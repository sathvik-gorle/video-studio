# Low-poly trends: PS1/PS2 parody shorts, blocky stories, and how to keep them moving

Stream S-TRENDS, researched 2026-12-07. This document extends `shorts-entertainment.md` (rule-world town §2.1, diorama
§2.8, day-in-the-life parody §2.9, policy §4, reference repos §5) and its presets. It does not repeat them. Read those
first for the "In this town" anatomy, the audio and IP policy, and the scene3d build requirements.

**Evidence grades** (used inline and in §D):
- **[R]** read first-hand on the page or repo during this session.
- **[S]** second-hand: a search-engine summary or snippet of a page that refused automated fetch (Know Your Meme,
  TikTok, Instagram and YouTube pages all refused or returned no body).
- **[M]** numbers a reference repo says it measured on its own or others' videos. Self-reported, not audited.
- **[H]** our own design choice or inference. Not a sourced fact; tune it with our own analytics.

---

## 0. TL;DR

1. **The "PS2 look" is a live wave right now, but the hustle-parody version is not documented anywhere I could read.**
   - AI "PS2 graphics" video took off on TikTok from September 2026. It came as 10–15 s vertical montages with hard
     cuts about every 2 s, low-poly people, blurry textures, flat light, fog at the end of the street and stiff walks.
     One post had 1.87M views and one 78.1k likes [S/R: makeviral.ai template page, a vendor].
   - "Sigma grindset / hustle culture" parody has run since mid-2020 as its own meme family [S: Know Your Meme].
   - I found **no indexed article, meme entry or repo** that names "PS2-style entrepreneurship/hustle parody reels" as
     a format. The owner has probably seen it in their own feed. Treat it as a **fresh mashup of two proven
     families**. The format templates below are built from the documented conventions of each parent, not from
     measured data on the mashup.
2. **The best-documented motion numbers for low-poly shorts** (§C) are:
   - a hard cut every 1.4–2.6 s, so **4–6 cuts per 10 s**;
   - the camera moving **82–96 % of the time**;
   - at least 6 different angles per short, and never the same angle 4 shots in a row;
   - faces held still for 0.6–0.8 s so they can be read;
   - the hook shot always moving;
   - a twist every 8–10 s.
   All are [M] from two MIT/credit-required reference skills. "A lot of static" almost certainly means our first short
   broke these rules: long shots, a locked camera, idle characters with no life.
3. **The "PS2 look" spec (§B) differs from PS1.** PS2 has no texture swim and almost no vertex wobble, because the
   hardware did perspective-correct, filtered texturing [R: Wikipedia GS specs].
   - The PS2 read comes from 480-line softness, blurry 128–256 px textures, Gouraud/baked vertex lighting, heavy
     distance fog, a warm colour-filter grade with bloom, faint scanlines, stiff mocap-ish animation and **game UI**:
     letterbox cutscene bars, dialogue boxes with name plates, objective tickers, money counters and mission cards.
   - Wobble, affine swim and 5-bit dithering are the PS1 read. Offer both as presets.
4. **Mass production risk.** YouTube's inauthentic-content rules and Instagram's originality rules (see
   `shorts-entertainment.md` §4) punish template sameness. Every template below therefore has a premise generator, a
   per-video world/palette variation and a recurring-character series hook. Series are allowed; identical outcomes
   are not.

---

## A. Format templates (ranked for our engine and the owner's goal)

Ranking weighs four things:
- fit with the owner's stated priority (PS2 hustle parody, blocky town stories, constant motion);
- how far the format is procedurally producible with `scene3d` plus HUD overlays;
- evidence that the parent format performs;
- template-fatigue risk.

**Shared conventions** apply to every template unless it says otherwise:
- 1080×1920, 30 fps;
- captions and HUD inside the composite safe zone of `shorts.md` §4.7: nothing critical at y < 220 or y > 1500, and
  nothing in the right 120–160 px;
- original procedural music and synthesized SFX only;
- no real brands or people;
- every cut on a word.

**"Hustle narrator" voice** means an overconfident motivational-speaker read [H]:
- Kokoro `am_fenrir` @0.95–1.0, or `am_michael` @0.95;
- 3.0–3.6 words/s, slower than story mode, so the self-seriousness lands;
- a 0.3–0.5 s pause before each punchline;
- a low-passed, "compressed console audio" treatment on in-game character lines only (§B.9).

### A1. "Founder Cutscene": PS2 story-mode cutscene of a hustle-culture moment
- **Pitch:** A dead-serious early-2000s game cutscene, letterboxed, with name-plate dialogue boxes, dramatizing a
  tiny entrepreneurial act ("He opened the spreadsheet. Nobody believed in him.") as if it were the final mission.
- **Beat sheet (24–35 s):**
  - 0.0–1.5: **cold open in motion**: slow push-in on the hero's face, letterbox bars already on, a chapter card
    slides in ("CHAPTER 7: THE PIVOT"). Hook line spoken on frame 0.
  - 1.5–8: setup in 3 shots (wide establishing → OTS → close). An NPC delivers a doubting line in a dialogue box.
  - 8–16: escalation. The hero states an absurd plan in grand terms. Cut to inserts that show the mundane reality
    (a lemonade table, a laptop with one tab open).
  - 16–22: the "cinematic" climax: low-angle orbit, music swell, the hero does the tiny action (presses Enter).
  - 22–26: a mission-result card ("OBJECTIVE COMPLETE: Sent 1 email · +5 Hustle · −3 Sleep") with a stat tick-up.
  - 26–30: tag. An NPC deadpan line, or the hero's phone buzzes with the anticlimax. Hold for 1 s, then cut.
- **Shots:**
  - 10–14 shots, mean 2.2 s.
  - Cutscene grammar: 180° rule kept, OTS pairs for dialogue, at least 2 slow orbits, 1 low-angle hero shot, 1 crane
    down for the climax.
  - Letterbox bars of 12 % height each, inside the safe zone. They are the "cutscene" signal [H].
- **Look:** the §B "ps2" preset at full strength, warm dusk colour filter, fog, bloom on windows and screens.
- **Voice and captions:**
  - Two voices: a narrator (hustle voice) plus a character line in each dialogue box.
  - The box text typewrites at 35–45 chars/s with a soft blip per character.
  - Spoken narrator lines get 1–3 word lower-middle captions; box lines are not double-captioned.
- **Sound:**
  - An original orchestral-synth "cutscene" pad that swells at the climax.
  - A UI chime on cards, a stat-tick "count" sound and a low boom on the chapter card.
  - The music drops out for 15–20 frames before the tag.
- **Premises:**
  1. A 19-year-old's first day "running" a two-cup lemonade stand.
  2. Quitting a job by renaming a spreadsheet tab.
  3. A man pitches his "app" to a pigeon in the park.
  4. A team meeting to decide the meeting's agenda, told as a war council.
  5. Buying one stock-photo office plant to "scale the vibe".
- **Why it retains:** the contrast of epic grammar with mundane stakes is legible muted. A chapter number implies a
  series ("Chapter 8 tomorrow"). The result card is a fixed payoff slot viewers wait for [H].

### A2. "Side Quest Accepted": hustle advice as a game objective chain
- **Pitch:** A third-person game camera follows a blocky hustler through a day of absurd "grindset" objectives, with an
  objective tracker, waypoint marker, XP pop-ups and a fail state.
- **Beat sheet (20–30 s):**
  - 0–1: **"NEW QUEST: Become a millionaire by Friday"** banner slams in over the hero, who is already walking. Quest
    chime.
  - 1–6: objective 1 (top-left tracker: "☐ Wake up at 4:00"). An alarm gag; the tick lands with "+10 DISCIPLINE".
  - 6–12: objective 2 ("☐ Cold plunge"): a tub of ice, a shiver animation, a "+10 ALPHA" pop that misfires to
    "−40 FEELING TOES".
  - 12–18: objective 3 ("☐ Network"): the hero hands a card to an NPC who stands in an idle loop. The NPC repeats one
    line.
  - 18–24: final objective. A huge waypoint arrow points to something tiny (a vending machine). A trip-and-fall turns
    into a "QUEST FAILED" card with the reason in small print.
  - 24–27: "Retry?" prompt. The hero is back in bed (loop seam to frame 0).
- **Shots:** a follow-cam (chase/lead-track) 50 % of the time; the camera always moves. Insert close-ups on each
  checkbox tick (0.5–0.8 s); one POV shot at the vending machine.
- **Look:** §B "ps2" preset, daylight city or suburb, waypoint as a bobbing low-poly arrow with a bloom halo.
- **Voice and captions:** the hustle narrator reads each objective like a coach. HUD text carries half the jokes, so
  the narration must not read the HUD verbatim. Pop text such as "+10 DISCIPLINE" appears 0.1 s after the action
  frame.
- **Sound:**
  - Distinct SFX for quest accept, objective tick, XP pop and fail sting.
  - Footstep trains on walks.
  - An original slow, heavy-bass loop (the "sigma edit" lineage was built on slowed, bass-heavy remixes [S: KYM]).
    We make our own; never a named track.
- **Premises:**
  1. "Make $10k passive income" (objective: "Buy a domain name").
  2. "Become a morning person" (seven alarms).
  3. "Launch a podcast" (the only listener is a houseplant).
  4. "Grind on vacation" (laptop at the beach, sand in the keyboard).
  5. "Dropship one product" (the product is a single spoon).
- **Why it retains:**
  - checkboxes create an open loop: viewers wait for the last box;
  - the HUD is a second joke channel;
  - the fail card plus "Retry?" loops naturally into frame 0 [H].
  - The NPC-repeats-a-line gag rides the long-running "NPC" meme family [S: The Conversation, Kotaku].

### A3. "Choose Your Founder": character-select stat screen
- **Pitch:** A PS2 character-select screen rotates through 3–4 blocky archetypes on turntables, with absurd stat bars
  and a "special move". The last pick reveals the punchline.
- **Beat sheet (15–22 s):**
  - 0–1: the select screen is already live: the hero turntable spins, the selection cursor bounces, "SELECT YOUR
    FOUNDER" appears.
  - 1–5: archetype 1. Stat bars animate in (HUSTLE ████████ 99, SLEEP █ 2, FUNDING ░ 0). Special move "Pivot".
  - 5–9: archetype 2 (cursor slides with a whoosh).
  - 9–13: archetype 3.
  - 13–17: the cursor hovers on a "???" locked slot. Unlock reveals a mundane character with all stats maxed
    ("Has a stable job").
  - 17–20: "PLAYER 2 HAS JOINED" or a confirm-sound gag; hold, cut.
- **Shots:** one locked UI layout, but **the 3D is always moving**: turntable 20–30°/s, a lit background with
  drifting particles, the camera micro-orbiting ±3°, a 0.3 s punch-in on every stat reveal.
- **Look:** §B "ps2" preset plus a menu backdrop (gradient void with floating low-poly shapes, scanlines 10–15 %).
- **Voice and captions:** a game-announcer voice (`am_puck` @1.1 or `bm_george` @1.05) reads the archetype names
  only. The stats are text. Caption the announcer.
- **Sound:** a menu loop (original jungle/breakbeat or ambient "save room" style [R: atlascloud]), cursor tick,
  select confirm, locked "denied" buzz.
- **Premises:**
  1. Choose your startup co-founder.
  2. Choose your gym persona.
  3. Choose your Monday-morning self.
  4. Choose your group-project member.
  5. Choose your landlord.
- **Why it retains:** the locked slot is a reveal promised from second 1. Stat bars give readable, comment-bait
  numbers ("my sleep stat is 1"). One template has unlimited archetype sets. Make the series hook a "Choose your X"
  weekly [H].

### A4. "Loading Screen Wisdom": hustle tips as game loading-screen tips
- **Pitch:** A low-poly character idles or runs in a void while a PS2-style loading bar crawls. The "TIP:" line
  cycles through hustle-culture advice that gets more absurd, and the bar never finishes.
- **Beat sheet (10–15 s, seamless loop):**
  - 0–0.5: "LOADING…" plus a spinning low-poly icon, a character mid-run on a treadmill loop, "TIP:" already on
    screen.
  - 0.5–3.5: tip 1 (plausible).
  - 3.5–6.5: tip 2 (worse).
  - 6.5–9.5: tip 3 (absurd).
  - 9.5–12: the bar reaches 99 %. It hangs, then snaps back to 12 % as the loop restarts.
- **Shots:** one continuous orbit of 360° per loop length, so camera angle = frame 0 at the end. Character
  animation cycles divide the loop length.
- **Look:** §B "ps2" preset, dark gradient backdrop with fog, a bloom rim light on the character.
- **Voice and captions:** none, or a whispered narrator per tip. The tip text is the caption, in the bottom-middle
  band (y 1250–1450).
- **Sound:** a low ambient loop with a 4-bar period equal to the loop, a disc-spin whirr, a soft tick per tip.
- **Premises (themes):**
  1. Startup tips.
  2. Productivity tips.
  3. "Finance bro" investing tips (all obviously absurd, no real advice, no real tickers).
  4. Dating-as-business tips.
  5. Gym-bro tips.
- **Why it retains:** perfect loop, plus a short length, plus text that needs a re-read, so watch time exceeds length
  [H; loop logic also in `shorts-entertainment.md` §2.8]. Very cheap to produce in bulk, so vary the character,
  backdrop and palette every time to avoid template flags.

### A5. "In This City" rule story, PS2 edition (blocky town family, upgraded)
- **Pitch:** The established "In this town…" rule-world story (§2.1 of the entertainment doc), moved into a PS2
  open-world city look with game HUD accents: a minimap moved to top-left, a wanted-style "rule meter", and a mission
  card at the twist.
- **Beat sheet:** use `rule-town-3d` from the presets (45–90 s). Add the following [H]:
  - a district name card on each new location (0.6 s);
  - a "RULE BROKEN" meter that fills during the problem/tries section;
  - a mission-failed or mission-complete card at the twist.
- **Shots and motion:** as measured for the trend [M: laSenu]:
  - median shot 1.35–2.6 s;
  - camera moving 82–96 % of the time;
  - 49–83 % of cuts staying in the same place;
  - a player-cam FOV 55–70°, pitched 15–30° down.
- **Look:** §B "ps2" preset at medium strength (keep faces readable): saturation 0.45–0.75, dusk or night, warm
  windows.
- **Voice, captions and sound:** as in the preset (narrator 3.5–4.7 w/s, 1–3 word captions, stressed word in
  yellow). Add HUD SFX on the cards.
- **Premises:**
  1. In this city, rent is paid in compliments.
  2. In this city, every job interview is a race.
  3. In this city, your bank balance floats above your head.
  4. In this city, everyone has a side hustle except me.
  5. In this city, meetings are held on moving buses.
- **Why it retains:** an evidenced format (hit-vs-flop measurements in the entertainment doc). The PS2 skin and the
  hustle rules differentiate it from the November 2026 flood of one-click town videos [M: laSenu notes].

### A6. "Boss Battle: Monday": RPG boss fight against a mundane enemy
- **Pitch:** A blocky office worker squares off against a giant low-poly "boss" (the Inbox, the Quarterly Review, the
  Group Chat) with HP bars, attack names and a turn-based menu.
- **Beat sheet (20–30 s):**
  - 0–1: the boss intro: name card with a slam ("THE INBOX · LV 99"), HP bar fills, camera shake.
  - 1–6: the hero's turn. The menu highlights "ATTACK / ITEM / RUN". "ITEM: Coffee" fires; damage numbers pop.
  - 6–12: the boss's turn. An absurd attack ("REPLY ALL") with impact frames and hit-stop; the hero's HP drops.
  - 12–20: two more exchanges, escalating. The hero tries "RUN" and it fails ("You can't run from a deadline").
  - 20–25: the twist finisher: a mundane item one-shots the boss ("ITEM: Out-of-office reply"). Victory fanfare and
    loot card.
  - 25–28: a tag. A sequel boss appears in the background, or a "Level up: +1 Burnout" card.
- **Shots:**
  - two-shot wide 40 %, boss low-angle 20 %, hero reaction close 20 %, menu/insert 20 %;
  - hit-stop 2–4 f on each hit;
  - camera kick 7 f;
  - at most 3 snap zooms [M: playlikemen motion-camera.md].
- **Look:** §B "ps2" preset, an arena version of an office (fog, coloured rim lights), damage numbers in a chunky
  outlined bitmap-style font.
- **Voice and captions:** text-driven, with optional battle-announcer lines (`am_puck` @1.15). Menu text is the joke;
  narration is minimal.
- **Sound:** an original battle loop (fast arpeggio), menu ticks, hit SFX layered on the 2–3 hero moments, a victory
  jingle (original).
- **Premises:**
  1. Boss: the Inbox.
  2. Boss: the Landlord's group text.
  3. Boss: the Self-checkout machine.
  4. Boss: the 7 a.m. Alarm.
  5. Boss: the "Quick call?" message.
- **Why it retains:** HP bars are a built-in progress meter (an open loop). Game-UI literacy makes it legible muted.
  Boss-of-the-week is a natural series.

### A7. "NPC Life": the background character's day, PS2 edition
- **Pitch:** The camera follows an open-world background NPC (fixed patrol path, 3 voice lines, a T-pose glitch) as it
  tries to "get its life together".
- **Beat sheet (25–40 s):** use `day-in-life-parody` (timestamp cards, 5–6 vignettes). Add NPC grammar [H]:
  - a repeating voice line;
  - walking into a wall then turning 90°;
  - a pop-in of distant objects;
  - a "player approaches" moment where it snaps into its idle;
  - a glitch beat (T-pose for 4 f).
- **Shots:** a mix of player-cam OTS ("the player passing by") and a dedicated follow cam. At least one shot where the
  "player" character sprints past and the NPC flinches.
- **Look:** §B "ps2" preset with deliberate artefacts: LOD pop-in at fog distance and slight texture blur at grazing
  angles. These are known PS2-era jank, and the "busted 3D" glitch appeal is noted [S: pulse.bot snippet on Werlen
  Ipsum].
- **Voice and captions:** a first-person NPC narrator, deadpan (`am_michael` @1.0). NPC barks repeat with identical
  audio. The repetition is the joke.
- **Sound:** a city ambience bed, identical footstep loop, a "bark" line, glitch blips.
- **Premises:**
  1. The NPC who sells the same hot dog for 20 years.
  2. The NPC trying to start a business but stuck on its patrol path.
  3. The guard NPC on its day off.
  4. The NPC who notices the player never pays.
  5. The NPC whose only line is "Nice weather".
- **Why it retains:** the NPC meme is durable and widely understood [S: Know Your Meme / The Conversation coverage of
  the NPC trend]. Glitch beats act as pattern interrupts.

### A8. "Achievement Unlocked": tiny wins as game trophies
- **Pitch:** Quick vignettes of everyday micro-failures, each rewarded with an achievement pop-up and a rarity
  percentage.
- **Beat sheet (12–20 s):**
  - 0–1: an achievement pops in the first frame over an action already happening.
  - Then 4–6 vignettes of 2.5–3 s each, every one ending in a pop-up: "[trophy icon] Hydration Novice: drank one glass of water
    · 3.2 % of players".
  - The last one is the biggest absurdity, or a "Secret achievement".
  - End on a hold of 1 s.
- **Shots:** each vignette is a single moving shot (push-in or orbit), a hard cut between vignettes; 5–7 cuts per
  10 s.
- **Look:** §B "ps2" preset or cozy toon; the pop-up is a rounded dark panel with an icon, top band (y 240–420).
- **Voice and captions:** none, or a whispered reading of the achievement title. The pop-up text is the caption.
  - Use an original trophy-ding style.
  - Do not imitate any console's real achievement sound or UI. Design our own shape and colour.
- **Sound:** an original "ding" per pop, ambient bed.
- **Premises:**
  1. Adulting achievements.
  2. Remote-work achievements.
  3. Student achievements.
  4. Gym-beginner achievements.
  5. "Founder" achievements (first invoice, first refund).
- **Why it retains:** a fixed rhythm (pop every ~3 s) creates anticipation. The rarity % is comment bait. Short.

### A9. "What [place] must feel like": PS2 place montage (non-narrative)
- **Pitch:** The current AI PS2 wave format [S/R: makeviral]: a 10–15 s montage of an invented place rendered like a
  PS2 open world, with a one-line caption "what [place] must feel like…". **We build fictional or generic places**,
  never real landmarks or brands.
- **Beat sheet (10–15 s):**
  - 0–2: the strongest establishing shot (a street with fog at the end), caption on.
  - 2–12: 4–5 shots of 2 s each: NPCs walking stiffly, blocky cars, a market, a sunset, an interior.
  - 12–14: a return to a near-identical frame to frame 0 (loop).
- **Shots:** hard cuts about every 2 s [S/R: makeviral, "hard cuts about every 2 seconds"]. Each shot a slow dolly or
  pan; no static frames.
- **Look:** §B "ps2" preset, sunny or golden hour, palm trees or snow per place, hazy fog, hard shadows.
- **Voice and captions:** no voice. One caption in lowercase with a trailing ellipsis, top band. Music carries it.
- **Sound:** an original nostalgic synth/jungle loop and ambience.
- **Premises:**
  1. What a 1999 shopping mall must feel like.
  2. What a seaside town in winter must feel like.
  3. What a rooftop city at 6 a.m. must feel like.
  4. What a night market must feel like.
  5. What a ski village must feel like.
- **Why it retains:** a nostalgia hit plus a perfect loop. It is the trend's own measured shape (10–15 s, 2 s cuts).
  Lowest effort per video, highest template risk: rotate worlds hard.

### A10. "Tutorial Prompt": press [button] to hustle
- **Pitch:** The opening-tutorial grammar of a game ("Press ◆ to jump") applied to adult life or hustle culture. A
  slow-motion freeze waits for the "player", then the character fails.
- **Beat sheet (12–20 s):**
  - 0–1: a "TUTORIAL" banner, the hero mid-action.
  - 1–4: the world slows to 20 % and a prompt appears ("Hold ◆ to Negotiate Salary"). A pulsing ring.
  - 4–7: the prompt is "pressed" (pulse). The hero does something wrong. A "Try again" text.
  - 7–14: two more prompts, escalating.
  - 14–17: the final prompt is "Press ◆ to Give Up". It works instantly and gets a celebration.
- **Shots:** slow-motion holds are still moving (0.2× speed plus a slow push-in). A whip pan between prompts.
- **Look:** §B "ps2" preset; prompts use **our own invented button glyph** (a diamond or hexagon with a letter). Do
  not use real console button symbols.
- **Voice and captions:** none, or the narrator's internal monologue. The prompt text is the caption.
- **Sound:** a time-slow whoosh down, prompt pulse, failure buzzer.
- **Premises:**
  1. Asking for a raise.
  2. Leaving a party politely.
  3. Assembling flat-pack furniture.
  4. Cancelling a free trial.
  5. Pitching investors.
- **Why it retains:** each prompt is a mini open loop (will it work?) with a 3 s payoff cadence.

### A11. "Game Over / Ending Credits": the hustle's bad ending
- **Pitch:** A dramatic PS2 ending: the hero walks into the sunset as a "BAD ENDING 3 of 12" card appears, the credits
  list absurd causes, and a post-credits scene tags it.
- **Beat sheet (15–25 s):**
  - 0–2: "ENDING UNLOCKED" over a slow-motion hero.
  - 2–10: credits roll over a crane-up shot ("Directed by: Your 3 a.m. thoughts · Funding: Mom").
  - 10–15: "Your choices: ☒ Bought the course ☒ Quit the job ☐ Read the contract".
  - 15–20: post-credits stinger: an NPC finds the hero's abandoned business card.
- **Shots:** 3–5 long-ish but always-moving shots (crane, dolly, orbit), then a fast stinger (3 cuts in 3 s).
- **Look:** §B "ps2" preset, a strong colour-filter sunset grade, bloom.
- **Voice and captions:** the credits are the text. Optional melancholy narrator line at the end.
- **Sound:** an original credits ballad (synth piano), a vinyl-crackle-free clean mix, a stinger hit.
- **Premises:**
  1. The NFT-of-a-sandwich ending.
  2. The "I'll start Monday" ending.
  3. The dropshipping ending.
  4. The "learn to code in 3 days" ending.
  5. The 5 a.m.-club ending.
- **Why it retains:** endings imply a series ("Ending 4 of 12"), so the numbered collection drives follows [H]. The
  post-credits stinger rewards finishing.

### A12. Liminal low-poly walk loop
- **Pitch:** First-person or third-person slow walk through an empty low-poly space (a mall at night, a school
  hallway, a pool room), fog, one caption.
- **Beat sheet (10–20 s):** a constant walk; one micro-event every 3–4 s (a light flickers, a vending machine hums, a
  distant figure); the end frame equals the start (corridor repeat).
- **Shots:** a single continuous move or 3–4 long glides. **The camera never stops**; bob ±1.5 cm at step rate
  1.6–1.8 Hz [H].
- **Look:** the §B "ps1" preset (dither, wobble, fog close), muted pastel or sodium lighting.
- **Voice and captions:** none. One caption ("you've been here before").
- **Sound:** a room-tone drone, fluorescent hum, distant reverb footsteps.
- **Premises:**
  1. Empty mall at 3 a.m.
  2. School after the bell.
  3. Indoor pool.
  4. Airport gate at night.
  5. Hotel corridor.
- **Why it retains:** nostalgia and the eerie liminal appeal are documented [S: Dazed, Hyperallergic, Polyester]. Loop
  watch time. **Lower fit** for the owner's comedy goal; include it as a variety slot.

### A13. Low-poly pet RPG ("my cat is a level-40 boss")
- **Pitch:** A low-poly animal treated as a game character: stat cards, quest log, boss music when it knocks a glass
  off the table.
- **Beat sheet (12–20 s):** stat card intro (0–2) → 3 vignettes of pet "abilities", each with a HUD pop (2–14) → an
  ultimate move with impact frame (14–17) → hold.
- **Shots:** low "pet-height" camera, follow cam, 5–6 cuts per 10 s.
- **Look:** §B "ps2" preset or toon. Animals as simple segmented rigs.
- **Voice and captions:** an announcer or nature-doc narrator (`bm_george` @1.0). HUD text.
- **Premises:**
  1. Cat vs glass of water.
  2. Dog vs mail carrier.
  3. Parrot learns a ringtone.
  4. Hamster's cardio routine.
  5. Goldfish's memory stat.
- **Why it retains:** pets are a broad audience. Low-poly animal channels exist (e.g. a "PS1-style" animal shorts
  channel surfaced in search [S]). No view data verified.

### A14. Cozy diorama with a hustle caption (variety/loop slot)
- Use `diorama-loop` from the presets as is. The one change is the caption: a deadpan hustle joke over a cozy scene
  ("me at 2 a.m. 'building my empire'"), which ties it to the channel's hustle identity.
- The "assembling diorama" variant is an active Blender genre: the room builds itself piece by piece [S: 80.lv].
  Procedurally this is cheap (stagger props in with overshoot).

**Series architecture [H]:**
- Give the channel one recurring hustler hero with a signature item (a too-big briefcase, a headset, a vest), one
  recurring sceptic NPC and one recurring world.
- Rotate templates A1 → A2 → A6 → A3 → A5 so consecutive videos never share a template.
- Number episodes ("Chapter 7", "Ending 4 of 12", "Boss #9").
- This is the "recurring character, distinct storyline" pattern YouTube explicitly allows
  (`shorts-entertainment.md` §4).

---

## B. PS2 look spec (with a PS1 sibling preset)

PS2 versus PS1, from the hardware:
- **PS2 Graphics Synthesizer:** 4 MB eDRAM, NTSC display modes 256–704 × 448/224, bilinear and trilinear filtering
  with mipmaps, **perspective-correct texturing**, hardware fog, 32-bit display colour, 4/8-bit palettized textures
  [R: Wikipedia, PS2 technical specifications].
- **PS1:** 320×240-class resolutions, integer vertex coordinates (wobble), affine texture mapping, Gouraud shading,
  16-bit colour with optional dithering, no depth buffer [R: playshader-one README; MenacingMecha README].
- So the viral **"PS2 look" = soft, blurry, foggy, bloomy, vertex-lit, low-texel, game-UI-framed**, while the
  **"PS1 look" = crunchy, wobbly, swimming, dithered**.
- The AI-PS2 prompt vocabulary agrees: "Gouraud vertex shading", "baked flat textures", "aliased edges", "slight
  pixel dithering", 480i/480p, "faint CRT scanlines", characters at 3,000–5,000 triangles [R: atlascloud blog,
  2026-11-10].

### B.1 Parameters (preset `ps2`, with `ps1` in brackets)

| Parameter | `ps2` | `ps1` | Basis |
|---|---|---|---|
| Internal render size (9:16) | **360×640**, ×3 nearest-neighbour to 1080×1920 (integer scale) | **270×480**, ×4 nearest | PS2 448-line class [R wiki]; PS1 320×240 class [R playshader]; lowpoly-shorts-skill snaps to 270×480 [M] |
| Upscale filter | nearest, then a 0.5 px Gaussian "CRT softness" pass at output res | nearest only | [H] PS2 reads soft, PS1 crunchy |
| Anti-aliasing | off (aliased edges) | off | [R atlascloud; lferreira457 README "keep antialiasing off"] |
| Colour depth | 6 bits/channel (64 levels) with 4×4 ordered dither at 30 % strength; 16-bit framebuffer feel | **5 bits/channel (31–32 levels)**, 4×4 Bayer at full strength | PS1 15/16-bit [R playshader, Godot-PSX]; PS2 dithering "slight" [R atlascloud]; 6-bit PS2 level is [H] |
| Dither pattern | 4×4 Bayer in screen space at internal res (so it scales up as visible blocks) | same | [R lowpoly-shorts-skill shader; lferreira457 'psx' pattern] |
| Vertex snapping | **off**, or a very subtle snap to a 720×1280 grid | snap clip-space xy to a 135×240 to 270×480 grid (coarser = more wobble) | PS2 sub-pixel precision → little wobble [H, from GS fixed-point]; PS1 integer vertices [R] |
| Texture mapping | perspective-correct | affine, at 0.6–0.8 mix (pure affine swims too much on big quads) | [R wiki; lferreira457 `affine: 0.75`] |
| Texture size | 128–256 px, **bilinear** filtering, mipmaps on, palette-reduced to 16–256 colours | 32–128 px, **nearest**, no mipmaps, posterized to 15–16 levels | [R wiki: 4/8-bit CLUT]; PS1 [R MenacingMecha tips]; 64–256 px [M lowpoly-shorts-skill] |
| Geometry budget | hero 3k–5k tris; NPC 800–1.5k; props 50–500 | hero 300–800; props 12–200 | [R atlascloud 3–5k]; PS1 numbers [H] |
| Lighting | per-vertex (Gouraud) Lambert from 1 key + hemisphere ambient; baked vertex-colour AO in corners; 1–4 point lights for practicals; **no** per-pixel speculars or shadow maps (blob shadows under characters) | per-vertex Lambert, flat ambient, optional flat shading on props | [R atlascloud "Gouraud", Godot-PSX features] |
| Fog | linear, colour = sky horizon; start 35–45 % of the far plane, end at the far plane (60–120 m for streets); objects pop in at the fog end | denser: start 25 %, far 30–60 m | "heavy fog"/"hazy fog at the street's end" [S/R makeviral]; fog limits draw distance [R MenacingMecha] |
| Colour grade | a warm or cool **colour filter** per scene (multiply 0.9–1.1 per channel), saturation 0.85–1.0, a slight black lift (+0.03) | no grade, slightly crushed blacks | PS2 GTA-era "colour filter" is the reason skygfx exists [R aap/skygfx describes reproducing PS2 graphics]; exact values [H] |
| Bloom | threshold 0.75, intensity 0.25–0.4, radius 4–6 px at internal res; windows, screens, sky | none | [R atlascloud "faint bloom"]; values [H] |
| Scanlines / interlace | horizontal scanlines at **15 % opacity** every 3rd output row (one per internal row); optional 1-frame interlace comb on fast pans | optional 8–10 % | [R atlascloud "interlaced scanlines at 15% opacity"] |
| Grain / noise | 2–3 % luma noise, changing every frame (keeps "static" frames alive) | 0–2 % | [H] |
| Character animation rate | 30 fps but **stiff**: few keys, linear-ish interpolation, no secondary motion, slightly floaty feet | **15 fps stepped** (animate on 2s), snapped poses | "stiff walk animations" [S/R makeviral]; on-2s [R entertainment doc §2.4] |
| Camera | smooth 30 fps; cutscene lens FOV 35–50; gameplay FOV 55–70 | same | player cam [M laSenu] |
| Faces | texture faces (2–3 swappable expression textures, blink texture) on blocky heads | same, at lower res | [M lowpoly-shorts-skill: project a face texture onto the head] |
| Aspect framing | full 9:16, or a 4:3 pillarbox "TV" frame inside 9:16 as an A/B test | same | [R atlascloud: "test 4:3 pillarboxed against 9:16"] |

### B.2 HUD and UI kit (all original designs; no console, publisher or game marks)
- **Cutscene letterbox:** black bars 12 % of height top and bottom, slid in over 8 frames.
- **Dialogue box:**
  - placement: bottom-middle, y 1180–1460, x 90–990;
  - style: dark translucent panel (70 % opacity) with a 3 px light border and a name plate tab top-left;
  - text: typewriter at 35–45 chars/s, a per-character blip, and a "▼" advance arrow that bobs at 2 Hz;
  - optional 3D portrait bust in a square inset.
- **Chapter / mission card:**
  - a centre band with a big title, small-caps subtitle and a slide-in rule line;
  - 1.2–1.8 s on screen;
  - a low boom on entry.
- **Objective tracker:** top-left, y 240–420. A checkbox list; ticks animate with a 6-frame scale overshoot.
- **Stat pops:** "+10 HUSTLE" style floating text in a chunky outlined font. It rises 60 px over 0.8 s and fades;
  green for gains, red for losses.
- **Money / XP counter:** top-right inside the safe zone (x ≤ 920). Count-up animations at 20–40 increments/s with
  ticks.
- **Minimap:** a circle top-left (not bottom: platform UI covers the bottom 320+ px) showing a stylized map with a
  waypoint.
- **Loading screen:** a "TIP:" line, a progress bar and a spinning low-poly icon.
- **Pause / menu:** a vertical list with a cursor bounce. Never real console button glyphs.
- **Fonts:** one OFL pixel/bitmap-style face for HUD, one bold sans for captions. Captions in the PS2 style stay
  bigger and cleaner than the HUD.

### B.3 Sound conventions for the look
- Synthesized menu SFX: cursor tick, confirm, deny, chime.
- "Low-bitrate UI chimes over jungle breakbeats or save-room loops" [R atlascloud].
- Optional 22–32 kHz band-limit on game-character lines and UI only. Never band-limit the narrator: intelligibility
  wins [H].

---

## C. Motion checklist ("no static" numbers)

Sources: laSenu `roblox-in-this-town` (measured on 12 hits vs 5 flops) [M], NurMohammadDuari `lowpoly-shorts-skill`
(~200 shorts, a self-reported 4.4M views in 28 days) [M], playlikemen motion rules [M], makeviral PS2 montage
description [S/R], opus.pro (unsourced) [S]. Where they agree, the number is in bold.

**Cuts**
- [ ] **Hard cut every 1.4–2.6 s → 4–6 cuts per 10 s** for narrated stories (laSenu median 1.35–2.6 s; lowpoly-skill
  ~2.3 s; PS2 montage ~2 s; opus "2–4 s").
- [ ] Montage or loop formats (A9, A8): exactly ~2 s per shot → 5 per 10 s.
- [ ] Character-select / loading formats (A3, A4) may hold one layout for 3–4 s **only if** the 3D inside keeps
  moving and a UI event lands at least every 1 s.
- [ ] Cuts land on words (anchor to word timestamps), never on fixed seconds [M lowpoly-skill rule 15].
- [ ] At least **6 different angles per short**; never the same angle **4 shots in a row** [M].
- [ ] 49–83 % of cuts stay in the same place with a new angle (hits) versus 18–33 % (flops) [M laSenu].

**Camera**
- [ ] The camera is moving **82–96 % of the time** [M laSenu]. Target ≥ 85 %.
- [ ] Default move per shot: a push-in to 0.85× distance, or an orbit drift of 3–10° over the shot [M lowpoly-skill
  `push: 0.85`, `drift`].
- [ ] **The hook shot always moves** [M].
- [ ] Fast moves are short and followed by a hold [M].
- [ ] No crane or arc over ~30° in 2 s (motion sickness) [M].
- [ ] At most 3 snap zooms per short, each a ≥ 40 % FOV change in 5–7 frames [M playlikemen].
- [ ] A camera kick of 7 frames on impacts [M].
- [ ] "Holds" are moving holds: ≥ 0.5 % scale drift per second, or a 1–2° orbit [H; "moving hold, never frozen"
  in the entertainment doc].

**Readability (the counterweight)**
- [ ] Faces stay still 0.6–0.8 s when they carry the beat [M].
- [ ] Hold ≥ 1 s after a punchline [M playlikemen / entertainment doc §2.3].

**Elements moving per shot [H, derived from the "extras with their own activity" and "hero must act" rules]**
- [ ] The hero is always doing an action verb (never "standing next to objects") [M lowpoly-skill rules 4, 19].
- [ ] At least **3 independently moving things per shot**: the hero, ≥ 1 extra or prop with its own activity, and
  ≥ 1 ambient element (fog drift, particles, traffic, flicker, steam, a HUD counter).
- [ ] Two or more people in frame **40–60 % of the time** [M laSenu].
- [ ] A visual event (cut, punch-in, HUD pop, sticker, expression swap, prop appearing on a word) **at least every
  1.0–1.5 s** [H; consistent with 2 s cuts plus mid-shot events]. Everything the narrator says appears on screen
  on the word [M rule 19].

**Idle animation conventions (no frozen bodies)**
- [ ] Breathing: chest/torso scale 1.0–1.5 % at 0.2–0.3 Hz [H].
- [ ] Blinks: 4 frames, every 0.5–2.3 s, randomized [M playlikemen].
- [ ] Weight shift or head turn every 2–4 s, with random phase per character so extras never sync [H; "default idle
  loops" and "dancing extras" are flop signals per laSenu].
- [ ] Reactions start 6–8 f after the event, head first, body 3–6 f later [M].
- [ ] Anticipation 4–8 f, overshoot 10–20 %, settle 6–12 f [M].
- [ ] Expression changes on key words; never the same face all video [M rule 5]. Shock faces only at turning points
  (59 % shock faces "felt far too traumatic") [M laSenu].
- [ ] Ambient world loops: every place has its own people doing what the place is for [M laSenu].

**Structure and pacing**
- [ ] First word at ~0.04 s; no intro, no logo [M lowpoly-skill].
- [ ] The subject is big and readable by 1.5 s (11/12 hits vs 0/5 flops) [M laSenu].
- [ ] Twist or escalation every 8–10 s; never a linear story [M].
- [ ] Cut right after the last line, or loop to frame 0 [M].
- [ ] Length: comedy 18–28 s [S opus, unsourced], explainers 30–40 s and stories 55–62 s (never over 70) [M
  lowpoly-skill], rule stories 56–180 s with a median ~100 s [M laSenu]. YouTube Shorts in the **11–20 s** band had
  the highest median views in a 508k-post dataset [R quso.ai, 2026-06-29].
- [ ] Narration 3.4–4.7 words/s for stories [M]. The hustle narrator is slower (3.0–3.6) by design [H].
- [ ] No narration pause > 0.8 s except a deliberate pre-punchline beat [M laSenu].

**On-screen text and safe zones**
- [ ] Captions 1–3 words, lower-middle third (y ~1250–1450) or a single big centre word; the stressed word in
  yellow [M laSenu; lowpoly-skill "small, yellow, middle"].
- [ ] HUD text inside x 90–940, y 240–1460 [composite of `shorts.md` §4.7; reference checker uses tags x 60–940,
  y 250–1230 and captions y 250–1470 R].
- [ ] At most ~6 words of non-caption text at once (`shorts.md`). A HUD joke line can go to 10 words if it holds
  ≥ 2 s.

**What gets suppressed** (details in `shorts-entertainment.md` §4)
- Template-identical AI story channels lost YPP in November 2026 [V there].
- Instagram removes recommendations from accounts that mainly post unoriginal or reposted content. Watermarks don't
  make content original; status is re-checked monthly, and an account regains eligibility 30 days after its last
  unoriginal post [S: Instagram creators blog / PetaPixel / Tubefilter].
- Low-effort visual signals flagged by measured flops: flicker, see-through bodies, sliding feet, the camera inside
  a wall, default idle loops, empty grey towns [M laSenu].

---

## D. Evidence table

| # | Claim | Source | Grade |
|---|---|---|---|
| 1 | AI PS2 filter began as a Midjourney prompt on Reddit, Nov 2023; popular on TikTok/IG Mar 2024 | https://knowyourmeme.com/memes/ai-ps2-filter (fetch 403; search summary) and https://chinafilminsider.com/?p=19761 (read) | S / R |
| 2 | @hurtabdu1 PS2 slideshow passed 1M plays in ~48 h (Mar 2024); >3.5M Xiaohongshu posts | https://chinafilminsider.com/?p=19761 | R (secondary journalism) |
| 3 | PS2 **video** wave from Sep 2026; "what [city] must feel like…" travel series Oct 2026; @3dmoggerr post 1.87M views; Switzerland reel 78.1k likes (as of 16 Nov) | https://www.makeviral.ai/templates/ps2-filter | R (vendor template page; numbers unverified) |
| 4 | PS2 montage traits: 10–15 s, 9:16, hard cuts ~2 s, low-poly people, blocky cars, blurry textures, flat light, hard shadows, hazy fog, stiff walks, 480i scanlines | same | R (vendor) |
| 5 | PS2 cutscene prompt vocabulary: 3–5k-tri characters, Gouraud vertex shading, baked flat textures, aliased edges, slight dithering, 480i/p, scanlines 15 % opacity, faint bloom, HUD (health bar, nameplate, pixel dialogue box), low-bitrate UI chimes over breakbeats/save-room loops, test 4:3 pillarbox vs 9:16 | https://www.atlascloud.ai/blog/tips/turn-photo-into-ps2-filter-character-video (2026-11-10) | R (vendor blog) |
| 6 | PS2 GS: 4 MB eDRAM; NTSC modes 256–704×448/224; bilinear/trilinear + mipmaps; perspective-correct; hardware fog; 4/8-bit palettized textures; 32-bit display | https://en.wikipedia.org/wiki/PlayStation_2_technical_specifications | R |
| 7 | Sigma grindset / hustle-culture memes parody and promote self-improvement and entrepreneurship, popular from mid-2020; slowed-remix audio | https://knowyourmeme.com/memes/hustle-culture-memes-male-motivation-memes (403; search summary) | S |
| 8 | **No source found** combining PS2 look + hustle/entrepreneur parody | searches logged in §E | (gap) |
| 9 | Demake / "what if a film were an RPG cutscene" low-poly genre; Blender; nostalgia + handmade contrast to AI photorealism | https://sabukaru.online/articles/polywood-dreams-how-fersetid-is-demaking-cinemamerging-a-subculture-in-gaming-into-a-subculture-in-cinemanbsp (2025-10-30) | R |
| 10 | "Busted 3D" deliberately glitchy low-poly short resonating on TikTok/IG | pulse.bot article on Werlen Ipsum "Le Jardin" (DNS failed; snippet only) | S |
| 11 | "You're gonna love this game" trend frames routine tasks as simulator games | https://thecliquemagazine.com/home/the-youre-gonna-love-this-game-tiktok-trend | R (year not shown) |
| 12 | NPC trend (since 2022): repetitive scripted reactions; widely understood | https://theconversation.com/people-are-pretending-to-be-npcs-on-tiktok-and-its-not-just-weird-its-also-lucrative-210795 ; https://kotaku.com/tiktok-npc-in-real-life-trend-twitter-gen-z-video-games-1849575169 | S |
| 13 | Liminal/weirdcore/dreamcore are nostalgia-driven TikTok aesthetics; low-poly montages of early-2000s horror games resurfacing | https://www.dazeddigital.com/science-tech/article/52477/1/inside-the-uncanny-world-of-liminal-spaces-tiktok-reddit-nostalgia ; https://hyperallergic.com/tiktok-creator-fungkiigrrl-making-nostalgia-cool ; https://www.polyesterzine.com/features/glitch-art-digital-decay-and-why-tiktok-is-celebrating-imperfect-technology | S |
| 14 | Self-assembling low-poly diorama animations are an active Blender genre | https://80.lv/articles/cute-low-poly-scenes-assembled-in-blender/ | S |
| 15 | Low-poly shorts measured: length 30–40 / 55–62 s (≤ 70), 3.44 w/s, hard cut ~2.3 s, first word 0.04 s, small yellow mid captions, twist every 8–10 s, ≥ 6 angles, never same angle 4×, faces still 0.6–0.8 s, hook camera moves, arcs ≤ 30°/2 s, textures 64–256 px nearest, 5-bit + 4×4 Bayer, 540×960 render with 270×480 snap | https://github.com/NurMohammadDuari/lowpoly-shorts-skill (`references/formula.md`, `shots.md`, `rules.md`, `ps1-shader.md`; licence NOASSERTION, "credit required") | M (self-reported) |
| 16 | Rule-story motion: median shot 1.35–2.6 s, camera moving 82–96 %, same-place cuts 49–83 % (flops 18–33 %), 2+ people 40–60 %, hero readable by 1.5 s | laSenu/roblox-in-this-town (MIT), via `shorts-entertainment.md` §2.1 | M |
| 17 | Blinks 4 f every 0.5–2.3 s; snap zooms ≤ 3; kick 7 f; anticipation/overshoot/settle numbers | playlikemen/roblox-reels-skill (MIT), via `shorts-entertainment.md` §2.3 | M |
| 18 | Reference low-poly skill renders 1080×1920 30 fps; checker bands: tags x 60–940, y 250–1230; captions y 250–1470; music held 18 LU under voice | https://github.com/Aesthetical0/creator-starter-pack `skills/low-poly-shorts` (MIT) | R |
| 19 | Shorts retention: median ~45 % view-through, top 10 % ~91 %; 11–20 s band highest median views; dataset ~508k posts, 1,900 creators, 12 months | https://quso.ai/research/video-retention-benchmarks (2026-06-29) | R (vendor dataset, method stated) |
| 20 | "High-performing Shorts average one cut every 2–4 s"; comedy 18–28 s; 50–60 % of drop-offs in first 3 s; captions +15–25 % retention | https://www.opus.pro/blog/ideal-youtube-shorts-length-format-retention | R (page read; **claims unsourced**) |
| 21 | Safe zones disagree across sources; common TikTok values 108 top / 320 bottom / 120 right / 60 left | https://adaptlypost.com/en/blog/social-media-safe-zones-2026-complete-guide (search summary) | S |
| 22 | Instagram: unoriginal-content accounts lose recommendations; watermarks/light edits not original; 30-day recovery (Apr 2026) | https://creators.instagram.com/recommendations-and-originality ; https://petapixel.com/2026/04/30/new-instagram-policies-target-reposted-content/ ; https://tubefilter.com/2026/04/30/instagram-removes-algorithm-recommendations-repost-content-aggregator | S |
| 23 | Claude-built low-poly shorts tutorials on YouTube in Nov 2026 (PS1 style, blocky characters, yellow captions) | YouTube search results (e.g. https://www.youtube.com/watch?v=lBh7dN2ts88); pages returned no description | S |

### D.1 Reference repos for the PS1/PS2 look (references only; implement from scratch, vendor nothing)

| Repo | ★ (2026-12-07) | Licence | Technique worth studying |
|---|---|---|---|
| dsoft20/psx_retroshader | 1,245 | MIT | Unity: vertex-lit + unlit + reflective; affine mapping; fog-driven polygon cut-out; distortion amount via ambient alpha; posterize image effect |
| Kodrin/URP-PSX | 937 | MIT | Unity URP: vertex snapping/jitter, texture pixelation, colour precision, screen-space fog, pixelation and **dithering as render features** |
| MenacingMecha/godot-psx-style-demo | 745 | MIT | Godot: vertex snapping, affine textures, limited colour depth, dither moved to a **post pass**; tips (PS1 resolutions 256/320/512×240, posterize textures to 15–16 levels, filtering/mips off) |
| marmitoTH/godot-psx-shaders | 295 | MIT | Godot 3: the original PSOne shader set the demo above builds on |
| aap/skygfx | 317 | none stated | Reproduces **PS2** GTA-era graphics on PC (colour filter, PS2 post); read its write-ups only, no code use (no licence) |
| GarrettGunnell/Godot-PSX (Acerola) | 199 | none stated | Commented shader: affine, integer clip-space snap, Y-billboarding, flat/Gouraud, linear fog, **15-bit PSX dither + quantization**; reference reading only |
| DreliasJackCarter/PSXifyBlender2.8 | 89 | none stated | Blender PS1 render look (shader/compositor); reference only |
| lferreira457/threejs-psx-shader | 53 | MIT | **three.js**: low-res pass, ordered dithering with a "psx" pattern, colour steps per channel, screen-space fog, CRT, vertex snap and affine as material patches. Closest to our stack |
| mourad-bakhali/psx_shader_effect | 41 | none stated | Shaky-vertex material (reference only) |
| gamedevboi/PS1-shaders-for-godot | 41 | none stated | Shader collection (reference only) |
| Muvkina/bevy_psx_shader | 18 | Apache-2.0 | Bevy PSX material |
| dragthelake/godot-psx-shader | 10 | MIT | Godot 4: snapping, affine warp, per-vertex lighting |
| BucketOSoftware/playshader-one | 5 | MPL-2.0 | three.js GLSL: fixed-point/integer vertices, Gouraud, 16-bit colour truncated with optional dither, affine; clear hardware-limit list |
| NurMohammadDuari/lowpoly-shorts-skill | 0 | NOASSERTION ("credit required") | Claude Code skill: PS1 three.js material for SkinnedMesh (snap, affine, Gouraud, fog, 5-bit Bayer) plus measured shot/script rules. **Do not copy code** (licence unclear) |
| Aesthetical0/creator-starter-pack | 0 | MIT (adapted parts from artemnovitckii/claude-animation-skills, MIT) | Claude Code skill: three.js PS1 shorts in headless Chrome, safe-zone checker, shaped music bed |
| bandinopla gist (ThreeJS PS1 material) | n/a | unknown | 320×240 resolution uniform, 16-bit colour depth, dither scale (from search snippet) |

Shader logic for every effect in §B fits in ~150 lines of our own GLSL (the techniques are standard). Write it fresh
in `46e-*.js` (S-LOOK's file). Do not paste from any repo above.

---

## E. What I could not verify (be careful with these)

1. **The PS2 hustle/entrepreneur parody format itself.** Many searches ("PS2" + hustle / sigma / finance bro /
   founder / entrepreneur / corporate / cutscene) returned nothing that documents it. I could not open TikTok
   discover pages (empty body), Instagram (login) or Know Your Meme (403). Templates A1–A4, A6, A10 and A11 are
   therefore **genre syntheses**: PS2 game grammar plus documented hustle-parody humour. They are not copies of an
   observed trend. Ask the owner for 2–3 example reel links (titles only) to calibrate.
2. **All view/like counts** for the PS2 wave come from a vendor template page (makeviral), not the platform.
3. **Cut-rate versus retention causality.** No peer-reviewed or platform-published study ties cuts per second to
   retention. The 2–4 s, 2.5 s and "+32 %" figures circulating are unsourced. Our motion numbers rest on two reference
   repos' self-reported measurements of hit versus flop videos (small samples: 12 vs 5; ~200 shorts).
4. **PS2 parameter values** (6-bit colour, bloom thresholds, colour-filter multipliers, 360×640 internal) are design
   choices consistent with hardware facts and prompt vocabulary. They are not measurements of viral videos.
5. **Safe-zone pixels** differ by source and platform version. Preview real uploads.
6. **Reddit sentiment** on the PS2/AI wave: no threads surfaced via search.
7. **Low-poly animal channels** (A13): channels exist in search results, but I could not read their stats.
8. Idle-animation frequencies marked [H] (breathing 0.2–0.3 Hz, weight shift 2–4 s, ≥ 3 moving elements per shot)
   are animation-practice defaults, not measured on viral shorts.

### Searches run (for audit)
- PS2 hustle parody; PS2 sigma low poly; PS2 graphics finance bro/founder; PS2 cutscene office parody
- YouTube PS2 entrepreneur sigma shorts; "mission passed" meme; sigma grindset KYM
- "you're gonna love this game"; day-in-the-life CEO parody; NPC skit; liminal low poly; cozy diorama;
  low-poly animal shorts
- PS1 shader GitHub (gh search: "ps1 shader", "psx shader", "ps1 style three.js", "psx blender", "ps2 graphics",
  "low poly shorts", "psx unity")
- PS2 GS specs; safe zones; retention pacing; Instagram originality
