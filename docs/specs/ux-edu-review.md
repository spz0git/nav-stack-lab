# UI/UX and educational review of Nav Stack Lab
Status: spec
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
