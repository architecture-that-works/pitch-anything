# Design system stand-in

A minimal stand-in for the Architecture that Works design system, which lives in its own repository and is maintained in isolation. pitch-anything only ever reads it, through `design/contract.yaml`.

It exists so decks, checks and tests run without the real one. Point a deck at the real design system with `meta.design_system: git+https://github.com/<org>/<design-system>@<tag>` or a local path, or set `PITCH_DESIGN_SYSTEM`.

Format: W3C Design Tokens Community Group (DTCG), one file per theme in `tokens/`. Primitives live under `primitive.*`; semantic tokens (the ones in the contract) alias them.
