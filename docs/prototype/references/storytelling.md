# Storytelling frameworks · what to adopt, adapt or avoid

From `research/report.md` section 2. The reviewer agent reads this; it decides which framework governs a deck.

| Framework | Verdict | Use it for | Leave out |
|---|---|---|---|
| **Minto, Pyramid Principle and SCQA** | Adopt, primary for internal decks | Answer first, SCQA opening, 2 to 4 MECE supporting groups, action titles, horizontal and vertical logic, ghost deck before design | Nothing; it is the default for exec-brief |
| **Anderson, TED official guide** (+ TEDx speaker guides) | Adopt for stage, adapt for internal | Through-line, idea building as a gift, the five tools (connection, narration, explanation, persuasion, revelation), visuals only for revelation, explanation or delight, 18 minute ceiling, invisible structure, ≥ 42 pt on screen | Agenda slides on stage, sales pitches, opening with yourself or a string of numbers |
| **Duarte, sparkline and Glance Test** | Adapt | Vision talks, transformation pitches, current versus target; every slide graspable in a few seconds | Over-engineering routine decks |
| **Reynolds, Presentation Zen** | Adopt as aesthetic baseline, adapt density | Whitespace, one visual anchor, no template chrome | Extreme minimalism in exec-brief, where slides must stand alone |
| **Knaflic, Tufte, Cairo** | Adopt universally for data | Declutter, grey plus one accent, direct labels, takeaway titles, lie factor 0.95 to 1.05, small multiples, truthfulness | Chart junk, truncated bar axes, spaghetti lines, legends far from data |
| **Kahneman** | Adopt the replicated core | Loss and gain framing with numbers, anchoring on a transparent baseline, fluency with caveats, counter WYSIATI by showing rejected options and downsides, peak-end | Priming and ego depletion (failed replication) |
| **Klaff, Pitch Anything** | Adapt heavily, avoid manipulation | Crisp time boxes, short real stakes stories as hooks, calm peer posture, frame awareness as a diagnostic | Croc brain science, power busting, false deadlines, prizing games, frame stacking to dodge scrutiny |

## The two conflicts, resolved by profile
1. **Answer first versus suspense.** exec-brief: Minto (answer on slide 2). stage-keynote: Duarte and Anderson (tension, resolution late).
2. **Standalone density versus billboard.** exec-brief: action titles, sourced exhibits, readable as a PDF. stage-keynote: one idea, ≤ 12 words, edge to edge.

## Ethics line
Persuasion here respects the audience. Never manufacture scarcity or deadlines, hide denominators, distort scales, cherry-pick anecdotes as representative, or present an internal VP with deal-making games. Always show at least one real downside of the recommended option.

## STRONG in 20 minutes, recalibrated (second report)
From the second research report (LikeC4 solution bricks and evidence-calibrated pitching, intake in `research/INTAKE.md`). The skeleton is `library/storylines/strong-20.yaml`; `new_deck.py --storyline strong-20` starts a deck from it.

| Klaff step | Keep | Replace with | Why |
|---|---|---|---|
| Set the frame | A shared time box | Answer first (SCQA) in the first 90 seconds, the decision named up front | Authority comes from concision and command of the trade-off, not status games |
| Tell the story | Concrete stakes | What is versus what could be (Duarte), without blaming teams | |
| Reveal the intrigue | A short tension story | A real, anonymised incident or near miss from your own floor | Experts counter-argue when they sense evasion (hot cognition); a real problem keeps them engaged |
| Offer the prize | The offer | The paved road is the prize and stays optional; going off-road is allowed at the team's own cost | Controlling language ("must", "mandatory") raises reactance, most of all for freedoms engineers already hold |
| Nail the hookpoint | A memorable moment | Show it running, then raise and answer the two toughest objections yourself (support, then refute) | Refutational two-sided messages outperform one-sided ones; conceding without refuting underperforms |
| Get a decision | One clear ask | Binary approvals with owners, dates only for Now (Now, Next, Later) | Fragile dates cost credibility |

Rules that follow for decks: one action title of 15 words or fewer that carries the argument, plus two or three labels placed on the diagram itself (spatial contiguity); morph only between slides that are the same thing at two zoom levels, never between unrelated slides; never colour alone for status (border, glyph and word).

### Evidence status
Claims from the report are graded before they reach a slide or a talk. **Established** means a well-known, replicated source I could place; **verify** means check the primary source before quoting it.

| Claim | Source given | Status |
|---|---|---|
| Triune brain ("croc brain") is not how vertebrate brains evolved | Cesario, Johnson and Eisthen 2020 | Established |
| Refutational two-sided messages beat one-sided; non-refutational concessions do worse | O'Keefe 1999 meta-analysis | Established (effects are small, r about 0.08) |
| Controlling language drives reactance through anger and counterarguing | Rains 2013 | Established |
| Gain and loss framing do not differ in persuasiveness in general | O'Keefe and Jensen 2006 | Established |
| Ego depletion and social priming failed preregistered multi-lab replications | Hagger et al. 2016, Vohs et al. 2021 | Established |
| Prospect theory framing replicated across countries | Ruggeri et al. 2020 | Established |
| Partial redundancy (short labels with visuals) helps | Adesope and Nesbit 2012 | Established |
| Animated transitions help only with real semantic correspondence | Heer and Robertson 2007 | Established |
| Freedom-threatening language effect sizes (r 0.17 to 0.21) | "Li and Shi 2026" multilevel meta-analysis | **Verify**: could not place this paper |
| Mayer principle effect sizes quoted (d 0.86, 0.70, 1.31, 0.78) | Mayer 2021 | **Verify** against the edition you cite |
| EU AI Act fine levels and dates for data governance | vendor summaries | **Verify** against the Act's own penalty article before any slide uses them |
| Golden-path speedups (weeks to hours) | vendor case studies | **Verify**; label as vendor claims, measure your own |
| Company figures (sales, R&D spend, internal incidents) | annual report, internal logs | **Verify** each number at its source; internal incidents with the people involved |
