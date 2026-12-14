/* ============================================================
   Map tools (7.3), as in RViz: a toolbar on the map picks what a tap does (Select, Goal, Goal with heading, Kidnap,
   Beacon on/off) and the active tool is always visible; Esc returns to Goal. Select pins a card with the live values of
   the robot, its estimate, a goal, a person, an agent track or a beacon. The Layers button opens the map's display
   list: a switch and a one-line status for each overlay.
   ============================================================ */
const ICON = {
  select: '<path d="M4 2.5l8.5 5-3.8 1.1L6.6 12.6z" fill="currentColor" stroke="none"/>',
  wp: '<circle cx="8" cy="8" r="5"/><path d="M8 5.2v5.6M5.2 8h5.6"/>',
  pose: '<circle cx="5" cy="11" r="2.6"/><path d="M7 9l5.5-5.5M8.8 3.5h3.7v3.7"/>',
  kidnap:
    '<circle cx="4.2" cy="11.8" r="2.2" fill="currentColor" stroke="none"/><path d="M6 10l4.6-4.6" stroke-dasharray="1.8 1.6"/><circle cx="12" cy="4" r="2.2"/>',
  beacon: '<path d="M8 2.2l5.2 5.8L8 13.8 2.8 8z"/><path d="M4.4 4.4l7.2 7.2"/>',
  paint:
    '<rect x="2.5" y="9" width="4.5" height="4.5" fill="currentColor" stroke="none"/><path d="M8.5 9.5l4.8-4.8a1.3 1.3 0 0 0-1.8-1.8L6.7 7.7z"/>',
  erase: '<path d="M6.2 13.5h7.3M2.8 10.1l6.4-6.4 3.6 3.6-6.2 6.2H5.4z"/><path d="M5.9 7l3.6 3.6"/>',
  clear: '<path d="M3 4.6h10M6.4 4.6V3h3.2v1.6M4.6 4.6l.7 8.6h5.4l.7-8.6"/>',
  edit: '<path d="M2.6 13.4l.9-3.3 7.2-7.2a1.4 1.4 0 0 1 2 0l.6.6a1.4 1.4 0 0 1 0 2l-7.2 7.2z"/><path d="M9.6 4l2.4 2.4"/>',
  layers: '<path d="M8 2.4l5.8 2.9L8 8.2 2.2 5.3z"/><path d="M2.2 8.2L8 11.1l5.8-2.9M2.2 11L8 13.9l5.8-2.9"/>'
};
const svgI = k =>
  `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[k]}</svg>`;
const TOOLS = [
  ['select', 'Select', 'V', 'Select: click the robot, its estimate, a goal, a person, a track or a beacon to see its values'],
  ['wp', 'Goal', 'G', 'Goal: tap the map to add a goal (up to 8 open)'],
  ['pose', 'Goal with heading', 'H', 'Goal with heading: press and drag the way the robot should face'],
  ['kidnap', 'Kidnap', 'K', 'Kidnap: tap where to put the robot. The estimator is not told'],
  ['beacon', 'Beacon on/off', 'B', 'Beacon: tap a diamond to switch it off or on'],
  [
    'paint',
    'Paint obstacles',
    'W',
    'Paint: press and drag to paint obstacles in 0.4 m blocks; the plan follows at once. Mission tab: an empty floor, clear what you painted'
  ],
  ['erase', 'Erase obstacles', 'E', "Erase: press and drag over obstacles to remove them (the level's too); the outer walls stay"]
];
const EDIT_TOOLS = ['kidnap', 'beacon', 'paint', 'erase'];
const drawTool = () => tapMode === 'paint' || tapMode === 'erase';
let toolBefore = 'wp',
  toolHintT = 0;
function setTool(id) {
  // in 3D only Select and Goal work (a ray to the floor); any other tool shows the 2D map (ui/v3-cam.js)
  if (id !== 'wp' && id !== 'select' && cv.hidden) {
    v3View('2d', null, true);
    toast(`${TOOLS.find(t => t[0] === id)[1]} works on the 2D map`);
  }
  if (id !== 'kidnap') toolBefore = id;
  tapMode = id;
  if ($('#maptools')) $('#maptools').classList.remove('open');
  $('#maptools')
    .querySelectorAll('[data-tool]')
    .forEach(b => b.setAttribute('aria-pressed', String(b.dataset.tool === id)));
  editMenuLabel(id);
  cv.style.touchAction = id === 'pose' || id === 'paint' || id === 'erase' ? 'none' : 'manipulation';
  cv.dataset.tool = id;
  const h = $('#toolhint'),
    T = TOOLS.find(t => t[0] === id);
  h.textContent = T[3];
  h.hidden = id === 'wp';
  clearTimeout(toolHintT);
  if (id !== 'wp' && id !== 'kidnap')
    toolHintT = setTimeout(() => {
      h.hidden = true;
    }, 5000); // Kidnap is one tap and then gone, so its hint stays
  if (id === 'kidnap') logE('Tap the map where the robot should be teleported', 'warn');
}
{
  const bar = document.createElement('div');
  bar.className = 'maptools';
  bar.id = 'maptools';
  bar.setAttribute('role', 'toolbar');
  bar.setAttribute('aria-label', 'Map tools');
  bar.innerHTML =
    TOOLS.map(
      ([id, name, key]) =>
        `<button type="button" data-tool="${id}" aria-pressed="false" aria-label="${name}" title="${name} (${key})">${svgI(id)}<span class="mt-lbl">${name}<kbd>${key}</kbd></span></button>`
    ).join('') +
    `<span class="mt-sep"></span><button type="button" id="clearwp" aria-label="Clear goals and trails" title="Remove every goal and the trails driven so far (the previous run has its own Forget, bottom right)">${svgI('clear')}<span class="mt-lbl">Clear goals and trails</span></button>`;
  const hint = document.createElement('div');
  hint.className = 'toolhint';
  hint.id = 'toolhint';
  hint.hidden = true;
  hint.setAttribute('aria-live', 'polite');
  const mw = $('.mapwrap');
  mw.insertBefore(hint, mw.firstChild);
  mw.insertBefore(bar, mw.firstChild);
  // phones show the chosen tool only; this opens the rest
  const fold = document.createElement('button');
  fold.type = 'button';
  fold.className = 'mt-fold';
  fold.setAttribute('aria-label', 'Show all map tools');
  fold.innerHTML =
    '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4.5 6.5l3.5 3.5 3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  fold.onclick = () => bar.classList.toggle('open');
  bar.appendChild(fold);
  bar
    .querySelectorAll('[data-tool]')
    .forEach(b => (b.onclick = () => setTool(b.dataset.tool === tapMode && b.dataset.tool !== 'wp' ? 'wp' : b.dataset.tool)));
  // think-first s9: in Basic, Kidnap, Beacon, Paint, Erase and Clear sit in one "Edit map" menu. The same buttons (ids,
  // data-tool, keys) are wrapped, not rebuilt; in Advanced the wrapper is display: contents, so the toolbar is as it was.
  const menu = document.createElement('div');
  menu.id = 'mt-menu';
  menu.className = 'mt-menu';
  const first = bar.querySelector('[data-tool="kidnap"]');
  bar.insertBefore(menu, first);
  [...EDIT_TOOLS.map(id => bar.querySelector(`[data-tool="${id}"]`)), bar.querySelector('.mt-sep'), bar.querySelector('#clearwp')].forEach(
    el => menu.appendChild(el)
  );
  const edit = document.createElement('button');
  edit.type = 'button';
  edit.id = 'mt-edit';
  edit.setAttribute('aria-haspopup', 'menu');
  edit.setAttribute('aria-expanded', 'false');
  edit.setAttribute('aria-controls', 'mt-menu');
  edit.setAttribute('aria-pressed', 'false');
  bar.insertBefore(edit, menu);
  edit.onclick = () => editMenu(!menu.classList.contains('open'));
  edit.onkeydown = e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      editMenu(true, e.key === 'ArrowUp' ? -1 : 0);
    }
  };
  menu.onkeydown = e => {
    const items = [...menu.querySelectorAll('button')],
      i = items.indexOf(document.activeElement),
      go = n => {
        e.preventDefault();
        items[(n + items.length) % items.length].focus();
      };
    if (e.key === 'ArrowDown') go(i + 1);
    else if (e.key === 'ArrowUp') go(i - 1);
    else if (e.key === 'Home') go(0);
    else if (e.key === 'End') go(items.length - 1);
    else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      editMenu(false, null, true);
    } else if (e.key === 'Tab') editMenu(false);
  };
  // choosing an item closes the menu and returns to Edit map (the item's own handler has run: it is on the button)
  menu.addEventListener('click', e => {
    if (e.target.closest('button')) editMenu(false, null, true);
  });
  addEventListener('resize', () => editMenu(false));
  addEventListener('scroll', () => editMenu(false), true);
  document.addEventListener('pointerdown', e => {
    if (menu.classList.contains('open') && !e.target.closest('#mt-edit, #mt-menu')) editMenu(false);
  });
  editMenuLabel('wp');
}
// open or close the Edit map menu; `at` -1 focuses the last item, 0 the pressed one (or the first); `back` returns focus to Edit map
function editMenu(open, at = 0, back = false) {
  const menu = $('#mt-menu'),
    edit = $('#mt-edit');
  if (!menu || !edit || menu.classList.contains('open') === open) return;
  menu.classList.toggle('open', open);
  $('.mapwrap').classList.toggle('mt-open', open); // lifts the map over the sticky status strip while the menu is open
  edit.setAttribute('aria-expanded', String(open));
  if (open) {
    // fixed, so the map's frame does not clip it: beside the toolbar on a wide page, under it on a phone, inside the viewport
    const bar = $('#maptools').getBoundingClientRect(),
      w = menu.offsetWidth,
      h = menu.offsetHeight,
      wide = innerWidth > 760;
    menu.style.left = Math.max(8, Math.min(wide ? bar.right + 6 : bar.left, innerWidth - w - 8)) + 'px';
    menu.style.top = Math.max(8, Math.min(wide ? bar.top : bar.bottom + 6, innerHeight - h - 8)) + 'px';
    const items = [...menu.querySelectorAll('button')];
    (at === -1 ? items[items.length - 1] : items.find(b => b.getAttribute('aria-pressed') === 'true') || items[0]).focus({
      preventScroll: true
    });
  } else if (back) edit.focus();
}
// Edit map shows the active edit tool's icon and name, pressed (Kidnap, Beacon, Paint, Erase), else its own
function editMenuLabel(id) {
  const edit = $('#mt-edit');
  if (!edit) return;
  const on = EDIT_TOOLS.includes(id),
    T = TOOLS.find(t => t[0] === id),
    name = on ? T[1] : 'Edit map';
  edit.setAttribute('aria-pressed', String(on));
  edit.setAttribute('aria-label', on ? `Edit map: ${name} is on` : 'Edit map');
  edit.title = on
    ? `Edit map: ${name} is on. Open the menu to change it.`
    : 'Edit map: kidnap the robot, switch beacons, paint or erase obstacles, clear goals';
  edit.innerHTML = `${svgI(on ? id : 'edit')}<span class="mt-lbl">${name}</span><svg class="mt-car" viewBox="0 0 16 16" width="10" height="10" aria-hidden="true"><path d="M4.5 6.5l3.5 3.5 3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}
// The menu's items carry menu roles only in Basic, where they are a menu; in Advanced they are toolbar buttons as before
// (called from wsApply, ui/workspace.js, when the level changes)
function editMenuSync() {
  const menu = $('#mt-menu');
  if (!menu) return;
  const basic = levelBasic();
  if (!basic) editMenu(false);
  if (basic) menu.setAttribute('role', 'menu');
  else menu.removeAttribute('role');
  if (basic) menu.setAttribute('aria-label', 'Edit map');
  else menu.removeAttribute('aria-label');
  menu.querySelectorAll('button').forEach(b => (basic ? b.setAttribute('role', 'menuitem') : b.removeAttribute('role')));
}
$('#clearwp').onclick = () => {
  WPS = [];
  S.fsm.queue = [];
  S.fsm.state = 'IDLE';
  S.track = null;
  S.plan = null;
  S.ctlViz = null;
  S.search = null;
  S.trailT = [];
  S.trailE = [];
  if (SEL && SEL.k === 'goal') SEL = null;
  logE('Goals and trails cleared');
  draw();
  refreshAll();
};
setTool('wp');

/* ---------- Select: a pinned card with live values ---------- */
let SEL = null;
function mapSelectAt(x, y) {
  const best = mapPick(x, y, 18);
  SEL = best ? best[2] : null;
  renderSelection();
  draw();
}
// the selected thing in the shown state (live, or the replayed frame), or null when it no longer exists
function selResolve(V) {
  if (!SEL) return null;
  const k = SEL.k;
  if (k === 'robot') return V.robot;
  if (k === 'est') return P.loc === 'truth' ? null : V.est;
  if (k === 'goal') return WPS[SEL.i] || null;
  if (k === 'ped') return V.peds[SEL.i] || null;
  if (k === 'track') return (V.agents && V.agents.tracks.find(t => t.id === SEL.id)) || null;
  if (k === 'beacon') return S.beacons.find(b => b.id === SEL.id) || null;
  return null;
}
function selCard(V) {
  const o = selResolve(V);
  if (!o) return null;
  const r = V.robot,
    e = V.est,
    f2 = v => (+v).toFixed(2),
    row = (a, b) => `<dt>${a}</dt><dd>${b}</dd>`;
  const LOCN = {truth: 'ground truth', dr: 'dead reckoning', ekf: 'EKF', pf: 'particle filter', slam: 'EKF-SLAM', custom: 'your code'};
  switch (SEL.k) {
    case 'robot':
      return [
        'True pose',
        row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          row('heading', `${deg(o.th).toFixed(1)}°`) +
          row('speed', `${f2(o.v)} m/s`) +
          (isCar() ? row('steering δ', `${deg(o.d).toFixed(1)}°`) : row('turn rate ω', `${f2(o.w)} rad/s`)) +
          row('command', `${f2(V.cmd.v)} m/s · ${isCar() ? deg(V.cmd.steer || 0).toFixed(1) + '°' : f2(V.cmd.w) + ' rad/s'}`) +
          (isDyn()
            ? (q =>
                row('slip', `β ${deg(q.beta).toFixed(1)}° · α_f ${deg(q.af).toFixed(1)}° · α_r ${deg(q.ar).toFixed(1)}°`) +
                row('yaw rate', `${f2(o.r || 0)} rad/s (kinematic ${f2(o.wk || 0)})`) +
                row('a_y', `${f2(Math.abs(q.ay))} of ${f2(P.mu * GRAV)} m/s² (μg)`))(dynSlip(o))
            : '') +
          row('contact', o.contact || o.pedContact ? '<span class="bad">yes</span>' : 'no')
      ];
    case 'est': {
      const P3 = V.Pc,
        sd = i => (P3 ? Math.sqrt(Math.max(0, P3[i])) : null);
      return [
        `Estimate · ${LOCN[P.loc] || P.loc}`,
        row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          row('heading', `${deg(o.th).toFixed(1)}°`) +
          row('error', `${f2(hyp(r.x - o.x, r.y - o.y))} m · ${deg(Math.abs(wrap(r.th - o.th))).toFixed(1)}°`) +
          (P3 ? row('σ x · y · θ', `${f2(sd(0))} · ${f2(sd(4))} m · ${deg(sd(8)).toFixed(1)}°`) : '') +
          (V === S && S.pf ? row('particles', `N_eff ${S.pf.neff.toFixed(0)} of ${S.pf.N}`) : '')
      ];
    }
    case 'goal': {
      const q = S.fsm.queue.indexOf(SEL.i);
      return [
        `Goal ${q >= 0 ? q + 1 : SEL.i + 1}`,
        row('status', o.done ? (o.skipped ? 'skipped' : 'reached') : q === 0 ? 'active' : 'queued') +
          row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          (o.th != null ? row('heading', `${deg(o.th).toFixed(0)}°`) : '') +
          row('distance', `${f2(hyp(r.x - o.x, r.y - o.y))} m from the robot`)
      ];
    }
    case 'ped':
      return [
        o.car ? 'Vehicle (ground truth)' : `Person ${SEL.i + 1} (ground truth)`,
        row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          row('speed', `${f2(o.car ? o.v : hyp(o.vx || 0, o.vy || 0))} m/s${o.wait > 0 ? ' · paused' : ''}`) +
          row('distance', `${f2(Math.max(0, hyp(r.x - o.x, r.y - o.y) - (o.r || 0.3)))} m to the robot's centre, minus its radius`)
      ];
    case 'track': {
      const pr = agOn() ? agPred(o, P.agT) : null;
      return [
        `Agent track #${o.id}`,
        row('status', o.conf ? 'confirmed' : 'tentative') +
          row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          row('velocity', `${f2(hyp(o.vx, o.vy))} m/s · ${deg(Math.atan2(o.vy, o.vx)).toFixed(0)}°`) +
          row('radius', `${f2(o.r)} m`) +
          row('hits', String(o.hits)) +
          row('σ position', `${f2(Math.sqrt(Math.max(0, o.pxx)))} m`) +
          (pr ? row(`in ${P.agT} s`, `${f2(pr[0])}, ${f2(pr[1])} m (r ${f2(pr[2])})`) : '') +
          (o.lp && P.agPred === 'learned'
            ? row(
                'learned futures',
                o.lp.modes
                  .map(m => `${Math.round(100 * m.p)} % → ${f2(m.pts[m.pts.length - 1][0])}, ${f2(m.pts[m.pts.length - 1][1])} m`)
                  .join('<br>')
              )
            : '')
      ];
    }
    case 'beacon': {
      const d = hyp(r.x - o.x, r.y - o.y);
      return [
        `Beacon ${o.id}`,
        row('status', beaconsOff().has(o.id) ? 'switched off' : V.bDown && V.bDown[o.id] ? 'in an outage' : 'on') +
          row('position', `${f2(o.x)}, ${f2(o.y)} m`) +
          row('range', `${f2(d)} m from the robot${d > P.lmRange ? ' (beyond the ' + P.lmRange + ' m sensor range)' : ''}`) +
          (V === S && S.bWhy
            ? row('this scan', (BS_WHY[S.bWhy[o.id]] || ['no scan yet'])[0]) +
              row(
                'readings',
                `${(S.bSeen[o.id].filter(t => t > S.t - 5).length / Math.max(0.2, Math.min(5, S.t))).toFixed(1)} per s (scan rate 5 Hz)`
              )
            : '') +
          row(
            'noise',
            `σ_r ${(0.08 * P.lmK).toFixed(2)} m · σ_b ${deg(0.03 * P.lmK).toFixed(1)}° → ${f2(d * 0.03 * P.lmK)} m sideways here`
          )
      ];
    }
  }
  return null;
}
{
  const c = document.createElement('div');
  c.className = 'selcard';
  c.id = 'selcard';
  c.hidden = true;
  c.setAttribute('aria-live', 'polite');
  c.innerHTML =
    '<div class="selhead"><b id="sel-title"></b><button type="button" class="ibtn sm" id="sel-x" aria-label="Clear the selection" title="Clear the selection (Esc)">×</button></div><dl id="sel-body"></dl>';
  $('.mapwrap').appendChild(c);
  $('#sel-x').onclick = () => {
    SEL = null;
    renderSelection();
    draw();
  };
}
function renderSelection() {
  const c = $('#selcard');
  if (!SEL || !S) {
    setProp(c, 'hidden', true);
    return;
  }
  const f = replayFrame(),
    card = selCard(f ? frameView(f) : S);
  if (!card) {
    setProp(c, 'hidden', true);
    return;
  }
  setProp(c, 'hidden', false);
  setText($('#sel-title'), card[0]);
  setHTML($('#sel-body'), card[1]);
}
// a dashed ring around the selected thing (drawn in world coordinates by draw())
function drawSelection(px) {
  const o = selResolve(S);
  if (!o || o.x == null) return;
  const rr = SEL.k === 'ped' || SEL.k === 'track' ? (o.r || 0.3) + px(6) : px(14);
  ctx.save();
  ctx.strokeStyle = TOK.accent;
  ctx.lineWidth = px(2);
  ctx.setLineDash([px(4), px(3)]);
  ctx.beginPath();
  ctx.arc(o.x, o.y, Math.max(rr, px(12)), 0, TAU);
  ctx.stroke();
  ctx.restore();
}

/* ---------- Layers: the map's display list, with a status line per overlay ---------- */
const LAYER_DEFS = [
  ['belief', 'Belief', 'Particles or the 95 % covariance ellipse', 'loc'],
  ['beam', 'Beacon readings', 'Rays from the estimate', 'loc'],
  ['trail', 'Trails', 'Solid = truth, dashed = estimate', 'loc'],
  ['gnss', 'GNSS fixes', "Dots: fused; crosses: gated; hollow: not fused. The ring is the latest fix's reported 2σ", 'loc'],
  ['lidar', 'Lidar hits', 'As perceived', 'per'],
  ['sonar', 'Sonar ring', 'Each cone and its returned arc, where it was measured (Sensors → Ultrasonic ring)', 'per'],
  ['radar', 'Radar', 'Field of view and detections with their radial velocity (Sensors → Radar)', 'per'],
  ['cost', 'Costmap', 'Inflation', 'per'],
  ['ghost', 'True-map outline', 'Over the built map', 'per'],
  ['agents', 'Agents', 'Tracks, predictions, ego positions at the same times', 'per'],
  ['search', 'Planner search', 'A* closed set, Hybrid A* nodes or the RRT* tree', 'plan'],
  ['dwa', 'Local plan', 'DWA rollouts, MPC prediction and reference', 'ctl'],
  ['look', 'Lookahead', "The path tracker's carrot", 'ctl'],
  ['slip', 'Sideslip', 'Velocity at the centre of mass against the heading', 'ctl'],
  ['ghostrun', 'Previous run', 'Ghost trail and ghost plot series', ''],
  ['sweep', 'Experiment runs', "The paths of the last experiment's runs, coloured by the varied value", ''],
  ['frontier', 'Frontiers', 'Known free cells next to unknown space, the chosen frontier brighter (Mission → Explore)', 'plan'],
  ['graph', 'Pose graph', 'Keyframes and their edges; loop closures in the accent colour (Localize → Pose-graph SLAM)', 'loc'],
  [
    'vo',
    'Velocity obstacles',
    "Each person's cone of colliding velocities, the command and the chosen velocity (Control → Response to agents → Velocity obstacles)",
    'ctl'
  ]
];
// [has something to draw now?, status text]
function layerStatus(k) {
  const tr = P.loc === 'truth',
    ctlTr = ['pp', 'rwf', 'stanley', 'pid'].includes(P.ctl);
  switch (k) {
    case 'belief':
      return S.pf ? [1, `${S.pf.N} particles`] : S.Pc ? [1, '95 % ellipse'] : [0, tr ? 'ground truth has no belief' : 'no covariance yet'];
    case 'gnss':
      return !P.gnss
        ? [0, 'GNSS is off (Sensors)']
        : S.gnss && S.gnss.fixes.length
          ? [1, `${S.gnss.fixes.length} fixes · ${S.gnss.gated} gated`]
          : [0, S.gnss && S.gnss.down ? 'in an outage' : 'no fix yet'];
    case 'beam':
      return !sensorOn(sensorByKey('beacons'))
        ? [0, 'the beacons are off (Sensors)']
        : tr || P.loc === 'dr'
          ? [0, `${tr ? 'ground truth' : 'dead reckoning'} uses no beacons`]
          : [1, `${S.lastZ.length} readings this scan`];
    case 'trail':
      return S.trailT.length > 1 ? [1, `${S.trailT.length} points`] : [0, 'starts when the robot moves'];
    case 'lidar':
      return !P.lidar ? [0, 'the lidar is off (Sensors)'] : S.scanPts.length ? [1, `${S.scanPts.length} hits`] : [0, 'no scan yet'];
    case 'sonar':
      return P.sonar
        ? [S.sonArcs ? 1 : 0, `${clamp(Math.round(P.sonN), 4, 16)} sonars · cycle ${sonCycle().toFixed(2)} s`]
        : [0, 'the ultrasonic ring is off (Perceive)'];
    case 'radar':
      return radarOn()
        ? [S.radar ? 1 : 0, S.radar ? `${S.radar.det.length} detections` : 'no scan yet']
        : [0, 'the radar is off (Perceive)'];
    case 'cost':
      return [1, `inflation ${P.infl} m`];
    case 'ghost':
      return P.per === 'mapping' ? [1, 'over the lidar map'] : [0, 'only with lidar mapping (Perceive)'];
    case 'agents':
      return agOn() ? [1, `${S.agents ? S.agents.tracks.length : 0} tracks`] : [0, 'agent tracking is off (Perceive)'];
    case 'search':
      return S.search
        ? [
            1,
            S.planStats
              ? `${S.planStats.name} · ${S.planStats.exp || 0} ${S.planStats.name === 'RRT*' ? 'nodes' : 'expansions'}`
              : 'last search'
          ]
        : [0, 'no search to show (straight line or no plan yet)'];
    case 'dwa':
      return P.ctl === 'dwa' || P.ctl === 'mpc'
        ? [S.ctlViz ? 1 : 0, P.ctl === 'mpc' ? 'MPC prediction' : 'DWA rollouts']
        : [0, 'only DWA and MPC'];
    case 'look':
      return ctlTr ? [S.ctlViz && S.ctlViz.carrot ? 1 : 0, 'carrot of the path tracker'] : [0, 'only the path trackers'];
    case 'slip':
      return isDyn()
        ? [Math.abs(S.robot.v) > 0.05 ? 1 : 0, `β ${deg(dynSlip(S.robot).beta).toFixed(1)}°`]
        : [0, 'only the car with tyre slip (Vehicle)'];
    case 'ghostrun':
      return GHOST && GHOST.level === LV.id ? [1, GHOST.label] : [0, 'no previous run on this level'];
    case 'vo':
      return P.spd === 'vo'
        ? [S.vo ? 1 : 0, S.vo ? `${S.vo.cones.length} cone${S.vo.cones.length === 1 ? '' : 's'}` : 'no tracked person near']
        : [0, 'only with Response to agents → Velocity obstacles'];
    case 'graph':
      return S.pg ? [1, `${S.pg.nodes.length} keyframes, ${S.pg.loops} loop closures`] : [0, 'only with pose-graph SLAM (Localize)'];
    case 'frontier':
      return exploring()
        ? [
            S.frontiers && S.frontiers.length ? 1 : 0,
            S.frontiers ? `${S.frontiers.length} frontier${S.frontiers.length === 1 ? '' : 's'}` : 'none yet'
          ]
        : [0, 'only while exploring (Mission → Goal order → Explore)'];
    case 'sweep':
      return EXP.results.length && EXP.level === LV.id
        ? [1, `${EXP.results.length} runs of the last experiment`]
        : [0, 'no experiment run on this level yet (Tools → Experiments)'];
  }
  return [0, ''];
}
function layerPopHTML() {
  return (
    `<div class="lp-head"><b>Layers</b><span class="lbl">${layersEdited ? 'your choice' : 'set by the tab'}</span>${layersEdited ? `<button type="button" class="btn small" id="lp-auto">Let each tab choose</button>` : ''}</div>` +
    LAYER_DEFS.map(([k, name, sub, sys]) => {
      const [has, st] = layerStatus(k),
        on = !!LAYERS[k];
      return `<label class="lp-row${on ? '' : ' off'}"${sys ? ` data-sys="${sys}"` : ''}><input type="checkbox" data-layer="${k}" ${on ? 'checked' : ''}><span class="lp-name">${name}<small>${sub}</small></span><span class="lp-st ${on && has ? 'live' : on ? 'idle' : ''}" title="${esc(st)}">${esc(st)}</span></label>`;
    }).join('') +
    (GHOST && GHOST.level === LV.id
      ? `<p class="lp-foot">Previous run: ${esc(GHOST.label)} (${GHOST.t.toFixed(0)} s). <button type="button" class="btn small" id="lp-forget">Forget it</button></p>`
      : '') +
    `<p class="lp-foot">Drawing only; nothing here changes the simulation.</p>`
  );
}
let lpKey = '';
function renderLayerPop(force) {
  const p = $('#layerpop');
  if (!p || p.hidden) return;
  const key = LAYER_DEFS.map(([k]) => (LAYERS[k] ? 1 : 0) + layerStatus(k).join('/')).join('|') + layersEdited;
  if (key === lpKey && !force) return;
  lpKey = key;
  const foc = document.activeElement && p.contains(document.activeElement) ? document.activeElement.dataset.layer : null;
  p.innerHTML = layerPopHTML();
  p.querySelectorAll('input[data-layer]').forEach(
    cb =>
      (cb.onchange = () => {
        LAYERS[cb.dataset.layer] = cb.checked;
        layersEdited = true;
        renderLayerPop(true);
        if (activeTab === 'view') renderAllPanes();
        draw();
      })
  );
  const fg = $('#lp-forget');
  if (fg)
    fg.onclick = () => {
      forgetGhost();
      renderLayerPop(true);
    };
  const au = $('#lp-auto');
  if (au)
    au.onclick = () => {
      layersEdited = false;
      layersKey = '';
      applyTabLayers(true);
      renderLayerPop(true);
      if (activeTab === 'view') renderAllPanes();
    };
  if (foc) {
    const el = p.querySelector(`input[data-layer="${foc}"]`);
    if (el) el.focus();
  }
}
function toggleLayerPop(on) {
  const p = $('#layerpop'),
    b = $('#mv-layers');
  on = on == null ? p.hidden : on;
  p.hidden = !on;
  b.setAttribute('aria-expanded', String(on));
  if (on) {
    renderLayerPop(true);
    const f = p.querySelector('input');
    if (f) f.focus();
  }
}
{
  const b = document.createElement('button');
  b.id = 'mv-layers';
  b.type = 'button';
  b.title = 'Layers: what the map draws (L)';
  b.setAttribute('aria-label', 'Layers');
  b.setAttribute('aria-expanded', 'false');
  b.setAttribute('aria-controls', 'layerpop');
  b.innerHTML = svgI('layers');
  const vb = $('.mapview');
  vb.insertBefore(b, $('#mv-key'));
  const top = document.createElement('div');
  top.className = 'mapview mv-top';
  vb.parentNode.insertBefore(top, vb);
  top.appendChild(b);
  top.appendChild($('#mv-key'));
  b.onclick = () => toggleLayerPop();
  const p = document.createElement('div');
  p.className = 'layerpop';
  p.id = 'layerpop';
  p.hidden = true;
  p.setAttribute('role', 'dialog');
  p.setAttribute('aria-label', 'Map layers');
  $('.mapwrap').appendChild(p);
  document.addEventListener(
    'pointerdown',
    e => {
      if (!p.hidden && !p.contains(e.target) && !b.contains(e.target)) toggleLayerPop(false);
    },
    true
  );
}

/* ---------- the previous run's path: a chip on the map names it and offers Pin, Hide (the layer) and Forget. Pin keeps it
   as the compared run (runs.js), which stays through Reset and new settings on this level; the chip then names it too. ---------- */
// the ghost is drawn unless it is the pinned run, which runs.js draws in its own style
const ghostOn = () => !!(LAYERS.ghostrun && GHOST && GHOST.level === LV.id && !(GHOST.run && GHOST.run === RUNS.cmp));
function forgetGhost() {
  GHOST = null;
  renderGhostChip();
  if (activeTab === 'view') renderAllPanes();
  draw();
  drawPlot();
}
let ghKey = '';
function renderGhostChip() {
  const c = $('#ghostchip');
  if (!c) return;
  const sim = AN.mode === 'sim',
    pin = sim && cmpOn() ? RUNS.cmp : null,
    gh = sim && ghostOn();
  const key = (gh ? GHOST.label + GHOST.t + !!GHOST.run : '') + '|' + (pin ? pin.id + runName(pin) : '');
  if (key === ghKey) return;
  ghKey = key;
  c.hidden = !gh && !pin;
  if (c.hidden) return;
  c.innerHTML =
    (pin
      ? `<div class="gh-row"><span class="gh-swatch pin" aria-hidden="true"></span><span class="gh-txt" title="${esc(runName(pin))}">Pinned: ${esc(pin.label)} (${pin.t.toFixed(0)} s)</span><button type="button" class="btn small" id="gh-unpin" title="Stop comparing with this run (it stays in Runs)">Unpin</button></div>`
      : '') +
    (gh
      ? `<div class="gh-row"><span class="gh-swatch" aria-hidden="true"></span><span class="gh-txt" title="${esc(GHOST.label)}">Previous run (${GHOST.t.toFixed(0)} s)</span>${GHOST.run ? `<button type="button" class="btn small" id="gh-pin" title="Keep this path on the map through Reset and new settings, to compare runs with it (Runs has its numbers)">Pin</button>` : ''}<button type="button" class="btn small" id="gh-hide" title="Hide the previous-run layer (Layers → Previous run brings it back)">Hide</button><button type="button" class="btn small" id="gh-forget" title="Remove the previous run from the map and the plots">Forget</button></div>`
      : '');
  const on = (sel, f) => {
    const b = $(sel);
    if (b) b.onclick = f;
  };
  on('#gh-pin', () => {
    const r = GHOST.run;
    runKeep(r);
    if (RUNS.cmp !== r) runCompare(r);
    renderGhostChip();
    toast('Pinned: its path stays on the map (amber, dashed) and its series in the plots while you change settings and run again', 5200);
  });
  on('#gh-unpin', () => {
    runCompare(null);
    renderGhostChip();
  });
  on('#gh-hide', () => {
    LAYERS.ghostrun = false;
    layersEdited = true;
    renderGhostChip();
    renderLayerPop(true);
    if (activeTab === 'view') renderAllPanes();
    draw();
    drawPlot();
  });
  on('#gh-forget', forgetGhost);
}
{
  const c = document.createElement('div');
  c.id = 'ghostchip';
  c.className = 'ghostchip';
  c.hidden = true;
  $('.mapwrap').appendChild(c);
}

/* ---------- the planner's search, step by step: the last plan's expansion order (S.searchTrace) played back on the map.
   The sim pauses while it plays; Run (or Done) returns to the finished search. ---------- */
function searchPlayStart(auto) {
  const tr = S.searchTrace;
  if (!tr || !tr.n) return false;
  running = false;
  SP.on = true;
  SP.tr = tr;
  SP.n = 0;
  SP.gen++;
  SP.play = !!auto;
  SP.last = performance.now();
  LAYERS.search = true;
  renderSearchChip();
  draw();
  if (SP.play) requestAnimationFrame(spTick);
  return true;
}
function searchPlayEnd() {
  SP.on = false;
  SP.play = false;
  SP.tr = null;
  dirty.search = true;
  lastSearch = null;
  renderSearchChip();
  draw();
}
// A lesson, mode or level change ends a playback: its loop would otherwise keep drawing a hidden map.
function searchPlayStop() {
  if (SP.on) searchPlayEnd();
}
function spTick(now) {
  if (!SP.on || !SP.play) return;
  const N = SP.tr.n;
  SP.n = Math.min(N, SP.n + ((now - SP.last) / 1000) * Math.max(1, N / SP.dur));
  SP.last = now;
  if (SP.n >= N) SP.play = false;
  renderSearchChip();
  draw();
  if (SP.play) requestAnimationFrame(spTick);
}
function spGo(n) {
  SP.n = clamp(Math.round(n), 0, SP.tr.n);
  SP.play = false;
  renderSearchChip();
  draw();
}
function renderSearchChip() {
  const c = $('#searchchip');
  if (!c) return;
  c.hidden = !SP.on;
  if (!SP.on) {
    SP.key = '';
    return;
  }
  const tr = SP.tr,
    N = tr.n,
    n = Math.floor(SP.n),
    wh = tr.type === 'rrt' ? 'node' : 'expansion';
  let extra = '';
  if (tr.type === 'grid' && n > 0) {
    let f = 0;
    const ca = tr.closedAt,
      oa = tr.openAt;
    for (let k = 0; k < NC; k++) if (oa[k] >= 0 && oa[k] <= n && !(ca[k] > 0 && ca[k] <= n)) f++;
    extra = ` · frontier ${f}`;
  }
  const txt = `${tr.name} · ${wh} ${n} of ${N}${extra}${n >= N ? ' · done' : ''}`;
  if (!c.firstChild || SP.key !== N + '|' + tr.name) {
    SP.key = N + '|' + tr.name;
    c.innerHTML = `<span class="sp-t" id="sp-t"></span><span class="sp-b"><button type="button" class="ibtn sm" data-sp="0" title="Back to the start" aria-label="Back to the start">⏮</button><button type="button" class="ibtn sm" data-sp="-1" title="One ${wh} back" aria-label="One ${wh} back">◀</button><button type="button" class="ibtn sm" data-sp="p" id="sp-p" aria-label="Play or pause"></button><button type="button" class="ibtn sm" data-sp="1" title="One ${wh} forward" aria-label="One ${wh} forward">▶</button><button type="button" class="ibtn sm" data-sp="N" title="To the end" aria-label="To the end">⏭</button></span><input type="range" id="sp-r" min="0" max="${N}" step="1" aria-label="Search step"><button type="button" class="btn small" id="sp-x" title="Back to the finished search; Run drives">Done</button>`;
    c.querySelectorAll('[data-sp]').forEach(
      b =>
        (b.onclick = () => {
          const a = b.dataset.sp,
            n0 = Math.floor(SP.n);
          if (a === 'p') {
            if (SP.n >= SP.tr.n) SP.n = 0;
            SP.play = !SP.play;
            SP.last = performance.now();
            if (SP.play) requestAnimationFrame(spTick);
            renderSearchChip();
          } else spGo(a === '0' ? 0 : a === 'N' ? SP.tr.n : n0 + +a);
        })
    );
    $('#sp-r').oninput = e => spGo(+e.target.value);
    $('#sp-x').onclick = searchPlayEnd;
  }
  $('#sp-t').textContent = txt;
  $('#sp-p').textContent = SP.play ? '❚❚' : '▷';
  $('#sp-p').title = SP.play ? 'Pause' : 'Play';
  const r = $('#sp-r');
  if (+r.value !== n) r.value = String(n);
}
{
  const c = document.createElement('div');
  c.id = 'searchchip';
  c.className = 'searchchip';
  c.hidden = true;
  c.setAttribute('role', 'group');
  c.setAttribute('aria-label', 'Planner search playback');
  $('.mapwrap').after(c);
} // under the map, so it never covers the search
// draw the search as it stood after n steps: expanded set, frontier (A*), the newest node and its way back to the start
function drawSearchPlay(px) {
  const tr = SP.tr,
    n = Math.floor(SP.n);
  if (!tr) return;
  const A = TOK.accent;
  const back = pts => {
    ctx.strokeStyle = A;
    ctx.lineWidth = px(2.4);
    ctx.beginPath();
    pts.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
    ctx.stroke();
  };
  const cur = (x, y, r) => {
    ctx.fillStyle = TOK.bad;
    ctx.strokeStyle = TOK['map-bg'];
    ctx.lineWidth = px(1.5);
    ctx.beginPath();
    ctx.arc(x, y, r, 0, TAU);
    ctx.fill();
    ctx.stroke();
  };
  if (tr.type === 'grid') {
    const key = SP.gen + '|' + n;
    if (SP.paintKey !== key) {
      SP.paintKey = key;
      const g = srchCv.getContext('2d'),
        im = g.createImageData(GW, GH),
        d = im.data,
        Ac = rgb(A),
        Fc = rgb(TOK.amber),
        ca = tr.closedAt,
        oa = tr.openAt;
      for (let k = 0; k < NC; k++) {
        const cl = ca[k] > 0 && ca[k] <= n,
          op = !cl && oa[k] >= 0 && oa[k] <= n;
        if (!cl && !op) continue;
        const C = cl ? Ac : Fc;
        d[k * 4] = C[0];
        d[k * 4 + 1] = C[1];
        d[k * 4 + 2] = C[2];
        d[k * 4 + 3] = cl ? 70 : 190;
      }
      g.putImageData(im, 0, 0);
      lastSearch = null;
    }
    ctx.drawImage(srchCv, 0, 0, W, H);
    if (n > 0) {
      const u = tr.order[n - 1],
        pts = [];
      for (let k = u, i = 0; k >= 0 && i < NC; k = tr.par[k], i++) pts.push(center(k));
      back(pts);
      const c = center(u);
      cur(c[0], c[1], px(4));
    }
  } else if (tr.type === 'pts') {
    const q = tr.pts,
      s = tr.cell ? tr.cell * 0.8 : px(2);
    ctx.fillStyle = rgba(A, 0.4);
    for (let i = 0; i < n; i++) ctx.fillRect(q[2 * i] - s / 2, q[2 * i + 1] - s / 2, s, s);
    if (n > 0) {
      const pts = [];
      for (let i = n - 1, k = 0; i >= 0 && k < 100000; i = tr.pix[i], k++) pts.push([q[2 * i], q[2 * i + 1]]);
      back(pts);
      cur(q[2 * (n - 1)], q[2 * (n - 1) + 1], px(4));
    }
  } else {
    const {X, Y, Pa0, QX, QY, rew} = tr,
      m = Math.max(1, n),
      Pa = Pa0.slice(0, m);
    for (let k = 0; k < rew.length; k += 2) if (rew[k] < m) Pa[rew[k + 1]] = rew[k];
    ctx.strokeStyle = rgba(A, 0.45);
    ctx.lineWidth = px(1);
    ctx.beginPath();
    for (let i = 1; i < m; i++) {
      ctx.moveTo(X[i], Y[i]);
      ctx.lineTo(X[Pa[i]], Y[Pa[i]]);
    }
    ctx.stroke();
    if (m > 1) {
      const i = m - 1;
      ctx.setLineDash([px(3), px(3)]);
      ctx.strokeStyle = TOK.rose;
      ctx.lineWidth = px(1.2);
      ctx.beginPath();
      ctx.moveTo(X[Pa[i]], Y[Pa[i]]);
      ctx.lineTo(QX[i], QY[i]);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = TOK.rose;
      ctx.beginPath();
      ctx.arc(QX[i], QY[i], px(3), 0, TAU);
      ctx.fill(); // the random sample this node grew toward
      const pts = [];
      for (let k = i, c = 0; k >= 0 && c < m; k = Pa[k], c++) pts.push([X[k], Y[k]]);
      back(pts);
      cur(X[i], Y[i], px(4));
    }
  }
}

/* ---------- keys: V G H K B pick a tool, L opens Layers, Esc closes Layers or the map key, clears the selection, returns to Goal ---------- */
document.addEventListener('keydown', e => {
  const t = e.target,
    tag = t && t.tagName;
  if (e.metaKey || e.ctrlKey || e.altKey || tag === 'TEXTAREA') return;
  if (e.key === 'Escape') {
    if (!$('#layerpop').hidden) {
      toggleLayerPop(false);
      $('#mv-layers').focus();
      return;
    }
    if (!$('#legend').hidden) {
      legendShow(false);
      return;
    }
    if (SEL) {
      SEL = null;
      renderSelection();
      draw();
      return;
    }
    if (tapMode !== 'wp') setTool('wp');
    return;
  }
  if ((tag === 'INPUT' && t.type !== 'range' && t.type !== 'checkbox') || tag === 'TEXTAREA' || tag === 'SELECT' || AN.mode !== 'sim')
    return;
  const k = e.key.toLowerCase(),
    T = TOOLS.find(x => x[2].toLowerCase() === k);
  if (T) {
    e.preventDefault();
    setTool(T[0]);
  } else if (k === 'l') {
    e.preventDefault();
    toggleLayerPop();
  }
});
