// GAI-510 head-to-head (experiment, never in CI): the GAI-480 review engine, unchanged, with
// either Groq (as in production) or Claude as the model. Same cases and expectations as
// lib/review-engine.live.test.ts; only the client differs.
//
//   H2H_PROVIDER=claude H2H_OUT=out.jsonl npx vitest run lib/h2h.live.test.ts
//   H2H_PROVIDER=groq GROQ_API_KEY=... H2H_OUT=out.jsonl npx vitest run lib/h2h.live.test.ts
//
// H2H_RUNS (default 3) runs of #10261, H2H_PLANTED_RUNS (default 1) per planted bug,
// H2H_ONLY one case name. Each review appends one JSON line to H2H_OUT.
import { describe, it } from 'vitest';
import { appendFileSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import OpenAI from 'openai';
import { buildRelatedCode } from './related-code';
import { reviewBlock, verifyContext } from './verify-findings';
import { buildPRSystemPrompt, frameworkChecks } from './prompts';
import { CATEGORY_INSTRUCTION, buildSuppressionInstruction } from './memory-core';
import { detectFrameworks } from './classifier';
import { runReviewEngine } from './review-engine';
import { parseReview } from './parse-review';
import { issueLines } from './review-format';
import { claudeChatClient, type CallRecord } from './h2h-claude-client';

const PROVIDER = process.env.H2H_PROVIDER ?? '';
const LIVE = PROVIDER === 'claude' || (PROVIDER === 'groq' && !!process.env.GROQ_API_KEY);
const FIX = join(__dirname, '__fixtures__', 'pr-reviews');
const OTJ = 'admin/scripts/controllers/one-time-job/oneTimeJobOverviewController.js';
const TR = 'admin/scripts/controllers/technician-route/technicianRouteController.js';
const OTJ_HTML = 'admin/templates/one-time-job/one-time-job.html';
const TR_HTML = 'admin/templates/technician-route/technicianroute.html';
const read = (f: string) => readFileSync(join(FIX, f), 'utf8');
const BODY = `## PM-20703: Duplicate one-time job invoices (recreate invoice fixes)

A one-time job could get a second invoice when the page was stale and the user closed the job with an invoice again. The backend now refuses a duplicate (\`INVOICE_ALREADY_EXIST\`) unless the UI says the user really wants another invoice. This PR is the UI side of that.

- "Yes, close and create another invoice" now calls \`createJobInvoice(jobId, true)\`, which sends \`recreateInvoice: true\` and \`existingInvoiceId\` to \`/create_one_job_invoice\`.
- If the API answers \`INVOICE_ALREADY_EXIST\`, the job is reloaded instead of showing an error.
- \`checkInvoiceExist\` keeps the job's current invoice id; "Yes, close and create another invoice" passes \`recreateInvoice\` through \`closeJob\` → \`createOneJobInvoice\`. On \`INVOICE_ALREADY_EXIST\` the route's job status is refreshed.`;

type Case = { name: string; files: Map<string, string>; patches: Map<string, string> };
function baseCase(): Case {
  return {
    name: '10261',
    files: new Map([[OTJ, read('10261-oneTimeJobOverviewController.js')], [TR, read('10261-technicianRouteController.js')]]),
    patches: new Map([
      [OTJ, read('10261-oneTimeJobOverviewController.patch')], [TR, read('10261-technicianRouteController.patch')],
      [OTJ_HTML, read('10261-one-time-job.html.patch')], [TR_HTML, read('10261-technicianroute.html.patch')],
    ]),
  };
}
function planted(name: string, path: string): Case {
  const c = baseCase();
  c.name = name;
  c.files.set(path, read(`planted/${name}.js`));
  c.patches.set(path, read(`planted/${name}.patch`));
  return c;
}

/** The client the engine gets, plus a per-call log (time, tokens, cost). */
function makeClient(): { client: OpenAI; model: string; log: CallRecord[] } {
  const log: CallRecord[] = [];
  if (PROVIDER === 'claude') {
    const c = claudeChatClient({ log });
    return { client: c as unknown as OpenAI, model: process.env.CLAUDE_MODEL || 'claude', log };
  }
  const groq = new OpenAI({ baseURL: process.env.GROQ_BASE_URL || 'https://api.groq.com/openai/v1', apiKey: process.env.GROQ_API_KEY ?? '', timeout: 120_000 });
  const metered = {
    chat: { completions: { create: async (p: any) => {
      const started = Date.now();
      const r: any = await groq.chat.completions.create(p);
      log.push({ ms: Date.now() - started, inputTokens: r.usage?.prompt_tokens ?? 0, outputTokens: r.usage?.completion_tokens ?? 0, cacheRead: 0, cacheWrite: 0, costUsd: null, transport: 'sdk', model: r.model ?? p.model });
      return r;
    } } },
  };
  return { client: metered as unknown as OpenAI, model: process.env.LLM_MODEL || 'openai/gpt-oss-120b', log };
}

async function review(c: Case, run: number) {
  const { client, model, log } = makeClient();
  const entries = [...c.patches].map(([path, content]) => ({ path, content, domain: 'frontend', status: 'modified', name: path.split('/').pop()! }));
  const related = await buildRelatedCode({ repo: '', ref: '', files: entries, headFiles: c.files, repoPaths: Promise.resolve(null) });
  const blocks = [`## PR Description\n${BODY}`, ...entries.map(f => reviewBlock(f, c.files.get(f.path), 'diff', related.get(f.path), c.files, c.patches))];
  const paths = entries.map(e => e.path);
  const systemPrompt = buildPRSystemPrompt() + CATEGORY_INSTRUCTION
    + buildSuppressionInstruction(['missing-null-check', 'type-mismatch', 'ui-regression'])
    + frameworkChecks(detectFrameworks(paths, entries.map(e => e.content)));
  const started = Date.now();
  let out: Record<string, unknown>;
  try {
    const r = await runReviewEngine({
      client, model, systemPrompt, userHeader: 'PR: gate6/poolbrain-portal#10261\n\n', blocks, files: c.files, diffs: c.patches,
      verify: verifyContext(entries),
    });
    const parsed = parseReview(r.text);
    const issues = issueLines(r.text);
    out = {
      provider: PROVIDER, case: c.name, run, ok: true, verdict: parsed.verdict, complete: r.complete, passes: r.passes,
      blocking: issues.filter(i => i.severity === 'Critical' || i.severity === 'High').map(i => `[${i.severity}] ${i.text}`),
      medium: issues.filter(i => i.severity === 'Medium').map(i => i.text),
      low: issues.filter(i => i.severity === 'Low').map(i => i.text),
      dropped: r.dropped.map(d => `${d.action ?? 'dropped'}: ${d.issue.slice(0, 160)} — ${d.reason}`),
      judged: r.judged.map(j => `${j.verdict} ${j.severity}: ${j.text.slice(0, 120)}`),
      text: r.text,
    };
  } catch (err) {
    out = { provider: PROVIDER, case: c.name, run, ok: false, error: String((err as Error)?.message ?? err).slice(0, 500) };
  }
  Object.assign(out, {
    seconds: Math.round((Date.now() - started) / 100) / 10, calls: log.length,
    inputTokens: log.reduce((s, l) => s + l.inputTokens + l.cacheRead + l.cacheWrite, 0),
    outputTokens: log.reduce((s, l) => s + l.outputTokens, 0),
    costUsd: log.every(l => l.costUsd !== null) ? Math.round(log.reduce((s, l) => s + (l.costUsd ?? 0), 0) * 10000) / 10000 : null,
    models: [...new Set(log.map(l => l.model))], at: new Date().toISOString(),
  });
  if (process.env.H2H_OUT) appendFileSync(process.env.H2H_OUT, `${JSON.stringify(out)}\n`);
  const { text: _t, ...brief } = out;
  console.log(JSON.stringify(brief, null, 2));
  return out;
}

describe.skipIf(!LIVE)(`GAI-480 engine with ${PROVIDER || '(set H2H_PROVIDER)'}`, () => {
  const runs = Number(process.env.H2H_RUNS ?? 3);
  const plantedRuns = Number(process.env.H2H_PLANTED_RUNS ?? 1);
  const only = process.env.H2H_ONLY ?? '';
  // Results are recorded, not asserted: a failed expectation must not stop the other cases.
  it.runIf(!only || only === '10261')('#10261 (expect: no Critical/High, same verdict every run)', async () => {
    for (let i = 0; i < runs; i++) await review(baseCase(), i + 1);
  }, 3_600_000);
  const PLANTED: [string, string][] = [
    ['P1-spinner-never-reset', TR], ['P2-wrong-arguments', TR], ['P3-undefined-name', OTJ], ['P4-id-never-set', TR],
  ];
  for (const [name, path] of PLANTED) {
    it.runIf(!only || only === name)(name, async () => {
      for (let i = 0; i < plantedRuns; i++) await review(planted(name, path), i + 1);
    }, 3_600_000);
  }
});
