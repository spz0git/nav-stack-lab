# Check: 3D view of the robot and its world (round 4)
Build branch and commit: org/3d-view at 5440b59
QA branch: qa/3d-view-r4 (qa/3d-view-r3 7445045 + org/3d-view merged). Scenarios: tests/qa3d.py; criteria fixed in its header.
Environment: macOS, headless Chromium (SwiftShader), load average 5-8.5 (not idle). Base: base/3d-view via git archive.

Round 4 changed: spec amended (s2 r1 cap 98,304; s12 r5 C41; s15 and s16 added). Reran qa3d.py unchanged (s1-s14), added s2cap, s15, s16.
Final qa3d.py run: QA_FAILS [s1.g, s2.a, s5.d, s7.b, s11.c, s12.c, s12.g, s13.e, s14.c, s16.b0]; PAGE_ERRORS [].
Not counted (criteria predate an amendment, kept): s1.g, s2.a (81,920 cap, now 98,304; s2.cap passes), s5.d, s7.b, s11.c, s12.c, s12.g (C41), s16.b0 (QA's own pixel test cannot tell a solid shelf from unknown floor: light --obst #cdd2cb vs --unknown #d3d9d1; replaced by s16.b0b).

| Statement | Result | Evidence |
|---|---|---|
| s1 | pass | s1.a-f, h, i pass (s1.i: 3D draws exactly where #map3d has a box) |
| s2 | pass | s2.cap: 96,999 B <= 98,304; build 200 B under exits 1, dist unchanged; s2.b-e pass |
| s3 | pass | s3.a-f pass (snapshot = S, replay frames exact, car box, pick/project) |
| s4 | pass | s4.a-c: identical runs 3D on/off, no writes in v3-*.js, golden unchanged |
| s5 | pass | s5.a-c, s5.e pass (amended r4); s5.d not counted |
| s6 | pass | s6.a-c: hits = scanPts, key wording, 2D-only layers listed |
| s7 | pass | s7.a, c-k pass; s7.b not counted (amended r1) |
| s8 | pass | s8.a-d pass |
| s9 | pass | s9.a-c pass |
| s10 | pass | s10.a-c pass (no WebGL, shader fail, lost context) |
| s11 | pass | s11.a p95 0.2 ms; s11.d-i pass; s11.c not counted (QA's 60 px number) |
| s12 | could not check | s12.a, b, d, e, f pass. Amended r5 (C41) exempts obstacle tops (1.49/1.38:1) and puts the mark on edges and lit sides. Edge tokens 3.33/3.59:1 pass, south side 3.02:1 light; but dark sides read 1.12:1 on the faces the camera saw and no scenario measures drawn edge pixels or the lit side in dark. Needs a scenario written for C41 |
| s13 | fail | s13.e: shelf Predict; first track at 12.55 s, line of sight clears at 12.65 s, all 5 seeds (unchanged since round 1; spec says "past its corner", edge vs centre unsaid) |
| s14 | could not check | acceptance check on the owner's iPhone. Run part passes; s14.c at 1024x768 with chip: key covered by #firstrun (same as round 3) |
| s15 | pass | s15.a 16/16 eyes match QA's own segment test, opacity 0.25 +-0.05; b chase faded west wall 0.25, facing west none; c eye empty; d first draw 0.96, <= 0.30 at 88 ms, back at 100 ms; reduced motion first draw 0.25; e robot pixel [41,115,111] vs [165,169,164] fade off; f p95 0.2 vs 0.2 ms |
| s16 | fail | r4: v3test.py "rebuilt on 48x32 warehouse (true map, 28 blocks): median 2.00 ms, worst 14.10 ms (at most 8)"; the worst is the first (cold) build [14.1, 6.4, 3.2 ...], load average 8.5. My s16.f: 16 builds in 8 s, max 6.5 ms (pass). r1-r3, r5-r7 pass: s16.a floor free/unknown/occupied/mid within 40 of tokens (occupied exactly 40); s16.b blocks = cells with lo>0 (1181 cells, 0 mismatches); s16.b0b side view differs 279 from oracle on 8/8 shelves; s16.c ghost on/off differs at 17 pixels, key line only with Ghost on; s16.d, d-oracle key lines; s16.e replay line only in replay; s16.g identical 120 s |

## Failures
- s16 r4 (not reproduced by me): steps: `tests/v3test.py` part mapping, 48x32 warehouse, 20 builds. Expected each <= 8 ms. Actual first 14.10 ms, rest 1.7-6.4 ms. Saw: builder's test fails once (gate). Suspect: cold first build under load. My s16.f saw no build over 6.5 ms. Rule applied: not called verified.
- s13.e: as above, unchanged.

## Gate
`python3 tests/run_all.py --changed base/3d-view` (whole suite, build.mjs changed), run once: exit 1. smoke, test, p5test, tles, chtest, dyntest, extest, trtest, lvtest, sntest, saftest, uitest PASS; v3test FAIL (the s16 r4 line above only).

## Built but not asked for
Test hooks: __v3.faded, fade, map, mapBlocks, key, xray, pixel, judge. 34+ screenshots in docs/screenshots/3d/ (now also fade and mapping pairs). See-through track rings (C33). Doc edits outside the page.

## Not covered
s16 block height (HEIGHTS.obstacle) and dashed look of outlines not measured (pixels only: ghost on vs off). s15 r3 (edges at full opacity) and s14 are acceptance checks, not run. Real hardware and phone; noisy shared machine (timings read as upper bounds). s12 under C41 (above). npm test not rerun (round 3: 3 tracker failures, same on base).

## How to rerun
```
uv venv .venv; VIRTUAL_ENV=$PWD/.venv uv pip install playwright; ./build.sh
mkdir base && git archive base/3d-view | tar -x -C base
export QA_BASE_DIR=$PWD/base NAV_LAB_CHROMIUM=<chromium headless shell>
cd tests && ../.venv/bin/python qa3d.py            # or: qa3d.py s2cap s15 s16
../.venv/bin/python run_all.py --changed base/3d-view
```

## Verdict (chief, after QA round 4)
- Owner: "Yes, the output looks great! The org did an amazing job and I want to incorporate the changes to the official Nav Stack Lab actually."
- Result: 13 of 16 statements pass. s16 r4's first full build (14.1 ms under load, 8 ms limit) accepted by the owner (C46); s13.e fails only by a criterion that predates C45's wording; s12 (C41) and s14 (owner's iPhone) not checked.
- Owner's time: 36 min active (7 h 33 min elapsed), over 11 replies.
- Open calls: C15 obstacle heights; C26 darker obstacle edges on both maps; C32 the pillar Try's narrow band; C33/C34 see-through track rings; C35–C40 requirements amended after QA; mapping-mode warehouse p95 1.7 of 2.0 ms (unmapped walls tracked as people); 1.3 KB of the 96 KB cap left; no changelog entry yet for s15/s16; the gate fails on the s16 r4 line.
