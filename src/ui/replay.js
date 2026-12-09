/* ============================================================
   Timeline (7.2): one time cursor for the whole page. The track under the map spans the recorded frames of the
   current run (10 Hz, up to 5 minutes) with the run's events as marks. Dragging it, clicking the plot or an event
   log line pauses and replays that moment: map, status strip, plot and log all show it. Hovering the track or the
   plot shows a time cursor in the plot and the robot at that time on the map. Run or Step continues from the live state.
   ============================================================ */
// playing: the recording plays at the speed setting; loop: [tA, tB] in s or null, the region playback wraps in and
// the plots' whole-run window and the CSV are trimmed to
const REPLAY = {active: false, i: 0, playing: false, acc: 0, loop: null};
const CURSOR = {hover: null}; // hovered time [s] on the track or the plot, or null
function replayFrame() {
  return REPLAY.active && REC.frames.length ? REC.frames[clamp(REPLAY.i, 0, REC.frames.length - 1)] : null;
}
// the time the page is showing: the replayed frame's, or the live one
function shownT() {
  const f = replayFrame();
  return f ? f.t : S ? S.t : 0;
}
function frameAt(t) {
  const F = REC.frames;
  let lo = 0,
    hi = F.length - 1;
  if (hi < 0) return -1;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (F[m].t < t) lo = m + 1;
    else hi = m;
  }
  return lo > 0 && Math.abs(F[lo - 1].t - t) < Math.abs(F[lo].t - t) ? lo - 1 : lo;
}
// Runs fn(f) with S as the state the page shows: the live S, f null; or, in replay, frameView(f) of the replayed
// recorded frame f (no interpolation), restored to the live S afterwards even if fn throws. Returns fn's result.
// The goals live on WPS, not S: in replay each recorded goal's done and skipped are the frame's for the call (f.done),
// the live ones put back after (in SHOWN.wd, which grows only with the number of goals: no allocation per draw); a goal
// added since the frame keeps its live state.
// Every view draws through it (the 2D map here, the 3D view in loop.js), so both show the same moment. The view of a
// frame is kept while the frame, the live S and its trails stay the same, so a replay paused or redrawn makes no new one.
const SHOWN = {f: null, live: null, nT: 0, nE: 0, v: null, wd: []};
function withShownState(fn) {
  const f = replayFrame();
  if (!f) return fn(null);
  const live = S,
    goals = WPS,
    wd = SHOWN.wd,
    n = Math.min(goals.length, f.done.length);
  if (SHOWN.f !== f || SHOWN.live !== live || SHOWN.nT !== live.trailT.length || SHOWN.nE !== live.trailE.length)
    Object.assign(SHOWN, {f, live, nT: live.trailT.length, nE: live.trailE.length, v: frameView(f)});
  for (let i = 0; i < n; i++) {
    const w = goals[i];
    wd[2 * i] = w.done;
    wd[2 * i + 1] = w.skipped;
    if (w.done !== f.done[i][0]) w.done = f.done[i][0]; // written only when different: no skipped appears where none was
    if (w.skipped !== f.done[i][1]) w.skipped = f.done[i][1];
  }
  S = SHOWN.v;
  try {
    return fn(f);
  } finally {
    S = live;
    for (let i = 0; i < n; i++) {
      const w = goals[i];
      if (w.done !== wd[2 * i]) w.done = wd[2 * i];
      if (wd[2 * i + 1] === undefined) delete w.skipped;
      else if (w.skipped !== wd[2 * i + 1]) w.skipped = wd[2 * i + 1];
    }
  }
}
function drawMaybeReplay() {
  withShownState(draw);
}
// Jump to a time: pause, replay the nearest recorded frame
function seekTime(t) {
  const i = frameAt(t);
  if (i < 0) return;
  running = false;
  REPLAY.active = true;
  REPLAY.i = i;
  logDirty = true;
  syncScrub();
  drawMaybeReplay();
  drawPlot();
  refreshAll();
  hashSoon();
}
function seekFrame(i) {
  const n = REC.frames.length;
  if (!n) return;
  seekTime(REC.frames[clamp(i, 0, n - 1)].t);
}
function exitReplay() {
  if (REPLAY.active) {
    REPLAY.active = false;
    REPLAY.playing = false;
    logDirty = true;
    syncScrub();
    draw();
    drawPlot();
    refreshAll();
    hashSoon();
  }
}
// Play the recording (P): from the shown moment, or from the start (or the loop's start) when live; pauses the simulation
function replayPlay(on) {
  const F = REC.frames;
  if (on && F.length < 2) return;
  if (on) {
    running = false;
    if (!REPLAY.active) {
      REPLAY.active = true;
      REPLAY.i = REPLAY.loop ? frameAt(REPLAY.loop[0]) : 0;
    } else if (!REPLAY.loop && REPLAY.i >= F.length - 1) REPLAY.i = 0;
    REPLAY.playing = true;
    REPLAY.acc = 0;
  } else {
    REPLAY.playing = false;
    hashSoon();
  }
  logDirty = true;
  syncScrub();
  drawMaybeReplay();
  drawPlot();
  refreshAll();
}
// one animation frame of playback (loop.js): frames are 10 Hz, so 0.1 s of recording per 0.1 s × speed
function replayTick(dt) {
  if (!REPLAY.playing || !REPLAY.active) return;
  const F = REC.frames;
  if (F.length < 2) {
    REPLAY.playing = false;
    return;
  }
  REPLAY.acc += dt * speed;
  const n = Math.floor(REPLAY.acc / 0.1);
  if (!n) return;
  REPLAY.acc -= n * 0.1;
  const a = REPLAY.loop ? frameAt(REPLAY.loop[0]) : 0,
    b = REPLAY.loop ? frameAt(REPLAY.loop[1]) : F.length - 1;
  let i = REPLAY.i + n;
  if (i > b) {
    if (REPLAY.loop && b > a) i = a + ((i - a) % (b - a + 1));
    else {
      i = b;
      REPLAY.playing = false;
      hashSoon();
    }
  }
  REPLAY.i = i;
  logDirty = true;
}
// The loop region: I and O set the in and out points at the shown moment; the handles on the track drag them
function loopSet(which, t) {
  const R = twRange();
  if (!R) return;
  const [r0, r1] = R;
  if (t == null) t = shownT();
  t = clamp(t, r0, r1);
  if (which === 'clear') REPLAY.loop = null;
  else if (which === 'in') REPLAY.loop = [t, REPLAY.loop ? Math.max(REPLAY.loop[1], Math.min(r1, t + 0.5)) : r1];
  else REPLAY.loop = [REPLAY.loop ? Math.min(REPLAY.loop[0], Math.max(r0, t - 0.5)) : r0, t];
  if (REPLAY.loop && REPLAY.loop[1] - REPLAY.loop[0] < 0.2) REPLAY.loop = null;
  tlKey = '';
  syncScrub();
  drawPlot();
}
// Event marks: what a log line means for the timeline
const TL_KINDS = [
  [/^(Plan|Replan)\b/, 'plan', 'plan'],
  [/^Reached goal|^Mission complete/, 'goal', 'goal'],
  [/Collision|walked into|contact/i, 'contact', 'contact'],
  [/kidnapped|Scattered|Relocali[sz]ed|Position σ/, 'loc', 'localization'],
  [/no path|Skipping goal|Speed planner|stuck/i, 'warn', 'warning']
];
function tlKind(msg) {
  for (const [re, k, name] of TL_KINDS) if (re.test(msg)) return [k, name];
  return null;
}
let tlKey = '';
function syncScrub() {
  const sc = $('#scrub');
  if (!sc || !S) return;
  const F = REC.frames,
    n = F.length;
  setProp(sc.dataset, 'state', n < 2 ? 'empty' : REPLAY.active ? 'replay' : running ? 'live-running' : 'live');
  const r = $('#scrubr');
  setProp(r, 'max', String(Math.max(0, n - 1)));
  setProp(r, 'disabled', n < 2);
  setProp(r, 'value', String(REPLAY.active ? clamp(REPLAY.i, 0, n - 1) : Math.max(0, n - 1)));
  const f = n ? F[REPLAY.active ? clamp(REPLAY.i, 0, n - 1) : n - 1] : null,
    tEnd = n ? F[n - 1].t : 0;
  const t0 = n ? F[0].t : 0,
    span = Math.max(1e-6, tEnd - t0);
  setText(
    $('#scrubt'),
    n < 2
      ? 'no recording yet'
      : REPLAY.active
        ? `${f.t.toFixed(1)} / ${tEnd.toFixed(1)} s · ${REPLAY.playing ? 'playing' : 'replay'}`
        : `${S.t.toFixed(1)} s · live`
  );
  setProp($('#scrub-live'), 'hidden', !REPLAY.active);
  const pb = $('#scrub-play');
  setProp(pb, 'disabled', n < 2);
  setAttr(pb, 'aria-pressed', String(REPLAY.playing));
  setText(pb, REPLAY.playing ? '❚❚' : '▶');
  setProp(pb, 'title', REPLAY.playing ? 'Pause the recording (P)' : 'Play the recording (P)');
  const lp = $('#tl-loop');
  if (REPLAY.loop && n > 1) {
    const [a, b] = REPLAY.loop;
    setProp(lp, 'hidden', false);
    lp.style.left = `${((100 * (a - t0)) / span).toFixed(2)}%`;
    lp.style.width = `${((100 * (b - a)) / span).toFixed(2)}%`;
    lp.title = `Loop ${a.toFixed(1)}–${b.toFixed(1)} s`;
  } else setProp(lp, 'hidden', true);
  // marks: redrawn when the log or the recorded span changes
  const key =
    S.log.length + '|' + (S.log[0] && S.log[0].t) + '|' + t0.toFixed(1) + '|' + tEnd.toFixed(0) + '|' + HEALTH.ev.length + '|' + LOGV.q;
  if (key !== tlKey) {
    tlKey = key;
    $('#tl-marks').innerHTML =
      n < 2
        ? ''
        : S.log
            .map(l => {
              const k = tlKind(l.msg);
              if (!k || l.t < t0 - 1e-6 || l.t > tEnd + 1e-6) return '';
              return `<i class="tl-m ${k[0]}" style="left:${((100 * (l.t - t0)) / span).toFixed(2)}%" title="${l.t.toFixed(1)} s · ${esc(l.msg)}"></i>`;
            })
            .join('') +
          HEALTH.ev
            .filter(h => h.t >= t0 - 1e-6 && h.t <= tEnd + 1e-6)
            .map(
              h =>
                `<i class="tl-m h-${h.lvl}" style="left:${((100 * (h.t - t0)) / span).toFixed(2)}%" title="${h.t.toFixed(1)} s · ${esc(h.msg)}"></i>`
            )
            .join('') + // health lights turning amber or red (health.js)
          (LOGV.q
            ? S.log
                .filter(l => logShow(l) && l.t >= t0 - 1e-6 && l.t <= tEnd + 1e-6)
                .map(
                  l =>
                    `<i class="tl-m hit" style="left:${((100 * (l.t - t0)) / span).toFixed(2)}%" title="${l.t.toFixed(1)} s · ${esc(l.msg)}"></i>`
                )
                .join('')
            : '');
  } // lines matching the log search
}
{
  const r = $('#scrubr');
  r.oninput = e => {
    seekFrame(+e.target.value);
  };
  // , and . step one frame (0.1 s); Home/End go to the start and back to live
  r.addEventListener('keydown', e => {
    if (e.key === 'End') {
      e.preventDefault();
      exitReplay();
    }
  });
  $('#scrub-live').onclick = exitReplay;
  $('#scrub-play').onclick = () => replayPlay(!REPLAY.playing);
  // the loop region's handles drag its in and out points; × clears it
  {
    const lp = $('#tl-loop'),
      tr = $('#tl-track');
    let drag = null;
    lp.querySelectorAll('.tl-h').forEach(h =>
      h.addEventListener('pointerdown', e => {
        e.preventDefault();
        e.stopPropagation();
        drag = h.classList.contains('a') ? 'in' : 'out';
        h.setPointerCapture(e.pointerId);
      })
    );
    lp.addEventListener('pointermove', e => {
      if (!drag) return;
      const F = REC.frames;
      if (F.length < 2) return;
      const b = r.getBoundingClientRect(),
        u = clamp((e.clientX - b.left) / b.width, 0, 1);
      loopSet(drag, F[0].t + u * (F[F.length - 1].t - F[0].t));
    });
    lp.addEventListener('pointerup', () => {
      drag = null;
    });
    lp.addEventListener('pointercancel', () => {
      drag = null;
    });
    lp.querySelector('.tl-x').onclick = e => {
      e.stopPropagation();
      loopSet('clear');
    };
  }
  const tr = $('#tl-track');
  tr.addEventListener('pointermove', e => {
    const F = REC.frames;
    if (F.length < 2) return;
    const b = r.getBoundingClientRect(),
      u = clamp((e.clientX - b.left) / b.width, 0, 1);
    CURSOR.hover = F[0].t + u * (F[F.length - 1].t - F[0].t);
    tr.title = `${CURSOR.hover.toFixed(1)} s`;
    hoverChanged();
  });
  tr.addEventListener('pointerleave', () => {
    CURSOR.hover = null;
    hoverChanged();
  });
}
document.addEventListener('keydown', e => {
  const t = e.target,
    tag = t && t.tagName;
  if ((tag === 'INPUT' && t.type !== 'range') || tag === 'TEXTAREA' || tag === 'SELECT' || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === ',' || e.key === '.') {
    const n = REC.frames.length;
    if (n < 2 || AN.mode !== 'sim') return;
    e.preventDefault();
    seekFrame((REPLAY.active ? REPLAY.i : n - 1) + (e.key === '.' ? 1 : -1));
  }
  if (AN.mode !== 'sim') return;
  const k = e.key.toLowerCase();
  if (k === 'p') {
    e.preventDefault();
    replayPlay(!REPLAY.playing);
  } else if (k === 'i') {
    e.preventDefault();
    loopSet('in');
  } else if (k === 'o') {
    e.preventDefault();
    loopSet('out');
  }
});
// A hover elsewhere on the page (track or plot) redraws the plot cursor and the robot at that time on the map
let hoverQ = 0;
function hoverChanged() {
  if (!hoverQ)
    hoverQ = requestAnimationFrame(() => {
      hoverQ = 0;
      if (AN.mode !== 'sim' || !S) return;
      drawMaybeReplay();
      drawPlot();
      renderValues();
    });
}
// the robot (true pose) and the estimate at the hovered time, drawn faintly on the map
function drawHoverGhost(px) {
  if (CURSOR.hover == null || !REC.frames.length) return;
  const f = REC.frames[frameAt(CURSOR.hover)];
  if (!f) return;
  ctx.save();
  ctx.globalAlpha = 0.38;
  robotShape(f.est.x, f.est.y, f.est.th, false, px);
  robotShape(f.robot.x, f.robot.y, f.robot.th, true, px);
  ctx.restore();
}
