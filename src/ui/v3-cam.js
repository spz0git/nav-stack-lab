/* ============================================================
   3D view (4/4): the switch, the three cameras and their input (docs/specs/3d-view.md s1, s7–s10). Orbit turns about
   a point on the floor, Chase follows behind the robot, Robot's eye looks from it. Drag, wheel, pinch and the arrow
   keys move them; a press that does not move acts as the map tool (Select, Goal) through a ray to the floor. Once a
   frame (v3CamTick, from loop.js) the camera becomes V3.setView, only when it changed, so a view set from outside
   stays until the camera moves. A change eases over 300 ms (a cut with prefers-reduced-motion); a drag follows at once.
   ============================================================ */
const CAM_MODES = ['orbit', 'chase', 'eye'],
  CAM_TOOLS = ['select', 'wp'], // the tools that work in 3D; the others open the 2D map
  CAM_LIM = {opitch: [10, 89], cyaw: [-180, 180], cpitch: [10, 45], cdist: [1.5, 12], eyaw: [-60, 60], epitch: [-30, 30], efov: [30, 90]},
  CAM_FOV = {orbit: 45, chase: 60},
  CHASE_UP = 2.5 / 4, // the chase camera's height over its distance behind (2.5 m over 4 m)
  DEG = Math.PI / 180;
// the cameras' state in degrees and metres: orbit about (tx, ty) on the floor, yaw where the camera is seen from there
// (counter-clockwise from +x); chase and eye turned relative to the robot's heading
const CC = {mode: 'orbit', orbit: {}, chase: {}, eye: {}, d0: 10, asp: 0, world: '', moved: false, dirty: true};
Object.assign(CC, {tw0: -1, last: 0, wait: false, fol: false});
// poses: eye x y z, target x y z, field of view (degrees); the shown one, a tween's start, the goal, the last one set
const CP = {cur: new Float64Array(7), from: new Float64Array(7), goal: new Float64Array(7), set: new Float64Array(7)};
Object.assign(CP, {fol: new Float64Array(3), rb: new Float64Array(3), view: new Float32Array(16)});
const camRM = matchMedia('(prefers-reduced-motion: reduce)');
function camDefaults(m) {
  if (!m || m === 'orbit') {
    const o = V3.orbitDefault(CC.asp || 1.5);
    Object.assign(CC.orbit, {yaw: o.yaw, pitch: o.pitch, dist: o.dist, tx: o.tx, ty: o.ty});
    CC.d0 = o.dist;
    CC.moved = false;
  }
  if (!m || m === 'chase') Object.assign(CC.chase, {yaw: 0, pitch: 25, dist: 4});
  if (!m || m === 'eye') Object.assign(CC.eye, {yaw: 0, pitch: 0, fov: 75});
}
function camClamp() {
  const o = CC.orbit,
    c = CC.chase,
    e = CC.eye,
    L = CAM_LIM;
  o.yaw = ((((o.yaw + 180) % 360) + 360) % 360) - 180;
  o.pitch = clamp(o.pitch, L.opitch[0], L.opitch[1]);
  o.dist = clamp(o.dist, 0.25 * CC.d0, 1.5 * CC.d0);
  o.tx = clamp(o.tx, 0, W);
  o.ty = clamp(o.ty, 0, H);
  c.yaw = clamp(c.yaw, L.cyaw[0], L.cyaw[1]);
  c.pitch = clamp(c.pitch, L.cpitch[0], L.cpitch[1]);
  c.dist = clamp(c.dist, L.cdist[0], L.cdist[1]);
  e.yaw = clamp(e.yaw, L.eyaw[0], L.eyaw[1]);
  e.pitch = clamp(e.pitch, L.epitch[0], L.epitch[1]);
  e.fov = clamp(e.fov, L.efov[0], L.efov[1]);
}
// a discrete change eases from the shown pose (keys, buttons, a new camera, a reset); a drag does not
function camChanged(ease) {
  camClamp();
  CC.dirty = true;
  CC.tw0 = ease && !camRM.matches && V3.on ? performance.now() : -1;
  if (CC.tw0 >= 0) CP.from.set(CP.cur);
  v3SyncUI();
}
// the goal pose of the camera now: orbit from its parameters, chase behind the followed pose, eye at the robot
function camGoal(g) {
  if (CC.mode === 'orbit') {
    const o = CC.orbit,
      p = o.pitch * DEG,
      y = o.yaw * DEG;
    g[0] = o.tx + o.dist * Math.cos(p) * Math.cos(y);
    g[1] = o.ty + o.dist * Math.cos(p) * Math.sin(y);
    g[2] = o.dist * Math.sin(p);
    g[3] = o.tx;
    g[4] = o.ty;
    g[5] = 0;
    g[6] = CAM_FOV.orbit;
  } else if (CC.mode === 'chase') {
    const c = CC.chase,
      f = CP.fol,
      a = f[2] + c.yaw * DEG,
      p = c.pitch * DEG,
      up = CHASE_UP * c.dist,
      L = up / Math.sin(p); // to where its look meets the floor
    g[0] = f[0] - c.dist * Math.cos(a);
    g[1] = f[1] - c.dist * Math.sin(a);
    g[2] = up;
    g[3] = g[0] + L * Math.cos(p) * Math.cos(a);
    g[4] = g[1] + L * Math.cos(p) * Math.sin(a);
    g[5] = 0;
    g[6] = CAM_FOV.chase;
  } else {
    const e = CC.eye,
      r = CP.rb,
      a = r[2] + e.yaw * DEG,
      p = e.pitch * DEG;
    g[0] = r[0];
    g[1] = r[1];
    g[2] = HEIGHTS.eye;
    g[3] = r[0] + 2 * Math.cos(p) * Math.cos(a);
    g[4] = r[1] + 2 * Math.cos(p) * Math.sin(a);
    g[5] = HEIGHTS.eye + 2 * Math.sin(p);
    g[6] = e.fov;
  }
}
// a pose's camera about its target: 0 distance, 1 azimuth, 2 elevation (radians)
function camSph(p, i) {
  const dx = p[0] - p[3],
    dy = p[1] - p[4],
    dz = p[2] - p[5],
    r = Math.hypot(dx, dy, dz) || 1e-6;
  return i === 0 ? r : i === 1 ? Math.atan2(dy, dx) : Math.asin(clamp(dz / r, -1, 1));
}
// between two poses at u (0–1): the target in a line, the camera about it on a sphere (shortest turn), the field of view
function camMix(o, a, b, u) {
  const sph = camSph;
  let da = sph(b, 1) - sph(a, 1);
  da -= TAU * Math.round(da / TAU);
  const r = sph(a, 0) + (sph(b, 0) - sph(a, 0)) * u,
    az = sph(a, 1) + da * u,
    el = sph(a, 2) + (sph(b, 2) - sph(a, 2)) * u;
  for (let i = 3; i < 7; i++) o[i] = a[i] + (b[i] - a[i]) * u;
  o[0] = o[3] + r * Math.cos(el) * Math.cos(az);
  o[1] = o[4] + r * Math.cos(el) * Math.sin(az);
  o[2] = o[5] + r * Math.sin(el);
}
// the shown robot (live, or the replayed frame)
const camReadRobot = () => {
  const r = v3Robot();
  ((CP.rb[0] = r.x), (CP.rb[1] = r.y), (CP.rb[2] = r.th));
};
// once per rAF while 3D shows (loop.js), before the draw
function v3CamTick(ts) {
  if (!V3.on || V3.lost || !V3.gl) return;
  if (CC.wait && SNAP.drew) v3Wait(false);
  const cv = V3.cv,
    w = cv.clientWidth,
    h = cv.clientHeight,
    dt = clamp((ts - CC.last) / 1000, 0, 0.25);
  CC.last = ts;
  if (!w || !h) return;
  const asp = w / h,
    world = W + 'x' + H;
  if (world !== CC.world) ((CC.world = world), (CC.asp = asp), camDefaults(), (CC.dirty = true));
  if (asp !== CC.asp) {
    CC.asp = asp;
    const d = V3.orbitDefault(asp).dist;
    if (CC.moved) CC.d0 = d;
    else camDefaults('orbit');
    camClamp();
    CC.dirty = true;
  }
  withShownState(camReadRobot);
  // the chase follows the robot a little behind (300 ms to settle), or rigidly with reduced motion or on a jump
  const f = CP.fol,
    r = CP.rb,
    jump = Math.hypot(r[0] - f[0], r[1] - f[1]) > 3;
  if (CC.mode === 'chase') {
    if (!CC.fol || camRM.matches || jump) ((f[0] = r[0]), (f[1] = r[1]), (f[2] = r[2]), (CC.fol = true));
    else {
      const kp = 1 - Math.exp(-dt / 0.08),
        kt = 1 - Math.exp(-dt / 0.2);
      let dth = r[2] - f[2];
      dth -= TAU * Math.round(dth / TAU);
      f[0] += (r[0] - f[0]) * kp;
      f[1] += (r[1] - f[1]) * kp;
      f[2] += dth * kt;
    }
  } else CC.fol = false;
  camGoal(CP.goal);
  const u = CC.tw0 < 0 ? 1 : (performance.now() - CC.tw0) / 300;
  if (u >= 1) ((CC.tw0 = -1), CP.cur.set(CP.goal));
  else camMix(CP.cur, CP.from, CP.goal, u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
  let same = !CC.dirty;
  for (let i = 0; same && i < 7; i++) same = CP.cur[i] === CP.set[i];
  if (same) return;
  CC.dirty = false;
  CP.set.set(CP.cur);
  const c = CP.cur,
    D = Math.hypot(W, H);
  m4look(CP.view, c[0], c[1], c[2], c[3], c[4], c[5]);
  const range = Math.hypot(c[0] - c[3], c[1] - c[4], c[2] - c[5]);
  V3.setView(CP.view, c[6] * DEG, CC.mode === 'eye' ? 0.03 : Math.max(0.05, range * 0.02), 2 * range + 2 * D);
}

// ---------- what the input does to the camera ----------
// a drag by (dx, dy) pixels turns the camera so that the scene moves with the pointer
function camTurn(dx, dy) {
  const m = CC.mode,
    c = CC[m];
  if (m === 'eye') {
    const k = c.fov / Math.max(1, V3.cv.clientHeight);
    c.yaw += dx * k;
    c.pitch += dy * k;
  } else {
    c.yaw -= dx * 0.3;
    c.pitch += dy * (m === 'orbit' ? 0.25 : 0.15);
  }
  if (m === 'orbit') CC.moved = true;
  camChanged(false);
}
// the arrows move the camera: (ax, ay) = (−1 left | 1 right, 1 up | −1 down), 15° a turn and 5° a tilt
function camKey(ax, ay) {
  const m = CC.mode,
    c = CC[m];
  c.yaw += (m === 'eye' ? -ax : ax) * 15;
  c.pitch += ay * 5;
  if (m === 'orbit') CC.moved = true;
  camChanged(true);
}
// zoom by f (> 1 is closer): the orbit's and chase's distance, the eye's field of view
function camZoom(f, ease) {
  const c = CC[CC.mode];
  if (CC.mode === 'eye') c.fov /= f;
  else c.dist /= f;
  if (CC.mode === 'orbit') CC.moved = true;
  camChanged(ease);
}
// a pan of the orbit's target by (dx, dy) metres to the camera's right and forward (the other cameras turn instead)
function camPan(dx, dy, ease) {
  if (CC.mode !== 'orbit') return;
  const o = CC.orbit,
    y = o.yaw * DEG;
  o.tx += -Math.sin(y) * dx - Math.cos(y) * dy;
  o.ty += Math.cos(y) * dx - Math.sin(y) * dy;
  CC.moved = true;
  camChanged(ease);
}
// metres per pixel on the floor at the orbit's target (a pan drag follows the pointer there)
const camMpp = () => (2 * CC.orbit.dist * Math.tan((CAM_FOV.orbit * DEG) / 2)) / Math.max(1, V3.cv.clientHeight);
function camMode(m, ease = true) {
  if (!CAM_MODES.includes(m)) return;
  if (m !== CC.mode) {
    CC.mode = m;
    V3.cam = m;
    camChanged(ease);
    if (V3.on) hashSoon();
  }
  v3SyncUI();
}
function camCycle() {
  camMode(CAM_MODES[(CAM_MODES.indexOf(CC.mode) + 1) % 3]);
  v3Keep();
}
function camReset() {
  camDefaults(CC.mode);
  camChanged(true);
}
// the world size of one pixel at floor point (x, y): Select's reach in 3D (transport.js mapPick)
function v3MetresPerPx(x, y) {
  const V = CAM.view,
    depth = -(V[2] * x + V[6] * y + V[14]);
  return (Math.max(0.1, depth) * 2 * Math.tan(CAM.fov / 2)) / Math.max(1, V3.cv.clientHeight);
}

// ---------- the controls: the 2D | 3D switch (transport.js), the camera segment, the wait, the lost state's buttons ----------
{
  const mw = $('.mapwrap'),
    bl = mw.appendChild(document.createElement('div')),
    seg = document.createElement('div'),
    phone = matchMedia('(max-width: 760px)');
  Object.assign(bl, {id: 'v3-bl', className: 'v3bl'});
  // the caption under the camera segment, over the view; on a phone the caption, the chip and the key (in 3D) go
  // under the view, full width: over it they would cover a small view and its buttons
  V3UI.place = () => {
    const lg = $('#legend');
    if (phone.matches) mw.after(V3UI.cap, V3UI.chip);
    else (bl.appendChild(V3UI.cap), mw.appendChild(V3UI.chip));
    if (V3.on) phone.matches ? V3UI.chip.after(lg) : bl.prepend(lg);
    else if (lg.parentNode !== mw) $('.mapview.mv-top').before(lg);
  };
  phone.addEventListener('change', V3UI.place);
  Object.assign(seg, {id: 'v3-cam', className: 'seg sm v3cam', hidden: true});
  seg.setAttribute('role', 'group');
  seg.setAttribute('aria-label', '3D camera');
  seg.innerHTML = [
    ['orbit', 'Orbit', 'Orbit: turn around the world (C: next camera)'],
    ['chase', 'Chase', 'Chase: follow behind the robot (F)'],
    ['eye', "Robot's eye", "Robot's eye: look from the robot (C: next camera)"]
  ]
    .map(
      ([k, n, t]) =>
        `<button type="button" data-cam="${k}" aria-pressed="false" title="${t}" aria-label="${n}">${k === 'eye' ? '<span class="v3w">Robot\'s eye</span><span class="v3n">Eye</span>' : n}</button>`
    )
    .join('');
  bl.prepend(seg);
  V3UI.place();
  seg.onclick = e => {
    const b = e.target.closest('button');
    if (b) (camMode(b.dataset.cam), v3Keep());
  };
  const w = document.createElement('p');
  Object.assign(w, {id: 'v3-wait', className: 'v3wait', hidden: true, textContent: 'Building the 3D view…'});
  w.setAttribute('role', 'status');
  mw.appendChild(w);
  $('#mv-2d').onclick = () => v3View('2d', null, true);
  $('#mv-3d').onclick = () => v3View('3d', null, true);
  const p = document.createElement('p');
  p.id = 'v3-lostmsg';
  p.className = 'v3lost-msg';
  $('#v3-lost p').after(p);
  $('#v3-restore').onclick = v3Restore;
  V3.back = () => v3View('2d', null, true);
  $('#v3-back').onclick = V3.back;
  addEventListener('v3restored', () => ((LOST.fails = 0), ($('#v3-lostmsg').textContent = ''), (CC.dirty = true)));
  addEventListener('v3lost', () => v3Wait(false));
  camDefaults();
}

// ---------- input on the canvas (listened to on .mapwrap: a restored context may bring a new canvas) ----------
const PT = new Map(), // pointers down: id → [x, y]
  GS = {btn: 0, x0: 0, y0: 0, lx: 0, ly: 0, moved: false, pan: false, multi: false, d: 0, mx: 0, my: 0, tq: 0, tqT: 0, tqX: 0, tqY: 0};
const on3d = e => V3.on && e.target === V3.cv;
// a tap: Select or Goal at the floor point under it (picked now, so a moving camera does not move it)
function v3Tap(px, py) {
  const q = V3.pick(px, py);
  if (CC.mode !== 'eye') return v3TapAt(q);
  // the eye waits for a second tap, which recentres it instead
  const now = performance.now();
  if (GS.tq && now - GS.tqT < 300 && Math.hypot(px - GS.tqX, py - GS.tqY) < 24) {
    clearTimeout(GS.tq);
    GS.tq = 0;
    return void ((CC.eye.yaw = CC.eye.pitch = 0), camChanged(true));
  }
  Object.assign(GS, {tqT: now, tqX: px, tqY: py, tq: setTimeout(() => ((GS.tq = 0), v3TapAt(q)), 300)});
}
function v3TapAt(q) {
  if (tapMode === 'select') {
    if (q) mapSelectAt(q.x, q.y);
    else ((SEL = null), renderSelection());
  } else if (tapMode === 'wp') {
    if (q) tapAt(q.x, q.y, null);
    else toast('Tap the floor to add a goal', 2000);
  }
}
{
  const mw = $('.mapwrap'),
    two = () => {
      const [a, b] = [...PT.values()];
      return [Math.hypot(a[0] - b[0], a[1] - b[1]), (a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    };
  mw.addEventListener('pointerdown', e => {
    if (!on3d(e) || e.button > 2) return;
    if (e.isPrimary) PT.clear(); // a new gesture: a pointer that never came up is gone
    PT.set(e.pointerId, [e.clientX, e.clientY]);
    try {
      e.target.setPointerCapture(e.pointerId);
    } catch (_) {}
    if (PT.size === 1)
      Object.assign(GS, {
        x0: e.clientX,
        y0: e.clientY,
        lx: e.clientX,
        ly: e.clientY,
        moved: false,
        multi: false,
        pan: e.button === 2 || e.shiftKey,
        btn: e.button
      });
    else if (PT.size === 2) {
      const [d, mx, my] = two();
      Object.assign(GS, {multi: true, d, mx, my});
    }
  });
  mw.addEventListener('pointermove', e => {
    if (!PT.has(e.pointerId) || !V3.on) return;
    PT.set(e.pointerId, [e.clientX, e.clientY]);
    if (PT.size === 2) {
      const [d, mx, my] = two();
      if (GS.d > 0 && d > 0) camZoom(d / GS.d, false);
      if (CC.mode === 'orbit') camPan(-(mx - GS.mx) * camMpp(), (my - GS.my) * camMpp(), false);
      Object.assign(GS, {d, mx, my});
      return;
    }
    if (PT.size !== 1) return;
    if (!GS.moved && Math.hypot(e.clientX - GS.x0, e.clientY - GS.y0) >= 5) GS.moved = true;
    if (!GS.moved) return;
    const dx = e.clientX - GS.lx,
      dy = e.clientY - GS.ly;
    GS.lx = e.clientX;
    GS.ly = e.clientY;
    if (GS.pan && CC.mode === 'orbit') camPan(-dx * camMpp(), dy * camMpp(), false);
    else camTurn(dx, dy);
  });
  const up = e => {
    if (!PT.delete(e.pointerId)) return;
    if (PT.size === 1) {
      const [p] = PT.values();
      GS.lx = p[0];
      GS.ly = p[1];
    }
    // a press that moved under 5 px acts as the tool where it went down
    if (!PT.size && e.type === 'pointerup' && !GS.moved && !GS.multi && GS.btn === 0 && V3.on) v3Tap(GS.x0, GS.y0);
  };
  mw.addEventListener('pointerup', up);
  mw.addEventListener('pointercancel', up);
  mw.addEventListener('contextmenu', e => on3d(e) && e.preventDefault());
  // the wheel: 1.1 a notch (100 px of deltaY; lines and pages scaled to it)
  mw.addEventListener(
    'wheel',
    e => {
      if (!on3d(e)) return;
      e.preventDefault();
      const d = e.deltaY * (e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? 800 : 1);
      camZoom(Math.pow(1.1, clamp(-d / 100, -5, 5)), false);
    },
    {passive: false}
  );
  // with the canvas focused: arrows turn 15° and tilt 5°, Shift+arrows pan 1 m, + and − zoom 1.25×
  mw.addEventListener('keydown', e => {
    if (!on3d(e) || e.metaKey || e.ctrlKey || e.altKey) return;
    const a = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[e.key],
      z = {'+': 1.25, '=': 1.25, '-': 0.8, _: 0.8}[e.key];
    if (a && e.shiftKey && CC.mode === 'orbit') camPan(a[0], a[1], true);
    else if (a) camKey(a[0], a[1]);
    else if (z) camZoom(z, true);
    else return;
    e.preventDefault();
  });
}

// ---------- the interface for lessons and tests (docs/specs/3d-view.md "Interfaces"): the hash's strings ----------
Object.assign(V3, {
  // mode '2d' | '3d', cam 'orbit' | 'chase' | 'eye' (null or anything else keeps it); not remembered in this browser
  set: (mode, cam) => v3View(mode, cam),
  state: () => ({mode: V3.on ? '3d' : '2d', cam: CC.mode, gl: V3.gl ? V3.kind : null})
});
Object.assign(window.__v3, {
  set: V3.set,
  state: V3.state,
  // tests: the camera's parameters and poses; reset; whether a tween runs
  cam: () => ({
    mode: CC.mode,
    orbit: {...CC.orbit},
    chase: {...CC.chase},
    eye: {...CC.eye},
    d0: CC.d0,
    cur: [...CP.cur],
    goal: [...CP.goal],
    tween: CC.tw0 >= 0
  }),
  rb: () => [...CP.rb]
});
