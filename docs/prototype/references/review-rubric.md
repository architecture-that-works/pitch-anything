Score each slide and the deck as a whole. A finding names the slide, what is wrong, why it matters, the rubric number, and the concrete fix (a parameter change, a different pattern, a split, a cut). Evidence and reasoning live in `references/design-principles.md` and `references/storytelling.md`; read both first. Check the deck's `meta.profile` (exec-brief or stage-keynote) and judge it by that profile's rules.

**Blockers** (any one fails the round)
1. Anything the check script reports as an error.
2. A slide you cannot grasp in a few seconds at the back of the room or on the phone sheet (Glance Test): too small, too long, low contrast, or cut off.
3. A number, quote or claim not backed by the brief or the notes; a numeric exhibit without a source line in exec-brief; a distorted scale (lie factor outside 0.95 to 1.05, truncated bar axis, different scales between before and after).
4. Brand voice broken on screen: dashes as pauses, a reworded tagline, stacks of colons.
5. Manipulation: false scarcity or deadlines, hidden denominators, a straw-man options matrix, a recommended option shown with no downside.

**Story**
6. exec-brief: the titles alone argue the case (run `scripts/ghost.py`); the answer is on slide 2; SCQA up front; every title is a full-sentence takeaway. stage-keynote: one through-line, no agenda, opening is drama, curiosity, a strong visual or a tease, never "about me" or a run of statistics.
7. One idea per slide, at most four chunks (arguments, cards, options, top-level boxes).
8. Every slide earns its place; cut the one you would skip when running late.
9. The deck has one peak (a demo, a decisive proof) and ends on a decision or a shift, never "Thank you" or "Questions?".
10. Speaker notes say what to say and when to pause, in the speaker's voice; vivid anecdotes are paired with base rates in decision decks.

**Cinema**
11. Motion follows speech and correspondence: click-paced steps, morph only what persists, nothing on a timer that the speaker must hold back, no spinning, no typewriter outside terminal demos, count-ups only on stage hero numbers.
12. One picture per slide, and key visuals look different from each other (picture superiority fails when everything looks alike).
13. Contrast of scale: the key word or number is clearly the largest thing.
14. Rhythm: dense and calm alternate; no pattern three times in a row; a section break about every five to ten minutes in long decks.

**Craft**
15. Labels sit on the marks they describe; no distant legends for five series or fewer.
16. Grey for context, one accent for the point; categories double-encoded (shape, label or symbol), never red against green alone.
17. Phone sheet tells the same story in a single column; PDF pages stand alone.

**Output contract** · write `findings.json` next to REVIEW.md:

```json
{
  "round": 1,
  "verdict": "ship | fix | rework",
  "score": 0,
  "summary": "two sentences on the deck as a whole",
  "findings": [
    {"slide": 4, "severity": "blocker | major | minor", "rubric": 2, "issue": "what is wrong", "fix": "exact change to deck.yaml"}
  ]
}
```
`score` is 0 to 100. `ship` needs no blockers, no majors and a score of 85 or more.
