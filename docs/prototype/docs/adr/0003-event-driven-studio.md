# 3 · Deck Studio is event driven, no polling

Status: accepted · 2026-11-26

**Context.** The studio has to reflect edits from the browser, from other editors on disk, and from teammates on GitHub.

**Decision.** The browser subscribes to one server-sent event stream. Files are watched with OS events. GitHub repository events arrive through `gh webhook forward` with HMAC-verified deliveries; pushes that change the deck are fast-forward pulled unless there is local unsaved work.

**Consequences.** Zero idle API traffic and sub-second feedback. `gh webhook forward` is a development tool, which fits a local editor; a hosted studio would use a real repository webhook with the same endpoint and secret.
