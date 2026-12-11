# 1 · deck.yaml is the single source of truth

Status: accepted · 2026-11-26

**Context.** Decks are made by agents, by hand and in Deck Studio. Several editors on one deck drift apart unless one representation wins.

**Decision.** Every deck is one `deck.yaml` against a library of patterns with declared parameter contracts. HTML, PDF, thumbnails and measurements are build outputs. Deck Studio writes every edit straight back to the YAML.

**Consequences.** Decks diff and review well in git and are easy for agents to write. Visual edits round-trip through YAML, so the studio reformats the file and drops inline comments other than the leading block. Anything a pattern cannot express goes into a new pattern, not into per-deck HTML.
