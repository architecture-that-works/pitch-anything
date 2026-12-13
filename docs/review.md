# Review

How to judge a built deck: seventeen points, and a reader who has not seen the deck being
written. The reasons behind the points are in [`design-principles.md`](design-principles.md)
and [`storytelling.md`](storytelling.md); read both first. Judge a deck by the rules of its
delivery mode, `meta.profile`.

The deck check (`uv run pitch check`) comes first and is not part of the review: a deck with
a finding is not reviewed, it is fixed.

## The rubric

**Blockers.** Any one fails the round.

1. Anything the deck check reports.
2. A slide you cannot grasp in a few seconds from the back of the room or on a phone: too
   small, too long, low contrast or cut off (the Glance Test).
3. A number, quote or claim that the brief or the notes do not back; a numeric exhibit without
   a source in an exec-brief; a distorted scale (a lie factor outside 0.95 to 1.05, a truncated
   bar axis, different scales for before and after).
4. The brand's voice broken on screen, where the brand has voice rules: a reworded tagline,
   for one.
5. Manipulation: false scarcity or a false deadline, a hidden denominator, an options matrix
   with a straw man, a recommended option shown without a downside.

**Story**

6. In an exec-brief the titles alone argue the case, the answer is on slide 2, SCQA comes up
   front and every title is a full-sentence takeaway. A stage-keynote has one through-line and
   no agenda, and opens with drama, curiosity, a strong visual or a tease, never with "about
   me" or a run of statistics.
7. One idea per slide and at most four chunks: arguments, cards, options or top-level boxes.
8. Every slide earns its place. Cut the one you would skip when running late.
9. The deck has one peak, a demo or a decisive proof, and ends on a decision or a shift,
   never on "Thank you" or "Questions?".
10. The speaker notes say what to say and when to pause, in the speaker's voice. In a decision
    deck a vivid anecdote comes with a base rate.

**Cinema**

11. Motion follows speech and correspondence: steps the presenter paces, a morph only for
    what persists, nothing on a timer the speaker must hold back, no spinning, no typewriter
    outside a terminal demo, a count-up only on the hero numbers of a stage talk.
12. One picture per slide, and key visuals look different from each other.
13. Contrast of scale: the key word or number is clearly the largest thing.
14. Rhythm: dense and calm alternate, no layout three times in a row, and a long deck has a
    section break about every five to ten minutes.

**Craft**

15. Labels sit on the marks they describe; no distant legend for five series or fewer.
16. Grey for context and one accent for the point. Categories are encoded twice, by shape,
    label or symbol, never by red against green alone.
17. On a phone the deck tells the same story in a single column, and its printed pages stand
    alone.

## A remark and a verdict

A remark names the slide, the rubric point, the problem as the audience meets it, and the
exact change to `deck.yaml` that fixes it: new text, another layout, a split into two slides,
a cut, or a move to the notes. It is a **blocker**, a **major** or a **minor**.

The round ends in one verdict:

- **ship**: no blocker and no major. Publish.
- **fix**: apply every blocker and major and the minors that are cheap, run the deck check,
  then start the next round.
- **rework**: go back to the storyline, the titles alone, before touching a slide.

Stop after three rounds, also without a ship, and report what remains.

## Review with a fresh reader

The author knows what the deck means; the audience sees only what it shows. So each round is
read by someone, a person or an agent, who has not seen the deck being written. Give the
reader the built deck and its `deck.yaml`, and this brief:

> You review a presentation deck as its toughest friendly critic: a film editor who also
> knows the subject. You have not seen it before. Judge only what is on the slides and in
> the speaker notes.
>
> 1. Open the built deck and go through every slide, wide and at phone width. Read
>    `deck.yaml` for the words and the speaker notes.
> 2. Walk the rubric in order: blockers, story, cinema, craft. Be specific: every remark
>    names the slide, the rubric point, the problem as the audience meets it and the exact
>    change to `deck.yaml`.
> 3. Prefer a few strong remarks over many small ones. Do not repeat what the deck check
>    already reports.
> 4. Do not rewrite the speaker's voice into yours. Keep their words where they work and
>    change only what fails the rubric.
> 5. End with the verdict and the three remarks that matter most, in one short paragraph.
