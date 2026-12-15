# Check: UI/UX and educational review (ux-edu-review)
Build branch and commit: org/ux-edu-review @ bcef868
QA branch: qa/ux-edu-review

Scenarios and criteria were fixed before running; they are in `tests/qa_uxedu.py` (browser: s2 to s6, s8), `tests/node/qa_uxedu.test.mjs` (build, wording, interfaces), `tests/qa_ux.py` (UX numbers), `tests/qa_cases_dr.json` and `tests/qa_cases_bias.json` (re-measures). `./build.sh` on the branch leaves `dist/` byte-identical to the commit.

| Statement | Result | Evidence |
|---|---|---|
| s1 | pass | Read `docs/assessment-2026-12-14.md`: layout as the 2026-10-25 review (date, scope, method, verdict, verified, findings by area, not checked); U1-U13, L1-L8, A1-A8 all present, each with evidence, severity and one status; the 8 screenshots are tracked in git (`git ls-files` = 8) and each is linked by path. Spot-reproduced: 34 first-screen controls, 29 under 44 px at 375 px both themes, page height 1166 (`qa_ux.py`). |
| s2 | pass | `qa_uxedu.py`: pick (5 changes, last stored): aria-pressed on last only, no ok/no, see closed AND hidden, exact "Picked: ... Press Run experiment 1; ..." text, nudge/aria-label/title removed, `pred` and `pre` stored; no pick: button nudged and still runs; reload before run restores it. Sweep over all 239 Predicts in the DOM: pick before run leaves none marked, see hidden, picked line, button plain; every pick in `pre`. |
| s3 | pass | `qa_uxedu.py`: right pick -> "You predicted right: ...", wrong -> `You predicted "..." The measurement says: ...`, ok on answer and no on pick only, see unhidden and open (height > 10 px); no pick -> "You ran this without a pick. ..."; late pick -> verdict plus "This pick came after the run and does not count towards the lesson.", `pred` set, `pre` not set; reload keeps each state. 12-lesson sweep across groups (wrong then right). |
| s4 | pass | 66 lessons; 0 files with `## Check yourself`; Learn DOM has 0 `.selfcheck`, 0 number inputs, no "Check yourself" text; no lesson data mentions it; the build refuses three spellings of the heading and the error names the file (`qa_uxedu.test.mjs`). Strip steps are `Experiment n` only. |
| s5 | pass | 8 stored-state fixtures (all run + picks first -> done; one pick missing -> part; one run missing -> part; `done` flag -> done; duplicate/out-of-range `tried` indexes do not fake completion; predict-free lesson done when run). UI: run without pick stays `part`, strip and tooltip name experiment 1 in the specified words; after Reset, pick-then-run on all experiments -> `done`; a later pick leaves it done; list dot and tooltip `Done: 3 of 3 experiments run, 3 of 3 predictions made first`. |
| s6 | pass | Old state (no `v`, all run, `check`) -> done, `v` 2, `pre` only for the stored pick, persisted, survives a later pick and a reload. Old states without the check or with a run missing -> part. Whole catalogue of 66 lessons migrates exactly (check-passed groups done, others part). Reset clears `tried`, `pred`, `pre`, `done` for the lesson. Six hostile stored values (null, array, string, wrong types, bad JSON) load with no page error. |
| s7 | pass | Wording present at every named place (glossary:40, ch2:130, intro/04 lines 6/11/21, loc/01:18, loc/02:21); no 2σ sentence in any lesson keeps a bare "95 %"; `git diff main -- src/ui/plot.js` empty and `step.js` differs only by `100` -> `NEES_WIN` (`qa_uxedu.test.mjs`). Intro/04's first Predict keeps `Answer` and option count; only its option 2 text was reworded as the spec says. |
| s8 | pass | Page, one synchronous step: Health Consistency flag at 7.79 no, 7.8 no, 7.81 yes, 7.9 yes, 3.0 no. Status strip row and Health agree at 12, 9 (flag) and 2 (no flag). 60 old samples of 20 outside the window do not flag; 20 fresh 40s among 80 threes (mean 10.4) flag. `neesMean` leaves its input alone and uses only the last 100. Builders' `nees.test.mjs` covers the replay frame without `neesM` (read: it shows r23). |
| s9 | could not check | Rerun with the repo's measurers on this branch: intro/02:16, 17, 33 (seeds 7 2 3 4 5: first-2-min peaks 5.48 3.38 4.15 5.14 6.76; ten-minute 15.54 10.43 13.14 11.69 10.47; calibrated 2.57 2.86 2.94 4.12 3.70, smaller than with bias at all five); intro/03:16, 31; intro/04:16/17/33/34/48 (inside 0.95 0.95 0.93 0.97 0.97; bias x3 0.71 0.74 0.59 0.54 0.67; seconds above 7.8: 5 11 8 29 31; DR 0.98 0.93 1.00 1.00 0.78); intro/06:31 (identical at all seeds); intro/08:31 legs; intro/10:16 (yields 4 6 5 5 8, one contact each); saf/04:52 (Localize red 40.5 46.5 37.5 40.5 s at seeds 7 2 3 4 5 with no earlier loc line at seed 7). All held. Not rerun: intro/05:32, intro/07:33, saf/03 rows and the ch8 table rows, so the statement as written ("every corrected sentence") is not fully shown. Needs: the same measurers on those rows. |
| s10 | pass | intro/02:16 says "left running, the error keeps wandering after about two minutes" with the ten-minute figure; reproduced 15.54 m at seed 7 (text 15.5). intro/09:5 says "a frequent reason", not "the most common reason" (`qa_uxedu.test.mjs`). |
| s11 | pass | Review has first-screen, 768, focus, phone/3D/Train/Safety tables and the findings table with status per finding. Reproduced: 375 px first screen 34 controls / 29 under 44 px in light and dark, no horizontal overflow at 375/768/1440 in light and dark in Sim and Learn, palette: focus enters it and Escape returns to Run (`qa_ux.py`). Not all numbers (768 region sizes, Train/Safety counts, text under 11 px) were reproduced. |
| s12 | pass | `./build.sh` -> BUILD_OK v89, `dist/` unchanged by the rebuild. `python3 tests/run_all.py --changed` (which selects all 13 scripts because `src/worker/main.js` changed): PASS smoke 84 s, test 16 s, p5test 213 s, tles 33 s, chtest 210 s, dyntest 26 s, extest 11 s, trtest 16 s, lvtest 18 s, sntest 15 s, saftest 39 s, uitest 445 s, v3test 168 s; ERRORS / ERR / FAILS lines empty. Node: `npm test` equivalent has 3 failures in `tracker.test.mjs`, identical on `main` (see Findings). |

## Built but not asked for
- Learn list tooltip for a started lesson also appends "; no pick before the run: experiment N" (the spec gives only the Done wording); harmless, serves r14.
- `LEARN.v`, `learnMigrate` run inside `lessonState` (as the spec says); no extra feature found.

## Findings
- The Health message says "mean of the last 0 s" when fewer than about 3 samples exist (`Math.round(n * 0.2)`); r24 says `<n> s`. With 2 samples: `overconfident: NEES 30.0, mean of the last 0 s`. Minor wording (flagged only in the first seconds of a run).
- At 7.81 the message and the strip row print "7.8" while flagged "above 7.8" (one-decimal rounding). Cosmetic.
- Tests: `node --test tests/node/*.test.mjs` has 3 failures in `tracker.test.mjs` ("L5 people tracker ... as measured"); they fail identically on `main`, so they are not caused by this branch, and `npm test` is not part of the stated s12 gate.
- `docs/lessons/ctl/15-running-out-of-grip.md` still says "the most common reason for running out of grip"; outside s10 (lesson 9 only), recorded in case the same correction was meant there.
- Node headless run of the "bias x3" case with my own harness gave different seconds above 7.8 (0 0 34 7.6 15.4) from the page's (5 11 8 29 31, as the lesson says); the page is what the lesson shows, and my harness differs in setup, so this is not a product claim; recorded as unexplained.

## Not covered
- Everything is the simulator or the built page in headless Chromium; no real phone, touch input or screen reader. Dark mode was checked only for overflow and control counts, not visually.
- Visual quality of the review's screenshots, contrast on gradients and plots, 768 px region sizes, Train and Safety control counts.
- Requirement r11 (`lessonMinutes` ignores check text) was shown only by the absence of any check text in lesson data.
- r27: saf/03 not re-measured by me; saf/04 was.
- Real-time behaviour and the other twelve tests of the repo beyond the gate below.

## How to rerun
```
cd <repo>; ./build.sh; git status --short dist        # empty: dist matches src
source /Users/sz/Repos/nav-stack-lab/.venv/bin/activate
cd tests
python3 qa_uxedu.py            # FAILS must be []
python3 qa_ux.py               # FAILS must be []
cd ..; node --test tests/node/qa_uxedu.test.mjs tests/node/nees.test.mjs
cd tests; python3 measure_loc.py @qa_cases_dr.json   # intro/02 peaks (seeds 7 2 3 4 5, 600 s, every 1)
python3 measure_loc.py @qa_cases_bias.json           # intro/04:34 seconds above 7.8 (rows with nees > 7.8)
python3 measure_loc.py @why_cases/loc.json; python3 measure_plan.py @why_cases/plan.json; python3 measure_per.py @why_cases/per.json; python3 measure_dyn.py @why_cases/dyn.json
node measure_saf.mjs "$(cat qa_saf04_cases.json)"       # cases built from docs/lessons/saf/04 tries 4 and 5, seeds 7 2 3 4 5, 200 s
cd ..; python3 tests/run_all.py --changed            # the gate
```

## Verdict (2026-12-15)
11 of 12 statements pass; none fails; s9 could not be checked in full (see the table).

The owner's answer to "did it deliver the value": partly. In the owner's words: "The value is a bit underwhelming for how long it took. I was expecting feedback on the UI/UX design as well and not just the way the user interacts with the experiments."
What that points at (chief): the review's UI/UX part measures (sizes, overflow, focus, contrast at three widths) and does not judge the design: hierarchy, layout, density, navigation, wording, look. The fixes built were all in the lessons' interaction and text.

Totals: the owner's time 26 min active (11 h 52 min elapsed), over 9 replies, to the verdict. Sub-agents: about 1.6 M tokens over 13 reports, as they reported them.

Open calls:
- C19: an old lesson stays done only if its removed question had been answered.
- `CLAUDE.md` still describes `## Check yourself` in the lesson format; the build now refuses that heading.
- `docs/lessons/ctl/15-running-out-of-grip.md` still says "the most common reason"; only lesson 9 was in scope (s10).
- The Health message can read "mean of the last 0 s" in a run's first seconds, and prints "7.8" at a mean of 7.81 while flagging "above 7.8".
- s9: intro/05, intro/07, saf/03 and the chapter 8 table were not rerun by QA.
- `tests/node/tracker.test.mjs` fails 3 tests on this machine on `main` as well; cause not found.
- A preview artifact exists: "Nav Stack Lab — preview: ux-edu-review".

Not done in this run, by the rules of the run: merge, version, release.
