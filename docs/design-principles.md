# Design principles

Ten rules for a slide that works. Each names the evidence behind it and where it is held
today: by the deck check (`uv run pitch check`), by the layouts and the page, or by the review
([`review.md`](review.md)). How to build the story around the slides is in
[`storytelling.md`](storytelling.md).

Evidence is graded. **Strong** means replicated experiments or meta-analyses with effect
sizes. **Moderate** means practice consensus with partial lab support. What failed
replication is listed under [Do not build on](#do-not-build-on). Effect sizes are quoted as
the sources give them: check the primary source before one reaches a slide
([`storytelling.md`](storytelling.md#evidence-status)).

## Two delivery modes

A deck names its delivery mode in `meta.profile`; a slide may name its own with `profile:`.

- **`exec-brief`** is an internal decision. The answer comes first, titles are full-sentence
  takeaways, slides are dense but sourced, and the deck still works when it is forwarded to
  someone who missed the meeting.
- **`stage-keynote`** is a conference talk. It has narrative tension, one idea per slide in
  few words, and a structure the audience does not see.

Every layout renders in both. On the page the mode changes one thing today: the numbers of a
`stats` slide count up on stage only. The other differences are rules for the author and the
reviewer.

## The ten principles

| # | Principle | Evidence | Held today by |
|---|---|---|---|
| 1 | **One relevant visual plus spoken words.** Every live slide is a structured graphic the speaker narrates, not prose to read. Speaker notes never appear on the slide. | Strong · multimedia d = 1.35, modality d = 1.00 (Mayer 2021) | The layouts are graphics by design; the deck check holds each layout's word budget; `notes` never reach a slide |
| 2 | **Change the picture when you say it.** Complex visuals build in steps the presenter paces, in step with speech. Never on a timer. | Strong · temporal contiguity d = 1.31, segmenting meta-analysis k = 88 | Build steps move on a key; a demo clip plays only when the speaker starts it |
| 3 | **Every mark encodes data or structure.** No decorative stock photos, borders, 3D or motion for its own sake. | Strong · coherence d = 0.86 | The layouts; review point 11 |
| 4 | **Labels sit on the thing they label.** No detached legend for five series or fewer. | Strong · spatial contiguity g = 0.63 | Review point 15 |
| 5 | **Grey for context, one accent for the point.** | Strong · signalling g+ = 0.53, for novices and experts alike | Every style has one accent token; review point 16 |
| 6 | **Four chunks at most.** Three to four arguments, number cards, options or top-level boxes per slide; split a bigger system into levels. | Strong · Cowan's limit of about four chunks | Each layout's contract caps its lists; review point 7 |
| 7 | **Action titles in exec-brief, invisible structure on stage.** Exec-brief titles are full-sentence takeaways of 15 words or fewer, so the titles alone tell the story. Stage slides carry 12 words or fewer and no agenda. | Moderate · Minto, Knaflic, the TEDx speaker guide | Review point 6 |
| 8 | **Honest fluency.** High contrast, crisp type and a consistent grid make sound work easier to believe, so pair them with assumptions and sources. Frame both the cost of doing nothing and the gain. Never fake scarcity, hide a denominator or distort a scale. | Strong · fluency (Reber et al. 2004); prospect theory replicated (Ruggeri et al. 2020) | Every style is checked for contrast (ADR-008); a slide records its `source`; review points 3 and 5 |
| 9 | **Animate only for correspondence or staging.** Morph only what keeps its identity; otherwise cut or cross-fade. A stagger is polish at most. | Strong · Heer and Robertson 2007; a stagger shows no gain (Chevalier et al.) | Timings are set once, in `src/html/deck.css`; a layout or a style never sets one (ADR-005) |
| 10 | **Design the peak and the end, and make it survive offline.** One memorable proof or demo. Close on a decision or a shift, never on "Thank you" or "Questions?". The printed and the phone view stand alone. | Moderate to strong · the peak-end rule | Review points 9 and 17 |

## Do not build on

- **Behavioural priming and ego depletion** (Kahneman, chapters 3 and 4) failed large
  preregistered replications. No "priming" imagery, no scheduling theory built on willpower.
- **The croc brain, or triune brain** (Klaff) is refuted neuroanatomy. Keep the craft: crisp
  time boxes, short real stories, a calm peer posture. Drop the biology.
- **Frame stacking for "hot cognition"**, to switch off analysis. A knowledgeable audience
  argues back harder. Never use it, least of all with engineers and finance.

## Boundary conditions

- **Redundancy** is small overall (d = 0.10), but short printed labels and takeaway titles
  beside narration help, and a full transcript on screen hurts. Hence action titles plus
  direct labels, with the detail in the notes.
- **Picture superiority** disappears when pictures look alike. A generic icon grid or the same
  boxes and arrows on every slide does not stick: make key visuals distinct.
- **Expertise reversal**: a scaffold that helps a novice can slow an expert, but signalling
  and segmenting help both.

## Motion

| Primitive | Verdict | Rule |
|---|---|---|
| Build steps | Core | Paced by the presenter; one to four steps per slide, each with a meaning |
| Morph between slides | Selective | Only for objects that persist across slides, 300 to 450 ms, ease out |
| Entry in sequence | Constrained | 40 ms per item and 250 ms in total at most; off on dense exec-brief slides |
| Count-up | Stage only | 400 ms at most, on the hero numbers of a stage-keynote; never in an exec-brief |
| Typewriter | Retired for content | Terminal command input only |
| Live components | Signature | Always a static final state for print and reduced motion |
