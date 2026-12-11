# Brand · Architecture that Works

Default brand for Yannic's decks. Use the `atw-night` theme (dark is how he operates) or `atw-chartroom` for print and bright rooms.

- **Brand name** Architecture that Works (capital W, no exclamation mark).
- **Tagline, always verbatim** Hands-on architecture you can run, not just admire on a slide.
- **Signature, last slide and footer** Yannic · Architecture that Works · Hands-on architecture you can run, not just admire on a slide.
- **Handles** github.com/architecture-that-works · flagship repo agentic-sdlc · yannicsuurmeijer.com (say yannicsuurmeijer.dev on stage).
- **Personality** precise engineer with good energy. Exact, structured, trustworthy, approachable, makes others smarter. Never cold, corporate or buzzword heavy.

## Colour and type
Deep navy `#0B1F3A`, teal `#14B8A6` as the single accent at most about a tenth of a surface, warm off-white `#F7F5F0` instead of pure white. Space Grotesk for headings, Inter for body, JetBrains Mono for labels and code. 8px grid, 6 to 8px radius, optional subtle blueprint grid. All of it lives in `themes/atw-*.css`.

## Family names
Everything in the organisation builds forward on the brand name: **<thing> that Works**. The GitHub organisation is Architecture that Works (`architecture-that-works`), its GitHub project is Project that Works, and the GitHub App the agents act through is `agent-that-works`. Name new things the same way, in sentence case for display ("Project that Works") and kebab case for identifiers (`agent-that-works`).

## Marks
Two marks, one family. Both are designed in the design system, which holds their files (consume, never copy). Here they are drawn from theme tokens so they follow every style.

| Mark | Who it stands for | Here |
|---|---|---|
| **Helm** · a ship's wheel, no hub dot, teal king spoke at 45° to starboard, comet sweep from nine o'clock | Yannic and the organisation | `helm()` in `patterns/_macros.html` (placeholder until the design system's SVG replaces it) |
| **Needle** · a bearing: a slim ring with a compass needle, teal point up and to the right at the king spoke's 45° | `agent-that-works`, the non-user identity that opens pull requests and writes notes in issues | `agent_mark(size, cut)` in `patterns/_macros.html` |

The Needle's rules, decided in the logo sessions of 11 December 2026 (canvas: agent-that-works · GitHub App logo):

- **The point steers the right way.** Teal ahead, up and to the right at exactly 45°, the same angle as the helm's king spoke. Paper behind. The point sits inside the ring with a clear gap, never touching or crossing the rim.
- **Centred.** Tip and tail are the same length, so the needle's centre is the ring's centre.
- **Proportions** on the 32 unit grid (the "verhouding" Yannic chose, the small cut): ring radius 12, rim 2.4, needle 7.2 wide, tip 1.26 clear of the rim. The large cut is lighter for big uses: ring 10, rim 1.75, needle 4.9 wide.
- **Three cuts, picked by size**, like the helm and its margin cut. Large for 64px and up. Small for 40px and below (just enough navy around the ring). Circle for round crops: the small cut scaled 1.19 so the ring runs along the crop at 15.75 of 16. GitHub shows the app logo as a circle, so the circle cut is the upload (`agent-that-works-needle-github-512.png`, a square navy PNG; GitHub crops it).
- **Colours** navy `#0B1F3A` ground, paper `#F7F5F0` ring and tail, teal `#14B8A6` point. On light grounds the Chart Room version: paper ground, navy ring, teal-700 `#0F766E` point.
- **Known trade-off.** On a white page the circle cut's paper ring meets the page at its edge. Bring the ring in by about a pixel if light mode matters more than size.
- **Check marks at real pixels.** Render every candidate at 16, 20, 24, 32 and 40px and look at the pixels enlarged before choosing; what reads at 240px can fail at 20px. Shapes that read as something else at small sizes were rejected: a crosshair (ticks on the ring), a close button (a four point rose), a reload icon (a looping arrow).
- **Never colour alone.** A person's avatar is round and an app's is a rounded square or a circle; the Needle carries the rest of the difference by shape.

On slides, use the Needle wherever the agent acts (a bot's byline, an actor in a flow or C4 diagram, the author of a pull request) and the helm for Yannic and the organisation.

## Voice on slides
- No dashes of any kind as pauses. Restructure with periods, commas, parentheses or the middot ·. Hyphens only inside identifiers like `agentic-sdlc`, and in "Hands-on".
- Few colons. The check allows one per slide by default.
- Warm and concrete, grounded in real tools and real moments (the campervan, sailing, GitHub mobile). Admit misjudgments and credit pushback.
- Titles are sentences people would say out loud, not labels.
- End on an invitation to imagine or act, never on "thank you".
