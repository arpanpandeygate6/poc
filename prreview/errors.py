class PRReviewError(Exception):
    """Base error."""


class InputError(PRReviewError):
    """Problem collecting PR input (git, GitHub, Jira, arguments)."""
