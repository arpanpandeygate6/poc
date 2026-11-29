// Experiment only (GAI-510, option A): a Claude-backed stand-in for the OpenAI-SDK client the
// GAI-480 engine receives from lib/llm.ts. It implements the one method the engine uses,
// `chat.completions.create({ model, messages, max_tokens, temperature?, seed?, response_format? })`,
// and returns the same shape (`choices[0].message.content`, `finish_reason`, `usage`, `model`),
// so nothing else in the engine changes.
//
// Transports:
//   * ANTHROPIC_API_KEY set  → the official Anthropic SDK (`@anthropic-ai/sdk`, messages.create).
//     This is what a production change would use.
//   * otherwise              → the Claude Code CLI (`claude -p`, no tools, empty working dir,
//     system prompt replaced), so the experiment can run on a Claude Code login.
//
// Differences from Groq that the experiment accepts on purpose:
//   * temperature / seed are ignored: current Claude models reject non-default sampling values.
//   * response_format json_object becomes an instruction (+ code-fence stripping).
//   * the engine's model names (openai/gpt-oss-*) are ignored: every call goes to CLAUDE_MODEL.
import { spawn } from 'node:child_process';
import { appendFileSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

type Msg = { role: 'system' | 'user' | 'assistant'; content: string };
type Params = { model?: string; messages: Msg[]; max_tokens?: number; response_format?: { type: string }; [k: string]: unknown };

export interface CallRecord { ms: number; inputTokens: number; outputTokens: number; cacheRead: number; cacheWrite: number; costUsd: number | null; transport: 'sdk' | 'cli'; model: string }

const JSON_RULE = '\n\nAnswer with one JSON object only: no prose before or after it, no code fences.';
// Claude-specific quoting rule (H2H_QUOTE_RULE=1). The engine's judge checks each "evidence"
// line verbatim against the file; Claude tends to join two quotes on one line ("A  vs  B") or
// shorten code ("{ ... }"), which fails that check although the verdict is right (run 1, P1/P2).
const QUOTE_RULE = '\nIn every "evidence" value, copy code lines exactly as they appear in the file: one source line per line '
  + '(separate lines with \\n), never joined by words such as "vs" or "with", never shortened with "..." inside a line, '
  + 'and include the line that proves the claim (for a removed line, quote the removed line).';
const SDK_PRICE = { input: 2 / 1e6, output: 10 / 1e6, cacheRead: 0.2 / 1e6, cacheWrite: 2.5 / 1e6 }; // Sonnet 5.5 list price

export class ClaudeCallError extends Error {
  constructor(message: string, readonly status?: number) { super(message); this.name = 'ClaudeCallError'; }
}

function splitMessages(messages: Msg[], json: boolean): { system: string; turns: Msg[] } {
  const system = messages.filter(m => m.role === 'system').map(m => String(m.content)).join('\n\n')
    + (json ? JSON_RULE + (process.env.H2H_QUOTE_RULE === '1' ? QUOTE_RULE : '') : '');
  return { system, turns: messages.filter(m => m.role !== 'system') };
}

function unfence(text: string): string {
  const m = text.trim().match(/^```(?:json)?\s*\n([\s\S]*?)\n?```$/);
  return m ? m[1] : text;
}

function completion(text: string, finish: string, model: string, input: number, output: number) {
  return {
    id: `claude-${Date.now()}`, object: 'chat.completion', created: Math.floor(Date.now() / 1000), model,
    choices: [{ index: 0, message: { role: 'assistant', content: text }, finish_reason: finish }],
    usage: { prompt_tokens: input, completion_tokens: output, total_tokens: input + output },
  };
}

async function viaSdk(p: Params, model: string, log: CallRecord[]) {
  const { default: Anthropic } = await import('@anthropic-ai/sdk');
  const client = new Anthropic();
  const json = p.response_format?.type === 'json_object';
  const { system, turns } = splitMessages(p.messages, json);
  const started = Date.now();
  let res;
  try {
    res = await client.messages.create({
      model, max_tokens: Math.max(1024, Number(p.max_tokens ?? 8000)), system,
      messages: turns.map(t => ({ role: t.role as 'user' | 'assistant', content: String(t.content) })),
    });
  } catch (err) {
    const status = (err as { status?: number }).status;
    throw new ClaudeCallError(`Claude API error${status ? ` ${status}` : ''}: ${(err as Error).message}`, status);
  }
  const text = res.content.filter(b => b.type === 'text').map(b => (b as { text: string }).text).join('');
  const u = res.usage;
  const cacheRead = u.cache_read_input_tokens ?? 0, cacheWrite = u.cache_creation_input_tokens ?? 0;
  log.push({ ms: Date.now() - started, inputTokens: u.input_tokens, outputTokens: u.output_tokens, cacheRead, cacheWrite, transport: 'sdk', model: res.model,
    costUsd: u.input_tokens * SDK_PRICE.input + u.output_tokens * SDK_PRICE.output + cacheRead * SDK_PRICE.cacheRead + cacheWrite * SDK_PRICE.cacheWrite });
  const finish = res.stop_reason === 'max_tokens' ? 'length' : 'stop';
  return completion(json ? unfence(text) : text, finish, res.model, u.input_tokens + cacheRead + cacheWrite, u.output_tokens);
}

const ENV_KEEP = ['HOME', 'PATH', 'USER', 'LOGNAME', 'SHELL', 'TMPDIR', 'LANG', 'LC_ALL', 'TERM'];

function viaCli(p: Params, model: string, log: CallRecord[]): Promise<ReturnType<typeof completion>> {
  const bin = process.env.CLAUDE_BIN || 'claude';
  const json = p.response_format?.type === 'json_object';
  const { system, turns } = splitMessages(p.messages, json);
  const prompt = turns.map(t => (turns.length > 1 ? `[${t.role}]\n${t.content}` : String(t.content))).join('\n\n');
  const cwd = mkdtempSync(join(tmpdir(), 'h2h-claude-'));
  const args = ['-p', '--output-format', 'json', '--model', model, '--system-prompt', system, '--tools', '',
    '--strict-mcp-config', '--disable-slash-commands', '--no-session-persistence', '--setting-sources', '',
    '--permission-mode', 'dontAsk', '--max-budget-usd', process.env.CLAUDE_CALL_BUDGET_USD || '1'];
  const childEnv = Object.fromEntries(ENV_KEEP.filter(k => process.env[k]).map(k => [k, process.env[k]!])) as unknown as NodeJS.ProcessEnv;
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const child = spawn(bin, args, { cwd, env: childEnv });
    let out = '', err = '';
    const timer = setTimeout(() => child.kill('SIGKILL'), 300_000);
    child.stdout.on('data', (d: Buffer) => (out += d));
    child.stderr.on('data', (d: Buffer) => (err += d));
    child.on('error', e => { clearTimeout(timer); rmSync(cwd, { recursive: true, force: true }); reject(new ClaudeCallError(`claude CLI failed to start: ${e.message}`)); });
    child.on('close', code => {
      clearTimeout(timer);
      rmSync(cwd, { recursive: true, force: true });
      let env: Record<string, any>;
      try { env = JSON.parse(out); } catch { return reject(new ClaudeCallError(`claude CLI exit ${code}: ${(err || out).slice(0, 400)}`)); }
      const status = typeof env.api_error_status === 'number' ? env.api_error_status : undefined;
      if (env.is_error || env.subtype !== 'success') return reject(new ClaudeCallError(`claude CLI ${env.subtype}: ${String(env.result ?? '').slice(0, 300)}`, status));
      const u = env.usage ?? {};
      const used = Object.keys(env.modelUsage ?? {})[0] ?? model;
      const input = (u.input_tokens ?? 0) + (u.cache_read_input_tokens ?? 0) + (u.cache_creation_input_tokens ?? 0);
      log.push({ ms: Date.now() - started, inputTokens: u.input_tokens ?? 0, outputTokens: u.output_tokens ?? 0, cacheRead: u.cache_read_input_tokens ?? 0,
        cacheWrite: u.cache_creation_input_tokens ?? 0, costUsd: env.total_cost_usd ?? null, transport: 'cli', model: used });
      const text = String(env.result ?? '');
      resolve(completion(json ? unfence(text) : text, 'stop', used, input, u.output_tokens ?? 0));
    });
    child.stdin.end(prompt);
  });
}

/** An object the engine can use wherever it expects `new OpenAI(...)`. */
export function claudeChatClient(opts: { model?: string; log?: CallRecord[] } = {}) {
  const log = opts.log ?? [];
  const useSdk = !!process.env.ANTHROPIC_API_KEY;
  const model = opts.model || process.env.CLAUDE_MODEL || (useSdk ? 'claude-sonnet-5-5' : 'sonnet');
  // H2H_TRACE=<file>: append every request and answer (JSON lines) for debugging.
  const trace = process.env.H2H_TRACE;
  const create = async (p: Params) => {
    const r = await (useSdk ? viaSdk(p, model, log) : viaCli(p, model, log));
    if (trace) appendFileSync(trace, `${JSON.stringify({ request: p, answer: r.choices[0].message.content })}\n`);
    return r;
  };
  return { log, transport: useSdk ? 'sdk' : 'cli', chat: { completions: { create } } };
}
