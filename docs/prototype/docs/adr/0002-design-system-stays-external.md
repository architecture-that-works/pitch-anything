# 2 · The design system stays external, consumed through a token contract

Status: accepted · 2026-12-06

**Context.** The Architecture that Works design system is maintained in isolation and serves more than decks (website, GitHub, docs). Copying its values into the deck library would fork the brand.

**Decision.** `design/contract.yaml` lists the tokens a deck needs, as W3C DTCG paths mapped to CSS custom properties. A deck points at a design system by path or by `git+<url>@<tag>`. `scripts/tokens.py` validates and converts the theme's token file at build time. Built-in themes remain only as a fallback.

**Consequences.** Re-skinning means a new design system tag, not a deck change. Contract changes are versioned and handed to the design system repo as issues. Decks pinned to a tag build reproducibly.
