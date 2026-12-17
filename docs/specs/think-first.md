# Think first: a simpler Basic, and a nudge to predict before pressing
Status: done
Org: nav-learning

## Purpose
Make the page lighter on first contact and make predicting before pressing, and saying why afterwards, the easy path in the lessons, without slowing the open lab.

## Customer value
For a first-time visitor (an engineering undergraduate or a curious engineer, on desktop or phone) who found the page "very dense": the first screen shows the map, Run and one line of help, and the lessons ask them to commit to a prediction before each experiment and to name the cause after it, so they leave able to say why, not only that a run worked. Experts keep everything through Advanced, unchanged.

## Spec
- s1 [learning] In every lesson, a Try that has a Predict must show its button below the Predict's answers, reading "Run experiment <n>", dimmed until a pick; pressed before a pick, it still runs (amended, C20). — verified by: test
- s2 [learning] After a pick the button must show its own label at full strength, also after a reload (the pick is remembered); the lesson's Reset must bring the nudge back. — verified by: test
- s3 [learning, autonomy] Every one of the 23 Tries in the Foundations lessons (docs/lessons/intro/, 11 lessons) must have a "why" question after its run: three causes, exactly one right. — verified by: test
- s4 [autonomy] Each why question's right cause must be visible without a script in that Try's plots, status strip, map or log, and must hold at seeds 7, 2, 3, 4 and 5. — verified by: test
- s5 [learning] The why question must appear only after its Try button has been pressed (this visit, or recorded as tried); a pick must mark right or wrong with a one-sentence reason, be remembered, and be cleared by the lesson's Reset. — verified by: test
- s6 [ux] The first-run hint must be a "Start lesson 1" button plus one line of at most 15 words saying the full simulator stays open to play with (amended, C21, C23). — verified by: test
- s7 [ux] Start here must show at most three sentences and one button, "Start with lesson 1" (lesson 1 of the first pass) before any progress, else the next lesson as today; the rest stays, folded. — verified by: test
- s8 [ux] In Basic at 760 px wide or less, the four health lights must be hidden unless a lesson is open; in Advanced and wider they show as today. — verified by: test
- s9 [ux] In Basic, Kidnap, Beacon, Paint, Erase and Clear must sit in one "Edit map" menu, Goal and Select stay as buttons; in Advanced the toolbar is as today. — verified by: test
- s10 [ux] In Basic, Localize must offer only Ground truth, Dead reckoning, EKF and Particle filter, plus whichever other estimator is selected, shown pressed; Advanced shows all seven as today. — verified by: test
- s11 [ux, learning] Every lesson Try must still run with its cfg applied from Basic, with no error; a link that sets an item Basic now hides must open Advanced with its toast, as links do today. — verified by: test
- s12 [ux] Every new or changed control must work by keyboard with a visible focus, have a label, and fit at 375, 760 and 1440 px in light and dark. — verified by: test
- s13 [ux] (amended, C29) In Basic with no lesson open, "Pause on contact", the recording scrubber and the event log must be hidden, and the speed menu must show; Advanced and an open lesson show all four (C22, C29). — verified by: test
- s14 [ux] Basic must show, on the first screen at 375 and 1440 px, a visible way into the full simulator (Advanced) whose words say it is the full simulator (C23). — verified by: test
- s15 [ux] Pressing a lesson's or chapter's Try button where the map is not beside the lesson (the stacked layout, phones and tablets) must bring the simulator into view, and the learner must be able to get back to that experiment in one press (C27, C28). — verified by: test
- s16 [ux] On the 2D map the true robot must be drawn as a recognisable vehicle, not a plain disc or box: the differential-drive robot as a round mobile base and the car as a car, each with its heading readable at a glance, at every zoom and in light and dark (C30, C31). — verified by: test, review
- s17 [ux] In the 3D view the robot must be modelled the same way (a mobile base with wheels and its lidar; a car with wheels and cabin), within the 3D view's size limit and frame-time budget (C30, C31). — verified by: test, review
- s18 [ux, learning] The first lesson in the list, "Find your way around", must show a first-time visitor in a few minutes what each part of the screen is for, one area per step, each with a "Show me" button that highlights that area on the page with a one-sentence label; "Start lesson 1" and Start here's first pass open it (C34). — verified by: test, review
- s19 [ux] In the Learn column each lesson group's heading (Foundations, Localization, …) must read as a section heading, clearly larger and heavier than a lesson title, with its one-line description and its progress, at 375, 760 and 1440 px (C35). — verified by: test

- s20 [ux] Opening the page with no hash on a visit where the tour is due must start the eight steps of "Find your way around" by themselves, one at a time with Next, Back and Skip and "Step k of 8"; a page opened with any hash never starts it; it changes no setting, level or run state (step 8 does not run L1) (C39, C43, C44). — verified by: test
- s21 [ux] The tour's last step must ask "Don't show again" / "Show every time"; the choice is remembered; leaving early counts as show again; the tour lesson and the View menu's Help section can start it, and the Help section can turn it back on; without storage it shows on each open and says it cannot remember (C40, C44). — verified by: test
- s22 [learning, autonomy] In at least 8 Foundations lessons, a Try must carry its own "Look" highlight: after the Predict pick, as the run starts, a ring without dimming around a part of the page with a label that names what to watch and never the result, plus a "Show again" link; it lasts 12 s, never takes focus, scrolls or catches clicks, and on the stacked layout is drawn only if the area is at least half on screen; a Look on the plots only in a Try that sets "plot" (C41, C42, C43, C44). — verified by: test, review

## Requirements by area
### Learning
**s1** (amended, C20)
- r1 For every Try with a Predict, its run button must sit directly below the Predict's answers, read "Run experiment <n>" (n = its number in the lesson), and carry class `nudge` (opacity 0.55) while its pick is unset. — verified by: test (tles.py: all 239, position, text, opacity)
- r2 A Try without a Predict (8 of 247) must keep its button where and as it is today, at full strength, without `nudge`. — verified by: test (tles.py)
- r3 Pressing a nudged button before any pick must apply the cfg, run, and mark the Try as tried. — verified by: test (p5test.py)
- r4 A nudged button must not be `disabled` or aria-disabled; its accessible name must be "Run experiment <n>, pick an answer first"; it keeps its focus ring. — verified by: test (tles.py)
- r5 Its title must read "Pick an answer above first, or press to just run it". — verified by: test
- r6 The "Experiment <n>" heading of the Try card stays at the top of the card, without a button beside it, for Tries with a Predict. — verified by: test (tles.py)
**s2**
- r1 After a pick the button must show at opacity 1, without `nudge`, at once, without re-rendering the lesson; its text stays "Run experiment <n>". — verified by: test (p5test.py)
- r2 After a reload, a Try with a stored pick must show its button at full strength. — verified by: test (p5test.py)
- r3 The lesson's Reset (`.lp-reset`) and "Reset all progress" must clear the picks and why picks they cover, bringing the nudge back. — verified by: test (p5test.py)
**s3**
- r1 Each of the 23 Foundations Tries must carry a `Why:` block with exactly three causes and one `Answer:`; the build must fail on any other count. — verified by: test (build, tles.py)
- r2 Each cause must carry a reason of at most 25 words; each cause at most 12 words; no "all of the above" or "none". — verified by: test (build)
- r3 The right cause must be a mechanism named in that Try's Shows: text; it asks for the cause of the outcome, never restates the Predict's answer. — verified by: review
- r4 Each wrong cause must be one a learner could plausibly hold and that the measured run contradicts. — verified by: review against the measurement
- r5 Lessons outside Foundations must parse unchanged without a Why. — verified by: test (tles.py ERR [])
**s5**
- r1 A why question must be absent from the page until its Try is pressed this visit or recorded as tried. — verified by: test (p5test.py)
- r2 A pick must mark the picked and the right cause (`ok` / `no`) and show: right, "Right: <reason>"; wrong, "Not quite. <reason of the pick> The cause is: <right cause>." — verified by: test (p5test.py)
- r3 The pick must be stored in `LEARN.why["<lesson>:<j>"]`, survive a reload, and be cleared by the lesson's Reset and Reset all progress. — verified by: test (p5test.py)
- r4 After a wrong pick the other causes must stay pressable. — verified by: test (p5test.py)
Details for the builder:
- Syntax, after Predict in a Try (tools/lessons.mjs; update its header): `Why: <question, "Why did …?">`, three lines `- <cause> :: <reason>`, `Answer: <0-based index>`. Predict also uses `- ` and `Answer:`, so the parser needs a why state; `Answer:` belongs to the current block.
- LESSON_DATA: the Try's third element gains `why: {q, opts: [{t, r}], a}`.
- src/ui/learn.js lessonBodyHTML (~213): built (head 1e4d31c) with "Predict first" in the card head; C20 moves the button below `.pred-opts` with "Run experiment <n>"; `nudge` while `pr && ch == null`. Add `<div class="why" data-wk="<lesson>:<j>">` after the Try only when tried; render it also on the first press (lessonProgRefresh).
- predPick (~312): remove `nudge`, restore the label.
- src/ui/path.js: `LEARN.why = {}` in the LEARN literal (line 9); learnReset (line 43) clears `LEARN.why` like `LEARN.pred` (line 49).
- The lesson circle's rule does not change (src/ui/path.js:72).
- Tests: tests/tles.py (nudge, why count and parse), tests/p5test.py (press before pick, pick, reload, Reset, why flow).

### Autonomy
**s3, s4**
- r1 Each why question's reason must name the surface where its cause is seen (a plot, the status strip, the map or the event log). — verified by: review
- r2 No right cause may need a number only a script computes (RMS, NEES, band coverage, clearance) unless a plot or the Metrics list in Basic shows it. — verified by: review
- r3 Each why question must be measured headless at seeds 7, 2, 3, 4 and 5, pressing the Try's own cfg with a "seed" override; the output is kept in the PR. — verified by: test (measure scripts)
- r4 At every one of those seeds the observation in the right cause's reason must hold, and every wrong cause must be contradicted. — verified by: measurement
- r5 A why question failing at any seed must be reworded to the part that holds; it must not ship failing. — verified by: measurement
Details for the builder:
- Seed overrides: tests/measure_per.py:129-130 (`{**cfg, 'seed': seed}`, default seeds 7,2,3,4,5); tests/measure_plan.py:31-33 (`seeds` and `cfg`, pressed via tryGo); tests/measure_saf.mjs:17 (`seeds`); tests/measure_dyn.py:14 (cfg, no seed loop: put "seed" in the cfg); tests/measure_loc.py:54 (cases with `seed`, `goals`, `set`: copy the Try's cfg).
- The cause per Try, from its Shows: (wording is the builder's; the measurement decides):
  01 Run L1: planned once per goal, controlled every tick; the corners test the turn rate (measure_plan). 01 L2 shelves: a straight line would hit a shelf, so the planner searches (measure_plan).
  02 Dead reckoning: the controller steers by the estimate, so nothing on board sees the gap (measure_loc). 02 Calibrated: calibration removes bias, not noise; ask the cause only, never "smaller error": the peak is 1.7 to 4.1 m across seeds (measure_loc).
  03 EKF: a beacon reading every 0.2 s bounds the error (measure_loc). 03 Reach 3 m: between readings the filter is dead reckoning (measure_loc).
  04 Band: the band comes from the modelled noise and the error stays inside it; 04 Bias ×3: an unmodelled bias, the band stays narrow and the error leaves it. Ask only what the plot shows (the error line against the band), not coverage or NEES (measure_loc).
  05 Map: the lidar maps only what it sees (measure_per). 05 Hide true map: unknown cells count as free, so it replans when a wall appears; the cause, not the count, which is 2 to 4 (measure_per).
  06 No band: the shortest path hugs obstacles (measure_plan). 06 Default band: the band is a preference, not a rule; ask what the map shows, not the clearance number (measure_plan).
  07 ε=1: A* must check the side aisles before it can be sure (measure_plan). 07 ε=3: heading toward the goal is almost always right here (measure_plan).
  08 Short lookahead: stiff and accurate with a perfect pose and no delay (measure_dyn). 08 Long: cannot follow a sharp corner (measure_dyn).
  09 Short with 0.2 s delay: the delay is about twice the loop's margin (0.105 s), so it oscillates (measure_dyn). 09 Long, same delay: a 0.63 s margin absorbs it (measure_dyn).
  10 Speed planning: the tracker needs most of a second to notice a turn, and slowing cannot dodge; check seeds 2 to 4, which the Shows: text sets apart (measure_saf). 10 Ignore people: no one steps aside and no yielding means strikes (measure_saf).
  11 Open: nothing blocks the beams, so the track is confirmed early. 11 Pillar: the tracker coasts at walking speed through a 0.5 s gap. 11 Shelf: never seen, so no track; the ring is 2.1 m away, too late to stop (all measure_per, occl).

### UX
**s6** (amended, C21, C23; r1–r3 as first built are replaced)
- r1 `#firstrun` must hold a button `#firstrun-start` reading "Start lesson 1", the line "The full simulator stays open: press Run and tap the map to play." and "Got it". — verified by: test (uitest.py ~861)
- r2 "Start lesson 1" must open Learn at LEARN_PATH[0], as `#path-start` does, and hide the hint. — verified by: test
- r3 Got it, Run or starting a lesson must hide the hint, and it must stay hidden on later visits (stored in this browser, try/catch; without storage it shows each visit). — verified by: test
- r4 The hint must fit in at most 3 lines at 375 px and 2 at 1440 px; the button comes first in tab order and is at least 44 px tall at 375 px. — verified by: test (smoke.py health_ok)
- r5 With a lesson open or in Advanced the hint must not show. — verified by: test
**s7**
- r1 Start here's open body must show these three sentences, then the button, then one `<details>` "More about Start here": "Lessons are short reads with experiments you run on the robot." "Each takes a few minutes; together they visit every part of the stack once." "Press the button to begin." — verified by: test
- r2 Before any lesson progress the button (id path-start) must read "Start with lesson 1" and open LEARN_PATH[0]; with progress it reads and opens as pathNextLabel does today. — verified by: test
- r3 The fold must hold today's other Start here text: who it is for, how the pieces fit, the step list with its minutes, after the first pass. — verified by: review
**s8**
- r1 In Basic, at 760 px wide or less, with no lesson open, #health must be display:none; with a lesson open, in Advanced, or wider, it shows. — verified by: test (smoke.py, three widths, both levels)
**s9**
- r1 In Basic, #maptools must show Select, Goal, Goal with heading and one "Edit map" button (id mt-edit, aria-haspopup="menu", aria-expanded); Advanced keeps today's buttons. — verified by: test
- r2 The menu must list Kidnap (K), Beacon on/off (B), Paint obstacles (W), Erase obstacles (E), Clear goals and trails, as the existing buttons with their data-tool and #clearwp ids. — verified by: test (uitest.py)
- r3 Esc, a tap outside or choosing an item must close the menu and return focus to Edit map; the arrow keys move between items. — verified by: test
- r4 While Kidnap, Beacon, Paint or Erase is active, Edit map must show aria-pressed="true" and that tool's icon and name. — verified by: test
- r5 The keys K, B, W, E and the palette's commands must still select their tools in Basic. — verified by: test
- r6 On phones, where the tools fold into one button today (styles.css ~5338), Basic must show Edit map as the only extra tool control, not two. — verified by: test (smoke.py at 375)
**s10**
- r1 In Basic the estimator seg must show Ground truth, Dead reckoning, EKF and Particle filter; EKF-SLAM, Pose-graph SLAM and Your code only in Advanced. — verified by: test
- r2 If P.loc is one of the three hidden in Basic (set by a Try, a link or Advanced), its button must still show in Basic, pressed. — verified by: test
**s11**
- r1 Every Try of every lesson, pressed from Basic, must apply its cfg with ERRORS []; loc/05 and loc/08 show their SLAM estimator pressed (s10 r2). — verified by: test (p5test.py)
- r2 A link setting an estimator or tool Basic hides must open Advanced with its toast, through levelForLink (workspace.js:242) and palette.js:55, which must check the option, not only the field. — verified by: test (uitest.py)
**s12**
- r1 Edit map and its items must have accessible names and a visible :focus-visible ring; tab order Select, Goal, Goal with heading, Edit map. — verified by: test (uitest.py)
- r2 At 375, 760 and 1440 px, light and dark, the menu must not overflow the viewport or cover Run. — verified by: test (smoke.py)
**s13** (C22)
- r1 (amended, C29) In Basic with no lesson open, the "Pause on contact" control, `#scrub` and the event log must compute to display:none at 375, 760 and 1440 px; `#speed` must show in the transport bar at those widths, fit without wrapping Run off the bar, and keep its options and its stored value as in Advanced. — verified by: test (smoke.py)
- r2 With a lesson open, or in Advanced, all four must show as today. — verified by: test
**s14** (C23)
- r1 `#tg-adv` must read "Full simulator" (title "Advanced: every tab, setting, plot and the event log") and stay in the app bar, visible and reachable by Tab, at 375 and 1440 px. — verified by: test (smoke.py)
- r2 After the hint's line, a link button "Open full simulator" (data-adv) must switch to Advanced; it hides with the hint. — verified by: test
- r3 The terms must match: View's row "Full simulator (Advanced): every tab, setting and plot"; the pane note "More tabs (Sensors, Mission, Vehicle) and plots in the full simulator"; the toast "Switched to the full simulator (Advanced) to show <what>". — verified by: test, review
- r4 `#tg-adv` must stay visible after Got it, after lesson 1, with a lesson open and in Advanced, aria-pressed="true" in Advanced; pressing it again returns to Basic. — verified by: test
**s15** (C27, C28)
- r1 The stacked layout is every viewport where the desktop grid does not apply, i.e. not `(min-width: 961px) and (min-height: 600px)` (src/styles.css ~5142). There, pressing any Try button (lesson: src/ui/learn.js ~525; chapter: src/ui/chapters.js ~336), with or without a pick, must scroll the page so the top of `.stage` (the map and the transport bar) is at the top of the viewport, after the Try's cfg is applied; smooth, or instant under prefers-reduced-motion. A Try that opens Analyze (lessonGo) scrolls to where its result shows. — verified by: test (at 375 and 760 px: `.stage` top within 0–8 px of the viewport top after the press)
- r2 Where the map is beside the lesson (the desktop grid), the press must not scroll the page or the lesson column. — verified by: test (at 1440 px: scroll positions unchanged)
- r3 After the jump, a button "Back to experiment <n>" (the Try's number in its lesson; "Back to the lesson" for a Try without a number) must show fixed near the bottom of the viewport, not covering Run or the status strip, while that Try's button is out of view. Pressing it must scroll back so the Try's button is in view with its why question below it, and move focus to the why question's first cause if there is one, else to the Try's button. It hides when the Try's button scrolls back into view, on another Try, on closing the lesson, and on leaving Learn. — verified by: test
- r4 The jump must not move keyboard focus; the back button must have an accessible name, a visible :focus-visible ring and fit at 375 and 760 px in light and dark. — verified by: test
**s16** (C30, C31)
- r1 The footprint drawn must stay the collision footprint: the differential-drive base a circle of radius RR (src/core/constants.js:17), the car its rectangle (carPath, src/ui/map.js); nothing drawn may stick out of it by more than 0.03 m, so a robot touching a wall still looks like it touches. — verified by: test
- r2 Differential drive, true pose: a round base with a rim, two drive wheels at the sides (dark tyres inside the circle's edge), a caster or bumper at the front, a lidar puck at the centre when the lidar is on (P.lidar), and a front marker (lit bumper strip or headlights) that shows the heading. Car, true pose: body, windshield toward the front, four wheels with the front pair turned by the actual steering angle (as today), headlights at the front. — verified by: review (screenshots at 375 and 1440 px, light and dark, zoom 1× and 4×)
- r3 Below about 18 px across on screen the robot must fall back to a simpler glyph (filled base plus heading mark) so it stays legible; it must never draw smaller than today's minimum (14 px). — verified by: test
- r4 The estimated pose stays an outline in the accent colour, dashed, in the same new silhouette (no fill, no detail), with its heading line, so truth and estimate are never confused. The hover ghost and the replay robot follow the same rule as the estimate or the truth, as today. — verified by: test, review
- r5 The true robot keeps a body colour that contrasts with the map background (3:1 or more) in light and dark; a second colour for details comes from the existing tokens (TOK), no new hard-coded colours. — verified by: test
- r6 The map must draw no slower than before: the robot's draw cost may rise by at most 0.3 ms a frame at 1440 px (measure before and after). — verified by: test
- r7 Lesson and chapter text that describes the robot's look ("dark disc", "circle", "cylinder" meaning the robot) must be updated to the new look, and only such text. — verified by: review (grep)
**s17** (C30, C31)
- r1 Differential drive: a base cylinder of radius RR lower than today, two wheels at the sides, a bumper or caster at the front, the lidar puck on top when P.lidar is on, and a front marker in a contrasting token colour showing the heading. Car: body box, a cabin or windshield box set back from the front, four wheels, front wheels turned by the steering angle if the instancing allows a yaw per instance. Built only from the instanced primitives the 3D view already has (box, cyl, cap via `inst`, src/ui/v3-draw.js ~483) unless a new one fits the size limit. — verified by: review (screenshots in the default orbit and the follow camera)
- r2 The 3D view's modules must stay within the build's limit (96 KB, build.mjs:40; 94.7 KB before this change). If the robot cannot fit, stop and report how many bytes it needs; do not raise the limit. — verified by: test (build, v3test.py)
- r3 v3test.py's frame-time budget and degrade steps must still pass; the robot adds at most a fixed handful of instances (state the count). — verified by: test (v3test.py)
- r4 `__v3.snapshot()` and any test reading the robot's instance count or colours must be updated to the new model. — verified by: test
- r5 (C32) The 3D robot must render steadily: with the run paused, in the default orbit and the chase camera, two frames at the same camera must give the same pixels on the robot (no shimmer from overlapping or coplanar faces between its parts, the heading stripe and the lidar puck); while it runs, its parts must move with the pose, no part flickering or shaking on its own (the car's front wheels follow a smoothed steering angle if the raw one is noisy); and the frame time with the robot must stay within the 3D view's budget, no degrade step triggered that was not triggered before the robot change. — verified by: test (v3test.py), review on a phone-sized viewport
- r6 (C33) While the run plays, the 3D view must draw the robot (its parts, the heading stripe, the lidar puck) and the chase camera at a pose interpolated between the last two simulation ticks by the time since the last tick (position linearly, heading by the shortest angle, the car's steering angle too), so it moves every frame instead of every third; paused, stepped, scrubbed or replayed it shows the tick's pose exactly; a jump larger than a tick's motion allows (reset, a level load, kidnap, a pose set by the user) shows at once with no glide. The simulation, the 2D map and every measured number are unchanged. The 3D modules' limit is raised to 98 KB (100,352 bytes) in build.mjs, tests/v3test.py and docs/specs/3d-view.md s2. — verified by: test (v3test.py: the on-screen robot moves on consecutive frames while running; exact tick pose when paused; no glide on a kidnap), review
**s18** (C34)
- r1 A new lesson "Find your way around" appears first in the Foundations group's list and first in Start here's first pass (LEARN_PATH, src/ui/path.js:96), with a short line there; `#firstrun-start` ("Start lesson 1") and the Start here button open it. Level 1 (Basic). About 3 minutes. — verified by: test
- r2 Existing lessons keep their identity: stored progress (LEARN.pred, why, tried, check, seen, keyed "intro:n" by position today, src/ui/learn.js:106), `#lesson=` hash links, the lessons' own cross-links (`lsref`) and the tests' references must still point at the same lessons as before. Either the new lesson gets an id that shifts nothing, or every stored key and link is migrated once, without loss; state which. — verified by: test (a stored state from the current build loads with every pick on the same lesson)
- r3 Steps, one area each, in this order, each a `## Try:` with a "Show me" button and 1–3 sentences of what the area is for and what to do with it: (1) the map and its tools (Select, Goal, Goal with heading, Edit map; zoom and fit; 2D / 3D); (2) Run, Step, Reset and the speed menu; (3) the status strip (mission state, time, goals, pose, collisions) and, where shown, the health lights; (4) the plots under the map; (5) the tabs beside the map (Localize, Perceive, Plan, Control: where the settings are); (6) Simulate / Learn and Full simulator; (7) the Learn column itself (Start here, the lesson list, and in a lesson: Predict, Run experiment, the why question); (8) Layers and the "?" help. Each sentence names what the visitor sees, in the page's own words (button labels exactly as shown). The last step's button runs L1, so the lesson ends with the robot moving. — verified by: review, test (every named label exists in the page in Basic)
- r4 "Show me" highlights its area in place: the rest of the page dims, the area keeps full contrast with a visible outline, and a label with the step's one sentence sits next to it, inside the viewport. It closes on a click anywhere, Escape, or the next Show me, and closes by itself when the lesson closes. On the stacked layout (s15 r1's condition) it first scrolls the area into view and offers s15's back button. It must not change any setting, level or run state (except the last step's run). Areas hidden in the current level or width (e.g. health lights at 760 px or less in Basic) are not highlighted: the label says where they are found instead. A Try's cfg names the area (e.g. `"show": "transport"`); unknown names fail the build. — verified by: test (each area at 375, 760, 1440 px: the outline's box is within the viewport and on the named element; Escape closes; no P change), review
- r5 Keyboard and screen readers: Show me works from the keyboard; the label is announced (aria-live) and the highlight does not trap focus; Escape returns focus to the Show me button; contrast of the label and outline 4.5:1 / 3:1 in light and dark. — verified by: test
- r6 The lesson has a `## Check yourself` of two or three questions answered by looking at the page ("Where do you see that the robot reached a goal?"), and no Predict or why question (there is nothing to predict). tles.py, p5test.py and the Start here texts that count the first pass (s7: "Each takes a few minutes; together they visit every part of the stack once") still pass and read true. — verified by: test
**s19** (C35)
- r1 The group heading (`.lgroup > h3`, src/ui/learn.js ~520, src/styles.css ~1639 and ~4314) must be at least 1.25× the lesson title's font size and weight 700, in the group's colour (`--sys`), with a left bar or rule in that colour; the group's `.note` sits right under it; a progress count "n of m done" (from lessonState) sits on the heading's line or right under it. — verified by: test (computed sizes at 375, 760, 1440 px)
- r2 The heading must not be hidden or shrunk while reading a lesson more than today (`.learncol.reading` keeps its current rule), and the text must fit without overflow at 375 px in light and dark, with contrast 4.5:1. — verified by: test
Details for the builder (s6, s13, s14):
- src/index.html:65 (hint markup); src/ui/transport.js:258-266 (`firstRun` is an in-memory `let` today: store the dismissal; wire #firstrun-start to the #path-start action); src/ui/polish.js:378-386 (placeTools moves #tg-adv into the phone's tools sheet below 760 px: keep it in the bar; if it cannot fit at 375 px, stop and say so); polish.js ~118, ~128 (labels); src/ui/panes.js ~418 (the pane note); src/ui/workspace.js ~203 (the toast); src/styles.css ~2236 and ~5208 (hint layout); the Basic rules in styles.css ~3612 for s13.
- The level is still "advanced" in code, hashes and lessons; only the visible words change. learn.js:466's "advanced" lesson tag is a different meaning: leave it.
- Tests: smoke.py health_ok (the hint's line count, s13 visibility at three widths, s14 at 375 and 1440); uitest.py ~861-862 (the hint: three controls, new ids) and any test expecting the "Advanced" label (grep tg-adv).
Details for the builder (s7–s12):
- src/index.html:65: replace the hint; drop the spans; remove src/ui/transport.js:267-268, which fill them.
- src/ui/path.js startHereHTML (~135-158): three `<p>`, the button, then the fold with the existing paragraphs, the ol and the minutes.
- src/styles.css ~3612 (the Basic block): add `.layout[data-level='basic']` rules; the health lights use `:not(.lesson-open)`. Inside a lesson the Edit map items stay folded too; no lesson needs them.
- src/ui/maptools.js (~73 builds the tool buttons): add Edit map and its menu around the existing buttons, do not recreate them, so ids, data-tool and keys stay. setTool marks #mt-edit pressed for kidnap, beacon, paint, erase.
- Estimator options: all sit in one seg (src/ui/schema.js:293, options at ~301-302), so CSS cannot decide: add an option flag for Advanced-only (a fourth tuple slot; the third is `off`, read in fieldHTML, src/ui/panes.js:634), filtered in fieldHTML when levelBasic() and P[f.k] !== v.
- Tests: smoke.py (Basic: health at three widths, Edit map, four estimators); uitest.py (the hint test ~860-865, which asserts the old count and minutes; ~308-317 clicks a tool button that Basic now folds: open the menu first); p5test.py (Tries from Basic).

## Interfaces between areas
- Autonomy → Learning: for each of the 23 Tries, the why block in the syntax above (question, three causes with reasons, the answer index), and the measured seed table with the script output; written into the lesson files by the builder of the learning area.
- Learning → UX: the why block renders inside the lesson card, below the Try; nothing under #maptools.
- UX → Learning: Start here's button and fold are UX's; the lessons' Try buttons and why blocks are Learning's.

## Build order
- UX and Learning build at once, in separate worktrees (UX: index.html, styles.css, maptools.js, schema.js, panes.js fieldHTML, path.js startHereHTML; Learning: learn.js, tools/lessons.mjs, path.js LEARN and learnReset). Both touch path.js in separate functions; merge Learning after UX.
- The autonomy area (the 23 why blocks, measured) builds after Learning's parser exists, on Learning's branch.

## Assumptions
- A Try's Predict is the existing `Predict:` block (tools/lessons.mjs header); 239 of 247 Try sections have one today. Tries without a Predict get no nudge.
- A lesson's circle stays as today: done when every experiment is pressed and Check yourself passed; predictions and why picks are not required.
- Basic is the default level (docs/roadmap.md:508); an open lesson already shows the full dock in Basic (src/styles.css:3615, `.lesson-open`). A link that sets a hidden setting switches to Advanced with a toast (src/ui/workspace.js:245, levelForLink); a Try never changes the level (tryGo, src/ui/panes.js:167, has no setLevel).
- Only loc/05 and loc/08 set an estimator Basic will hide (EKF-SLAM, Pose-graph SLAM); no Foundations Try uses a hidden item.

## Out of scope
- The live-tweak lesson (C5, C7, C8, C10–C13): a second run with its own spec.
- Numeric, model-checked predictions (a later round).
- Anything new before Run in free play in Simulate (C3).
- Any change to Advanced.
- A PID or drone lesson; any reply to the commenter.

## For the owner only: cost and time
Expectation: about 3 to 5 million tokens for build, QA and at most one fix round, and two to four hours elapsed. It rests on: the leads' nine turns so far, about 0.3 million tokens as they reported; three build areas, of which UX and Learning are moderate (copy, styles, one menu, one parser block, two test files each) and Autonomy is the heavy one (23 why blocks, each measured at five seeds through the existing scripts); one QA pass over smoke, uitest, p5test and tles.

### UX (s20, s21; C39, C40, C43, C44)
**s20**
- r1 `src/ui/tour.js`, after `ui/showme.js` in `src/manifest.json`, builds the eight steps from lesson `intro:11` ("Find your way around"): each Try's `cfg.show` in order, the label from `SHOW_AREAS[name]`; the tour holds no copy of texts, areas or selectors. — verified by: test (no SHOW_AREAS sentence outside showme.js; step count = the lesson's Tries with `show`, 8)
- r2 `showMeStart(name, opener, find, backLabel, opts)` takes an optional `opts`. Without it, behaviour is exactly as now (click, Esc, scroll, resize close). With `opts.keep` the engine ignores click, scroll and resize as closers and calls `opts.onPlace(boxes)` after each placement. — verified by: test (s18 checks unchanged; a click on the dim during the tour leaves it open)
- r3 The tour ignores every cfg key but `show`: step 8 does not run L1. After the tour, `P`, the level index, `running` and the mode equal their values before. — verified by: test (snapshot before/after)
- r4 The tour label uses the area's `say`, or `gone` when no listed element is shown; its closing line reads "The page waits while the tour runs. Skip (or Esc) ends it." instead of "Click anywhere or press Esc to close."; step 1 opens with a welcome line; a click on the dim changes the closing line to the paused message (amended, C46). — verified by: test
- r5 A hidden area stays a step: it counts in "Step k of 8", shows its `gone` text and outlines its `via` element if shown, else the label sits centred with no hole. The tour never switches mode, level or the dock to reveal an area. — verified by: test (bare open in Basic at 375, 760, 1440 px: every step has a label; dock off gives step 4's `gone` text)
- r6 `SHOW_AREAS`: `learn` gains `via: ['#modesel']`, `plots` gains `via: ['#tg-dock']`. From a bare open (Simulate), step 7 outlines the Simulate/Learn control with its `gone` text; the lesson's step 7 still outlines `#learnview`. — verified by: test
- r7 With Analyze showing, steps 1, 2, 3 and 8 show their existing "← Back to the simulator" `gone` texts. — verified by: test
- r8 `#tour-bar`: `position: fixed`, `role="region"`, `aria-label="Tour"`, text "Step k of 8", buttons in tab order Back, Next, Skip. At 761 px and wider: at most 560 px wide, centred, at most 56 px high. At 760 px and narrower: viewport width − 16 px, at most 96 px high (row 1 "Step k of 8" and Skip; row 2 Back and Next), every button at least 44×44 px. — verified by: test (375, 760, 1440 px)
- r9 The bar sits at the bottom edge (8 px + `env(safe-area-inset-bottom)`) unless an outline box or the label overlaps that strip; then at the top edge. Overlap of the bar with every outline box and with the label is 0 px² at every step; if both strips overlap, the outline and label are clamped to the viewport minus the bar's strip (`smPlace` uses the reduced viewport). — verified by: test (8 steps × 375, 760, 1440 px × light, dark)
- r10 Bar and label text contrast ≥ 4.5:1, border ≥ 3:1, light and dark, using `--raise`, `--ink`, `--accent` as `.showme-label` does; z-index 72 (label 71, dim 70). — verified by: test
- r11 Back is `disabled` on step 1; if it had focus, focus moves to Next. — verified by: test
- r12 On the stacked layout each step scrolls its area into view with `tryJump` before placing (no back button: `find` returns null). A user scroll never ends the tour; it re-places outline, label and bar on the next animation frame, without calling `tryJump`. — verified by: test (375 px: scrollBy 200 keeps the bar, outline follows within 2 px)
- r13 A resize, rotation or `gridMQ` change keeps the step, re-evaluates shown areas, repeats the scroll jump on the stacked layout and re-places within 2 frames. — verified by: test (step 3 at 1440×900 → 375×800 → 800×375: still "Step 3 of 8", box in viewport on `#status`)
- r14 The tour starts only if `location.hash === ''` when its init runs (read before any code writes a hash) and the stored choice is not `'off'`. `#lesson=intro:12`, `#lesson=loc:1`, `#learn`, `#notes=…`, `#x` never start it, nor a later `hashchange`. — verified by: test (no `#tour-bar` after 2.5 s)
- r15 On a due bare open it starts after fonts are ready and two frames, `#tour-bar` visible within 2 s of `load`; while it runs `#firstrun` is hidden (attribute only, stored value untouched). — verified by: test
- r16 Either last-step button also calls `firstRunDone()`; Skip or Esc restore the hint as it was. On a visit where the tour is not due, the hint follows its own key as today. — verified by: test (three paths)
- r17 The tour does not start while another page dialog or popover is open (keys dialog, `#verpop`); it waits at most 1 s, then does not start. — verified by: review
- r18 On start focus moves to Next; on a step change it stays on the pressed button; on step 8 it moves to `#tour-bar` (`tabindex="-1"`), not a choice. No focus trap: Tab leaves the bar; nothing is `inert`. — verified by: test
- r19 Esc acts as Skip from anywhere (capture listener, stops propagation). ArrowRight/ArrowLeft as Next/Back outside text fields, selects and ranges are optional. — verified by: test
- r20 After the tour, focus returns to the element that had it at start if still connected (manual start: the Try button or the menu item); after an automatic start it stays on `body`. — verified by: test
- r21 `#showme-live` gets "Step k of 8. " + the label at each step; step 8 adds " Show this tour the next time you open the page?" (and, without storage, s21 r6's note). At the end: "Tour skipped.", "Tour closed. It will not show again." or "Tour closed. It will show every time." — verified by: test
- r22 The tour adds no CSS transition or animation and scrolls instantly. — verified by: review, test
**s21**
- r1 Step 8 replaces Next with two buttons, in order "Don't show again" and "Show every time"; Back stays; Skip is hidden (Esc still works). The question, in the floating label (amended, C45), reads "Show this tour the next time you open the page?" — verified by: test
- r2 Storage key `nav-stack-lab.tour`: "Don't show again" writes `'off'`, "Show every time" writes `'every'`; absent = not chosen, due. Due means not `'off'`. Either button closes the tour and announces per s20 r21. — verified by: test (value after each; reload shows or hides)
- r3 Leaving early (Skip, Esc, navigating away) writes nothing. Only a last-step button or the toggle (r5) writes. — verified by: test
- r4 Starting again: (a) the lesson gets a last, ninth Try "Take the tour", `cfg {"tour": true}` (shifts no stored key), and the intro one sentence: "Or take all eight in a row with Take the tour at the end." The Try handler calls `tourStart({opener})` when `cfg.tour`; the build accepts `tour`. (b) View menu → Help gets a first item `#vm-tour` "Take the tour" (`<span>8 steps</span>`): it closes the menu and starts the tour. — verified by: test (both start at "Step 1 of 8"; key unchanged until a last-step button)
- r5 View menu → Help gets `#vm-tourpref`: `<b>` "Show the tour when the page opens", `<span>` "On" (not `'off'`) or "Off", `aria-pressed`; pressing writes `'every'` or `'off'`. — verified by: test
- r6 Without storage (a probe `setItem`/`removeItem` throws) the tour starts on every bare open, works for the session, step 8's buttons close it without writing, and the step-8 label shows (amended, C45): "This browser can't remember your choice, so the tour shows each time you open the page." — verified by: test (context with `setItem` throwing)
- r7 The tour never writes `FIRSTRUN_KEY` except through `firstRunDone()` after a last-step button. — verified by: test
- r8 `tests/_browser.py` `launch(p, tour=False, **kw)` adds an init script that sets `nav-stack-lab.tour` to `'off'` when absent, so every existing script opens with the tour seen; `tour=True` gets real empty storage. — verified by: test (smoke, uitest, p5test unchanged and passing)
- r9 A uitest block "s20/s21 tour" runs from empty storage: start ≤ 2 s; 8 steps' text; Back/Next; hidden-area steps; no overlap (s20 r9) at 3 widths × 2 schemes; Esc; resize; the hashes; the no-storage note; both last-step buttons with reload; the lesson's and the menu's start; the no-change snapshot. — verified by: test
- r10 `SCOPE` in `tests/run_all.py` maps `src/ui/tour.js`, `src/ui/showme.js`, `docs/lessons/intro/12-*.md` and `src/ui/polish.js` to uitest.py (smoke for any page change); `_browser.py` runs the whole suite. — verified by: `run_all.py --changed --list`
Interfaces: new ids `#tour-bar`, `#vm-tour`, `#vm-tourpref`; key `nav-stack-lab.tour` (`'off'` | `'every'` | absent). Try 9's About: "Eight looks in a row, with Back, Next and Skip. At the end you choose whether it shows each time you open the page. It changes no setting and does not run L1." CHANGELOG line: "A short tour of the page now starts when you first open it. Skip it any time; the last step asks whether to show it again. Take it again from Learn → Find your way around or the View menu."
Risk: the live artifact runs in a sandboxed iframe; if `localStorage` throws there, the tour shows on every open with the note. Check in the published preview.

### Learning (s22; C41, C42, C43, C44)
Format and build (`tools/lessons.mjs`)
- r1 A Try may carry at most one line `Look: <area> | <label>`, parsed onto the Try's explained object as `look: {area, label}`, never into `cfg` (`"show"` stays Show me only). — verified by: tests/node and tles.py
- r2 The build fails, naming file and Try, when: the area is not in `SHOW_AREAS`; the label is empty; the line has no `|`; a Try has two `Look:` lines; a Try has both `Look:` and `"show"`; a Try has `Look:` but no explained object. — verified by: node test, one bad fixture per case
- r3 The build fails when the area is `plots` and the cfg has no `"plot"` (C43). — verified by: node test
- r4 A label has at most 14 words and 100 characters, one line, no HTML or TeX, and starts with "Watch". — verified by: build, node test
- r5 A label contains no digit and none of: rise, rises, grow, grows, fall, falls, drop, drops, flat, zero, stay, stays, never, always, wider, narrower, larger, smaller, more, fewer, faster, slower. — verified by: build; review for the rest
- r6 A `plots` label names the channel `cfg.plot` selects: `pos` "Position error", `cte` "Cross-track", `turn` "Steering", `st` "ST graph". — verified by: tles.py
- r7 The header of `tools/lessons.mjs` documents `Look:` beside `"show"`. — verified by: review
Areas (`SHOW_AREAS` in `src/ui/showme.js`, the same names in `tools/lessons.mjs`)
- r8 The eight existing entries keep their `sel`, `say`, `gone` and `part`; the only change to them is s20 r6's two `via` additions; the tour lesson's eight Tries keep their areas. — verified by: test
- r9 New `log`: `sel: ['.tele-log']`, `gone: 'The event log is in the telemetry dock, which is hidden. Turn it on with “Telemetry dock” at the top right, or “Telemetry” in the bar at the bottom of a phone.'` — verified by: test
- r10 New `metrics`: `sel: ['.tele-met']`, the same `gone` with "The Metrics list" as subject. — verified by: test
- r11 New `health`: `sel: ['#health']`, `gone: 'The four health lights sit beside the status strip; they show while a lesson is open on a phone, and in the full simulator.'` — verified by: test
- r12 New `settings`: `sel: ['#tabs', '#panes']`, `via: ['#mode-sim']`, `gone: 'The settings are on the Simulate side: press Simulate to see the tabs and the settings of the one that is open.'` — verified by: test
- r13 `plots` and `settings` carry a `where` text for the inline line when no ring shows: `plots` "in the telemetry dock under the map"; `settings` "in the tab panel beside the map". — verified by: test
Behaviour (new `src/ui/look.js`, hooked in the Try handler of `src/ui/learn.js` ~630; reuse `showMeStart`'s element lookup and the `.sm-out1`/`.sm-out2` outline styles)
- r15 A Try with `look` shows its ring once `tryGo` has resolved (the run has started); never on page open, lesson open or a Predict pick. — verified by: p5test (none before the press, one `.look-ov` within 1 s after)
- r16 A press with no pick, or a Try without a Predict, shows the Look at the press as well (the ring appears when the run starts, never before; C44). — verified by: p5test
- r17 One SVG outline, no dimming; ring and label `pointer-events: none`; an automatic Look never takes focus, scrolls or changes a setting. — verified by: p5test (click through reaches the map; activeElement and scrollY unchanged)
- r18 The label sits beside the ring, outside the box, and does not intersect `.mapwrap`, `#timeline .controls` or `#plot` nor any other area box it is not about; if no side fits, only the inline line shows. — verified by: p5test, smoke (375, 760, 1440 px)
- r19 Ring and label go at the first of: 12 s (`LOOK_MS = 12000`), Reset or a new Run, another Try's press, the lesson closing, a mode switch, Escape (focus stays). Not on click, scroll or resize; the ring follows its element and hides while the element is wholly off screen. — verified by: p5test (each exit; fake clock)
- r20 On the stacked layout an automatic Look draws the ring only if at least 50 % of the area's box is inside the viewport less the pinned bars (`tryPinned()`); it never scrolls; otherwise only the inline line shows. — verified by: smoke at 375 px, p5test
- r21 An area with no box (hidden dock, Simulate side hidden) shows no ring; the inline line carries the area's `gone` text. — verified by: p5test (dock folded)
- r22 After the press, the Try's card shows a line below its Run button: `Look: <label>`, plus the `where` text when no ring is drawn, plus the link; real text, not aria-hidden. Before that Try's first press nothing of the Look is in the card. — verified by: p5test
- r23 The link is `<button type="button" class="linklike">Show again</button>` with `aria-label="Show again: <label>"`; it shows the ring and label again for 12 s, may scroll with `tryJump` and the existing "Back to experiment n" button, and keeps focus on itself. — verified by: p5test
- r24 `#look-live` (`role="status"`, `aria-live="polite"`, `sr-only`) gets `Look: <label>` when the ring appears and is cleared when it goes; ring and floating label are aria-hidden; Run keeps focus after an automatic Look. — verified by: p5test, review
- r25 Under `prefers-reduced-motion: reduce` the ring does not animate; otherwise at most two pulses. Label contrast ≥ 4.5:1 light and dark; label max width 260 px, text ≥ 13 px. — verified by: uitest dark pass, review
- r26 A Look never starts while the s20 tour is open; a Look and a Show me are never open together (opening one closes the other). — verified by: p5test
The list (`docs/lessons/intro/`, Try numbers 1-based)
- r27 At least 8 Foundations lessons carry a Look; one per Try at most; lesson 11 and the tour get none. Each Look's area must be shown (`smShown`) at 1440 px in Learn with that Try's cfg applied; an entry whose area is not shown there (entries 3 and 7 depend on the Simulate side, which Learn may hide) is swapped for a `map` or `plots` Look on the same Try, with a label that meets r4–r6 and r31. — verified by: tles.py (count), p5test (shown)

| # | File | Try | Area | Label |
|---|---|---|---|---|
| 1 | 01-the-loop-a-robot-runs | 1 | map | Watch the map from the moment the run starts. |
| 2 | 02-where-am-i-odometry-drifts | 1 | map | Watch the two trails the robot leaves on the map. |
| 3 | 03-a-fix-from-outside… | 2 | settings | Watch the Sensors tab: the one setting that changed. |
| 4 | 04-the-robot-s-uncertainty… | 1 | plots | Watch the Position error plot: the error line and the band. |
| 5 | 05-seeing-the-world… | 2 | log | Watch the event log as the robot drives. |
| 6 | 06-keep-your-distance… | 2 | metrics | Watch Wall clearance in the Metrics list. |
| 7 | 07-finding-a-way… | 3 | settings | Watch Search effort on the Plan tab. |
| 8 | 08-following-the-line… | 2 | plots | Watch the Cross-track plot each time the robot turns a corner. |
| 9 | 09-why-controllers-wobble… | 1 | plots | Watch the Steering plot. |
| 10 | 10-people-in-the-way | 2 | status | Watch the Collisions count in the status strip. |

Each named thing (the Sensors setting at `lmRange`, "Search effort", "Wall clearance", "Collisions", the event log's replan lines) must exist on the page with that Try's cfg; checked by running the page, not by reading. — verified by: p5test
Tests
- r28 tles.py: every `look` has a known area; r4–r6; the plot table; ≥ 8 lessons; no two Looks in one lesson share a label; ERR for any failure. — verified by: test
- r29 p5test.py presses every Look Try with its Predict picked and again without: ring within 1 s, gone within 13 s, the area shown at 1440 px, the label misses the map, Run and `#plot`, Show again redraws, Escape clears; ERRORS []. — verified by: test
- r30 smoke.py runs one Look Try at 375, 760 and 1440 px and checks r18 and r20; no scroll from the Look at 375 px. — verified by: test
- r31 Review: no label states or implies which answer is right, a direction of change, or a number, read beside the Try's Predict, Answer, See and Why. — verified by: review
Interfaces: `look: {area, label}` on the Try; `LOOK_MS = 12000`; `#look-live`. UX supplies the ring and label styles (reuse `.sm-out1/2` and `.showme-label` tokens), the inline line and `linklike` style. CHANGELOG line: "In the first lessons, a ring now shows where to look when an experiment starts, with Show again to bring it back."
