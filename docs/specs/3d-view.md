# 3D view of the robot and its world
Status: done
Org: nav-3d-view

## Purpose
A good-looking 3D view of the same robot, world and moment the 2D map shows, live and in replay, drawn inside the page on desktop and phone, that changes no simulated number and shows nothing the 2D simulation does not model.

## Customer value
For someone learning or demonstrating navigation in Nav Stack Lab, in a browser, in the claude.ai artifact or on a phone: they can switch the map to 3D and see scale, line of sight and what each sensor covers from the robot's own position, including from the robot's eye, without losing the 2D map as the reference.

## Spec
- s1 [ux] A 2D | 3D switch in the map's view bar must replace the map canvas with the 3D view in the same slot, and only the shown view draws. — verified by: test
- s2 [realtime] The 3D view must be drawn by the page's own WebGL code, with no new runtime dependency, its modules adding at most 98 KB to dist/nav-stack-lab.html (amended from 96 KB, think-first C33; earlier from 80 KB, C44). — verified by: test
- s3 [sim] The 3D view must show the same world, robot, people (moving cars included) and moment as the 2D map, live and in replay (recorded 10 Hz frames, no smoothing), after level change, paint, erase, and on generated levels up to 48 × 32 m. — verified by: test
- s4 [sim] A run's numbers must be identical with the 3D view on and off. — verified by: test
- s5 [sim] Heights must live in one table in the core that the 3D view reads; the view must state that the simulation is 2D and the lidar one flat slice. — verified by: test
- s6 [sim, explainer] The 3D view must draw walls, robot, people, beacons, the lidar slice and hits at the lidar height (hits from the estimate), and flat on the floor sonar, radar, goals, plan, estimated pose, trails, tracks and predictions; any other shown layer is keyed "in 2D only". — verified by: test
- s7 [ux] Three cameras (orbit, chase, robot's eye) must work by mouse, touch and keyboard. — verified by: test
- s8 [ux] Select and Goal must work in 3D; any other tool must switch back to 2D with that tool active. — verified by: test
- s9 [ux] The hash must carry 3D and the camera mode when it holds a setup; otherwise the browser's remembered choice decides; the first open is 2D. — verified by: test
- s10 [ux, realtime] Without WebGL the page must stay on 2D and say why; on a lost context the view must say so and offer to restore it. — verified by: test
- s11 [realtime] The 3D draw must take at most 2 ms of JavaScript per frame at the 95th percentile in headless desktop Chromium, lowering resolution then rate to 30 Hz when frames run late, and saying so. — verified by: test
- s12 [ux] The 3D view must use the map's colours in light and dark, with one key light, contact shadows and anti-aliasing, and a key for every mark. — verified by: test
- s13 [explainer] A lesson's Try must be able to open the 3D view and its camera; one new lesson must teach what the robot sees (one slice; occlusion working, then failing). — verified by: test
- s14 [realtime, ux] The 3D view must work at 375, 760 and 1440 px, in the page opened as a file, in a sandboxed iframe, on GitHub Pages and in the claude.ai artifact on the owner's phone (iPhone, Chrome for iOS, which runs WebKit). — verified by: the acceptance check
- s15 [realtime] Any wall or obstacle between the camera and the robot must be drawn about 25 % opaque, in every camera, while every other wall stays solid. — verified by: test
- s16 [realtime, sim] In mapping mode the 3D view must show the robot's own map as the 2D map does: its floor, its mapped walls as blocks, the true walls only as Ghost outlines. — verified by: test

## Requirements by area
### Sim
**s3**
- r1 Each 3D draw's snapshot must equal exactly the state it drew from: robot (x, y, θ), est, every person's (x, y), t and tick; S live or frameView(f) in replay. — verified by: test (uitest.py)
- r2 In replay, the snapshot's t must equal the t of a recorded frame in REC.frames exactly, never a time between two frames. — verified by: test (uitest.py)
- r3 After paint, erase, loadLevel or a generated 48 × 32 m level, the scene's obstacle count must equal S.shapes.length and its floor [W, H] at the next draw. — verified by: test (lvtest.py)
- r4 A core point (x, y, 0) projected to the screen and picked back to the floor must return (x, y) within 0.05 m. — verified by: test (uitest.py)
- r5 A moving car (p.car) must draw as a box p.len × p.wid at p.th, live and in replay. — verified by: test (uitest.py)
Details for the builder:
- recFrame (src/core/record.js:22) must also record car, th, len, wid per person; display only (today a replayed car has none and the 2D replay draws it as a person; fix the 2D replay too).
- Frames: core x east, y north, θ counter-clockwise from +x, z up (right-handed). Core (x, y) → scene (x, y, z); a heading is a rotation by θ about +z. A straight-down camera must match the 2D map (y up, src/ui/map.js:210) with no flip.
- Live reads: W, H, S.shapes, S.robot, S.est, S.peds, S.scan, S.scanPts ([x, y, beam]), lidarReach(), S.sonArcs, S.radar, WPS, S.plan, S.segIdx, LV.beacons, S.bDown, S.trailT/S.trailE, S.agents (tracks, predictions).
- Replay: the 3D draw runs inside the same S swap as drawMaybeReplay (src/ui/replay.js:37-43); factor it into one shared withShownState(fn).
- Static geometry is built from S.shapes (rect → box, circle → cylinder; painted cells are already merged into rects by applyMap, src/core/config.js:163). Rebuild when S.shapes is a different object from the last built (applyMap/mapChanged, reset), when W or H change (setWorld), when P.bOff changes. Never per frame.
**s4**
- r1 L3 (150 s) and L5 (200 s) from tests/node/core.mjs CASES and the Parking lot (level index 5, 120 s), seed 7, must give byte-identical state with 3D off and with 3D drawn after every 4-tick advance: JSON of S.robot, S.est, t, tick, coll, collPed, dist, errSq, cteSq, the log (planner wall-clock " · N ms" masked), S.scan, the plan, and the next draw of every S.rng*. — verified by: test (uitest.py; tests/node/view3d.test.mjs for the recording)
- r2 Files src/ui/v3-*.js must contain no assignment to S., P., LV. or WPS and no call to advance, setParam, reset or any rng. — verified by: test (tests/node/view3d.test.mjs)
- r3 tests/node/golden.json must not change, and test.py's L1–L5 summary must equal the base branch's. — verified by: test (golden.test.mjs, test.py)
**s5**
- r1 Every height the view draws must come from HEIGHTS in src/core/constants.js; the v3 code holds no height literal. — verified by: test (tests/node/view3d.test.mjs greps for numeric z literals other than 0 and 0.01) and review
- r2 HEIGHTS (metres, frozen, read by nothing in the core until a 3D-sensing feature) must be exactly: wall 2.2 (shapes with border: true), obstacle 1.8 (every other rect, circle and painted cell), person 1.7, carAgent 1.5, robot 0.3, lidar 0.4, eye 0.6, beacon 1.0. — verified by: test
- r3 Every obstacle height must be at least person + 0.1 m and every sensor height (lidar) below the lowest obstacle, so the robot's eye never shows a person the lidar cannot see. — verified by: test (tests/node/view3d.test.mjs)
- r4 While 3D is shown, the view must show, as the caption (inside the view at its bottom left above 760 px; in a strip just under the view at 760 px and below, amended, C37) and the key's first line, at most two lines at 360 px: "The simulation is flat (2D). Heights are drawn, not sensed: the lidar sees one flat slice at 0.40 m; the sonar and radar are flat too." (0.40 read from HEIGHTS.lidar). — verified by: test (uitest.py)
**s6** (with explainer)
- r1 Lidar hits must be drawn at S.scanPts (placed from the estimate, src/core/fidelity.js:39-44) at z = HEIGHTS.lidar, never re-placed from the true pose. — verified by: test (uitest.py)
- r2 Sonar arcs (S.sonArcs) and radar detections (S.radar.det) must be drawn where the core placed them, at z = 0.01 m. — verified by: review
- r3 With localization error over 0.3 m (L3, odometry), the hits must visibly float off the wall faces, and the key must name the cause. — verified by: the acceptance check
Details: unicycle robot: cylinder radius RR = 0.3; car robot: box carLen() × CAR.width from the rear-axle pose, CAR.rear behind it (src/core/constants.js:42); person: capsule of radius p.r.

### Realtime
**s2**
- r1 The 3D modules' sections in the built page must total at most 98,304 bytes (amended, C44) (lesson, chapter and changelog text not counted), and build.mjs must fail above that. — verified by: test
- r2 The built page must gain no <script src>, import, fetch or URL-loaded texture; every texture is generated in code at start-up. — verified by: test (v3test.py)
- r3 The page's CSP (src/index.html:6) must stay byte-identical (no unsafe-eval). — verified by: test (v3test.py)
**s11**
- r1 Over 600 frames, the 3D draw's JavaScript time must be at most 2.0 ms at p95 and 6 ms at worst, on L5 at 1× and on a generated 48 × 32 m level, first 30 frames excluded. — verified by: test (v3test.py)
- r2 On the owner's phone the same p95 must be at most 3 ms, read from the &v3stats overlay. — verified by: the acceptance check
- r3 A full scene build on a generated 48 × 32 m level must take at most 60 ms; a rebuild after one paint or erase stroke on L5 at most 8 ms. — verified by: test (v3test.py)
- r4 Six or more late frames among the last 60 must lower the render scale one step (2 → 1.5 → 1 → 0.75 of CSS pixels, starting at min(devicePixelRatio, 2)), then switch to 30 Hz. — verified by: test
- r5 A frame is late when its rAF interval exceeds 1.25 × the target period (20.8 ms at 60 Hz, 41.7 ms at 30 Hz); intervals over 250 ms are ignored. — verified by: test
- r6 After any step the window must reset and the next judgement wait 60 frames. — verified by: test
- r7 After 600 frames with no late frame the view must step back up one level; if it falls back within 60 frames, the wait before the next probe doubles, to at most 60 s. — verified by: test
- r8 While degraded, a chip (inside the view at its bottom right above 760 px; under the view at 760 px and below, amended, C37) must read "Lower resolution (×0.75) to keep up" or "Lower resolution (×0.75), 30 Hz, to keep up", with the actual scale. — verified by: test
- r9 After start-up and level load, the per-frame 3D path must allocate no arrays, objects or closures. — verified by: review
**s10** (with ux)
- r1 If getContext returns null for webgl2, webgl and experimental-webgl, or a shader fails to compile or link, the page must stay on 2D and the switch be disabled with the reason (ux s10 r1). — verified by: test
- r2 Within 1 s of webglcontextlost (with preventDefault) the view must stop drawing and show the lost state (ux s10 r2). — verified by: test
- r3 On webglcontextrestored or Restore, the view must rebuild every program, buffer and mesh, then draw the shown moment. — verified by: test
**s14** (with ux)
- r1 Loaded in <iframe sandbox="allow-scripts"> with an opaque origin, the 3D view must draw a non-background pixel at the robot. — verified by: test (v3test.py)
- r2 On the owner's phone, in a preview artifact and on Pages, the view must run 5 minutes without loss or crash and come back after the app goes to the background and returns. — verified by: the acceptance check
Details for the builder:
- Modules in src/manifest.json after ui/maptools.js and before ui/loop.js: src/ui/v3-gl.js (context, shaders, buffers, context loss), src/ui/v3-mesh.js (scene build from S.shapes, 16-bit indices, split above 65,535 vertices), src/ui/v3-draw.js (per-frame draw, degrade, stats), then ux's src/ui/v3-cam.js.
- WebGL1 baseline with no extension; WebGL2 used when present. Context: antialias true, failIfMajorPerformanceCaveat false, powerPreference 'low-power', preserveDrawingBuffer false.
- Lighting: Lambert with a hemisphere light plus one key light (ux s12 r2). Contact shadows: a radial-falloff floor quad under the robot and each person in the fragment shader; ambient occlusion at wall bases baked into floor vertex colours at build. No shadow maps.
- Dynamic data in Float32Arrays allocated at level load from maxima (people, NBEAM = 120, plan points, sonar and radar vertices, trail and track points); bufferSubData each frame; matrices in fixed Float32Array(16).
- Loop hook: draw() (src/ui/map.js:194) starts with if (V3.on) { V3.dirty = true; return; } so no 2D draw while 3D shows; loop.js calls draw3dMaybe() once per rAF, drawing when dirty, running, replaying or the camera moved, inside withShownState; returns early when clientWidth is 0; at 30 Hz draws every other rAF.
- Test hook window.__v3 = {snapshot(), project(x, y, z) → [px, py], pick(px, py) → [x, y] | null, stats() → {n, p50, p95, max, late, scale, hz, lost}, slow(ms), lose(), fix(scale, hz), state() → {mode, cam, gl}, set(mode, cam)}. snapshot() → {t, tick, robot:{x,y,th}, est, peds:[{x,y}], nShapes, floor:[w,h], nHits}. The &v3stats hash flag shows stats on the page.
- Tests: new tests/v3test.py (size, CSP, budget, rebuild, degrade with slow(), recovery, no-WebGL via an init script that makes getContext return null, context loss via WEBGL_lose_context, sandboxed iframe) added to GATE in tests/run_all.py; SCOPE gains ^src/ui/v3- → v3test.py, uitest.py, lvtest.py, smoke.py. Headless Chromium gives WebGL on SwiftShader; if the pinned Playwright needs --enable-unsafe-swiftshader, pass it in v3test.py's own launch, not in _browser.py. Tests that read rates pin the degrade with __v3.fix unless testing it.

### UX
**s1**
- r1 .mapview (src/ui/transport.js:530) must begin with <div class="seg sm" id="mv-dim" role="group" aria-label="Map view"> holding buttons "2D" (#mv-2d) and "3D" (#mv-3d) with aria-pressed. — verified by: test (uitest.py)
- r2 Their tooltips must read "2D map (D)" and "3D view (D)"; D toggles the view unless a text field has focus or Analyze is open. — verified by: test
- r3 In 3D, #map must be hidden and #map3d take its exact box; the hidden view draws 0 frames, as does 3D wherever the map slot is hidden (Analyze); in the phone's Learn the map stays on screen, so 3D draws there as the 2D map does (amended, C35). — verified by: test
- r4 Showing 3D must show "Building the 3D view…" centred until the first frame; a level change resets the camera's framing and keeps its mode. — verified by: test
**s7**
- r1 A camera segment #v3-cam at the view's bottom left must read "Orbit · Chase · Robot's eye" ("Orbit · Chase · Eye" below 760 px); C cycles cameras, F and ◎ toggle Chase ↔ Orbit (amended, C36), 0 and ⤢ reset the camera. — verified by: test
- r2 Orbit's default must aim at the world's centre, vertical field of view 45°, pitch 55°, from the south, at the smallest distance showing the whole world. — verified by: test
- r3 Orbit must be limited to pitch 10–89°, distance 0.25–1.5× the default, target inside the world. — verified by: test
- r4 Chase's default must sit 4 m behind and 2.5 m above the true pose, pitch 25°, field of view 60°; drag turns it ±180° about the robot; distance 1.5–12 m. — verified by: test
- r5 Robot's eye must sit at the true pose at HEIGHTS.eye, looking along the heading, field of view 75°; drag looks ±60° yaw and ±30° pitch; double-click or double-tap recentres. — verified by: test
- r6 Mouse: left-drag turns, Shift-drag or right-drag pans, the wheel zooms by 1.1 per notch, a press moving under 5 px acts as the tool. — verified by: test
- r7 Touch: one finger turns, pinch zooms, two fingers pan, a tap acts as the tool; #map3d has touch-action: none. — verified by: test
- r8 With #map3d focused: ← → turn 15°, ↑ ↓ tilt 5°, + and − zoom 1.25×, Shift+arrows pan 1 m. — verified by: test
- r9 Camera changes must ease over 300 ms; with prefers-reduced-motion they cut and Chase follows rigidly. — verified by: test
**s8**
- r1 A tap or click must cast a ray to the floor (z = 0); Goal adds a goal at the hit through the 2D handler; Select calls mapPick(x, y, 18) (src/ui/transport.js:620). — verified by: test
- r2 A ray that misses the floor or lands outside the world must add nothing and show toast("Tap the floor to add a goal") for 2 s. — verified by: test
- r3 H, K, B, W or E (key or button) in 3D must show 2D with that tool active and toast("<Tool> works on the 2D map"); their tooltips add "(opens the 2D map)". — verified by: test
**s9**
- r1 In 3D the hash must end with &view=3d&cam=orbit|chase|eye; in 2D it writes neither key, so today's links are unchanged. — verified by: test
- r2 A setup hash decides the view (missing view means 2D); without a setup hash WS.view decides; invalid values are ignored. — verified by: test
- r3 WS (src/ui/workspace.js:8) must gain view: '2d'|'3d' (default '2d') and cam: 'orbit'|'chase'|'eye' (default 'orbit'), saved in nav-stack-lab.layout. — verified by: test
**s10** (with realtime)
- r1 Without WebGL, #mv-3d must have aria-disabled="true", pressing it stays on 2D, a view=3d link opens 2D, and both toast "3D needs WebGL, which this browser does not offer. The 2D map shows the same run." — verified by: test
- r2 On a lost context the view must show "The 3D view stopped: the browser took back its graphics memory." with buttons "Restore 3D" and "Back to 2D". — verified by: test
- r3 After 3 failed restores it must switch to 2D and toast "The 3D view could not restart. The 2D map shows the same run." — verified by: test
**s12**
- r1 Each mark must use the CSS token its 2D draw uses (src/ui/map.js:18-30): floor --map-bg, 1 m grid --grid, blocks --obst with edges --obst-edge, robot --ink, estimate --accent, people --warn, lidar --amber, beacons --beacon, MPC/DWA --ok; re-read on theme change. — verified by: test
- r2 One key light from azimuth 135°, elevation 50°: top faces 100 % of the token, sides facing the light 85 %, sides facing away 70 %, in both themes. — verified by: review
- r3 Contact shadows only: a blurred disc of footprint + 0.15 m at opacity 0.18 (light) and 0.35 (dark); no bloom, reflections or shadow maps. — verified by: the acceptance check
- r4 In 3D, #legend must list every kind of mark drawn with its swatch (explainer s6 r1), the 2D-only layers, and the note (sim s5 r4) first. — verified by: test
- r5 Text over the view must sit on --raise at contrast ≥ 4.5:1 (a control's own fill, such as a pressed button's --accent, counts as its background, amended, C39), and every mark ≥ 3:1 against the lit floor (obstacle tops keep the 2D map's --obst, 1.49:1 / 1.38:1, their edges and lit sides carrying the mark; amended, C41), in light and dark. — verified by: test
- r6 #map3d must have tabindex="0" and aria-label="3D view of the robot and its world. Drag to turn, pinch or scroll to zoom, tap the floor to add a goal; arrows turn, plus and minus zoom."; focus order map tools, canvas, view bar, camera segment. — verified by: test
**s14** (with realtime)
- r1 At 375, 760 and 1440 px, light and dark, the switch, camera segment, legend, note and degrade chip must be fully visible and not overlap. — verified by: test (smoke.py)
- r2 On a phone the page must scroll by dragging outside the map (the map is at most 507 px tall). — verified by: the acceptance check
Details for the builder: src/ui/v3-cam.js (cameras and input) after the realtime modules. Help sheet KEYS (src/ui/polish.js:189): "Map · D · 2D ⇄ 3D", "3D · Drag · wheel · Turn · zoom (Shift-drag pans)", "3D · ← → ↑ ↓ · + − · Turn, tilt, zoom (focus the 3D view)", "3D · C · Next camera", and the missing "Map · W E". Palette actions (src/ui/palette.js:112): "3D view" (D), "2D map" (D), "3D camera: Orbit", "3D camera: Chase", "3D camera: Robot's eye". D was chosen over 3 because the tab row shows 3 for Perceive (src/ui/tabs.js:7).

### Explainer
**s6** (with sim)
- r1 Every mark drawn in 3D must have a key entry worded like its LAYER_DEFS label (src/ui/maptools.js:274). — verified by: test
- r2 The marks and key entries must be: obstacle (block or cylinder, floor up) "Obstacle: solid from the floor up"; robot (solid, true pose) "Robot: where it really is"; estimated pose (dashed footprint outline with a heading tick, on the floor) "Outline: where it thinks it is"; person (capsule, true position) "Person"; lidar slice (translucent polygon through the hits at lidar height, empty behind obstacles) "Lidar: the one slice it sees"; hits (dots at lidar height) "Hits, placed where it thinks it is; off the wall = pose error"; sonar, radar, goals (numbered floor discs), plan, beacons, trails, tracks and predictions as their 2D entries. — verified by: the acceptance check
- r3 A layer that is on but not drawn in 3D must be listed in the key as "<name>: in 2D only". — verified by: test
**s13**
- r1 A Try's cfg must take "view": "2d" | "3d" and "cam": "orbit" | "chase" | "eye"; tryGo (src/ui/panes.js:167) applies them after the layers; parseLesson rejects cam without "view": "3d" at build time. — verified by: test
- r2 A Try without view must keep the current view, except it switches to 2D if a layer it turns on is 2D only. — verified by: test (p5test.py)
- r3 Opening a lesson must save the user's view and camera, and All lessons restore them, as userLayers does. — verified by: test (uitest.py)
- r4 p5test.py must check after each tryGo that the view and camera equal the Try's; without WebGL it accepts 2D and prints a "no WebGL" line. — verified by: test
- r5 p5test.py must accept a Try's inline level by comparing the level's name (today st[0]!=lv at tests/p5test.py:22 fails for a level object). — verified by: test
- r6 Every Predict answer in the new lesson must hold at seeds 7 and 2–5, measured headless. — verified by: test (measure_per.py, output kept in the PR)
Details for the builder (the new lesson):
- Appended, never inserted (lesson ids are positions): docs/lessons/intro/<next number>-what-the-robot-sees-one-slice-and-what-hides-behind-it.md, the next intro id; add it to LEARN_PATH (src/ui/path.js:92) with "what one flat lidar slice sees, and what hides behind things"; LESSON_LAYERS gets ['agents', 'lidar'].
- Title "What the robot sees: one slice, and what hides behind it". The one idea: the robot sees only where a straight beam in one flat slice reaches; behind anything the tracker can only guess, and a short guess works where a long blindness fails.
- Inline level: 16 × 8 m room, start [1.5, 2.5, 0], goal [14.5, 2.5], beacons [[1, 7], [15, 7], [8, 0.6]], one person from [10.6, 7.2] to [10.6, 0.8] at 1.2 m/s, mode pause, wait 60, trigger {near: [5, 2.5], r: 1}; settings {agents: 'lidar', spd: 'st'}. A starting layout: tune until the measures hold.
- Try "In the open": no inner shapes; view 3d, cam chase.
- Try "Behind a pillar" (working): a circle about [8.6, 3.8, 0.4] hiding the person 0.3–0.8 s; cam eye. Predict "The person passes behind the pillar. Their ring…": vanishes and a new dotted ring starts after / stays solid and glides on, then meets them again / stops where they were last seen. Answer: the second (tracks coast up to 1 s, src/core/agents.js:361).
- Try "Out from behind a shelf" (failing): rect [7, 4, 3, 3]; cam eye. Predict "When does a ring first appear around the person?": while still behind the shelf / only after they step past its corner, dotted first / when the robot's camera sees them. Answer: the second.
- Think about: why not see over the shelf (one slice; the camera here is not a sensor); a real table at 0.75 m (a real slice passes under it; the lab does not simulate this).
- Check yourself: three hits at 10 Hz confirm a track; how far does a person at 1.2 m/s walk before the ring turns solid? 0.36 m, tolerance 0.06.
- Glossary: LESSON_TERMS entry for the title: 'lidar beam occl slice cluster track confirm coast speedplanner closest seed'; new GLOSS.occl "occlusion: a beam stops at the first surface, so what is behind it goes unseen."; GLOSS.slice "scan plane: the one flat slice the lidar measures."
- Measure first (tests/measure_per.py, a new occl measure, seeds 7 and 2–5, each Try): first line of sight (losFree), first detection and confirmation times, robot–person distance at confirmation, for the pillar the time hidden and whether the track id is kept, first yield, closest approach, contacts, largest pose error (< 0.1 m).
- Changelog: an entry under ## Unreleased for the 3D view and the lesson, written for someone who uses the page.

### Added after the first verdict (C42–C44)
**s15**
- r1 Each frame, every obstacle or wall block that a ray from the camera to the robot's centre (at HEIGHTS.robot / 2) or its top passes through must be drawn at opacity 0.25 ± 0.05; every other block at 1. — verified by: test (v3test.py: __v3 reports the faded block ids; Chase with the robot 0.4 m from a wall on L5)
- r2 The fade must apply in Orbit, Chase and Robot's eye, change within 150 ms of a block starting or ending to hide the robot (eased, cut under prefers-reduced-motion), and keep blocks' depth so marks behind stay ordered. — verified by: test
- r3 Faded blocks must keep their edges visible (--obst-edge at full opacity) so the wall still reads as a wall. — verified by: the acceptance check
- r4 The fade must add at most 0.5 ms to the 3D draw's JavaScript p95 on L5 and the 48 × 32 m warehouse (s11 r1's limits still hold). — verified by: test
**s16**
- r1 When P.per === 'mapping', the 3D floor must show S.lo as paintOcc does (src/ui/map.js:63): unknown --unknown, free --map-bg, occupied --occ (or --obst), blended by the same log-odds rule. — verified by: test (pixel at a free, an unknown and an occupied cell, straight-down camera)
- r2 In mapping mode, cells with S.lo > 0 must rise as blocks to HEIGHTS.obstacle (merged into rectangles), and the true S.shapes must not be drawn solid. — verified by: test
- r3 In mapping mode, the true shapes must show only as faint outlines (--muted at 0.7, dashed where the renderer can) when LAYERS.ghost is on, and not at all when it is off, as the 2D map does (src/ui/map.js:352). — verified by: test
- r4 The floor texture and the mapped blocks must update when dirty.occ is set, at most every 0.5 s, the rebuild taking at most 8 ms on a 48 × 32 m world; the s11 r1 draw limits still hold. — verified by: test (v3test.py)
- r5 In replay, the robot's map shown is the live one (frameView does not record S.lo), as in 2D; the key must say "Robot's map: as now, not as at this moment" while replaying in mapping mode. — verified by: test
- r6 The key must explain the mapping marks: "Floor: the robot's map (grey: not seen yet)", "Blocks: walls it has mapped", "Outlines: the real walls (Ghost layer)". — verified by: test
- r7 A run's numbers must stay identical with 3D on and off in mapping mode (s4 r1's check on L5 with P.per = 'mapping'). — verified by: test

## Interfaces between areas
- sim → all: HEIGHTS in src/core/constants.js (metres, numbers: wall, obstacle, person, carAgent, robot, lidar, eye, beacon); frame mapping core (x, y, θ) → scene (x, y, z up, rotation θ about +z); withShownState(fn) giving S live or frameView(f); recFrame's car, th, len, wid per person.
- realtime → ux: V3.available() → {ok: bool, why: string}; V3.show(on: bool); V3.setView(view: Float32Array(16), fovY rad, near m, far m); V3.pick(clientX px, clientY px) → {x m, y m} | null (ray to z = 0); V3.status() → {scale, hz, lost}; events v3degrade, v3lost, v3restored on window; V3.restore().
- ux → realtime: the camera state {mode: 'orbit'|'chase'|'eye', yaw deg, pitch deg, dist m, target {x m, y m}} turned into the view matrix by v3-cam.js.
- ux → explainer: V3.set(mode, cam) and V3.state() → {mode, cam, gl}, the same strings as the hash; exposed on window.__v3.
- realtime → explainer: V3.layers {kind: bool}; key and caption as DOM over the canvas.
- explainer → all: the mark list and key wording (explainer s6 r2), the note (sim s5 r4), the cfg keys view and cam.

## Build order
1. Sim: HEIGHTS, recFrame fields, withShownState, tests/node/view3d.test.mjs.
2. Realtime, then UX on top of it (C24), on the interfaces above (realtime: v3-gl, v3-mesh, v3-draw, loop and map hooks, build size check, v3test.py; ux: v3-cam, switch, hash and WS, tools, key, help, palette, styles).
3. Explainer after both: cfg keys, tryGo, p5test, measurements, the lesson, glossary, changelog.

## Assumptions
- The run branches from `base/3d-view` (83e45c8, the v85 release), the owner's base for this feature; this clone's `main` is a different line.
- The owner's calls are in docs/specs/3d-view.decisions.md.
- The owner's phone is an iPhone with Chrome for iOS; it runs Apple's WebKit engine, so WebGL and context loss behave as in iOS Safari.

## Out of scope
- Sensors that react to heights (lidar, sonar, radar at a mounted height).
- A camera sensor that detects and tracks objects.
- Heights per level in the level format.
- Side-by-side 2D and 3D; an inset.
- Paint, Erase, Kidnap, Beacon and Goal with heading in 3D.
- Particles, covariance ellipses, cost map and planner search in 3D.
- Version bump, changelog release heading, publishing, merging.

## For the owner only: cost and time
The leads' turns so far: about 461k sub-agent tokens over eight turns (38.6k, 43.9k, 49.9k, 39.1k for takes; 68.0k, 66.9k, 73.7k, 82.8k for the spec), as reported. The build is about 2,000–3,000 lines across four areas (a WebGL renderer, cameras and input, a lesson with headless measurements) plus a new test file; I expect the builders at about 1.5–3 M tokens and QA at 0.3–0.6 M, with one fix round, so about 2–4 M tokens in all from here. It rests on the size of the renderer and the lesson tuning, which may need several measurement passes.
