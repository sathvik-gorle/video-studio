# Comedy pipeline

Language models converge on the same few jokes: over 90% of 1,008 sampled ChatGPT jokes were the same 25. So: anchor on a human seed, generate many angles, judge them pairwise, then punch up. Write each step's output into `brief.md`.

1. **Seed (from the user, required).** One real, specific observation, rule, character or frustration. Example: "my dorm's laundry room only works at 3 a.m."
   - If the user gave none, ask for one. Offer three seed shapes as examples: an annoying rule at work or school; an object that clearly hates you; a habit your friend group has.
   - Never free-invent the premise.
2. **Angles.** Write 12 variants of the seed's angle:
   - exaggerate;
   - reverse;
   - take it literally;
   - give an object feelings;
   - push it to its logical extreme;
   - put the wrong person in charge.
   Ban the stock templates: "X walks into a bar", puns on the topic's name, "nobody: / me:", "Karen", "it's giving", and anything that is a known meme's catchphrase.
3. **Pairwise tournament.** Compare the angles two at a time on surprise, specificity, showability (can our verbs and sets animate it?) and relatability. Keep the top 2. Pairwise judging tracks human taste better than scoring each one alone.
4. **Skeleton** (pick the preset's):
   - **rule-world:** rule → example with a number → stakes → except me → a named person → 3 failed tries → big moment → the flip of line 1;
   - **skit:** setup → escalation ×2 → turn → tag;
   - **list:** 3 plausible items → 1 absurd one;
   - **text story:** hook message → rising exchanges → typing pause → twist.
   Write the beats with seconds *first*, then the lines.
5. **Punch-up.**
   - The funny word goes last in its sentence.
   - Cut every word before a punchline that isn't needed.
   - Replace vague words with names and numbers.
   - One idea per line.
   - Plant 2 details early and pay them off.
   - Never explain the joke.
   - The tag calls back to something earlier.
6. **Critique (score 1–5; revise anything under 4):**
   - the hook is readable by 1.5 s;
   - every sentence is showable;
   - the escalation escalates;
   - the turn is surprising but fair;
   - the length is within the preset;
   - no cloned meme, catchphrase or character;
   - nothing mean-spirited about real groups.
7. **Stage.** Convert lines into `scene3d` shots and actions, with SFX on contact frames (2D `rig2d` skits are retired).
8. **Human gate.** Show the premise, the script and the frame-0 preview still, then render.

## Example skeletons (structures, not scripts)

- **Rule world:** "In this town, [everyday resource] costs [absurd currency]." → a price list with numbers → the rich family's version → except me: I [opposite trait] → [a neighbour with a quirk] → 3 attempts to get [thing] fail → festival day → the currency turns out to be [the planted detail].
- **Deadpan "In my X":** "In my school, [teachers or kids] [absurd rule]." → a small example → a bigger one → an absurd one → "which is why I [the narrator's twist complicity]."
- **Object monologue:** "[Object] here. You [user habit]." → two complaints → an escalation that reveals a secret life → a tag of one word of revenge.

Store premises the user liked as lessons: `studio learn add "comedy: <what worked>" --niche short`.
