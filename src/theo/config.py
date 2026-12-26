"""Theo's fixed choices: which models do what, and how long an idle chat is kept. They change
with the code (tested and committed), not per server.

What the owner may change while Theo runs (limits, the sign-up question, the site's address) is
kept in app.db and set on the admin page (theo.accounts: LIMITS, setting). Secrets (API keys) stay
in the environment: deploy/theo.env on a server."""

# The answering agent's model. Named, not left to Claude Code's default for the account, which
# differs between machines and changes with releases (eval/speed-results.md compares models).
MODEL: str | None = "claude-sonnet-5-6"
# Short titles for saved conversations (theo.chat.summarize).
SUMMARY_MODEL = "claude-haiku-5-5"
# Whether a message is an attack on Theo, for new accounts and what Jev flags, and the guide that
# answers questions about using it, and the host that replies to asides (theo.gatekeeper).
CHECK_MODEL = "claude-sonnet-5-6"
# The same request goes to this one if CHECK_MODEL declines to answer it.
CHECK_FALLBACK = "claude-opus-4-8"
# Finding a Bible passage from a description in the reader (theo.scripture.lookup).
LOOKUP_MODEL = "claude-haiku-5-5"
# Summaries of the commentaries on a Bible chapter (theo.scripture.summaries).
NOTES_MODEL = "claude-sonnet-5-5"
# An idle chat's Claude Code process is shut down after this long, and resumed from its
# transcript on the next question.
SUSPEND_MINUTES = 10
