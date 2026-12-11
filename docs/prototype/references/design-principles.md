# Design principles · evidence based (v2, from the deep research report)

Source: `research/report.md` (December 2026). Evidence strength follows the report: **strong** = replicated experiments or meta-analyses with effect sizes; **moderate** = practice consensus with partial lab support; **contested** = do not build on it. Each principle names how the engine and `check.py` enforce it, so the rule is mechanical wherever it can be.

## Two profiles, one contract
Every deck declares `meta.profile`: **exec-brief** (internal decisions: answer first, action titles, dense but sourced, survives as a PDF forwarded to someone who missed the meeting) or **stage-keynote** (conferences and TEDx: narrative tension, billboard slides, invisible structure). A slide may override with `profile:`. Patterns render in both; the profile changes type scale, margins, motion and the lint rules. Minto answer-first governs exec-brief; Duarte and Anderson suspense govern stage-keynote.

## The ten principles

| # | Principle | Evidence | Enforced by |
|---|---|---|---|
| 1 | **One relevant visual plus spoken words.** Every live slide is a structured graphic the speaker narrates, not prose to read. Speaker notes never appear on the slide. | Strong · multimedia d = 1.35, modality d = 1.00 (Mayer 2021) | Patterns are graphics by design; `dense` word budget; notes only in the notes panel |
| 2 | **Change the picture when you say it.** Complex visuals build in presenter-paced steps synced to speech. Never auto-timed. | Strong · temporal contiguity d = 1.31, segmenting meta-analysis k = 88 | Fragments (`.f`) are click paced; autoplay is off everywhere; inactive steps dim instead of vanishing where context helps |
| 3 | **Every mark encodes data or structure.** No decorative stock photos, borders, 3D, or gratuitous motion. | Strong · coherence d = 0.86 | Grain is a still texture; no spinning marks; brand-neutral pattern lint |
| 4 | **Labels sit on the thing they label.** No detached legends for five series or fewer. | Strong · spatial contiguity g = 0.63 | Chart patterns label directly; rubric item |
| 5 | **Grey for context, one accent for the point.** | Strong · signalling g+ = 0.53 for novices and experts alike | Tokens `--chart-context-*` and one `--accent`; rubric item |
| 6 | **Four chunks at most.** 3 to 4 arguments, KPI cards, options or top-level boxes per slide; chunk bigger systems hierarchically (C4). | Strong · Cowan's ~4 chunk limit | `chunk-cap` lint on every list a pattern marks as chunked |
| 7 | **Action titles in exec-brief, invisible structure on stage.** Exec-brief titles are full-sentence takeaways of 15 words or fewer, so the titles alone tell the story. Stage slides carry 12 words or fewer and no agenda. | Moderate · Minto, Knaflic, TEDx guide | `action-title` and `stage-words` lint; `ghost.py` prints titles only; `agenda-on-stage` lint |
| 8 | **Honest fluency.** High contrast, crisp type and a consistent grid make sound engineering easier to believe, so pair them with assumptions and sources. Frame both the cost of inaction and the gain; never fake scarcity, hide denominators or distort scales. | Strong · fluency (Reber et al. 2004), prospect theory replicated (Ruggeri et al. 2020) | `source` params on numeric exhibits with `missing-source` lint in exec-brief; rubric item on lie factor |
| 9 | **Animate only for correspondence or staging.** Morph only what keeps its identity; otherwise cut or cross-fade. Stagger is polish at most. | Strong · Heer and Robertson 2007; stagger shows no gain (Chevalier et al.) | Reveal 280 ms, stagger capped at 40 ms per item and 250 ms total; count-up only on stage and at most 400 ms; typewriter only for terminal input |
| 10 | **Design the peak and the end, and make it survive offline.** One memorable proof or demo; close on a decision or a shift, never "Thank you / Questions?". PDF and phone views stand alone. | Moderate to strong · peak-end rule | `weak-close` lint; print mode and PDF export; phone layouts checked |

## Quarantined (do not build on)
- **Behavioural priming** and **ego depletion** (Kahneman chapters 3 and 4) failed large preregistered replications. No "priming" imagery, no scheduling theories built on willpower.
- **The croc brain / triune brain** (Klaff) is refuted neuroanatomy. Keep the craft (crisp time-boxing, short real stories, calm peer posture), drop the biology.
- **Frame stacking for "hot cognition"** to switch off analysis: knowledgeable audiences counterargue harder. Never use it, least of all with engineers and finance.

## Boundary conditions worth remembering
- **Redundancy** is small overall (d = 0.10) but short printed labels and takeaway titles alongside narration help; full transcripts on screen hurt. Hence action titles plus direct labels, details in notes.
- **Picture superiority** disappears when pictures look alike. Generic icon grids and identical box-and-arrow slides do not stick; make key visuals distinct.
- **Expertise reversal**: scaffolds that help novices can slow experts, but signalling and segmenting help both.

## Motion vocabulary after the audit

| Primitive | Verdict | Engine rule |
|---|---|---|
| Step fragments | Core | Click paced, 1 to 4 semantic steps per slide |
| Morph (View Transitions) | Selective | Only for objects that persist across slides, 300 to 450 ms ease-out (backlog) |
| Reveal on entry | Constrained | 280 ms, stagger ≤ 40 ms per item and ≤ 250 ms total; off on dense exec-brief slides |
| Count-up | Stage only | ≤ 400 ms on stage-keynote hero numbers; never in exec-brief |
| Typewriter | Retired for content | Terminal command input only |
| Live components | Signature | Always a static final state for PDF and reduced motion |

## Story rules (unchanged, now with evidence)
- Write the titles first and read them alone (`python scripts/ghost.py deck.yaml`). In exec-brief they must argue the whole case.
- Exec-brief opens with SCQA and puts the answer on slide 2 (executive summary).
- Stage-keynote has one through-line, no agenda, an opening that is drama, curiosity, a strong visual or a tease, and a close that shows what changes.
- Real material only, credited. Pair every vivid anecdote with a base rate in decision decks.
