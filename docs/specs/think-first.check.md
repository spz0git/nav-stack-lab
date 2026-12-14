# Check: think-first (round 4)
Build branch and commit: org/think-first @ 15838e0 (`./build.sh` BUILD_OK v86). QA branch: qa/think-first-r4 (from qa/think-first-r3, org/think-first merged).

Scenarios: `tests/qa_think_first.py` (rounds 1-2, sections A to F and T; none dropped) and `tests/qa_why_seeds.py`; new this round `tests/qa_think_first_r3.py` (G s18, H s19, T s20, U s21, K/L/L2/L3/BG s22). Pass and fail criteria are in the scripts (each `rec(...)` line states the criterion and prints the measured value).
Criteria of two old scenarios changed because the spec changed under them (not to get a pass): s3 now counts the 23 Tries of lessons intro:0..10 (the new tour lesson intro:11 has no Why by design, s18 r6); s6 "Start lesson 1" now opens "Find your way around" (s18 r1); s7 "Continue with lesson 2/3" counts the tour as path lesson 1 (and a new scenario for the tour done); with storage blocked the tour starts and hides the hint, so the scenario presses Esc first (s20 r15/r16).

## Results

| Statement | Result | Evidence |
|---|---|---|
| s1 | pass | qa_think_first A: 239 Tries with Predict: button after `.pred-opts`, "Run experiment n", `nudge`, opacity 0.55, aria-label and title exact; 8 without unchanged. (163 old checks, 0 failed.) p5test ERRORS []. |
| s2 | pass | A: pick -> same node, opacity 1; reload keeps; lesson Reset and Reset all bring the nudge back. |
| s3 | pass | A: lessons intro:0..10: 23 Tries, each 3 causes, one answer, word limits, no all/none; none outside Foundations. Review items r3/r4 not run. |
| s4 | could not check | qa_why_seeds.py (seeds 7,2,3,4,5; ERRS []): numbers behind the reasons are measured at all 5 seeds; that each right cause is visible on the page without a script is a review item no run shows. |
| s5 | pass | A: why absent until pressed, wrong/right texts exact, stored `intro:0:0`, survives reload, Reset clears; corrupt stored states boot. A pick stored for intro:0:0 is still on "The loop" and none on the tour lesson (s18 r2 scenario). |
| s6 | pass | B (11 checks): "Start lesson 1" opens the tour lesson (`#lesson=intro:12`), hides hint, stores `nav-stack-lab.firstrun=1`; Got it / Run hide; storage blocked: the tour hides the hint, Esc restores it, Got it hides now, hint returns next visit. |
| s7 | pass | B: 3 sentences + button; "Start with lesson 1"; with intro:0 done "Continue with lesson 3" opens "Where am I?" (the tour is path lesson 1 and a learner past it resumes after it); with the tour lesson done "Continue with lesson 2" opens "The loop". |
| s8 | pass | B: health lights hidden at 375/760 in Basic with no lesson, shown at 761+, with a lesson, in Advanced; light and dark. |
| s9 | pass | C: Edit map menu, Goal/Select buttons, keys, focus return, Advanced unchanged. |
| s10 | pass | C: 4 estimators + the selected one pressed; Advanced 7. |
| s11 | pass | C hash links; p5test ERRORS [] (all Tries from Basic). |
| s12 | pass | C: 12 combinations at 375/760/1440, light/dark; tab order, focus ring; smoke ERRORS []. |
| s13 | pass | B: 13 checks, four widths, light/dark. |
| s14 | pass | B: `#tg-adv` "Full simulator" at 375 and 1440, hint button, back to Basic. |
| s15 | pass | D (39 checks) at 375/760, light/dark: map top 0..8 px, Back to experiment n, focus kept. |
| s16 | pass | E and T: 16 checks; draw cost 0.005 to 0.016 ms per frame. |
| s17 | fail | `python3 tests/v3test.py`, alone, three runs on this branch (full pass-through, rerun alone, rerun alone): FAILS ["s16 r4: the robot's map rebuilt on a 48 x 32 m warehouse (the true map, 28 blocks): median 2.00-2.10 ms, worst 15.30 and 19.20 ms of 20 (at most 8)"]; every other v3test check ok. The same check also fails on main (782edb5, clean worktree, alone): median 2.00 ms, worst 8.70 ms (at most 8). Median is far under the limit; the worst case is a spike, on main smaller than on this branch (8.7 vs 15-19 ms, one run each on main). Not shown to come from this branch, but it is not shown not to either. |
| s18 | pass | G (qa_think_first_r3.py, 0 failed): 8 Show me in spec order then Take the tour, keyboard at 375/760/1440 light and 1440 dark, state unchanged, Esc, ids unchanged; `tles.py` `TOUR minutes 4 min` (3 to 4) and the new sentences-per-step check (1 to 3 each) ERR []. Both round-3 defects (4 sentences in step 2; 5 min) are fixed. |
| s19 | pass | H at 375/760/1440 x light/dark (6 runs, 6 groups each): heading 24 px vs title 16 px (1.5x), weight >= 700, colour = `--sys`, left bar, "n of m done" on the heading's line, `.note` right under, no overflow, contrast >= 4.5; the count follows progress ("1 of 12 done" with the tour lesson done). |
| s20 | pass | T (r4): bar size at step 8 now within limits at 375/760/1440, light and dark (`r8/r9/r10 ... problems []`, 6 runs); all other r3 checks pass again; r21/s21 r1 now checked in the floating label (criterion follows spec amendment C45; see top note). |
| s21 | pass | U (r4): step-8 buttons, keys, announcement, View > Help items; r6 without storage (setItem throws, and localStorage getter throws): note in the label, live, closes without writing, starts again. Criterion moved from bar to label per C45. |
| s22 | pass | L2 (r4): with the dock folded (strip, `#plot` 0 x 0) the plots Look draws no ring and the line carries the dock text; K, L, L3, BG all pass; p5test ERRORS []. Round-3 defect fixed. |

Counts: pass 20 (s1 to s3, s5 to s16, s18 to s22), fail 1 (s17, also fails on main), could not check 1 (s4).
Round 4 note: two scenario criteria changed because the spec changed under them (C45 moved step 8's question and the no-storage note from the bar to the floating label): qa_think_first_r3.py lines for s20 r21/s21 r1 and s21 r6 now read the label. Nothing else changed; no scenario dropped.

## Repo scripts (each run alone, nothing else running)
| Script | Result |
|---|---|
| tles.py | pass: ERR [] (TOUR 4 min) |
| p5test.py | pass: ERRORS [] |
| smoke.py | pass: ERRORS [] |
| uitest.py | pass: FAILS [], ERRORS [] |
| v3test.py | fail (s17 above), reproduced alone twice more; same check fails on main 782edb5 in a clean worktree (worst 8.70 ms vs limit 8) |

My scenarios this round: qa_think_first.py A-E 161 checks 0 failed, F 2 checks 0 failed, qa_why_seeds.py ERRS [], qa_think_first_r3.py 101 checks 3 failed before the criterion update (all three the C45 move above), 0 failed after rerunning T and U; G, H, K, L, L2, L3, BG passed in the full run.
Early in the round two copies of my scenario runner overlapped by my mistake; I killed them and reran qa_think_first_r3.py alone; the numbers above come from clean runs (qa_think_first A-E/F and why-seeds ran during the overlap, 0 failed, and are not timing-sensitive).

## Built but not asked for
- Nothing found that serves no statement. Opening a lesson or pressing a Try closes the tour as Skip; the spec is silent on it.
- Seven Tries (loc:4:0,1 and loc:7:1..5) select a Basic-hidden estimator (covered by s10 r2).

## Not covered
- s4: that each right cause is visible on the page without a script is a review item no run shows. s3 r3/r4, s18 r3 wording quality, s22 r31, s20 r17: review items, no run.
- s16/s17 3D look: pixel checks only by v3test; no 3D screenshots read.
- s22 r25 reduced motion not run; s22 r29/r30 are the builders' tests.
- Real phone, Safari/Firefox, the published artifact's sandboxed iframe: only simulated no-storage was run.
- `npm test` and the rest of run_all.py not rerun this round (this round changed no src/core; round 3 showed the 3 npm failures also on main).

## How to rerun
```
git checkout qa/think-first-r4 && ./build.sh && cd tests && source ../.venv/bin/activate
python3 qa_think_first.py; python3 qa_think_first.py F; python3 qa_why_seeds.py; python3 qa_think_first_r3.py
python3 tles.py; python3 p5test.py; python3 smoke.py; python3 v3test.py; python3 uitest.py   # one at a time
```

## Verdict (owner, 2026-12-14)
- Result on org/think-first 15838e0 (QA round 4, qa/think-first-r4 6b66679): 20 of 22 pass; s17 fails (v3test s16 r4: worst map rebuild 15–19 ms against 8 ms on the 48 × 32 m warehouse; also fails on main at 8.70 ms on the same machine); s4 could not check (review item; the numbers hold at seeds 7, 2, 3, 4, 5).
- Did it deliver the value: **yes** (owner).
- Owner's time: 34 min active (24 h 58 min elapsed), over 14 replies, counted to the first verdict; the clock was not running for the rounds after C36.
- Open calls: merging main into this branch (the 3D view then about 600 bytes over its 98 KB limit: trim or about 99 KB); the tour lesson at 4 min against "about 3" (C45); Looks of lessons 3, 6 and 7 moved to the map, and on a phone most Looks show only as the card line; C26 lesson prose overstatements; the s15 flake (a chapter Try at 375 px leaves the stage at −1.8 px, now and then); the chapter back button's wording; the hint's four rows at 375 px, Edit map icon-only on desktop, an "Estimator" palette search opening the full simulator; the second robot look pass, not taken; later runs: the live-tweak lesson (C5, C7, C8, C10–C13), map-content Looks (C41 b), cause made visible (C24).
- Built but not asked for: opening a lesson or pressing a Try closes the tour as Skip; test hooks `robotShape` and `mapCtx` on `window.__nav`.
- Outside this run: three L5 people-tracker tests in `npm test` fail the same on main.
- Branches: org/think-first, qa/think-first-r4. Left for the owner: review, merge, release.
