// The 3D view's sim-side contract (docs/specs/3d-view.md, s4 and s5), run by `npm test`:
//  - s5 r2: HEIGHTS in src/core/constants.js holds exactly the stated heights, frozen, and nothing in the core reads it.
//  - s5 r3: every obstacle is at least a person + 0.1 m tall, and the lidar (and the robot's eye) sit below the lowest
//    obstacle, so the eye camera never shows a person the lidar cannot see.
//  - s4 r2: src/ui/v3-*.js assign nothing in S., P., LV. or WPS and call no advance, setParam, reset or rng.
//  - s5 r1: src/ui/v3-*.js write no height as a number: a z is 0, 0.01 or read from HEIGHTS (see Z_RULES below).
//  - s4: recording replay frames (recFrame, with each car's body) and reading them through frameView after every
//    4-tick advance leave a run byte-identical to one that records nothing, on L3, L5 and the Parking lot (seed 7).
//  - withShownState (src/ui/replay.js): fn sees the replayed frame's view, the live S is back after, even on a throw.
// The v3 scans pass while no src/ui/v3-*.js exists; each scanner is first checked against examples it must catch.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {ROOT, loadCore, GOLDEN_FILE} from './core.mjs';

const SRC = path.join(ROOT, 'src');
const read = p => fs.readFileSync(path.join(SRC, p), 'utf8');

// ---------- HEIGHTS (s5 r2, r3) ----------
// constants.js evaluated on its own (it touches no DOM): its HEIGHTS as the page and the core define it
const HEIGHTS = vm.runInNewContext(read('core/constants.js') + '\n;HEIGHTS', {}, {filename: 'constants.js'});
const WANT = {wall: 2.2, obstacle: 1.8, person: 1.7, carAgent: 1.5, robot: 0.3, lidar: 0.4, eye: 0.6, beacon: 1.0};

test('s5 r2: HEIGHTS holds exactly the stated heights in metres, and is frozen', () => {
  assert.deepEqual({...HEIGHTS}, WANT);
  assert.deepEqual(Object.keys(HEIGHTS), Object.keys(WANT));
  assert.ok(Object.isFrozen(HEIGHTS), 'HEIGHTS must be frozen');
});

// blank comments and the text of strings (keeping line numbers), so that prose never counts as code
function code(s) {
  let out = '',
    i = 0;
  while (i < s.length) {
    const c = s[i],
      d = s[i + 1];
    if (c === '/' && d === '/') {
      while (i < s.length && s[i] !== '\n') i++;
    } else if (c === '/' && d === '*') {
      const j = s.indexOf('*/', i + 2),
        e = j < 0 ? s.length : j + 2;
      out += s.slice(i, e).replace(/[^\n]/g, ' ');
      i = e;
    } else if (c === '"' || c === "'" || c === '`') {
      let j = i + 1;
      while (j < s.length && s[j] !== c) j += s[j] === '\\' ? 2 : 1;
      out += c + s.slice(i + 1, j).replace(/[^\n]/g, ' ') + c; // the text inside a string is not code either
      i = j + 1;
    } else out += s[i++];
  }
  return out;
}

test('s5 r2: one HEIGHTS table, in src/core/constants.js, and nothing in the core reads it', () => {
  const defs = [],
    uses = [];
  const walk = d => {
    for (const e of fs.readdirSync(d, {withFileTypes: true})) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p);
      else if (/\.js$/.test(e.name)) {
        const rel = path.relative(SRC, p),
          c = code(fs.readFileSync(p, 'utf8'));
        if (/\bHEIGHTS\s*=(?!=)/.test(c)) defs.push(rel);
        if (/^core\/|^worker\//.test(rel) && c.replace(/const HEIGHTS\s*=/, '').includes('HEIGHTS')) uses.push(rel);
      }
    }
  };
  walk(SRC);
  assert.deepEqual(defs, ['core/constants.js'], 'HEIGHTS must be defined once, in src/core/constants.js');
  assert.deepEqual(uses, [], 'the simulation is flat: no core module may read HEIGHTS until a 3D-sensing feature');
});

test('s5 r3: every obstacle is at least a person + 0.1 m; the lidar and the eye are below the lowest obstacle', () => {
  const lowest = Math.min(HEIGHTS.wall, HEIGHTS.obstacle),
    eps = 1e-9; // 1.7 + 0.1 in floating point
  for (const k of ['wall', 'obstacle'])
    assert.ok(HEIGHTS[k] >= HEIGHTS.person + 0.1 - eps, `${k} ${HEIGHTS[k]} m is lower than a person + 0.1 m`);
  assert.ok(HEIGHTS.lidar < lowest, `the lidar at ${HEIGHTS.lidar} m must be below the lowest obstacle (${lowest} m)`);
  // the eye camera follows from r3's purpose: above an obstacle it would show what the lidar's slice cannot
  assert.ok(HEIGHTS.eye < lowest, `the robot's eye at ${HEIGHTS.eye} m must be below the lowest obstacle (${lowest} m)`);
});

// ---------- the v3 modules only read the state (s4 r2) ----------
const v3Files = () =>
  fs
    .readdirSync(path.join(SRC, 'ui'))
    .filter(f => /^v3-.*\.js$/.test(f))
    .sort()
    .map(f => ({file: 'src/ui/' + f, text: read('ui/' + f)}));
const lineOf = (s, i) => s.slice(0, i).split('\n').length;
const CHAIN = String.raw`(?:\s*(?:\??\.\s*[\w$]+|\[[^\]\n]*\]))`;
const ASSIGN_OP = String.raw`(?:=(?![=>])|\+=|-=|\*\*=|\*=|\/=|%=|<<=|>>>=|>>=|&&=|\|\|=|\?\?=|&=|\|=|\^=|\+\+|--)`;
const MUTATORS = 'push|pop|shift|unshift|splice|sort|reverse|fill|copyWithin|set|add|delete|clear';
// What s4 r2 forbids in src/ui/v3-*.js, each with a name for the failure message.
const STATE_RULES = [
  // S.x = …, P.k += …, LV.beacons[0].x = …, WPS[i].done = …, S.t++ ; and S = …, WPS = … (rebinding the state)
  ['assignment to the state', new RegExp(String.raw`(?<![\w$.])(?:S|P|LV|WPS)${CHAIN}*\s*${ASSIGN_OP}`)],
  ['assignment to the state', new RegExp(String.raw`(?:\+\+|--)\s*(?:S|P|LV|WPS)\b`)],
  ['change of the state', new RegExp(String.raw`(?<![\w$.])(?:S|P|LV|WPS)${CHAIN}*\s*\.\s*(?:${MUTATORS})\s*\(`)],
  [
    'change of the state',
    new RegExp(
      String.raw`\b(?:Object\.(?:assign|defineProperty|defineProperties|setPrototypeOf)|Reflect\.(?:set|defineProperty|deleteProperty))\s*\(\s*(?:S|P|LV|WPS)\b`
    )
  ],
  ['change of the state', new RegExp(String.raw`\bdelete\s+(?:S|P|LV|WPS)\b`)],
  // a call to the simulation's step, a parameter change or a reset (bare, or through window, self, globalThis, __nav)
  ['call that changes the run', /(?:(?<![\w$.])|\b(?:window|self|globalThis|__nav)\s*\.\s*)(?:advance|setParam|reset)\s*\(/],
  // any of the core's random streams (S.rngW, S.rngA, …), or making one: drawing from them shifts every later draw
  ['use of a random stream', /\b(?:rng\w*|makeRng|mulberry32)\b/]
];
function stateFindings(text) {
  const c = code(text),
    out = [];
  for (const [what, re] of STATE_RULES) {
    const g = new RegExp(re.source, 'g');
    for (const m of c.matchAll(g)) out.push(`line ${lineOf(c, m.index)}: ${what}: ${m[0].trim()}`);
  }
  return out;
}

test('s4 r2: the state scanner catches writes to the state and calls that change the run', () => {
  const bad = [
    'S.robot.x = 1;',
    'S.t += 0.05;',
    'S.tick++;',
    '--S.tick;',
    'P.seed = 3;',
    'LV.beacons[0].x = 2;',
    'WPS[0].done = true;',
    'WPS = [];',
    'S = frameView(f);',
    'WPS.push({x: 1, y: 2});',
    'S.peds.splice(0, 1);',
    'Object.assign(S.robot, {x: 1});',
    'delete P.seed;',
    'advance(4);',
    'await advance(1);',
    'window.__nav.advance(4);',
    "setParam('ctl', 'pid');",
    'reset();',
    'const u = S.rngW.u();',
    'makeRng(7);'
  ];
  for (const s of bad) assert.ok(stateFindings(s).length, `not caught: ${s}`);
  const good = [
    'const x = S.robot.x, th = S.est.th;',
    'if (S.t === f.t && P.loc !== "truth") draw();',
    'for (const p of S.peds) n += p.car ? 2 : 1;',
    'const g = WPS.filter(w => !w.done);',
    'cam.reset(); stats.reset(); resetCamera(); advanceEase(dt);',
    'const PV = new Float32Array(16); PV[0] = 1; V3.S = 2;',
    '// S.robot.x = 1 in a comment is prose',
    "const msg = 'S.t = 0';",
    'const range = 4; // no rng here'
  ];
  for (const s of good) assert.deepEqual(stateFindings(s), [], `false alarm: ${s}`);
});

test('s4 r2: src/ui/v3-*.js assign nothing in S, P, LV or WPS and call no advance, setParam, reset or rng', () => {
  const found = v3Files().flatMap(({file, text}) => stateFindings(text).map(l => `${file} ${l}`));
  assert.deepEqual(found, [], 'the 3D view must only read the simulation state (s4 r2)');
});

// ---------- no height literals in the v3 modules (s5 r1) ----------
// A z (height) in v3 code is 0, 0.01 or read from HEIGHTS. The grep flags a number other than those written:
//  (a) to a name that says height: z, z0…z9, zTop, zLo…, anything ending in Z (eyeZ, topZ), height or …Height,
//      as `name = n`, `name: n` or `name ?? n` / `name || n`;
//      when the number ends the expression (z: 1.7, but not z: 0.5 * HEIGHTS.wall);
//  (b) as the last of exactly three values in a call or an array, (x, y, n), when the first two are not numbers
//      (a position: [p.x, p.y, 1.7], project(x, y, 0.4)); all-number triples (colours) are not positions.
// A line that is not a height can say so with a trailing comment `// v3-not-z: why` (seen in review).
const ZNAME = String.raw`(?:z\d*|z[A-Z][\w$]*|[\w$]*[a-z0-9]Z\d*|height|[\w$]*Height)`;
const NUM = String.raw`[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?`;
const Z_RULES = [
  new RegExp(String.raw`(?<![\w$])${ZNAME}\s*(?:=(?![=>])|:|\?\?|\|\|)\s*(${NUM})(?=\s*(?:[,;)}\]\n]|$))`),
  // a triple: two expressions that are not bare numbers, then a number
  new RegExp(String.raw`[[(](?!\s*${NUM}\s*,)[^,()[\]{}\n]+,(?!\s*${NUM}\s*,)[^,()[\]{}\n]+,\s*(${NUM})\s*[\])]`)
];
const zOk = n => {
  const v = Number(n);
  return v === 0 || v === 0.01;
};
function zFindings(text) {
  const c = code(text),
    raw = text.split('\n'),
    out = [];
  for (const re of Z_RULES)
    for (const m of c.matchAll(new RegExp(re.source, 'g'))) {
      const ln = lineOf(c, m.index);
      if (zOk(m[1]) || /\/\/\s*v3-not-z\b/.test(raw[ln - 1] || '')) continue;
      out.push(`line ${ln}: ${m[0].trim()}`);
    }
  return out;
}

test('s5 r1: the height scanner catches numbers written as heights', () => {
  const bad = [
    'const z = 1.8;',
    'const zTop = 2.2;',
    'let eyeZ = 0.6;',
    'const lidarZ = .4;',
    'mesh.push({x, y, z: 1.7});',
    'const height = 1.5;',
    'const boxHeight = 2;',
    'const z1 = zIn ?? 1.2;',
    'const v = [p.x, p.y, 1.7];',
    'const q = project(r.x, r.y, 0.4);',
    'vtx(x0, y1, 2.2);'
  ];
  for (const s of bad) assert.ok(zFindings(s).length, `not caught: ${s}`);
  const good = [
    'const z = HEIGHTS.lidar;',
    'const z = 0, zf = 0.01;',
    'const v = [p.x, p.y, HEIGHTS.person];',
    'const q = project(r.x, r.y, 0);',
    'const q = project(r.x, r.y, 0.01);',
    'const col = [0.2, 0.3, 0.4];',
    'const t = clamp(x, 0, 1);',
    'const zoom = 1.1, dist = 4;',
    'const a = mix(u, v, 0.5); // v3-not-z: an easing weight',
    '// z = 1.8 in a comment'
  ];
  for (const s of good) assert.deepEqual(zFindings(s), [], `false alarm: ${s}`);
});

test('s5 r1: src/ui/v3-*.js hold no height literal (every height comes from HEIGHTS)', () => {
  const found = v3Files().flatMap(({file, text}) => zFindings(text).map(l => `${file} ${l}`));
  assert.deepEqual(found, [], 'a height in the 3D view must be read from HEIGHTS (src/core/constants.js), or be 0 or 0.01');
});

// ---------- recording leaves the run unchanged (s4; the browser check with the 3D view drawn is uitest.py's) ----------
loadCore();
const C = globalThis.__core,
  GOLDEN = JSON.parse(fs.readFileSync(GOLDEN_FILE, 'utf8'));
// L3 (index 2), L5 (index 4) as in core.mjs CASES; the Parking lot (index 5) has a moving car
const RUNS = [
  {label: 'L3', level: 2, secs: 150, golden: 'L3 {} 150s'},
  {label: 'L5', level: 4, secs: 200, golden: 'L5 {} 200s'},
  {label: 'Parking lot', level: 5, secs: 120}
];
// The log's planner lines end in the planner's wall-clock time (" · 5 ms"), which differs between two runs with
// recording off as much as with it on: it is the one thing compared with the number masked. Nothing in these runs reads
// the clock (the MPC's real-time budget would; no case here uses the MPC).
const WALL_MS = / · \d+ ms\b/g;
const json = v => JSON.stringify(v, (k, x) => (ArrayBuffer.isView(x) ? Array.from(x) : x));
async function runState({level, secs}, record) {
  const S0 = () => C.S;
  C.P.seed = 7;
  C.loadLevel(level);
  C.REC.on = record;
  C.REC.frames = [];
  if ((S0().fsm.state === 'IDLE' || S0().fsm.state === 'DONE') && C.WPS.some(w => !w.done)) C.startMission();
  const trace = [],
    N = Math.round(secs / 0.05);
  let cars = 0;
  for (let n = 0; n < N; n += 4) {
    await C.advance(4);
    const S = S0();
    trace.push(json([S.t, S.tick, S.robot, S.est, S.peds.map(p => [p.x, p.y])]));
    if (record) {
      // what a draw reads, through the replay's view of the newest frame
      const f = C.REC.frames[C.REC.frames.length - 1],
        v = f && C.frameView(f);
      if (v) {
        for (const p of v.peds)
          if (p.car) {
            cars++;
            assert.ok([p.th, p.len, p.wid, p.v].every(Number.isFinite), 'a recorded car keeps th, len, wid and v');
          }
        json([v.robot, v.est, v.peds, v.scanPts, v.plan]);
      }
    }
  }
  const S = S0(),
    rngs = Object.keys(S)
      .filter(k => /^rng/.test(k))
      .sort()
      .map(k => [k, S[k] ? S[k].u() : null]); // the next draw of every stream (drawn last: it advances them)
  const state = json({
    robot: S.robot,
    est: S.est,
    t: S.t,
    tick: S.tick,
    coll: S.coll,
    collPed: S.collPed,
    dist: S.dist,
    errSq: S.errSq,
    cteSq: S.cteSq,
    log: S.log.map(l => ({...l, msg: l.msg.replace(WALL_MS, ' · _ ms')})),
    scan: S.scan,
    plan: S.plan,
    rngs
  });
  C.REC.on = false;
  return {state, trace, frames: C.REC.frames.length, cars, dist: +S.dist.toFixed(2), coll: S.coll};
}

for (const R of RUNS)
  test(`s4: recording frames and reading them leaves ${R.label} byte-identical (seed 7, ${R.secs} s)`, async () => {
    const off = await runState(R, false),
      on = await runState(R, true);
    assert.equal(off.frames, 0);
    assert.ok(on.frames > 100, `only ${on.frames} frames recorded`);
    assert.equal(on.trace.length, off.trace.length);
    const i = on.trace.findIndex((s, j) => s !== off.trace[j]);
    assert.equal(i, -1, `${R.label}: the run differs from step ${i * 4} on: ${on.trace[i]} ≠ ${off.trace[i]}`);
    assert.equal(on.state, off.state, `${R.label}: the final state differs with recording on`);
    if (R.level === 5) assert.ok(on.cars > 0, 'the Parking lot run recorded no car');
    // the same run as the golden case of tests/node/golden.json (its distance and contacts), so the harness is the core's
    if (R.golden) assert.deepEqual([off.dist, off.coll], [GOLDEN[R.golden].dist, GOLDEN[R.golden].coll]);
  });

test('recFrame keeps a moving car as a car (car, th, len, wid), people as before', async () => {
  C.P.seed = 7;
  C.loadLevel(5);
  C.REC.on = true;
  C.REC.frames = [];
  C.startMission();
  await C.advance(40);
  C.REC.on = false;
  const f = C.REC.frames[C.REC.frames.length - 1],
    live = C.S.peds;
  assert.equal(f.tick, C.S.tick);
  assert.equal(f.peds.length, live.length);
  f.peds.forEach((q, i) => {
    const p = live[i];
    assert.equal(q.x, p.x);
    assert.equal(q.y, p.y);
    if (p.car) assert.deepEqual([q.car, q.th, q.len, q.wid, q.v], [true, p.th, p.len, p.wid, p.v]);
    else assert.ok(!('car' in q) && !('th' in q), 'a person keeps the fields it had');
  });
  assert.ok(
    f.peds.some(q => q.car),
    'the Parking lot has a moving car'
  );
  assert.deepEqual(C.frameView(f).peds, f.peds);
});

// Every field recFrame records reaches the view a replay draws from: an own property of frameView(f) holding the frame's
// value, not the live state's showing through. done (the goals' state, on WPS, not S) is checked through withShownState,
// on a frame from before the first goal was reached; sig is excepted (the plot dock reads it from the frames). L5 with
// the sonar on, run until the first goal is reached; a frame 2 s old, so the live arcs, scan and people have moved on.
test("frameView: every recorded field is the frame's (sonar arcs included), none falls through to the live state", async () => {
  C.P.seed = 7;
  C.loadLevel(4);
  C.setParam('sonar', true, false);
  C.REC.on = true;
  C.REC.frames = [];
  C.startMission();
  for (let n = 0; n < 3000 && !C.WPS[0].done; n += 20) await C.advance(20); // until the first goal is reached
  await C.advance(40);
  C.REC.on = false;
  assert.ok(C.WPS[0].done, 'L5: the first goal is reached');
  const f = C.REC.frames[C.REC.frames.length - 21],
    v = C.frameView(f),
    own = k => Object.prototype.hasOwnProperty.call(v, k);
  assert.ok(f.tick < C.S.tick - 30, 'the frame is from before the live state');
  assert.ok(Array.isArray(f.sonArcs) && f.sonArcs !== C.S.sonArcs, 'the frame holds sonar arcs other than the live ones');
  assert.equal(v.sonArcs, f.sonArcs, "the view's sonar arcs are the frame's, not the live state's");
  const MAPPED = {
    scan: () => assert.deepEqual(v.scanPts.flat(), Array.from(f.scan), "scanPts are the frame's scan"),
    nT: () => assert.equal(v.trailT.length, f.nT, "the true trail is cut at the frame's length"),
    nE: () => assert.equal(v.trailE.length, f.nE, "the estimated trail is cut at the frame's length"),
    fsm: () => assert.deepEqual([v.fsm.state, [...v.fsm.queue]], [f.fsm.state, f.fsm.queue], "the mission's state is the frame's"),
    done: () => {
      // the goals are on WPS, not S: withShownState puts the frame's done and skipped on them for the draw
      const X = loadShown({S: C.S, REC: C.REC, WPS: C.WPS, frameView: C.frameView, REPLAY: {active: true, i: 0}}),
        state = () => C.WPS.map(w => [w.done, w.skipped]),
        live = JSON.stringify(state());
      for (const i of [5, C.REC.frames.length - 21]) {
        X.REPLAY.i = i;
        assert.deepEqual(X.withShownState(state), C.REC.frames[i].done, `frame ${i}: the goals drawn are the frame's`);
        assert.equal(JSON.stringify(state()), live, 'the live goals are back after the draw');
      }
      assert.equal(C.REC.frames[5].done[0][0], false, 'an early frame: the first goal open');
      assert.equal(C.WPS[0].done, true, 'live: the first goal reached');
    },
    sig: () => {}
  };
  for (const k of Object.keys(f)) {
    if (MAPPED[k]) {
      MAPPED[k]();
      continue;
    }
    assert.ok(own(k), `frameView does not put the recorded ${k} into the view: a replay would show the live one`);
    assert.equal(v[k], f[k], `the view's ${k} is not the frame's`);
  }
});

// ---------- withShownState (src/ui/replay.js) ----------
// The helper and replayFrame evaluated from the page's source in a context holding S, REC, REPLAY, WPS and frameView:
// stand-ins, or the core's own (the frameView test above).
function loadShown(ctx, prelude = '') {
  const src = read('ui/replay.js'),
    rf = src.match(/function replayFrame\(\) \{[\s\S]*?\n\}\n/),
    ws = src.match(/const SHOWN = [\s\S]*?\nfunction withShownState\(fn\) \{[\s\S]*?\n\}\n/);
  assert.ok(rf && ws, 'replayFrame and withShownState not found in src/ui/replay.js');
  vm.createContext(Object.assign(ctx, {clamp: (x, a, b) => (x < a ? a : x > b ? b : x)}));
  vm.runInContext(prelude + rf[0] + ws[0], ctx);
  return ctx;
}
function shownHarness() {
  return loadShown(
    {views: 0},
    `var S = {t: 9, trailT: [1, 2, 3], trailE: [1]}, live = S;
     var REC = {frames: [{t: 0.1, done: [[false, undefined]]}, {t: 0.2, done: [[false, false], [true, true]]}]};
     var REPLAY = {active: false, i: 0};
     var WPS = [{done: true, skipped: false}, {done: true}, {done: false}]; // the third added after both frames
     function frameView(f) { views++; const v = Object.create(S); v.t = f.t; return v; }
     `
  );
}

test('withShownState: live S when not replaying; the frame view in replay; S restored after, even on a throw', () => {
  const X = shownHarness(),
    run = s => vm.runInContext(s, X),
    get = s => JSON.parse(run(`JSON.stringify(${s})`));
  assert.deepEqual(get('withShownState(f => [f, S === live, S.t])'), [null, true, 9]);
  run('REPLAY.active = true; REPLAY.i = 1');
  assert.deepEqual(get('withShownState(f => [f === REC.frames[1], S !== live, S.t, Object.getPrototypeOf(S) === live])'), [
    true,
    true,
    0.2,
    true
  ]);
  assert.equal(run('S === live'), true, 'the live S is back after the call');
  assert.throws(() => run('withShownState(() => { throw new Error("x"); })'));
  assert.equal(run('S === live'), true, 'the live S is back after a throw');
  // one view per frame: a redraw of the same frame makes no new one; another frame, a reset or a longer trail does
  const v0 = X.views;
  run('withShownState(() => 0); withShownState(() => 0)');
  assert.equal(X.views, v0);
  run('REPLAY.i = 0; withShownState(() => 0)');
  assert.equal(X.views, v0 + 1);
  run('live.trailT.push(4); withShownState(() => 0)');
  assert.equal(X.views, v0 + 2);
  run('S = live = {t: 1, trailT: [], trailE: []}; withShownState(() => 0)');
  assert.equal(X.views, v0 + 3);
  assert.equal(run('withShownState(() => S.t)'), 0.1);
});

test("withShownState: in replay the goals are the frame's (done, skipped), the live ones back after, even on a throw", () => {
  const X = shownHarness(),
    run = s => vm.runInContext(s, X),
    get = s => JSON.parse(run(`JSON.stringify(${s})`)),
    goals = 'WPS.map(w => [w.done, "skipped" in w ? w.skipped : "none"])',
    LIVE = [
      [true, false],
      [true, 'none'],
      [false, 'none']
    ];
  assert.deepEqual(get(`withShownState(() => ${goals})`), LIVE, 'live: the goals as they are');
  run('REPLAY.active = true; REPLAY.i = 1');
  assert.deepEqual(
    get(`withShownState(() => ${goals})`),
    [
      [false, false],
      [true, true],
      [false, 'none']
    ],
    "the frame's goals; a later one as it is"
  );
  assert.deepEqual(get(goals), LIVE, 'the live goals are back, and no skipped appears where none was');
  run('REPLAY.i = 0'); // frame 0 recorded the first goal's skipped as undefined (null here): the frame's, not the live false
  assert.deepEqual(get(`withShownState(() => ${goals})`), [
    [false, null],
    [true, 'none'],
    [false, 'none']
  ]);
  assert.deepEqual(get(goals), LIVE);
  assert.throws(() => run('withShownState(() => { throw new Error("x"); })'));
  assert.deepEqual(get(goals), LIVE, 'the live goals are back after a throw');
  // the store for the live states is kept and grows only with the number of goals
  const wd = run('SHOWN.wd');
  run('REPLAY.i = 1; for (let i = 0; i < 50; i++) withShownState(() => 0)');
  assert.equal(run('SHOWN.wd'), wd);
  assert.equal(run('SHOWN.wd.length'), 4);
});
