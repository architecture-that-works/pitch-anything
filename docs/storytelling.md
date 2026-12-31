# Storytelling

Which published method governs which deck, what to take from each and what to leave out, and
the steps from a brief to a deck: [From brief to deck](#from-brief-to-deck) is the one
description of making a deck with Claude. The rules for a single slide are in
[`design-principles.md`](design-principles.md); how to judge the result is in
[`review.md`](review.md).

## Frameworks: adopt, adapt or avoid

| Framework | Verdict | Use it for | Leave out |
|---|---|---|---|
| **Minto**, the Pyramid Principle and SCQA (situation, complication, question, answer) | Adopt, first choice for internal decks | Answer first, an SCQA opening, two to four supporting groups that do not overlap and leave nothing out, action titles, logic across and down, the titles written before any slide | Nothing: it is the default for an exec-brief |
| **Anderson**, the official TED guide, and the TEDx speaker guides | Adopt for stage, adapt for internal | A through-line, building an idea as a gift, the five tools (connection, narration, explanation, persuasion, revelation), visuals only for revelation, explanation or delight, 18 minutes at most, invisible structure, type of 42 pt or more on screen | An agenda slide on stage, a sales pitch, opening with yourself or with a run of numbers |
| **Duarte**, the sparkline and the Glance Test | Adapt | Vision talks, pitches for a change, what is against what could be; every slide grasped in a few seconds | Over-engineering a routine deck |
| **Reynolds**, Presentation Zen | Adopt as the visual baseline, adapt the density | White space, one visual anchor, no template chrome | Extreme minimalism in an exec-brief, where slides must stand alone |
| **Knaflic, Tufte, Cairo** | Adopt for all data | Declutter, grey plus one accent, direct labels, takeaway titles, a lie factor of 0.95 to 1.05, small multiples, truthfulness | Chart junk, a truncated bar axis, spaghetti lines, a legend far from the data |
| **Kahneman** | Adopt the replicated core | Loss and gain framing with numbers, anchoring on a transparent baseline, fluency with caveats, showing rejected options and downsides against "what you see is all there is", the peak-end rule | Priming and ego depletion, which failed replication |
| **Klaff**, Pitch Anything | Adapt heavily, avoid manipulation | Crisp time boxes, short real stories about what is at stake as hooks, a calm peer posture, frame awareness as a diagnostic | The croc brain science, power busting, false deadlines, prizing games, frame stacking to dodge scrutiny |

## Two conflicts, resolved by delivery mode

1. **Answer first against suspense.** In an `exec-brief` Minto governs: the answer is on slide
   2. In a `stage-keynote` Duarte and Anderson govern: tension first, resolution late.
2. **Standalone density against the billboard.** An `exec-brief` has action titles and sourced
   exhibits and reads as a document. A `stage-keynote` has one idea in 12 words or fewer,
   edge to edge.

## Rules for every deck

- Write the titles first and read them alone. In an exec-brief they must argue the whole
  case.
- An exec-brief opens with SCQA and puts the answer on slide 2, as an executive summary.
- A stage-keynote has one through-line and no agenda. It opens with drama, curiosity, a
  strong visual or a tease, and it closes on what changes.
- One idea per slide, one picture per slide, one accent per slide.
- Real material only, credited. Never invent a quote, a testimonial, a number or a result.
  In a decision deck, pair every vivid anecdote with a base rate.

## The ethics line

Persuasion here respects the audience. Never manufacture scarcity or a deadline, hide a
denominator, distort a scale, present a hand-picked anecdote as typical, or play deal-making
games with the people who decide. Always show at least one real downside of the option you
recommend.

## The 20-minute pitch, recalibrated

Klaff's six steps, with what the evidence keeps and what it replaces, for a pitch to
engineers and the people who lead them.

| Klaff's step | Keep | Replace with | Why |
|---|---|---|---|
| Set the frame | A shared time box | The answer first (SCQA) in the first 90 seconds, with the decision named up front | Authority comes from being concise and in command of the trade-off, not from status games |
| Tell the story | Concrete stakes | What is against what could be (Duarte), without blaming teams | |
| Reveal the intrigue | A short story with tension | A real, anonymised incident or near miss from your own floor | Experts argue back when they sense evasion; a real problem keeps them engaged |
| Offer the prize | The offer | The paved road is the prize and stays optional; going off-road is allowed at the team's own cost | Controlling language ("must", "mandatory") raises reactance, most of all for freedoms engineers already hold |
| Nail the hookpoint | A memorable moment | Show it running, then raise the two toughest objections yourself and answer them: support first, then refute | A two-sided message that refutes beats a one-sided one; conceding without refuting does worse |
| Get a decision | One clear ask | Approvals that are yes or no, each with an owner; dates only for Now (Now, Next, Later) | A fragile date costs credibility |

Rules that follow for the slides:

- One action title of 15 words or fewer carries the argument, with two or three labels placed
  on the diagram itself.
- Morph only between slides that show the same thing at two zoom levels, never between
  unrelated slides.
- Never colour alone for a status: add a border, a glyph and a word.

## Evidence status

A claim is graded before it reaches a slide or a talk. **Established** means a well-known,
replicated source that could be placed. **Verify** means: check the primary source before
quoting it.

| Claim | Source | Status |
|---|---|---|
| The triune brain ("croc brain") is not how vertebrate brains evolved | Cesario, Johnson and Eisthen 2020 | Established |
| A two-sided message that refutes beats a one-sided one; conceding without refuting does worse | O'Keefe 1999, meta-analysis | Established (small effects, r about 0.08) |
| Controlling language drives reactance through anger and counter-argument | Rains 2013 | Established |
| Gain and loss framing do not differ in persuasiveness in general | O'Keefe and Jensen 2006 | Established |
| Ego depletion and social priming failed preregistered multi-lab replications | Hagger et al. 2016, Vohs et al. 2021 | Established |
| Prospect theory framing replicated across countries | Ruggeri et al. 2020 | Established |
| Partial redundancy (short labels with visuals) helps | Adesope and Nesbit 2012 | Established |
| An animated transition helps only with real semantic correspondence | Heer and Robertson 2007 | Established |
| Effect sizes for freedom-threatening language (r 0.17 to 0.21) | "Li and Shi 2026", multilevel meta-analysis | **Verify**: this paper could not be placed |
| The effect sizes quoted for Mayer's principles | Mayer 2021 | **Verify** against the edition you cite |

Figures from a vendor, from a law or from your own organisation are always **Verify**: take
each number from its primary source, label a vendor's claim as a vendor's claim, and check an
internal incident with the people involved.

## Slide kinds

A kind is a slide's job in the story. Each kind is a folder of default slides in
`src/library/`; `uv run pitch library` lists them with a line on each. "Where" is the part
of the story a kind serves: the opening, the proof, the landing, or any. "Support" is how
strong the research behind the kind is (see [Evidence status](#evidence-status)).

| Kind | Where | Its job | Support |
|---|---|---|---|
| `hook` | opening | Earn attention and plant the line the talk keeps coming back to | strong |
| `agenda` | opening | The sequence of decisions and the time for each; never on a stage | strong |
| `decide` | opening and landing | The whole argument on one page up front; at the end the exact decision, its owner and its date | strong |
| `analysis` | opening and proof | Agree on the question before the answer is debated; then why the problem happens and the few levers that matter | strong |
| `architecture` | proof | A shared map of boundaries, trust zones and ownership; the approved building blocks before the architecture | strong |
| `options` | proof | Real alternatives against stated criteria, including a downside of the winner | strong |
| `compare` | proof | Before against after, or a claim against the pushback, on matched scales | strong |
| `metrics` | proof | The one number, the trend or the scorecard, always with a baseline and a source | strong |
| `findings` | proof | What an audit found, ticked off with a running count | not rated |
| `demo` | proof | The real thing, working, with a recorded fallback | not rated |
| `roadmap` | proof and landing | A flow from end to end with its handoffs, or a loop where each step speeds up the next; then horizons of confidence and real dependencies, without false precision | strong |
| `objections` | landing | The two hardest fair challenges, each answered with evidence and the trade-off chosen on purpose | moderate |
| `team` | opening and landing | Why to trust the speaker on this problem; who builds, who runs and how teams work together | strong |
| `quote` | any | A real voice; in a decision deck, paired with how common the view is | strong to moderate |
| `chapter` | any | Reset attention and state the claim of the next part | strong |
| `close` | landing | Lock in the takeaway and the next action; stays up during questions | moderate to strong |

Kinds the library has no slide for yet are rows in the [roadmap](ROADMAP.md): the business
case, a decision record with its consequences, risks, the appendix and strategy on a page.

## From brief to deck

How a session that opens this repository turns someone's material into a page they can comment
on and, when they ask, a PowerPoint file. The commands, the talk folder and what each verb
writes are in [the interface](interface.md); this section gives the order and the judgement
calls.

**The start.** The work happens in one talk folder, as [Submit](interface.md#submit) describes
it, and the folder is never committed to this repository (ADR-009). What the person brings is
turned into `deck.yaml`, the only file edited:

- **Loose notes** are written into `deck.yaml` as titles, slide fields and `notes`.
- **A sketch or a whiteboard photo** is read for its content. A photo worth showing is placed
  beside `deck.yaml` and named as the image visual of a `split` slide.
- **A draft .pptx** goes through `pitch import`
  ([Start from a PowerPoint file](guide.md#start-from-a-powerpoint-file)). Each shape the
  report lists as not placed is rebuilt on a fitting layout from the text its report line
  carries, such as a table's cells on `compare`, or it is named to the person. A chart's line
  carries only its title, so its values are asked for or it becomes an open slide. The .pptx is
  never read any other way.

**Nothing invented.** Numbers, quotes and names come only from what the person gave
([Rules for every deck](#rules-for-every-deck)). A gap becomes a question in the round of
step 1, or an open slide that names what is missing.

1. **Brief.** Pin down the audience, the one message, the length in minutes, the source
   material and the setting: stage, call, phone or print. Ask only for what is missing and
   decides something, in one round.
2. **Delivery mode and storyline.** Set `meta.profile`. Write the titles as the storyline and
   read them alone before any slide exists.
3. **Map to layouts.** For each title, take a default slide from the library when one fits
   (`uv run pitch library` lists them; `use: <kind>/<variant>` picks one) and rewrite its
   words. Otherwise pick the layout whose use fits. Mind the rhythm: dense then calm, no
   layout three times in a row, a cover first and a closing last.
4. **Build and check until clean.** `uv run pitch check deck.yaml` reports every finding;
   fix each one. A finding is never waived. When a slide cannot pass in its layout, change
   the layout or split the slide. Never style one deck by hand. The check applies the
   title-length rule (at most 15 words in a title, or in a subtitle where the layout has one)
   and each layout's own word budget. It applies no purpose word budget, because no deck or
   slide sets a purpose (ADR-004); that budget is the preflight's (see PowerPoint below).
5. **Review with a fresh reader**, at most three rounds ([`review.md`](review.md)).
6. **Grow the library, not the deck.** A slide that worked becomes a default slide in
   `src/library/`. An arrangement you wanted twice becomes a layout
   ([`guide.md`](guide.md#add-a-layout)). A new look is a style or a brand pack, never
   overrides in a deck.

**Before handing over.** After step 4, the page is handed over only when `pitch check` finds nothing and
`pitch build` has written it. Every slide of the built page is looked at: with a browser, each
one opened at its `#slide-<n>` address ([Retrieve](interface.md#retrieve)). With no browser
(ADR-012), each slide's words and layout in `deck.yaml` are checked against the Glance Test in
[the rubric](review.md#the-rubric), and the person is told that no browser was used and asked to
open the page and confirm.

**Feedback.** A remark changes `deck.yaml`, never the page (ADR-014); then `pitch check` and
`pitch build` run again. Only the slides the remark is about change: every other slide keeps
its words.

**PowerPoint.** The file is made only when the person asks for it, with `pitch pptx`
([Export to PowerPoint](guide.md#export-to-powerpoint)), which reads the page in a browser on the
machine and stops when it can open none. Of a `tabs` or `cycle` slide only the open panel is in the
file; the command names each such slide, and the session tells the person. `pitch preflight` runs on the file
before it is handed over ([Check a PowerPoint file before it is sent](guide.md#check-a-powerpoint-file-before-it-is-sent)).
An error finding is fixed in `deck.yaml`, and the file is exported again to a new path, since
`pitch pptx` never overwrites one; then, as for feedback, `pitch check` and `pitch build` run
again, and `pitch preflight` runs on the new file.

Only `pitch preflight` applies the purpose word budget (briefing, 70 words, by default), and
it applies it to the exported file. That file's count also includes text the layouts add,
such as labels and signal words, so a slide that passed `pitch check` can still go over the
budget there. A session therefore expects possible `words-over-budget` findings from the
preflight and fixes them in `deck.yaml`, like any other error finding.
