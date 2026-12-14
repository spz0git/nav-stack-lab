# UI/UX and educational review of Nav Stack Lab
Status: build
Org: nav-learning

## Purpose
Find what stops a first-time learner, on desktop or phone, from understanding why each simulated result came out as it did, write it down, and fix what is false or small.

## Customer value
For a learner working through the lessons: a Predict is a real commitment (the page no longer gives the answer before the run), lessons end without a type-a-number question, and what the lessons say about the filter's band, the overconfidence flag and results at other seeds is true of the simulator. For the owner: one dated review that lists every finding with its evidence and says what was fixed, what is its own run and what was left by choice.

## Spec
- s1 [learning, ux, autonomy] `docs/assessment-2026-12-14.md` must list every finding of the three areas with evidence, severity and one status: fixed here, own run, or left by the owner's call. — verified by: review
- s2 [learning] Picking a Predict option must show no right or wrong mark and must not open "What you will see" until that experiment's button has been pressed. — verified by: test
- s3 [learning] After an experiment's button is pressed, its Predict must show the verdict for the stored pick and open "What you will see". — verified by: test
- s4 [learning] None of the 66 lessons may show a type-a-number question, and the completion checklist must have no "Check yourself" step. — verified by: test
- s5 [learning] A lesson must be complete exactly when every experiment has been run and every experiment with a Predict had a pick stored before its run. — verified by: test
- s6 [learning] A lesson stored as done before this change must still show as done after it. — verified by: test
- s7 [autonomy] Lesson and chapter text must state the 2σ band's coverage as "at least 95 %"; the band as drawn must not change. — verified by: review
- s8 [autonomy] The status strip and the Health light must flag "overconfident" by one test: mean NEES of the last 100 samples (20 s) above 7.8. — verified by: test
- s9 [autonomy] Every corrected seed-dependent sentence must hold at seeds 7, 2, 3, 4 and 5, with the measured numbers recorded in `docs/specs/ux-edu-review.measure.txt`. — verified by: the acceptance check
- s10 [autonomy] Foundations lesson 2 must say the dead-reckoning error keeps wandering after about two minutes; lesson 9 must say "a frequent reason", not "the most common reason". — verified by: review
- s11 [ux] The review must record measurements at 375, 768 and 1440 px, light and dark, and cover the 3D view's controls, Train, Safety, What's new and the palette. — verified by: review
- s12 [learning, autonomy] The build and the scoped gate (`python3 tests/run_all.py --changed`) must pass on the branch with ERRORS, ERR and FAILS empty. — verified by: test

## Assumptions
Everything measured is the simulator (headless core or the built page in headless Chromium); nothing is real hardware or recorded data.
The leads' first takes (this run, 2026-12-14) are the findings the review starts from.
No version bump, release commit or publish in this run; `CHANGELOG.md` gets entries under `## Unreleased`, and the rebuilt `dist/` is committed with each source change.

## Out of scope
"Why" questions for the five later groups (C3: its own run).
The live-tweak lesson (C11).
Phone tap targets and the completion checklist's layout (C7).
A tablet breakpoint (C10).
Redrawing the 2σ band (C5).
Predict option order and length, Think about, Start here, a bridge after the first pass: recorded in the review only.

## Requirements by area
### Learning
**s2**
- r1 Before an experiment's button is pressed, a pick must set `aria-pressed="true"` on that option and add neither `ok` nor `no` to any option. — verified by: test
- r2 Before the run, a pick must leave that experiment's `<details class="see">` closed and set `.pred-res` to the "picked" text below. — verified by: test
- r3 A pick before the run must remove `nudge`, `aria-label` and `title` from the Run button; with no pick the button keeps them and still runs. — verified by: test
- r4 Before the run the pick must be changeable any number of times; the last one is stored. — verified by: test
- r38 For an experiment with a Predict that has not been run, its `<details class="see">` must have the `hidden` attribute; the run must remove it, and a reload must restore the state the stored values give. — verified by: test

**s3**
- r5 Once `LEARN.tried[id]` holds j, the Predict must mark `ok` on the answer and `no` on a different stored pick, show the verdict text and open "What you will see". — verified by: test
- r6 A run without a pick must show "You ran this without a pick." with the measurement, and open "What you will see". — verified by: test
- r7 A pick made after the run must show its verdict at once, be stored in `LEARN.pred`, and must not set `LEARN.pre`. — verified by: test
- r8 After a reload each Predict must show the state its stored values give (rows of the state table). — verified by: test

**s4**
- r9 No `## Check yourself` section may remain in the 66 files of `docs/lessons/*/*.md`, and the build must fail, naming the file, if one is present. — verified by: test
- r10 An open lesson must contain no `.selfcheck` element and no number input, and its completion strip no "Check yourself" step. — verified by: test
- r11 `lessonMinutes` must not count check text. — verified by: test

**s5**
- r12 `lessonState(id).st` must be `'done'` exactly when `LEARN.done[id]` is set, or every try j is in `LEARN.tried[id]` and every try with a Predict has `LEARN.pre[id+':'+j]`. — verified by: test
- r13 A lesson with a run that had no pick before it must stay `'part'`; after Reset of that lesson it must be completable. — verified by: test
- r14 The completion strip and the list tooltip must name each experiment that was run without a counted pick, in the words below. — verified by: test

**s6**
- r15 Stored state that met the old rule (all tries run, and no check or `LEARN.check[id]`) must load as `'done'`, and a later pick must not unset it. — verified by: test
- r16 Reset of a lesson, or of all progress, must clear that lesson's `done`, `pre`, `pred` and `tried`. — verified by: test

**s12**
- r17 After the test changes below, `python3 tests/run_all.py --changed` on `org/ux-edu-review` must end with ERRORS, ERR and FAILS empty. — verified by: test

Details for the builder:
- Files: `src/ui/learn.js` (`predPick` at 476, `predResText` just above it, the strip near 202, the check block near 407–411, `selfCheck` and `SC_NEAR` near 500–535 with their wiring: remove); `src/ui/path.js` (`lessonState` 19–28, tooltip 35, `learnReset` near 46–53, load loop near 7–14, minutes near 137); `tools/lessons.mjs` (format note line 32, the parser near 260–274: a `## Check yourself` section becomes a build error); the 66 lesson files (delete the section).
- Words. Pick, before the run: `Picked: "<option>". Press Run experiment <n>; the answer comes after the run.` Verdict, right: `You predicted right: <option>.` Wrong: `You predicted "<option>". The measurement says: <right option>.` No pick: `You ran this without a pick. The measurement says: <right option>.` Pick after the run: the right or wrong verdict plus ` This pick came after the run and does not count towards the lesson.`
- Strip step per experiment: `✓ Experiment <n>`; `○ Experiment <n>` (title "Not run yet"); `○ Experiment <n>: run, but no pick before it` (title "Pick an answer first, then run. Reset the lesson to redo it."). The strip's layout, the Reset button's place and the Run button's `NUDGE_TITLE` do not change (C7).
- Tooltip (`path.js:35`): `Done: <t> of <n> experiments run, <p> of <q> predictions made first`.
- State: new `LEARN.pre` (`{"g:i:j": true}`), set in `predPick` only when j is not yet in `LEARN.tried[id]`; `LEARN.pred` keeps the latest pick. New `LEARN.done` (`{id: 1}`) and `LEARN.v = 2`. Migration on the first `lessonState` call after load when `LEARN.v !== 2` (the lessons must be loaded): for each lesson that met the old rule set `LEARN.done[id]`; for each tried j with a stored `pred` set `pre`. `LEARN.check` is read by the migration only and never written again.
- An experiment with no Predict counts when run.
- State table: no pick, not run: button dimmed, no verdict, does not count. Pick, not run: button normal, "picked" line, not yet. Pick, then run: verdict and "What you will see" open, counts. Run, no pick: "ran without a pick", does not count. Pick after run: verdict plus the note, does not count. Reload: as stored.
- Tests: `tests/tles.py` 43–52 and 126–132 (drop the check scenarios; add `PICK no mark`, `RUN verdict`, `NOCHECK`; the old-state fixture near line 120 stays and must give `done`); `tests/p5test.py` 84–125 (add `pre-run pick: no ok/no, see closed`, `pick after run does not set pre`; `reset` also expects `pre` and `done` empty); `tests/uitest.py` near 1093 (see how it sets done; add `s5 done needs picks before runs` and `s6 legacy done`); a Node test that the build rejects `## Check yourself`.
- Add `CHANGELOG.md` entries under `## Unreleased`, written for a learner.

### Autonomy
**s7**
- r18 `src/analysis/glossary.js:40`, `docs/notes/ch2-localization.md:130`, `docs/lessons/intro/04-*.md` (lines 6, 11, 21), `docs/lessons/loc/01-*.md:18` and `docs/lessons/loc/02-*.md:21` must state the band's coverage as "at least 95 %" in the words below. — verified by: review
- r19 `src/ui/plot.js` and the `sp` line of `src/core/step.js` must be unchanged against `main`. — verified by: review
- r20 Foundations lesson 4's first Predict must keep its option order and `Answer: 1`. — verified by: test

**s8**
- r21 One function `neesMean(a)` in `src/core/localization.js` must return the mean of the last `NEES_WIN = 100` samples of `a` (20 s at one sample per 0.2 s), or of those present when fewer, or `null` when empty. — verified by: test
- r22 The status strip, the Runs record and the Health "Consistency" check must all use `neesMean` and flag above `NEES_FLAG = 7.8`. — verified by: test
- r23 A replay frame must carry `sig.neesM`, and Health in replay must use it; a frame without it must give no Consistency flag, never the single last sample. — verified by: test
- r24 The Health message must read `overconfident: NEES <x.x>, mean of the last <n> s (flag above 7.8; 3 is consistent)`. — verified by: test

**s9**
- r25 Each sentence under "C8" below must hold at seeds 7, 2, 3, 4 and 5; where the measured numbers differ from the proposed words, the words follow the numbers. — verified by: the acceptance check
- r26 `docs/specs/ux-edu-review.measure.txt` must hold, for each corrected sentence, file:line, the command, the seeds, the raw numbers and "holds yes/no". — verified by: review
- r27 The experiments of `docs/lessons/saf/03-*.md` and `saf/04-*.md` that mention the Localize light must be re-measured with `tests/measure_saf.mjs` after r22; a sentence or Predict answer that no longer holds must be corrected and recorded as in r26. — verified by: the acceptance check

**s10**
- r28 `docs/lessons/intro/02-*.md` must say that, left running, the error keeps wandering after about two minutes, with the measured ten-minute figure. — verified by: review
- r29 `docs/lessons/intro/09-*.md:5` must say "a frequent reason" and not "the most common reason". — verified by: review

**s12**
- r30 `python3 tests/run_all.py --changed` must pass with the autonomy changes merged, including `chtest.py`, `sntest.py` and `saftest.py`. — verified by: test

Details for the builder:
- Units and clock: the tick is 0.05 s; NEES is sampled when `S.tick % 4 === 1` (every 0.2 s); `S.nees` holds at most 100 samples (`src/core/step.js:50–52`). NEES is dimensionless (3 degrees of freedom: x, y in the world frame, heading). Simulation only.
- C6 callers: `src/ui/status.js:82,101`; `src/core/health.js:36` becomes `f ? sig.neesM : neesMean(S.nees)` and its `slice(-25)` and `> 9` go; `src/core/record.js:50` adds `neesM` beside `nees` (the single sample stays: `src/ui/signals.js` plots it); `src/ui/runs.js:55`. Constants in `src/core/constants.js`. `core/` touches no DOM. Consistency stays level `warn` (amber); "Lost" (σ above 1 m, red) is not changed.
- C5 words. `ch2:130`: "…stays under it at least 95 % of the time for a consistent filter: 98 % ($1-e^{-4}$) when the two coordinates are equally uncertain, falling towards 95 % as one axis dominates." Same paragraph: "95 % of samples fall below 7.81" gains "(a single sample; the flag uses the 20 s mean)"; "A steady reading of 5 is therefore already significant…" becomes "The samples are correlated, so a healthy filter's mean wanders between about 2.5 and 5; above 7.8 is the flag." `glossary.js:40`: "at least 95 %". `glossary.js:106`: "well above 3 means overconfident; the lab flags a 20 s mean above 7.8". `intro/04:6`: "at least 19 times out of 20". `intro/04:11`: "A single sample is above 7.8 only 5 % of the time for a consistent filter; the lab flags the 20 s mean." `intro/04:21` option: "Now and then, at most about one moment in twenty". `loc/01:18`: "at least 95 %". `loc/02:21`: "less than one time in twenty, as it should".
- C8 (numbers marked * are to measure first): `intro/02:16` append the ten-minute sentence (seed 7: 13.0 m, seed 2: 9.1 m; seeds 3, 4, 5 *; if they differ much say "several metres"); `intro/02:17` and `:33`, `intro/03:16` and `:31`, `intro/04:17`: the seed label becomes "seeds 7, 2, 3, 4 and 5" with the ranges re-measured *; `intro/04:33`: the NEES range and "the flag may show only briefly" *; `intro/04:34` *; `intro/04:48` gains "(for the first two minutes)"; `intro/05:32` *; `intro/06:31`: "stay in the clear channel for most of each leg but cross the tint on every leg (1.4 to 5.7 m per path)"; `intro/07:33`: the narrow strip holds "on the two long legs (goals 3 and 4)"; `intro/08:31` and `:46`: measure cross-track error per leg, then reword *; `intro/10:16`: yields and contacts over the five seeds *.
- Measuring, from `tests/` after `./build.sh`, the repo's `.venv` active: `python3 measure_loc.py @why_cases/loc.json` (add a 600 s dead-reckoning case with `every:1`; a coarser `every` under-reads peaks), `measure_plan.py @why_cases/plan.json`, `measure_dyn.py @why_cases/dyn.json`, `measure_per.py @why_cases/per.json`, `node measure_saf.mjs`. The measure file follows `docs/specs/think-first.measure.txt`, then one table row per sentence.
- Tests: new `tests/node/nees.test.mjs` (mean over 1, 99, 100 and 101 samples; flag at 7.8 and just above); a `uitest.py` case "replay Health uses neesM" including a frame without it.
- Do not edit inside any `## Check yourself` section: learning deletes them. Do not commit `dist/` on the area branch.
- Add `CHANGELOG.md` entries under `## Unreleased`.

### UX
**s11**
- r31 The review's UX section must hold one table of first-screen measurements (visible controls, controls under 44 px, page width against viewport, page height) at 375, 768 and 1440 px, light and dark. — verified by: review
- r32 It must record 768 px as measured: the 761 px+ rules in one stacked column, each region's size, and what lies below a 1024 px fold. — verified by: review
- r33 It must give, for the level menu, palette, What's new, Layers and the map key, where focus goes on open and returns on Escape, at 375 and 1440 px, light and dark. — verified by: review
- r34 It must record the 3D view's switch, camera segment, note and key, and Tools → Train and Tools → Safety, at 375 and 1440 px, light and dark: control count, controls under 44 px, overflow. — verified by: review
- r35 Each finding must carry a number or a screenshot name, width, theme, severity and one status: fixed here, own run, left by the owner's call (with its C number), or unmeasured. — verified by: review
- r36 Screenshots the review cites must be in `docs/screenshots/assessment-2026-12-14/`, at most 8 files, committed (a `.gitignore` exception as for `docs/screenshots/3d/`), and the review must link each by its path. — verified by: review

**s1**
- r37 `docs/assessment-2026-12-14.md` must follow the layout of `docs/assessment-2026-10-25.md` (date, scope, method, verdict in one paragraph, what was verified, findings by area, what was not checked) and contain every finding listed below for the three areas. — verified by: review

Details for the builder:
- The UX builder writes the whole review file; it changes nothing in `src/`. Re-run the measurements yourself in headless Chromium on `dist/nav-stack-lab.html` (as `tests/_browser.py` does; the repo's `.venv`); the leads' numbers below are the starting list, and a number you cannot reproduce is reported as such.
- UX findings: (1) 768 px is the desktop rules in one column, map and lesson text never on screen together, status: own run, pinning unmeasured; (2) 29 of 34 first-screen controls under 44 px at 375 px, both themes, left by C7; (3) the lesson opens with the completion strip (11 items in lesson 1), left by C7; (4) on the phone the level menu is below Telemetry, not on the first screen, own run; (5) the phone bottom bar loses Settings in Learn, own run; (6) phone Learn: map about 250 px tall, status chips cut, own run; (7) focus returns to the opener on Escape for palette, What's new, level menu and Layers: working; (8) the 3D view's controls fit at 375 px: working, sizes left by C7; (9) Train and Safety: no overflow, small controls, left by C7; (10) 20 text elements under 11 px at 1440 px, own run; (11) Advanced tab row at 1440 px: "1 Sensors" and "2 Localize" touch, own run. No text under 4.5:1 on flat backgrounds in either theme; gradients and plots unchecked.
- Learning findings: (1) Predict gave the answer before the run, fixed here (s2, s3, C2); (2) the type-a-number questions, removed (s4, C4, C12); (3) completion by pressing, fixed here (s5, C13); (4) "why" questions only in Foundations (23; the five later groups' 224 experiments have none), own run (C3); (5) Predict answers are option 1 in about half and the longest option in 151 of 239, recorded only; (6) Think about opens to its answer with no commit, recorded only; (7) the live-tweak lesson of think-first is not built, own run (C11); (8) Start here hides who the page is for, and Next after the first pass leads straight into a graduate lesson, recorded only.
- Autonomy findings: (1) two overconfidence tests, fixed here (s8, C6); (2) band coverage stated as 95 %, fixed here in text (s7, C5); (3) the closed lap read as bounding dead-reckoning error, fixed here (s10, C8); (4) seed labels and ranges, fixed here (s9, C8); (5) bias ×3 flag may show only briefly, fixed here (s9); (6) windowed-NEES significance assumed independent samples, fixed here (s7); (7) "the most common reason", fixed here (s10, C9); (8) think-first C26's list, fixed here (s9). Not re-measured: ctl 14–18, saf 4–7, per 07–10.

## Interfaces between areas
- Learning owes autonomy: the Predict option order and `Answer:` indexes in `docs/lessons/intro/*.md` unchanged; it deletes only the `## Check yourself` section at each file's end.
- Autonomy owes learning: edits only above those sections, merged into `org/ux-edu-review` before learning deletes them.
- Learning owes UX: at 375 px no empty block before a run (the "picked" line, or the unchanged Predict prompt, fills it) and no empty last row in the strip.
- Learning and autonomy owe UX: nothing at build time; the findings lists above are the review's input.
- `dist/` is committed only by the learning builder, last, on the merged branch.

## Build order
1. In parallel: learning's first slice (s2, s3 in `src/ui/learn.js`, with its tests), autonomy (all), UX (the review).
2. The owner's first look at the slice; autonomy merged.
3. Learning's rest (s4, s5, s6), then the rebuild and the scoped gate (s12).

## For the owner only: cost and time
Leads so far: about 0.6 M sub-agent tokens over seven turns (their reported totals). Expected build: four builder runs (the autonomy one is the largest: five-seed measuring of about a dozen sentences plus two safety lessons) and one or two QA rounds, about 2 to 3 M sub-agent tokens and two to three hours of wall-clock, most of it measuring and browser tests. An expectation, not a limit.
