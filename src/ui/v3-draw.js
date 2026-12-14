/* ============================================================
   3D view (3/3): the frame (docs/specs/3d-view.md s3, s6, s11, s12). loop.js calls draw3dMaybe() once per rAF; it
   draws inside withShownState (live S, or the replayed frame) when the state, camera or canvas changed, and refills
   the marks only when the state changed, into buffers made once: after start-up and level load the frame allocates
   nothing. Budget (s11): 2 ms of JavaScript at p95; late frames step the render scale down, then the rate to 30 Hz.
   ============================================================ */
const FLAT_CAP = 49152,
  SHD_CAP = 1536,
  INST_CAP = 8 * INST_K;
const FBUF = new ArrayBuffer(FLAT_CAP * FLAT_FS * 4),
  FV = new Float32Array(FBUF),
  FU = new Uint32Array(FBUF),
  SV = new Float32Array(SHD_CAP * 8),
  HBUF = new ArrayBuffer(NBEAM * 12),
  HV = new Float32Array(HBUF),
  HU = new Uint32Array(HBUF),
  IN = {box: new Float32Array(INST_CAP * 12), cyl: new Float32Array(INST_CAP * 12), cap: new Float32Array(INST_CAP * 12)},
  SL = new Float32Array(3 * NBEAM), // the lidar slice's edge: x, y and range per beam
  TMP3 = new Float32Array(3),
  COL4 = new Float32Array(4),
  UV2 = new Float32Array(2);
// views of a buffer's first 2^k floats (an upload takes no new view), and of the instances in batches of INST_K
const viewsOf = (a, step) => {
  const v = [];
  for (let n = step; n < a.length; n += n) v.push(a.subarray(0, n));
  return v.concat([a]);
};
const VIEWS = {f: viewsOf(FV, 1024), s: viewsOf(SV, 1024), h: [HV]};
for (const k in IN) VIEWS[k] = Array.from({length: INST_CAP / INST_K}, (_, i) => IN[k].subarray(i * INST_K * 12, (i + 1) * INST_K * 12));
const viewFor = (vs, n) => {
  for (let i = 0; i < vs.length - 1; i++) if (vs[i].length >= n) return vs[i];
  return vs[vs.length - 1];
};
// what the frame drew: flat ranges (floor marks to fA, the robot's top to fB, the lidar slice to fN), counts, timings
const DRAW = {
  fN: 0,
  fA: 0,
  tA: 0,
  tB: 0,
  xA: 0,
  fB: 0,
  sN: 0,
  hN: 0,
  nI: {box: 0, cyl: 0, cap: 0},
  over: 0,
  lw: 0.035,
  k: 1,
  s: null,
  tick: -1,
  wps: null,
  nw: -1
};
Object.assign(DRAW, {ver: -1, w: 0, h: 0, tok: true, bOff: undefined, off: null, buildMs: 0});
// the snapshot of the state each fill drew from (s3 r1), copied in place
const SNAP = {
  t: 0,
  tick: 0,
  r: new Float64Array(6),
  n: 0,
  p: new Float64Array(6 * INST_CAP),
  nShapes: 0,
  fw: 0,
  fh: 0,
  nHits: 0,
  drew: false
};
// camera: view, projection and their product; the default orbit while ux has set no view
const CAM = {view: new Float32Array(16), proj: new Float32Array(16), vp: new Float32Array(16), fov: Math.PI / 4, near: 0.1, far: 200};
Object.assign(CAM, {user: false, ver: 0, rx: 1, ry: 0, hpx: 1, asp: 1});
const ORBIT = {yaw: -90, pitch: 55, dist: 10, tx: 0, ty: 0, fov: 45};
function drawBuffers(gl) {
  V3.buf = {flat: glBuffer(gl, FBUF.byteLength), shadow: glBuffer(gl, SV.byteLength), hits: glBuffer(gl, HBUF.byteLength)};
  DRAW.s = null;
}

// ---------- writers: flat marks (floor, the robot's top, the lidar slice), shadows, instances ----------
let fN = 0,
  sN = 0,
  dPh = 0;
function fv(x, y, ox, oy, u, v, c) {
  const o = fN++ * FLAT_FS;
  FV[o] = x;
  FV[o + 1] = y;
  FV[o + 2] = ox;
  FV[o + 3] = oy;
  FV[o + 4] = u;
  FV[o + 5] = v;
  FU[o + 6] = c;
}
function ftri(ax, ay, bx, by, cx, cy, c) {
  if (fN + 3 > FLAT_CAP) return void DRAW.over++;
  fv(ax, ay, 0, 0, GLTEX.su, GLTEX.sv, c);
  fv(bx, by, 0, 0, GLTEX.su, GLTEX.sv, c);
  fv(cx, cy, 0, 0, GLTEX.su, GLTEX.sv, c);
}
// a straight stroke w wide; an opaque one gets square ends, so a polyline's joints close
function fseg(x1, y1, x2, y2, w, c) {
  let dx = x2 - x1,
    dy = y2 - y1;
  const L = Math.sqrt(dx * dx + dy * dy),
    h = w / 2;
  if (L < 1e-6) return;
  dx /= L;
  dy /= L;
  if (c >>> 24 === 255) ((x1 -= dx * h), (y1 -= dy * h), (x2 += dx * h), (y2 += dy * h));
  const nx = -dy * h,
    ny = dx * h;
  ftri(x1 + nx, y1 + ny, x2 + nx, y2 + ny, x2 - nx, y2 - ny, c);
  ftri(x1 + nx, y1 + ny, x2 - nx, y2 - ny, x1 - nx, y1 - ny, c);
}
// a stroke dashed on/off metres; dPh carries the dash's phase along a line (0 starts one). Each step ends a dash or a
// gap and is at least 1 mm, so the loop is bounded.
function fdash(x1, y1, x2, y2, w, c, on, off) {
  if (!on) return fseg(x1, y1, x2, y2, w, c);
  const dx = x2 - x1,
    dy = y2 - y1,
    L = Math.sqrt(dx * dx + dy * dy),
    per = on + off;
  let s = 0,
    ph = dPh % per;
  for (let k = 0; s < L && k < 4096; k++) {
    const e = Math.min(L, s + Math.max(1e-3, ph < on ? on - ph : per - ph));
    if (ph < on) fseg(x1 + (dx * s) / L, y1 + (dy * s) / L, x1 + (dx * e) / L, y1 + (dy * e) / L, w, c);
    ph += e - s;
    if (ph >= per - 1e-9) ph = 0;
    s = e;
  }
  dPh = ph;
}
// a polyline of [x, y] points (null breaks it); points closer than step to the last one drawn are skipped
function fpoly(pts, w, c, on, step) {
  dPh = 0;
  let px = 0,
    py = 0,
    have = false;
  for (let i = 0, n = pts.length; i < n; i++) {
    const q = pts[i];
    if (!q) have = false;
    else if (!have) ((px = q[0]), (py = q[1]), (have = true));
    else if (i === n - 1 || Math.abs(q[0] - px) + Math.abs(q[1] - py) >= step) fdash(px, py, (px = q[0]), (py = q[1]), w, c, on, on * 0.75);
  }
}
// a ring of n chords (the unit circle's corners U kept per n); dashed, a dash is one straight piece from end to end
// (over a corner it cuts it, by at most half a line's width), not one per chord
const ringN = r => clamp(Math.round(r * 30), 12, 48),
  RINGS = [];
function fring(x, y, r, w, c, on, fill) {
  const n = ringN(r),
    U = RINGS[n] || (RINGS[n] = Float64Array.from({length: 2 * n + 2}, (_, i) => Math[i & 1 ? 'sin' : 'cos'](((i >> 1) * TAU) / n))),
    L = 2 * r * Math.sin(Math.PI / n),
    at = (d, j) => {
      const k = Math.min(n - 1, Math.floor(d / L)),
        f = d / L - k;
      return r * (U[2 * k + j] + (U[2 * k + 2 + j] - U[2 * k + j]) * f);
    };
  dPh = 0;
  if (w && on)
    for (let s = 0; s < n * L; s += 2 * on) {
      const e = Math.min(n * L, s + on);
      fseg(x + at(s, 0), y + at(s, 1), x + at(e, 0), y + at(e, 1), w, c);
    }
  else
    for (let k = 0; k < 2 * n; k += 2) {
      const ax = x + r * U[k],
        ay = y + r * U[k + 1],
        bx = x + r * U[k + 2],
        by = y + r * U[k + 3];
      if (fill) ftri(x, y, ax, ay, bx, by, fill);
      if (w) fseg(ax, ay, bx, by, w, c);
    }
}
// how far a ray from (x, y) in the world goes before it leaves it, at most R (fans are clipped to the floor)
function inWorld(x, y, ca, sa, R) {
  if (ca > 1e-9) R = Math.min(R, (W - x) / ca);
  else if (ca < -1e-9) R = Math.min(R, -x / ca);
  if (sa > 1e-9) R = Math.min(R, (H - y) / sa);
  else if (sa < -1e-9) R = Math.min(R, -y / sa);
  return Math.max(0, R);
}
// a sector from a0 to a1 filled with c (n steps); with w, its outline in cl, dashed on/on when on > 0
function ffan(x, y, R, a0, a1, c, n, w, cl, on) {
  let qx = x,
    qy = y;
  for (let k = 0; k <= n; k++) {
    const a = a0 + ((a1 - a0) * k) / n,
      r = inWorld(x, y, Math.cos(a), Math.sin(a), R),
      px = x + r * Math.cos(a),
      py = y + r * Math.sin(a);
    if (k) ftri(x, y, qx, qy, px, py, c);
    if (w && k) fdash(qx, qy, px, py, w, cl, on, on);
    if (w && (k === 0 || k === n)) ((dPh = 0), fdash(x, y, px, py, w, cl, on, on));
    qx = px;
    qy = py;
  }
}
// a digit lying on the floor, turned by the shader to read upright from the camera; sh moves it sideways
function fdigit(x, y, s, d, sh, c) {
  if (fN + 6 > FLAT_CAP) return;
  const u0 = (d * GLTEX.cell) / GLTEX.w,
    u1 = u0 + GLTEX.cell / GLTEX.w,
    v1 = GLTEX.cell / GLTEX.h,
    h = s / 2;
  fv(x, y, sh - h, -h, u0, v1, c);
  fv(x, y, sh + h, -h, u1, v1, c);
  fv(x, y, sh + h, h, u1, 0, c);
  fv(x, y, sh - h, -h, u0, v1, c);
  fv(x, y, sh + h, h, u1, 0, c);
  fv(x, y, sh - h, h, u0, 0, c);
}
// a contact shadow: footprint half sizes hx, hy and corner radius rad at (x, y, θ), opacity a
function fshadow(x, y, th, hx, hy, rad, a) {
  if (sN + 6 > SHD_CAP) return;
  const c = Math.cos(th),
    s = Math.sin(th);
  for (let i = 0; i < 6; i++) {
    const lx = (i === 1 || i === 2 || i === 4 ? 1 : -1) * (hx + 0.2),
      ly = (i === 2 || i === 4 || i === 5 ? 1 : -1) * (hy + 0.2),
      o = sN++ * 8;
    SV[o] = x + c * lx - s * ly;
    SV[o + 1] = y + s * lx + c * ly;
    SV[o + 2] = lx;
    SV[o + 3] = ly;
    SV[o + 4] = hx;
    SV[o + 5] = hy;
    SV[o + 6] = rad;
    SV[o + 7] = a;
  }
}
// an instance of kind 'box' | 'cyl' | 'cap': base at (x, y, z0), turned by θ, scaled (sx, sy, sz), capsule lift ez
function inst(kind, x, y, z0, th, sx, sy, sz, ez, col) {
  const n = DRAW.nI[kind],
    A = IN[kind],
    o = n * 12;
  if (n >= INST_CAP) return;
  A[o] = x;
  A[o + 1] = y;
  A[o + 2] = z0;
  A[o + 3] = th;
  A[o + 4] = sx;
  A[o + 5] = sy;
  A[o + 6] = sz;
  A[o + 7] = ez;
  A[o + 8] = col[0];
  A[o + 9] = col[1];
  A[o + 10] = col[2];
  A[o + 11] = 1;
  DRAW.nI[kind] = n + 1;
}
// a part of the robot, u ahead and v left of its pose, turned dth from its heading
function rpart(r, kind, u, v, dth, sx, sy, sz, z, col) {
  const c = Math.cos(r.th),
    s = Math.sin(r.th);
  inst(kind, r.x + u * c - v * s, r.y + u * s + v * c, z, r.th + dth, sx, sy, sz, 0, col);
}
// a track's predicted disc tt s ahead into PR, as the 2D map draws it (constant velocity unless a model predicts)
const PR = new Float64Array(3);
function v3Pred(t, tt) {
  if (P.agPred === 'custom' || (P.agPred === 'learned' && t.lp)) return PR.set(agPred(t, tt)); // the core's (a small array)
  const cv = P.agPred !== 'static' ? tt : 0;
  PR[0] = t.x + t.vx * cv;
  PR[1] = t.y + t.vy * cv;
  PR[2] = t.r + P.agGrow * cv;
}

// ---------- the marks of the shown state ----------
// [V3.layers key, key swatch class, swatch style, key text] (explainer s6 r2)
const V3_KEY = [
  ['obstacles', 'blk', 'background:var(--obst);border-color:var(--obst-edge)', 'Obstacle: solid from the floor up'],
  ['robot', 'disc', 'background:var(--ink)', 'Robot: where it really is'],
  ['est', 'ring dash', 'border-color:var(--accent)', 'Outline: where it thinks it is'],
  ['people', 'disc', 'background:var(--warn)', 'Person'],
  ['lidar', 'blk', 'background:var(--amber);opacity:.35', 'Lidar: the one slice it sees'],
  ['hits', 'dot', 'background:var(--amber)', 'Hits, placed where it thinks it is; off the wall = pose error'],
  ['sonar', 'blk', 'background:var(--ok);opacity:.4', 'Sonar ring'],
  ['radar', 'dot dia', 'background:var(--radar)', 'Radar: field of view and detections with their radial velocity'],
  ['goals', 'ring', 'border-color:var(--ink)', 'Goal, numbered'],
  ['plan', '', 'border-color:var(--accent)', 'Path'],
  ['beacons', 'dot dia', 'background:var(--beacon)', 'Beacon'],
  ['trails', '', 'border-color:var(--ink)', 'Trails: solid = truth, dashed = estimate'],
  ['tracks', 'ring', 'border-color:var(--warn)', 'Agents: tracks (grey dotted while tentative)'],
  ['predictions', 'ring dash', 'border-color:var(--warn)', 'Predictions: where each track will be in 1 s, 2 s, …'],
  // mapping mode (s16 r5, r6)
  ['mapFloor', 'blk', 'background:var(--unknown);border-color:var(--occ)', "Floor: the robot's map (grey: not seen yet)"],
  ['mapped', 'blk', 'background:var(--occ)', 'Blocks: walls it has mapped'],
  ['ghost', 'dash', 'border-color:var(--muted)', 'Outlines: the real walls (Ghost layer)'],
  ['mapNow', '', 'display:none', "Robot's map: as now, not as at this moment"]
];
V3.layers = Object.fromEntries(V3_KEY.map(k => [k[0], false]));
// the 2D layers the 3D view draws too; any other shown layer is keyed "in 2D only"
const V3_LAYERS3D = ['lidar', 'sonar', 'radar', 'trail', 'agents', 'ghost'];
// tracks (dotted while tentative) and their predicted discs: strokes k times as wide; with col (the halo) only the
// rings at the people's feet, in col
function v3Tracks(k, col) {
  const lw = DRAW.lw,
    c = (n, a) => col || tkc(n, a),
    Ly = V3.layers;
  for (let i = 0; i < S.agents.tracks.length; i++) {
    const t = S.agents.tracks[i];
    Ly.tracks = true;
    if (!t.conf) {
      fring(t.x, t.y, t.r, k * lw, c('muted', 0.8), 2 * lw, 0);
      continue;
    }
    if (col) {
      fring(t.x, t.y, t.r, 2 * k * lw, col, 0, 0);
      continue;
    }
    v3Pred(t, P.agT);
    fseg(t.x, t.y, PR[0], PR[1], 1.2 * k * lw, c('warn', 0.75));
    for (let j = 1; j <= P.agT + 1e-6; j++) {
      v3Pred(t, j);
      fring(PR[0], PR[1], PR[2], k * lw, c('warn', Math.max(0.15, 0.6 - 0.1 * j)), 3 * lw, 0);
      Ly.predictions = true;
    }
    if (P.agPred === 'learned' && t.lp)
      for (let m = 0; m < t.lp.modes.length; m++) {
        const M = t.lp.modes[m];
        for (let j = 0; M.p >= 0.05 && j < M.pts.length; j++) {
          const a = j ? M.pts[j - 1] : null;
          fseg(a ? a[0] : t.x, a ? a[1] : t.y, M.pts[j][0], M.pts[j][1], (1 + 2.5 * M.p) * k * lw, c('warn', 0.25 + 0.7 * M.p));
        }
      }
    fring(t.x, t.y, t.r, 2 * k * lw, c('warn', 1), 0, 0);
  }
}
// s17 r6: while the run plays, the robot is drawn between its last two ticks (by the time since the last one, loop.js's
// acc), so that it moves every frame; paused, stepped, scrubbed or replayed it is the tick's pose. A jump (a reset, a
// level, a kidnap, a pose set) is shown at once. One object, reused.
const RI = {x: 0, y: 0, th: 0, d: 0},
  RQ = {k: -1, f: false, s: null, x: 0, y: 0, th: 0, d: 0, a: [0, 0, 0, 0]};
// the robot is drawn between ticks (running), or still is until one fill shows the tick's pose after the run
const v3Tween = () => (running && !REPLAY.active) || RQ.f;
function v3Robot(fill) {
  const r = S.robot,
    q = RQ,
    a = q.a;
  if (!(running && !REPLAY.active)) return ((q.k = -1), (q.f = !fill && q.f), r);
  q.f = true;
  const d = r.d || 0;
  if (q.k !== S.tick || q.s !== S || r.x !== q.x || r.y !== q.y || r.th !== q.th) {
    const n = S.tick - q.k,
      jump = q.s !== S || n < 1 || Math.hypot(r.x - q.x, r.y - q.y) > 0.4 * n;
    if (jump) ((a[0] = r.x), (a[1] = r.y), (a[2] = r.th), (a[3] = d));
    else ((a[0] = q.x), (a[1] = q.y), (a[2] = q.th), (a[3] = q.d));
    ((q.k = S.tick), (q.s = S), (q.x = r.x), (q.y = r.y), (q.th = r.th), (q.d = d));
  }
  const u = clamp(acc / DT, 0, 1);
  let dth = r.th - a[2];
  dth -= TAU * Math.round(dth / TAU);
  RI.x = a[0] + (r.x - a[0]) * u;
  RI.y = a[1] + (r.y - a[1]) * u;
  RI.th = a[2] + dth * u;
  RI.d = a[3] + (d - a[3]) * u;
  return RI;
}
function v3Fill() {
  fN = sN = DRAW.hN = DRAW.over = DRAW.nI.box = DRAW.nI.cyl = DRAW.nI.cap = 0;
  const Ly = V3.layers,
    lw = DRAW.lw,
    e = S.est,
    r = v3Robot(true),
    car = isCar(),
    shA = TK.dark ? 0.35 : 0.18,
    peds = S.peds;
  for (let i = 0; i < V3_KEY.length; i++) Ly[V3_KEY[i][0]] = false;
  const map = P.per === 'mapping';
  Ly.obstacles = !map && S.shapes.length > 0;
  Ly.mapFloor = map;
  Ly.mapped = map && MAPV.list.length > 0;
  Ly.ghost = map && LAYERS.ghost && MESH.nGhost > 0;
  Ly.mapNow = map && !!replayFrame(); // frameView keeps the live S.lo (s16 r5)
  if (LAYERS.trail && S.trailT.length > 1) {
    fpoly(S.trailT, lw, tkc('ink', 0.45), 0, 0.1);
    fpoly(S.trailE, lw, tkc('accent', 0.7), 3 * lw, 0.1);
    Ly.trails = true;
  }
  // sonar: each cone where it was measured, to its reading (dashed when no echo came back), and the returned arc
  if (LAYERS.sonar && P.sonar && S.sonArcs) {
    const old = S.t - 2 * sonCycle() - 1e-6;
    for (let i = 0; i < S.sonArcs.length; i++) {
      const s = S.sonArcs[i];
      if (!s || s.t < old) continue;
      const a0 = s.th - s.w / 2,
        cl = !s.max ? tkc('ok', 0.45) : s.why === 'spec' ? tkc('warn', 0.6) : s.why === 'dead' ? tkc('bad', 0.7) : tkc('ok', 0.25);
      ffan(s.x, s.y, s.max ? P.sonMax : s.r, a0, a0 + s.w, tkc('ok', s.max ? 0.04 : 0.1), 8, 0.6 * lw, cl, s.max ? 3 * lw : 0);
      if (!s.max) ffan(s.x, s.y, s.r, a0, a0 + s.w, 0, 8, 2 * lw, tkc(s.why === 'xt' ? 'rose' : 'ok', 1), 0);
      Ly.sonar = true;
    }
  }
  // radar: the field of view from the estimate, each detection a diamond with its radial velocity over 0.5 s
  if (LAYERS.radar && radarOn() && S.radar) {
    const f = (P.radFov * Math.PI) / 360,
      c = tkc('radar', 1),
      s = 0.13 * DRAW.k;
    ffan(e.x, e.y, radReach(), e.th - f, e.th + f, tkc('radar', 0.05), 24, 0.8 * lw, tkc('radar', 0.35), 0);
    for (let i = 0; i < S.radar.det.length; i++) {
      const d = S.radar.det[i],
        L = 0.5 * d.v;
      if (Math.abs(L) > 0.02) fseg(d.x, d.y, d.x + L * Math.cos(e.th + d.b), d.y + L * Math.sin(e.th + d.b), 1.2 * lw, c);
      ftri(d.x + s, d.y, d.x, d.y + s, d.x - s, d.y, c);
      ftri(d.x + s, d.y, d.x - s, d.y, d.x, d.y - s, c);
    }
    Ly.radar = true;
  }
  // the plan: forward legs solid, reverse legs dashed, finished legs faded
  const pl = S.plan;
  if (pl && pl.segs && !(SP.on && SP.n < SP.tr.n))
    for (let i = 0; i < pl.segs.length; i++) {
      const g = pl.segs[i];
      fpoly(
        g.pts,
        (i === S.segIdx ? 2.4 : 1.6) * lw,
        tkc(g.dir > 0 ? 'accent' : 'warn', i < S.segIdx ? 0.3 : 1),
        g.dir < 0 ? 5 * lw : 0,
        0
      );
      Ly.plan = true;
    }
  DRAW.tA = fN;
  if (LAYERS.agents && S.agents && agOn()) v3Tracks(1, 0);
  DRAW.tB = fN;
  // goals: numbered discs, the active one in the ok colour, reached ones ticked, a heading arrow where one is asked
  const rw = 0.4 * DRAW.k;
  for (let i = 0; i < WPS.length; i++) {
    const w = WPS[i],
      q = S.fsm.queue.indexOf(i),
      active = q === 0 && S.fsm.state !== 'DONE',
      c = w.done ? tkc('muted', 0.6) : active ? tkc('ok', 1) : tkc('ink', 1),
      n = q >= 0 ? q + 1 : i + 1;
    fring(w.x, w.y, rw, (active ? 2.5 : 1.8) * lw, c, 0, tkc('map-bg', 1));
    if (w.done && !w.skipped)
      (fseg(w.x - 0.15, w.y, w.x - 0.03, w.y - 0.12, 1.8 * lw, c), fseg(w.x - 0.03, w.y - 0.12, w.x + 0.17, w.y + 0.13, 1.8 * lw, c));
    else if (!w.done) {
      if (n < 10) fdigit(w.x, w.y, 1.4 * rw, n, 0, c);
      else (fdigit(w.x, w.y, 1.4 * rw, Math.floor(n / 10) % 10, -0.4 * rw, c), fdigit(w.x, w.y, 1.4 * rw, n % 10, 0.4 * rw, c));
      if (w.th != null) {
        const ca = Math.cos(w.th),
          sa = Math.sin(w.th),
          t = rw + 0.45,
          b = t - 0.15;
        fseg(w.x + rw * ca, w.y + rw * sa, w.x + t * ca, w.y + t * sa, 1.8 * lw, c);
        ftri(
          w.x + t * ca,
          w.y + t * sa,
          w.x + b * ca - 0.1 * sa,
          w.y + b * sa + 0.1 * ca,
          w.x + b * ca + 0.1 * sa,
          w.y + b * sa - 0.1 * ca,
          c
        );
      }
    }
    Ly.goals = true;
  }
  // the estimated pose: the footprint's dashed outline on the floor, with a heading tick
  const ca = Math.cos(e.th),
    sa = Math.sin(e.th),
    ac = tkc('accent', 1);
  if (car) {
    const a = -CAR.rear,
      b = P.wheelbase + CAR.front,
      h = CAR.width / 2;
    dPh = 0;
    for (let k = 0; k < 4; k++) {
      const u0 = k === 1 || k === 2 ? b : a,
        u1 = k === 0 || k === 1 ? b : a,
        v0 = k < 2 ? -h : h,
        v1 = k === 0 || k === 3 ? -h : h;
      fdash(
        e.x + u0 * ca - v0 * sa,
        e.y + u0 * sa + v0 * ca,
        e.x + u1 * ca - v1 * sa,
        e.y + u1 * sa + v1 * ca,
        2 * lw,
        ac,
        4 * lw,
        2.5 * lw
      );
    }
    fseg(e.x, e.y, e.x + (b + 0.2) * ca, e.y + (b + 0.2) * sa, 2 * lw, ac);
  } else {
    fring(e.x, e.y, RR, 2 * lw, ac, 3.5 * lw, 0);
    fseg(e.x, e.y, e.x + 1.5 * RR * ca, e.y + 1.5 * RR * sa, 2 * lw, ac);
  }
  Ly.est = true;
  // people's walking direction (as in 2D); contact shadows of the people, the cars and the robot
  for (let i = 0; i < peds.length; i++) {
    const p = peds[i];
    if (p.car) fshadow(p.x, p.y, p.th, p.len / 2, p.wid / 2, 0.05, shA);
    else {
      fshadow(p.x, p.y, 0, p.r, p.r, p.r, shA);
      if (p.vx || p.vy) fseg(p.x, p.y, p.x + p.vx * 0.8, p.y + p.vy * 0.8, 1.5 * lw, tkc('warn', 1));
    }
  }
  const off = car ? carLen() / 2 - CAR.rear : 0,
    rcx = r.x + off * Math.cos(r.th),
    rcy = r.y + off * Math.sin(r.th);
  fshadow(rcx, rcy, r.th, car ? carLen() / 2 : RR, car ? CAR.width / 2 : RR, car ? 0.05 : RR, shA);
  // the tracks again, drawn after the solids only where a body hides them (C33): a halo in the floor's colour, so
  // that the rings read over a person of their own colour, then the same marks (tA to tB) a second time
  DRAW.xA = fN;
  if (Ly.tracks) v3Tracks(2.6, tkc('map-bg', 0.9));
  DRAW.fA = fN;
  // the robot's top (at HEIGHTS.robot): a stripe from its pose to its front, like the 2D heading line
  const L = car ? 0.6 * carLen() - CAR.rear - 0.02 : 0.75 * RR;
  fseg(r.x, r.y, r.x + L * Math.cos(r.th), r.y + L * Math.sin(r.th), 0.07, tkc('map-bg', 1));
  DRAW.fB = fN;
  // the lidar: its one slice (at HEIGHTS.lidar) from the estimate to each hit, or to its reach where nothing came
  // back, so empty behind obstacles; and the hits where the core placed them (from the estimate, s6 r1)
  if (LAYERS.lidar && P.lidar) {
    const pts = S.scanPts,
      a0 = e.th - Math.PI,
      da = TAU / NBEAM,
      bp = P.agents === 'learned' && S.agents && S.agents.beamP,
      R = lidarReach();
    for (let k = 0; k < NBEAM; k++) {
      SL[3 * k] = e.x + R * Math.cos(a0 + k * da);
      SL[3 * k + 1] = e.y + R * Math.sin(a0 + k * da);
    }
    for (let i = 0; i < pts.length && i < NBEAM; i++) {
      const p = pts[i],
        b = p.length > 2 ? p[2] : Math.round((Math.atan2(p[1] - e.y, p[0] - e.x) - a0) / da),
        k = ((b % NBEAM) + NBEAM) % NBEAM,
        o = DRAW.hN++ * 3;
      SL[3 * k] = HV[o] = p[0];
      SL[3 * k + 1] = HV[o + 1] = p[1];
      HU[o + 2] = bp && bp[p.length > 2 ? p[2] : i] > S.agents.beamThr ? tkc('rose', 1) : tkc('amber', 1);
    }
    const c = tkc('amber', TK.dark ? 0.16 : 0.13);
    for (let k = 0; k < NBEAM; k++) {
      const j = (k + 1) % NBEAM;
      ftri(e.x, e.y, SL[3 * k], SL[3 * k + 1], SL[3 * j], SL[3 * j + 1], c);
    }
    Ly.lidar = true;
    Ly.hits = DRAW.hN > 0;
  }
  // solids: the robot (cylinder, or the car's body) with its lidar on top, people (capsules), cars, beacons (posts)
  if (car) {
    // body, cabin set back (its top at HEIGHTS.robot), four wheels (the front pair turned), a lit strip at the front
    const lc = carLen(),
      w = CAR.width / 2;
    inst('box', rcx, rcy, 0.02, r.th, lc, CAR.width, 0.13, 0, TK.f.ink);
    rpart(r, 'box', 0.375 * lc - CAR.rear, 0, 0, 0.45 * lc, 0.8 * CAR.width, HEIGHTS.robot - 0.15, 0.15, TK.f.muted);
    rpart(r, 'box', lc - CAR.rear - 0.01, 0, 0, 0.04, 0.8 * CAR.width, 0.09, 0.08, TK.f['map-bg']);
    for (let i = 0; i < 4; i++) rpart(r, 'box', i & 1 ? P.wheelbase : 0, i & 2 ? w : -w, i & 1 ? r.d : 0, 0.2, 0.05, 0.14, 0, TK.f.muted);
  } else {
    // base, a narrower deck (its top at HEIGHTS.robot), two wheels at the sides, a lit bumper at the front
    inst('cyl', r.x, r.y, 0, 0, RR, RR, 0.12, 0, TK.f.ink);
    inst('cyl', r.x, r.y, 0.12, 0, 0.78 * RR, 0.78 * RR, HEIGHTS.robot - 0.12, 0, TK.f.ink);
    rpart(r, 'box', RR - 0.015, 0, 0, 0.05, 0.2, 0.06, 0.04, TK.f['map-bg']);
    rpart(r, 'box', 0, RR - 0.01, 0, 0.18, 0.05, 0.14, 0, TK.f.muted);
    rpart(r, 'box', 0, 0.01 - RR, 0, 0.18, 0.05, 0.14, 0, TK.f.muted);
  }
  if (P.lidar) inst('cyl', r.x, r.y, HEIGHTS.robot, 0, 0.08, 0.08, 1.5 * (HEIGHTS.lidar - HEIGHTS.robot), 0, TK.f.amber);
  Ly.robot = true;
  for (let i = 0; i < peds.length; i++) {
    const p = peds[i];
    if (p.car) inst('box', p.x, p.y, 0, p.th, p.len, p.wid, HEIGHTS.carAgent, 0, TK.f.warn);
    else inst('cap', p.x, p.y, 0, 0, p.r, p.r, p.r, Math.max(0, HEIGHTS.person - 2 * p.r), TK.f.warn);
    Ly.people = true;
  }
  if (P.bOff !== DRAW.bOff) ((DRAW.bOff = P.bOff), (DRAW.off = beaconsOff())); // a new Set only when the list changes
  for (let i = 0; i < S.beacons.length; i++) {
    const b = S.beacons[i],
      sw = DRAW.off.has(b.id),
      col = sw ? TK.f.muted : S.bDown && S.bDown[b.id] ? TMP3 : TK.f.beacon;
    for (let j = 0; j < 3; j++) TMP3[j] = TK.f.beacon[j] + (TK.f['map-bg'][j] - TK.f.beacon[j]) * 0.55; // an outage: paler
    inst('box', b.x, b.y, 0, Math.PI / 4, 0.24, 0.24, HEIGHTS.beacon, 0, col);
    Ly.beacons = true;
  }
  // what was drawn, for __v3.snapshot()
  SNAP.t = S.t;
  SNAP.tick = S.tick;
  SNAP.n = Math.min(peds.length, INST_CAP);
  SNAP.nShapes = MESH.nShapes;
  SNAP.fw = MESH.w;
  SNAP.fh = MESH.h;
  SNAP.nHits = DRAW.hN;
  SNAP.drew = true;
  SNAP.r[0] = r.x;
  SNAP.r[1] = r.y;
  SNAP.r[2] = r.th;
  SNAP.r[3] = e.x;
  SNAP.r[4] = e.y;
  SNAP.r[5] = e.th;
  for (let i = 0; i < SNAP.n; i++) {
    const p = peds[i],
      o = i * 6;
    SNAP.p[o] = p.x;
    SNAP.p[o + 1] = p.y;
    SNAP.p[o + 2] = p.car ? 1 : 0;
    SNAP.p[o + 3] = p.car ? p.th : 0;
    SNAP.p[o + 4] = p.car ? p.len : 0;
    SNAP.p[o + 5] = p.car ? p.wid : 0;
  }
  DRAW.fN = fN;
  DRAW.sN = sN;
}

// ---------- the camera ----------
// The default orbit (ux s7 r2): at the world's centre from the south, pitch 55°, field of view 45°, at the least
// distance that shows the whole world, walls' tops included, at this aspect ratio. yaw: where the camera is, seen from
// the target (degrees counter-clockwise from +x).
function orbitDefault(asp) {
  const p = (ORBIT.pitch * Math.PI) / 180,
    t = Math.tan((ORBIT.fov * Math.PI) / 360);
  let d = 0;
  for (let i = 0; i < 8; i++) {
    const qx = (i & 1 ? W : 0) - W / 2,
      qy = (i & 2 ? H : 0) - H / 2,
      qz = i & 4 ? HEIGHTS.wall : 0,
      depth = qy * Math.cos(p) - qz * Math.sin(p), // along the view direction (0, cos p, −sin p)
      up = qy * Math.sin(p) + qz * Math.cos(p);
    d = Math.max(d, Math.abs(qx) / (t * asp) - depth, Math.abs(up) / t - depth);
  }
  ORBIT.dist = d;
  ORBIT.tx = W / 2;
  ORBIT.ty = H / 2;
  return ORBIT;
}
function v3Camera(w, h) {
  const asp = w / Math.max(1, h);
  if (!CAM.user) {
    const o = orbitDefault(asp),
      p = (o.pitch * Math.PI) / 180,
      y = (o.yaw * Math.PI) / 180;
    m4look(
      CAM.view,
      o.tx + o.dist * Math.cos(p) * Math.cos(y),
      o.ty + o.dist * Math.cos(p) * Math.sin(y),
      o.dist * Math.sin(p),
      o.tx,
      o.ty,
      0
    );
    CAM.fov = (o.fov * Math.PI) / 180;
    CAM.near = Math.max(0.05, o.dist * 0.02);
    CAM.far = o.dist * 2 + 2 * Math.hypot(W, H);
  }
  m4persp(CAM.proj, CAM.fov, asp, CAM.near, CAM.far);
  m4mul(CAM.vp, CAM.proj, CAM.view);
  CAM.asp = asp;
  CAM.hpx = h / (2 * Math.tan(CAM.fov / 2)); // pixels per metre at depth 1
  // the numbers on the floor read upright: their "up" is the camera's forward direction along the floor
  let fx = -CAM.view[2],
    fy = -CAM.view[6];
  if (fx * fx + fy * fy < 1e-6) ((fx = CAM.view[1]), (fy = CAM.view[5]));
  const l = Math.sqrt(fx * fx + fy * fy) || 1;
  CAM.rx = fy / l;
  CAM.ry = -fx / l;
}
// the camera for the canvas as it is now (pick and project between frames)
function v3CamNow() {
  const r = V3.cv && V3.cv.getBoundingClientRect();
  if (r && r.width) v3Camera(r.width, r.height);
  return r && r.width ? r : null;
}

// ---------- the fade (s15): a block between the camera and the robot drawn at 25 % ----------
// Each frame, the blocks that a segment from the camera to the robot's centre (at HEIGHTS.robot / 2) or its top passes
// through; each block's p eases to 1 (hidden) or back to 0 in 120 ms, a cut with reduced motion or after a rebuild.
// While one eases the loop draws every frame (FADE.anim), so the time between frames is the real one.
const FADE = {ids: new Int32Array(64), a: new Float32Array(64), n: 0, t: 0, anim: false, off: false};
Object.assign(FADE, {e: new Float64Array(3), d: new Float64Array(3), s: new Float64Array(2)});
// the segment's span [s0, s1] (of 0–1) narrowed to lo ≤ o + s·d ≤ hi; false when empty
function slab(o, d, lo, hi) {
  const T = FADE.s;
  if (Math.abs(d) < 1e-12) return o >= lo && o <= hi;
  const a = (lo - o) / d,
    b = (hi - o) / d;
  T[0] = Math.max(T[0], Math.min(a, b));
  T[1] = Math.min(T[1], Math.max(a, b));
  return T[0] <= T[1];
}
// does the segment FADE.e + s·FADE.d (0 ≤ s ≤ 1) pass through block s, h high
function segHit(s, h) {
  const e = FADE.e,
    d = FADE.d,
    T = FADE.s;
  T[0] = 0;
  T[1] = 1;
  if (!slab(e[2], d[2], 0, h)) return false;
  if (s.t === 'r') return slab(e[0], d[0], s.x, s.x + s.w) && slab(e[1], d[1], s.y, s.y + s.h);
  const ox = e[0] - s.x,
    oy = e[1] - s.y,
    a = d[0] * d[0] + d[1] * d[1],
    b = ox * d[0] + oy * d[1],
    c = ox * ox + oy * oy - s.r * s.r,
    q = b * b - a * c;
  if (a < 1e-12) return c <= 0;
  return q >= 0 && Math.max(T[0], (-b - Math.sqrt(q)) / a) <= Math.min(T[1], (-b + Math.sqrt(q)) / a);
}
function v3Fade(B) {
  const F = FADE,
    V = CAM.view,
    r = v3Robot(),
    now = performance.now(),
    off = isCar() ? carLen() / 2 - CAR.rear : 0,
    step = B.snap || camRM.matches ? 1 : (F.anim ? Math.min(now - F.t, 150) : 16.7) / 120; // a first step: one frame
  F.t = now;
  B.snap = false;
  F.n = 0;
  F.anim = false;
  for (let i = 0; i < 3; i++) F.e[i] = -(V[4 * i] * V[12] + V[4 * i + 1] * V[13] + V[4 * i + 2] * V[14]); // the camera
  const dx = r.x + off * Math.cos(r.th) - F.e[0],
    dy = r.y + off * Math.sin(r.th) - F.e[1];
  for (let k = 0; k < B.list.length; k++) {
    const s = B.list[k];
    let hit = false;
    for (let w = 0.5; !F.off && !hit && w <= 1; w += 0.5) {
      F.d[0] = dx;
      F.d[1] = dy;
      F.d[2] = w * HEIGHTS.robot - F.e[2]; // at half and full robot height
      hit = segHit(s, shapeTop(s));
    }
    const p = (B.p[k] = clamp(B.p[k] + (hit ? step : -step), 0, 1));
    if (p > 0 && F.n < 64) ((F.ids[F.n] = k), (F.a[F.n++] = 1 - 0.75 * p * p * (3 - 2 * p)));
    if (p > 0 && p < 1) F.anim = true;
  }
}
// a block list's chunks without its faded blocks, or (fade) only those, each at its opacity; in COL4's colour
function blocks(gl, pr, B, fade) {
  const F = FADE;
  for (let c = 0, f = 0; c < B.chunks.length; c++) {
    const C = B.chunks[c];
    if (fade && !(f < F.n && B.ch[F.ids[f]] === c)) continue;
    bind(gl, 'lit', C.vb);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, C.ib);
    let from = 0;
    for (; f < F.n && B.ch[F.ids[f]] === c; f++) {
      const k = F.ids[f],
        i0 = B.i0[k];
      if (fade) ((COL4[3] = F.a[f]), gl.uniform4fv(pr.u.uCol, COL4), gl.drawElements(gl.TRIANGLES, B.ni[k], gl.UNSIGNED_SHORT, 2 * i0));
      else (i0 > from && gl.drawElements(gl.TRIANGLES, i0 - from, gl.UNSIGNED_SHORT, 2 * from), (from = i0 + B.ni[k]));
    }
    if (!fade && C.n > from) gl.drawElements(gl.TRIANGLES, C.n - from, gl.UNSIGNED_SHORT, 2 * from);
  }
}

// ---------- the frame ----------
// [location, size, type (5126 float, 5121 unsigned byte), normalized, offset] × n
const AT = {
  lit: [A_POS, 3, 5126, 0, 0, A_B, 3, 5126, 0, 12],
  inst: [A_POS, 3, 5126, 0, 0, A_B, 3, 5126, 0, 12, A_C, 2, 5126, 0, 24],
  flat: [A_POS, 2, 5126, 0, 0, A_B, 2, 5126, 0, 8, A_C, 2, 5126, 0, 16, A_COL, 4, 5121, 1, 24],
  shadow: [A_POS, 2, 5126, 0, 0, A_B, 2, 5126, 0, 8, A_C, 4, 5126, 0, 16],
  pts: [A_POS, 2, 5126, 0, 0, A_COL, 4, 5121, 1, 8],
  line: [A_POS, 3, 5126, 0, 0],
  occ: [A_POS, 2, 5126, 0, 0]
};
const STRIDE = {lit: 24, inst: 32, flat: 28, shadow: 32, pts: 12, line: 12, occ: 28};
// binds a program with the camera, the light and the label turn, and a buffer laid out for it
function use(gl, name, buf) {
  const pr = V3.prog[name],
    a = AT[name];
  glUse(gl, pr);
  gl.uniformMatrix4fv(pr.u.uVP, false, CAM.vp);
  if (pr.u.uL) (gl.uniform3fv(pr.u.uL, LIGHT_DIR), gl.uniform3fv(pr.u.uK, LIGHT_HEMI));
  if (pr.u.uR) ((UV2[0] = CAM.rx), (UV2[1] = CAM.ry), gl.uniform2fv(pr.u.uR, UV2), gl.uniform1i(pr.u.uTex, 0));
  if (buf) bind(gl, name, buf);
  return pr;
}
function bind(gl, name, buf) {
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  for (let i = 0, a = AT[name]; i < a.length; i += 5) gl.vertexAttribPointer(a[i], a[i + 1], a[i + 2], !!a[i + 3], STRIDE[name], a[i + 4]);
}
function flat(gl, pr, z, from, to) {
  if (to <= from) return;
  gl.uniform1f(pr.u.uZ, z);
  gl.drawArrays(gl.TRIANGLES, from, to - from);
}
function lines(gl, buf, n, tok) {
  const pr = use(gl, 'line', buf);
  COL4.set(TK.f[tok]);
  COL4[3] = 1;
  gl.uniform4fv(pr.u.uCol, COL4);
  gl.drawArrays(gl.LINES, 0, n);
}
function solids(gl, pr, kind) {
  const n = DRAW.nI[kind],
    U = V3.unit[kind];
  if (!n) return;
  bind(gl, 'inst', U.vb);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, U.ib);
  for (let b = 0; b * INST_K < n; b++) {
    gl.uniform4fv(pr.u.uI, VIEWS[kind][b]);
    gl.drawElements(gl.TRIANGLES, U.ni * Math.min(INST_K, n - b * INST_K), gl.UNSIGNED_SHORT, 0);
  }
}
function upload(gl, b, vs, n) {
  gl.bindBuffer(gl.ARRAY_BUFFER, b);
  gl.bufferSubData(gl.ARRAY_BUFFER, 0, viewFor(vs, n));
}
function v3Frame() {
  const gl = V3.gl,
    cv = V3.cv,
    w = Math.max(1, Math.round(cv.clientWidth * DG.scale)),
    h = Math.max(1, Math.round(cv.clientHeight * DG.scale));
  if (cv.width !== w || cv.height !== h) ((cv.width = w), (cv.height = h));
  if (DRAW.tok && !(DRAW.tok = false) && tkRead()) DRAW.s = null;
  DRAW.k = clamp(Math.max(W / 24, H / 16), 1, 2);
  DRAW.lw = 0.035 * DRAW.k;
  const built = meshScene(gl),
    map = P.per === 'mapping',
    B = map ? MAPV : MESH;
  if (built >= 0) ((DRAW.buildMs = built), (DRAW.s = null));
  // refill when the shown state changed (another tick or frame, the goals) or the page said so (V3.dirty)
  const refill = V3.dirty || DRAW.s !== S || DRAW.tick !== S.tick || DRAW.wps !== WPS || DRAW.nw !== WPS.length || v3Tween();
  if (map && meshMap(gl, refill) >= 0) V3.layers.mapped = MAPV.list.length > 0; // the key; the marks need no refill
  if (refill) {
    DRAW.s = S;
    DRAW.tick = S.tick;
    DRAW.wps = WPS;
    DRAW.nw = WPS.length;
    V3.dirty = false;
    v3Fill();
    upload(gl, V3.buf.flat, VIEWS.f, DRAW.fN * FLAT_FS);
    upload(gl, V3.buf.shadow, VIEWS.s, DRAW.sN * 8);
    upload(gl, V3.buf.hits, VIEWS.h, DRAW.hN * 3);
  }
  v3Camera(w, h);
  v3Fade(B);
  DRAW.ver = CAM.ver;
  DRAW.w = w;
  DRAW.h = h;
  gl.viewport(0, 0, w, h);
  gl.clearColor(TK.f.bg[0], TK.f.bg[1], TK.f.bg[2], 1);
  gl.depthMask(true);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  // 1. the floor and what lies on it, in order, without depth: it is all at z = 0, and whatever stands on it covers it
  gl.disable(gl.DEPTH_TEST);
  gl.enable(gl.BLEND);
  gl.bindTexture(gl.TEXTURE_2D, V3.tex);
  let pr;
  if (map) {
    // the robot's map (s16 r1), then over it the true walls' outlines while the Ghost layer is on (r3)
    pr = use(gl, 'occ', MESH.floor);
    gl.uniform2f(pr.u.uS, W, H);
    gl.bindTexture(gl.TEXTURE_2D, MAPV.tex);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.bindTexture(gl.TEXTURE_2D, V3.tex);
  } else flat(gl, (pr = use(gl, 'flat', MESH.floor)), 0, 0, 6);
  lines(gl, MESH.grid, MESH.nGrid, 'grid');
  pr = use(gl, 'flat', MESH.floor);
  flat(gl, pr, 0, 6, MESH.nFloor);
  if (map && LAYERS.ghost) flat(gl, use(gl, 'flat', MESH.ghost), 0, 0, MESH.nGhost);
  if (DRAW.sN) (use(gl, 'shadow', V3.buf.shadow), gl.drawArrays(gl.TRIANGLES, 0, DRAW.sN));
  pr = use(gl, 'flat', V3.buf.flat);
  flat(gl, pr, 0.01, 0, DRAW.xA);
  // 2. solids with depth; their faces pushed back a little so that edges and the robot's top stripe win
  gl.enable(gl.DEPTH_TEST);
  gl.disable(gl.BLEND);
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(1, 1);
  // the blocks: the true shapes, or in mapping mode the mapped cells (s16 r2); the faded ones are drawn last
  pr = use(gl, 'lit');
  COL4.set(map ? TK.f.occ : TK.f.obst);
  COL4[3] = 1;
  gl.uniform4fv(pr.u.uCol, COL4);
  blocks(gl, pr, B, false);
  pr = use(gl, 'inst');
  solids(gl, pr, 'box');
  solids(gl, pr, 'cyl');
  solids(gl, pr, 'cap');
  gl.disable(gl.POLYGON_OFFSET_FILL);
  lines(gl, B.edges, B.nEdge, 'obst-edge');
  gl.enable(gl.BLEND);
  // the tracks where a solid is in front of them (its depth nearer than theirs): seen through it (C33)
  if (DRAW.fA > DRAW.xA && !DRAW.noX) {
    gl.depthFunc(gl.GREATER);
    gl.depthMask(false);
    pr = use(gl, 'flat', V3.buf.flat);
    flat(gl, pr, 0.01, DRAW.xA, DRAW.fA);
    flat(gl, pr, 0.01, DRAW.tA, DRAW.tB);
    gl.depthFunc(gl.LEQUAL);
    gl.depthMask(true);
  }
  if (DRAW.hN) {
    pr = use(gl, 'pts', V3.buf.hits);
    gl.uniform1f(pr.u.uZ, HEIGHTS.lidar);
    UV2[0] = 0.09 * DRAW.k * CAM.hpx;
    UV2[1] = 3 * DG.scale;
    gl.uniform2fv(pr.u.uS, UV2);
    gl.drawArrays(gl.POINTS, 0, DRAW.hN);
  }
  pr = use(gl, 'flat', V3.buf.flat);
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(-1, -2);
  flat(gl, pr, HEIGHTS.robot, DRAW.fA, DRAW.fB);
  gl.disable(gl.POLYGON_OFFSET_FILL);
  // 3. the lidar slice: translucent, behind whatever is in front of it, hiding nothing
  gl.depthMask(false);
  flat(gl, pr, HEIGHTS.lidar, DRAW.fB, DRAW.fN);
  // 4. the faded blocks (s15) over all that is behind them, front faces only (one layer each), and their edges again
  // at full opacity on top (r3)
  if (FADE.n) {
    gl.enable(gl.CULL_FACE);
    pr = use(gl, 'lit');
    COL4.set(map ? TK.f.occ : TK.f.obst);
    blocks(gl, pr, B, true);
    gl.disable(gl.CULL_FACE);
    lines(gl, B.edges, B.nEdge, 'obst-edge');
  }
}

// ---------- the rate (s11 r4–r8): late frames, the render scale and 30 Hz ----------
const DG = {levels: [2, 1.5, 1, 0.75], list: [1], li: 0, scale: 1, hz: 60, fixed: false, late: new Uint8Array(60), wi: 0, wn: 0, nLate: 0};
Object.assign(DG, {wait: 60, okRun: 0, probe: 600, trial: false, frames: 0, upAt: -1e9, slowMs: 0});
// the steps from min(devicePixelRatio, 2) down
function dgStart() {
  const s = Math.min(window.devicePixelRatio || 1, 2);
  Object.assign(DG, {list: [s].concat(DG.levels.filter(l => l < s - 1e-9)), li: 0, scale: s, hz: 60, probe: 600, trial: false});
  dgWindow();
  dgChip();
}
// after any step: an empty window, and 60 frames before the next judgement
function dgWindow() {
  Object.assign(DG, {wi: 0, wn: 0, nLate: 0, wait: 60, okRun: 0});
}
function dgSet(li, hz) {
  const same = DG.list[li] === DG.scale && hz === DG.hz;
  Object.assign(DG, {li, scale: DG.list[li], hz});
  dgWindow();
  if (same) return;
  dgChip();
  window.dispatchEvent(new CustomEvent('v3degrade', {detail: {scale: DG.scale, hz}}));
}
// one judged frame's rAF interval [ms]: late beyond 1.25 periods; over 250 ms (a hidden tab) it does not count
function dgJudge(dt) {
  if (!(dt > 0) || dt > 250) return;
  const late = dt > 1250 / DG.hz ? 1 : 0;
  DG.frames++;
  DG.nLate += late - (DG.wn === 60 ? DG.late[DG.wi] : 0);
  DG.wn = Math.min(60, DG.wn + 1);
  DG.late[DG.wi] = late;
  DG.wi = (DG.wi + 1) % 60;
  DG.okRun = late ? 0 : DG.okRun + 1;
  if (DG.fixed) return;
  if (DG.wait > 0) DG.wait--;
  // a step up that stood 60 frames held: the next probe waits 600 frames again
  if (DG.trial && DG.frames - DG.upAt > 60) ((DG.trial = false), (DG.probe = 600));
  if (!DG.wait && DG.nLate >= 6) {
    // down within 60 frames of a step up: that probe failed, so the next one waits twice as long
    if (DG.trial) ((DG.trial = false), (DG.probe = Math.min(2 * DG.probe, 3600)));
    if (DG.li < DG.list.length - 1) dgSet(DG.li + 1, DG.hz);
    else if (DG.hz === 60) dgSet(DG.li, 30);
    // at the lowest scale and rate nothing is left to lower; the run of frames on time is kept
  } else if (DG.okRun >= Math.min(DG.probe, 60 * DG.hz) && (DG.hz < 60 || DG.li > 0)) {
    // the wait is at most 60 s at the rate it is counted at (1800 frames at 30 Hz, 3600 at 60 Hz)
    DG.upAt = DG.frames;
    DG.trial = true;
    dgSet(DG.hz < 60 ? DG.li : DG.li - 1, 60);
  }
}
function dgChip() {
  const c = $('#v3-chip');
  if (!c) return;
  c.hidden = !(V3.on && (DG.li > 0 || DG.hz < 60));
  c.textContent = `Lower resolution (×${+DG.scale.toFixed(2)})${DG.hz < 60 ? ', 30 Hz,' : ''} to keep up`;
}
// the 3D draws' JavaScript times, the last 600
const ST = {ms: new Float64Array(600), i: 0, n: 0, sort: new Float64Array(600)};
function stats() {
  const n = ST.n,
    a = ST.sort.subarray(0, n);
  a.set(ST.ms.subarray(0, n));
  a.sort();
  const q = f => (n ? +a[Math.min(n - 1, Math.floor(f * n))].toFixed(3) : 0);
  return {n, p50: q(0.5), p95: q(0.95), max: q(1), late: DG.nLate, scale: DG.scale, hz: DG.hz, lost: V3.lost};
}

// ---------- once per rAF (loop.js) ----------
const RAF = {n: 0, t1: 0, t2: 0, active: 0};
function draw3dMaybe(ts) {
  if (!V3.on || V3.lost || !V3.gl) return;
  const cv = V3.cv,
    t1 = RAF.t1,
    t2 = RAF.t2,
    f = replayFrame();
  RAF.t2 = t1;
  RAF.t1 = ts;
  if (!cv.clientWidth || !cv.clientHeight || (DG.hz === 30 && ++RAF.n % 2)) return; // 30 Hz: every other rAF
  const moved = CAM.ver !== DRAW.ver;
  // judged while something moves (a run, a replay playing, the camera), rAF to rAF (two rAFs at 30 Hz)
  if (running || REPLAY.playing || moved) RAF.active = 30;
  if (RAF.active > 0) (RAF.active--, dgJudge(ts - (DG.hz === 30 ? t2 : t1)));
  if (
    V3.dirty ||
    moved ||
    v3Tween() ||
    FADE.anim ||
    (P.per === 'mapping' && (dirty.occ || MAPV.due) && ts - MAPV.t >= 500) ||
    DRAW.tok ||
    !SNAP.drew ||
    DRAW.tick !== (f ? f.tick : S.tick) ||
    DRAW.w !== Math.max(1, Math.round(cv.clientWidth * DG.scale)) ||
    DRAW.h !== Math.max(1, Math.round(cv.clientHeight * DG.scale))
  )
    draw3dNow();
  if (DG.slowMs) for (const until = performance.now() + DG.slowMs; performance.now() < until;);
  if (V3UI.statsOn && ++RAF.st % 30 === 0) V3UI.stats.textContent = v3StatsText();
}
RAF.st = 0;
function draw3dNow() {
  if (!V3.on || V3.lost || !V3.gl || !V3.cv.clientWidth) return false;
  const t0 = performance.now();
  withShownState(v3Frame);
  ST.ms[ST.i] = performance.now() - t0;
  ST.i = (ST.i + 1) % 600;
  ST.n = Math.min(600, ST.n + 1);
  return true;
}
// at the page's refresh (loop.js, every third rAF): the key, when what it lists changed
function v3Refresh() {
  if (V3.on) v3KeySync();
}

// ---------- over the view: caption (sim s5 r4), key (explainer s6), degrade chip, lost state, &v3stats ----------
const V3_NOTE = `The simulation is flat (2D). Heights are drawn, not sensed: the lidar sees one flat slice at ${HEIGHTS.lidar.toFixed(2)} m; the sonar and radar are flat too.`;
const V3UI = {keySig: '', statsOn: false};
{
  const mw = $('.mapwrap'),
    el = (tag, id, cls, html) => {
      const e = document.createElement(tag);
      Object.assign(e, {id, className: cls, innerHTML: html, hidden: true});
      return mw.appendChild(e);
    };
  V3UI.cap = el('p', 'v3-note', 'v3cap', '');
  V3UI.cap.textContent = V3_NOTE; // placed with the camera's controls (ui/v3-cam.js)
  V3UI.chip = el('div', 'v3-chip', 'v3chip', '');
  V3UI.chip.setAttribute('role', 'status');
  V3UI.lost = el(
    'div',
    'v3-lost',
    'v3lost',
    '<div class="v3lost-box" role="alert"><p>The 3D view stopped: the browser took back its graphics memory.</p><div><button type="button" class="btn primary" id="v3-restore">Restore 3D</button><button type="button" class="btn" id="v3-back">Back to 2D</button></div></div>'
  );
  V3UI.stats = el('div', 'v3-stats', 'v3stats', '');
  V3UI.key = $('#legend').appendChild(document.createElement('div'));
  Object.assign(V3UI.key, {id: 'legend3d', className: 'lg3'});
  $('#v3-restore').onclick = () => V3.restore();
  $('#v3-back').onclick = () => V3.back();
  const theme = () => (DRAW.tok = V3.dirty = true);
  new MutationObserver(theme).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', theme);
  // &v3stats in the hash: the draw times on the page (kept on once seen; the page rewrites its hash)
  const hs = () => (V3UI.statsOn = V3UI.statsOn || /[#&]v3stats\b/.test(location.hash)) && (V3UI.stats.hidden = !V3.on);
  window.addEventListener('hashchange', hs);
  hs();
}
function v3StatsText() {
  const s = stats();
  return `3D ${V3.kind} · draw p50 ${s.p50.toFixed(2)} p95 ${s.p95.toFixed(2)} max ${s.max.toFixed(2)} ms (${s.n}) · ×${s.scale} ${s.hz} Hz · late ${s.late}/60`;
}
// the key in 3D: the note first, each kind of mark drawn now, then each shown layer that 3D does not draw
// (its signature is two bit masks, so that an unchanged key costs no allocation)
function v3KeySync() {
  let a = 0,
    b = 0;
  for (let i = 0; i < V3_KEY.length; i++) if (V3.layers[V3_KEY[i][0]]) a |= 1 << i;
  for (let i = 0; i < LAYER_DEFS.length; i++) {
    const k = LAYER_DEFS[i][0];
    if (LAYERS[k] && !V3_LAYERS3D.includes(k) && layerStatus(k)[0]) b |= 1 << i;
  }
  if (V3UI.keyA === a && V3UI.keyB === b && V3UI.keySig) return;
  V3UI.keyA = a;
  V3UI.keyB = b;
  V3UI.keySig = 'set';
  const on = V3_KEY.filter((k, i) => (a >> i) & 1),
    only = LAYER_DEFS.filter((d, i) => (b >> i) & 1);
  V3UI.key.innerHTML =
    `<p class="lg3-note">${V3_NOTE}</p>` +
    on.map(([k, c, st, t]) => `<span data-k="${k}"><i class="${c}" style="${st}"></i>${t}</span>`).join('') +
    only.map(d => `<span class="lg3-2d" data-k="${d[0]}">${d[1]}: in 2D only</span>`).join('');
}
function v3Lost() {
  V3.lost = V3.dirty = true;
  V3UI.lost.hidden = !V3.on;
  window.dispatchEvent(new CustomEvent('v3lost'));
}
// the context is back (the browser's restore, or a new canvas): programs, buffers, meshes again, then the shown moment
function v3Restored() {
  try {
    glSetup(V3.gl);
  } catch (e) {
    return false;
  }
  V3.lost = false;
  V3.dirty = V3UI.lost.hidden = true;
  draw3dNow();
  window.dispatchEvent(new CustomEvent('v3restored'));
  return true;
}
// a new canvas and context in the old one's place, for a lost context the browser does not give back
function v3Fresh() {
  const c = V3.cv.cloneNode(false);
  delete c.dataset.v3;
  V3.cv.replaceWith(c);
  V3.cv = c;
  return !glStart(c) && v3Restored();
}

// ---------- the interface (docs/specs/3d-view.md "Interfaces between areas") ----------
Object.assign(V3, {
  // {ok, why}; the first call makes the context and compiles the shaders (tens of ms)
  available() {
    if (!V3.tried) ((V3.tried = true), (V3.cv = glCanvas()), (V3.why = glStart(V3.cv)));
    return {ok: !V3.why, why: V3.why};
  },
  // the 3D view (true) or the 2D map (false) in the map's slot; false when 3D cannot be shown
  show(on) {
    on = !!on;
    if (on && !V3.available().ok) return false;
    if (on !== V3.on) {
      V3.on = on;
      V3.mode = on ? '3d' : '2d';
      V3.cv.hidden = !on;
      $('#map').hidden = on;
      $('#legend').classList.toggle('is3d', on);
      V3.dirty = true;
      SNAP.drew = false;
      V3UI.keySig = '';
      if (on && !DG.fixed) dgStart();
      if (on)
        MAPV.key = ''; // the 2D map may have taken dirty.occ meanwhile
      else ((dirty.occ = true), draw());
    }
    V3UI.cap.hidden = !on;
    V3UI.lost.hidden = !(on && V3.lost);
    V3UI.stats.hidden = !(on && V3UI.statsOn);
    dgChip();
    return true;
  },
  // the camera from ux: a view matrix (column-major, rigid), vertical field of view [rad], near and far [m]
  setView(view, fovY, near, far) {
    let same = CAM.user && CAM.fov === fovY && CAM.near === near && CAM.far === far;
    for (let i = 0; same && i < 16; i++) same = CAM.view[i] === Math.fround(view[i]);
    if (same) return;
    CAM.view.set(view);
    Object.assign(CAM, {fov: fovY, near, far, user: true, ver: CAM.ver + 1});
  },
  // back to the default orbit framing
  defaultView: () => Object.assign(CAM, {user: false, ver: CAM.ver + 1}),
  orbitDefault, // (aspect) → {yaw, pitch, fov (degrees), dist (m), tx, ty (the target)}
  // the floor point (z = 0) under a client pixel; null when the ray misses the floor or lands outside the world
  pick(px, py) {
    const r = v3CamNow();
    if (!r) return null;
    const V = CAM.view,
      t = Math.tan(CAM.fov / 2),
      cx = (((px - r.left) / r.width) * 2 - 1) * t * CAM.asp,
      cy = (1 - ((py - r.top) / r.height) * 2) * t,
      // the camera's position and the ray's direction in the world (the view is a rotation R and a shift: R^T)
      e = [0, 1, 2].map(i => -(V[4 * i] * V[12] + V[4 * i + 1] * V[13] + V[4 * i + 2] * V[14])),
      d = [0, 1, 2].map(i => V[4 * i] * cx + V[4 * i + 1] * cy - V[4 * i + 2]);
    if (d[2] > -1e-9) return null;
    const x = e[0] - (e[2] / d[2]) * d[0],
      y = e[1] - (e[2] / d[2]) * d[1];
    return x < 0 || y < 0 || x > W || y > H ? null : {x, y};
  },
  // a scene point to client pixels; null behind the camera
  project(x, y, z) {
    const r = v3CamNow(),
      M = CAM.vp;
    if (!r) return null;
    const w = M[3] * x + M[7] * y + M[11] * z + M[15];
    if (w <= 0) return null;
    return [
      r.left + (1 + (M[0] * x + M[4] * y + M[8] * z + M[12]) / w) * 0.5 * r.width,
      r.top + (1 - (M[1] * x + M[5] * y + M[9] * z + M[13]) / w) * 0.5 * r.height
    ];
  },
  status: () => ({scale: DG.scale, hz: DG.hz, lost: V3.lost}),
  // brings a lost context back: the browser's restore, or after 1.5 s a new canvas; resolves true when the view
  // draws again, false when it could not (ux counts those)
  restore() {
    if (!V3.lost) return Promise.resolve(true);
    return new Promise(res => {
      const ok = () => (clearTimeout(tm), res(true));
      addEventListener('v3restored', ok, {once: true});
      const tm = setTimeout(() => (removeEventListener('v3restored', ok), res(v3Fresh())), 1500);
      try {
        V3.loseExt.restoreContext();
      } catch (e) {
        /* not a loss the extension made: the browser restores, or not */
      }
    });
  },
  // "Back to 2D" on the lost state (ux may replace it, to keep its switch in step)
  back: () => V3.show(false)
});

// ---------- the test hook ----------
window.__v3 = {
  snapshot() {
    if (!SNAP.drew) return null;
    const p = [],
      [rx, ry, rth, ex, ey, eth] = SNAP.r;
    for (let i = 0, o = 0; i < SNAP.n; i++, o += 6)
      p.push(
        SNAP.p[o + 2]
          ? {x: SNAP.p[o], y: SNAP.p[o + 1], car: true, th: SNAP.p[o + 3], len: SNAP.p[o + 4], wid: SNAP.p[o + 5]}
          : {x: SNAP.p[o], y: SNAP.p[o + 1]}
      );
    return {
      t: SNAP.t,
      tick: SNAP.tick,
      robot: {x: rx, y: ry, th: rth},
      est: {x: ex, y: ey, th: eth},
      peds: p,
      nShapes: SNAP.nShapes,
      floor: [SNAP.fw, SNAP.fh],
      nHits: SNAP.nHits,
      inst: {...DRAW.nI}
    };
  },
  project: (x, y, z) => V3.project(x, y, z),
  pick: (px, py) => (q => q && [q.x, q.y])(V3.pick(px, py)),
  stats,
  statsReset: () => (ST.n = ST.i = 0),
  slow: ms => (DG.slowMs = +ms || 0), // ms of busy work after each 3D frame: a slow page
  lose: () => !!V3.loseExt && (V3.loseExt.loseContext(), true),
  // pins the render scale and rate (no stepping); fix() lets them adapt again from the start
  fix(scale, hz) {
    DG.fixed = scale != null;
    if (!DG.fixed) return dgStart();
    if (!DG.list.includes(scale)) DG.list = [scale];
    dgSet(DG.list.indexOf(scale), hz === 30 ? 30 : 60);
  },
  state: () => ({mode: V3.mode, cam: V3.cam, gl: V3.gl ? V3.kind : null}),
  // mode '2d' | '3d', and the camera mode kept for ux (orbit is the one framing so far)
  set(mode, cam) {
    if (['orbit', 'chase', 'eye'].includes(cam)) V3.cam = cam;
    if (mode === '3d' || mode === '2d') V3.show(mode === '3d');
    return window.__v3.state();
  },
  // tests: draw now; the drawn RGBA under a client point; the scene's last build; the degrade's state; V3 itself
  draw: draw3dNow,
  pixel(px, py) {
    if (!draw3dNow()) return null;
    const gl = V3.gl,
      r = V3.cv.getBoundingClientRect(),
      out = new Uint8Array(4);
    gl.readPixels(
      Math.round(((px - r.left) / r.width) * V3.cv.width),
      V3.cv.height - 1 - Math.round(((py - r.top) / r.height) * V3.cv.height),
      1,
      1,
      gl.RGBA,
      gl.UNSIGNED_BYTE,
      out
    );
    return Array.from(out);
  },
  build: () => ({ms: MESH.ms, chunks: MESH.chunks.length, nShapes: MESH.nShapes}),
  available: () => V3.available(),
  // tests: n judged frames of rAF interval dt [ms], as the loop would judge them
  judge(dt, n) {
    for (let i = 0; i < n; i++) dgJudge(dt);
    return {scale: DG.scale, hz: DG.hz, probe: DG.probe};
  },
  dg: () => ({probe: DG.probe, wait: DG.wait, list: DG.list.slice(), fixed: DG.fixed}),
  key: () => V3UI.key.textContent,
  // the recorded frames' times; the shown state as the 2D map would read it; the drawn hits (x, y, colour)
  frames: () => REC.frames.map(f => f.t),
  shown: () =>
    withShownState(() => JSON.parse(JSON.stringify({t: S.t, tick: S.tick, robot: S.robot, est: S.est, peds: S.peds, scanPts: S.scanPts}))),
  hits: () => Array.from(HV.subarray(0, DRAW.hN * 3)),
  over: () => DRAW.over,
  xray: on => ((DRAW.noX = !on), (V3.dirty = true)), // tests: the tracks seen through solids on or off
  // tests: the faded blocks [index in the block list, opacity]; the fade on or off; the robot's map's last build
  faded: () => Array.from(FADE.ids.subarray(0, FADE.n), (k, i) => [k, +FADE.a[i].toFixed(3)]),
  fade: on => ((FADE.off = !on), (V3.dirty = true)),
  // (force: the next draw builds it again)
  map: force => (
    (MAPV.key = force ? '' : MAPV.key),
    {t: MAPV.t, ms: MAPV.ms, n: MAPV.list.length, edges: MAPV.nEdge / 2, ghost: MESH.nGhost}
  ),
  mapBlocks: () => MAPV.list.map(b => [b.x, b.y, b.w, b.h]),
  V3
};
