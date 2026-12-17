/* ============================================================
   UI: the tour on open (think-first s20, s21). The eight steps of the lesson "Find your way around" (its Tries' "show"
   areas, in order), one at a time, drawn by the Show me engine (ui/showme.js) in its "keep" form, with a bar of Back, Next
   and Skip. A bare open of the page starts it unless the stored choice is 'off'; step 8 asks "Don't show again" or "Show
   every time". It changes no setting, level or run, and holds no copy of the areas' texts. Esc is Skip; nothing traps focus.
   The bar says "Tour", step 1 opens with a welcome line and offers the intro videos, and a click on the dimmed page says it
   is paused and points at Skip.
   Storage: nav-stack-lab.tour = 'off' | 'every' (absent = not chosen = due).
   ============================================================ */
const TOUR_KEY = 'nav-stack-lab.tour';
// the intro videos (tools/record-videos.mjs), on the project's site: a link, not a request; the View menu's Help has it too
const VIDEOS_URL = 'https://spz0git.github.io/nav-stack-lab/videos/';
const TOUR_LESSON = 'intro:11'; // "Find your way around"
const TOUR_NOTE = 'This browser can’t remember your choice, so the tour shows each time you open the page.';
const TOUR_ASK = 'Show this tour the next time you open the page?';
// step 1 says it is a tour; every step says the page waits; a click on the dim says it louder (the page is not broken)
const tourHead = n =>
  `Welcome to Nav Stack Lab. This is a quick tour of the screen, in ${n} steps. Or press Watch the intro for three short videos.`;
const TOUR_CLOSE = 'The page waits while the tour runs. Skip (or Esc) ends it.';
const TOUR_NUDGE = 'The page is paused for the tour. Press Skip to use it now, or Next to see the rest.';
const tourBare = location.hash === ''; // read before any code writes a hash: only a bare open starts the tour
let tourOn = null; // {steps, i, opener, bar, ...} while it runs
let tourMem = null; // the choice when the browser cannot store it (this visit only)
function tourRead() {
  try {
    return localStorage.getItem(TOUR_KEY);
  } catch (_) {
    return tourMem;
  }
}
function tourCanStore() {
  try {
    localStorage.setItem(TOUR_KEY + '.probe', '1');
    localStorage.removeItem(TOUR_KEY + '.probe');
    return true;
  } catch (_) {
    return false;
  }
}
function tourWrite(v) {
  tourMem = v;
  try {
    localStorage.setItem(TOUR_KEY, v);
  } catch (_) {}
}
const tourDue = () => tourRead() !== 'off';
const tourSteps = () => {
  const it = lessonItem(TOUR_LESSON);
  return it ? it.L.tries.map(t => t[1].show).filter(Boolean) : [];
};
const tourLive = msg => {
  const live = $('#showme-live');
  if (live) live.textContent = msg;
};
function tourBarBuild() {
  const bar = document.createElement('div');
  bar.id = 'tour-bar';
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', 'Tour');
  bar.tabIndex = -1;
  bar.innerHTML =
    `<span class="tb-step"></span>` +
    `<a class="btn tb-video" href="${VIDEOS_URL}" target="_blank" rel="noopener"><span aria-hidden="true">▶</span>Watch the intro</a>` +
    `<span class="tb-btns"><button type="button" class="btn tb-back">Back</button><button type="button" class="btn primary tb-next">Next</button>` +
    `<button type="button" class="btn primary tb-off" hidden>Don’t show again</button><button type="button" class="btn tb-every" hidden>Show every time</button></span>` +
    `<button type="button" class="btn tb-skip">Skip</button>`;
  document.body.appendChild(bar);
  return bar;
}
// the bar's state for the step: its text, which buttons show, where focus goes when a button goes away
function tourBarSet(moved) {
  const T = tourOn,
    bar = T.bar,
    n = T.steps.length,
    last = T.i === n - 1,
    q = s => bar.querySelector(s),
    back = q('.tb-back'),
    next = q('.tb-next'),
    a = document.activeElement; // before a button is disabled or hidden: the browser may then drop focus
  q('.tb-step').textContent = `Tour · Step ${T.i + 1} of ${n}`;
  back.disabled = T.i === 0;
  next.hidden = last;
  q('.tb-off').hidden = q('.tb-every').hidden = !last;
  q('.tb-skip').hidden = last;
  q('.tb-video').hidden = T.i !== 0; // step 1 only: the welcome
  if (last && moved) bar.focus({preventScroll: true});
  else if (a && bar.contains(a) && (a.disabled || a.hidden)) next.focus({preventScroll: true});
}
// the bar at the bottom edge; at the top if the bottom strip meets an outline or the label; if both do, outline and label
// give up that strip (the engine places them once more in the reduced viewport)
function tourPlace(boxes, label, pass) {
  const T = tourOn;
  if (!T) return;
  const bar = T.bar,
    L = label.getBoundingClientRect(),
    rects = boxes.map(b => ({l: b.x, t: b.y, r: b.x + b.w, b: b.y + b.h}));
  if (L.width) rects.push({l: L.left, t: L.top, r: L.right, b: L.bottom});
  const hit = () => {
    const r = bar.getBoundingClientRect();
    return rects.some(q => Math.min(q.r, r.right) - Math.max(q.l, r.left) > 0 && Math.min(q.b, r.bottom) - Math.max(q.t, r.top) > 0);
  };
  bar.classList.remove('top');
  if (!hit()) return;
  bar.classList.add('top');
  if (!hit()) return;
  bar.classList.remove('top');
  if (pass === 0) {
    T.view = {top: 0, bottom: innerHeight - bar.getBoundingClientRect().top};
    return 'again';
  }
}
// changed: a step button or key moved to step i (a resize shows the same step again)
function tourGo(i, moved) {
  const T = tourOn,
    n = T.steps.length;
  T.i = i;
  T.view = null;
  tourBarSet(moved);
  T.swap = true; // the engine closes the step before it, which is not the tour closing
  const head = i === 0 ? tourHead(n) : '';
  showMeStart(T.steps[i], null, () => null, '', {
    keep: true,
    head,
    closing: T.nudged ? TOUR_NUDGE : TOUR_CLOSE,
    onDim: tourNudge,
    live: say =>
      `Step ${i + 1} of ${n}. ${head ? head + ' ' : ''}${say}` + (i === n - 1 ? ' ' + TOUR_ASK + (T.store ? '' : ' ' + TOUR_NOTE) : ''),
    view: pass => (pass && T.view) || {top: 0, bottom: 0},
    // step 8's question (and the no-storage note) sit in the label, so the bar stays one short row
    extra: i === n - 1 ? [['tb-q', TOUR_ASK], ...(T.store ? [] : [['tb-note', TOUR_NOTE]])] : null,
    onPlace: tourPlace,
    onClose: () => {
      if (tourOn && !tourOn.swap) tourEnd('Tour skipped.');
    }
  });
  T.swap = false;
}
// a click on the dim: the label's last line and the bar say the page is paused, and stay so for the rest of the tour
function tourNudge() {
  const T = tourOn;
  if (!T || !showMeOn) return;
  T.nudged = true;
  T.bar.classList.add('nudge');
  const c = showMeOn.nodes[1].querySelector('.sm-close');
  if (c) c.textContent = TOUR_NUDGE;
  if (showMeOn.place) showMeOn.place();
  tourLive(TOUR_NUDGE);
}
const tourReplace = () => {
  const T = tourOn;
  if (!T || T.raf) return;
  T.raf = requestAnimationFrame(() => {
    T.raf = 0;
    if (tourOn === T && showMeOn && showMeOn.place) showMeOn.place();
  });
};
const tourResize = () => tourOn && tourGo(tourOn.i, false);
function tourKey(e) {
  const T = tourOn;
  if (!T) return;
  if (e.key === 'Escape') {
    e.preventDefault();
    e.stopPropagation();
    return tourEnd('Tour skipped.');
  }
  const t = e.target,
    typing = t && (/^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) || t.isContentEditable);
  if (typing || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === 'ArrowRight' && T.i < T.steps.length - 1) {
    e.preventDefault();
    e.stopPropagation();
    tourGo(T.i + 1, true);
  } else if (e.key === 'ArrowLeft' && T.i > 0) {
    e.preventDefault();
    e.stopPropagation();
    tourGo(T.i - 1, true);
  }
}
// a last-step button: remember the choice (if the browser can), mark the first-run hint done, close
function tourChoose(v) {
  if (!tourOn) return;
  if (tourOn.store) tourWrite(v);
  else tourMem = v;
  firstRunDone();
  tourEnd(v === 'off' ? 'Tour closed. It will not show again.' : 'Tour closed. It will show every time.', true);
}
function tourEnd(msg, chose) {
  const T = tourOn;
  if (!T) return;
  tourOn = null;
  document.removeEventListener('keydown', tourKey, true);
  removeEventListener('scroll', tourReplace, true);
  removeEventListener('resize', tourResize);
  gridMQ.removeEventListener('change', tourResize);
  cancelAnimationFrame(T.raf);
  T.swap = true;
  showMeClose();
  T.bar.remove();
  const fr = $('#firstrun');
  if (fr && !chose) fr.hidden = T.frHidden; // Skip and Esc leave the hint as it was
  tourLive(msg);
  let o = T.opener;
  if (o && o.closest && o.closest('#viewmenu')) o = $('#tg-view'); // the menu closed: back to its button
  if (o && o.isConnected) o.focus({preventScroll: true});
}
// Start the eight steps. o.opener: what had focus (a Try button, the menu item), given back when the tour ends.
function tourStart(o = {}) {
  if (tourOn) return false;
  const steps = tourSteps();
  if (!steps.length) return false;
  showMeClose();
  const fr = $('#firstrun');
  tourOn = {
    steps,
    i: 0,
    opener: o.opener || null,
    store: tourCanStore(),
    frHidden: fr ? fr.hidden : true,
    swap: false,
    nudged: false,
    view: null,
    raf: 0,
    bar: tourBarBuild()
  };
  const T = tourOn,
    q = s => T.bar.querySelector(s);
  if (fr) fr.hidden = true;
  q('.tb-back').onclick = () => tourGo(T.i - 1, true);
  q('.tb-next').onclick = () => tourGo(T.i + 1, true);
  q('.tb-skip').onclick = () => tourEnd('Tour skipped.');
  q('.tb-off').onclick = () => tourChoose('off');
  q('.tb-every').onclick = () => tourChoose('every');
  document.addEventListener('keydown', tourKey, true);
  addEventListener('scroll', tourReplace, true);
  addEventListener('resize', tourResize);
  gridMQ.addEventListener('change', tourResize);
  tourGo(0, false);
  q('.tb-next').focus({preventScroll: true});
  return true;
}
// View → Help: the "Show the tour when the page opens" row follows the stored choice
function tourPrefSync() {
  const b = $('#vm-tourpref');
  if (!b) return;
  const on = tourDue();
  b.setAttribute('aria-pressed', String(on));
  b.querySelector('span').textContent = on ? 'On' : 'Off';
}
function tourPrefToggle() {
  tourWrite(tourDue() ? 'off' : 'every');
  tourPrefSync();
}
// The automatic start: a bare open on a visit where the tour is due, once the fonts are in and two frames are drawn; it
// waits up to a second for a dialog or popover that is open, then does not start
if (tourBare && tourDue()) {
  const t0 = performance.now(),
    go = () => {
      const pop = $('#verpop');
      if (document.querySelector('dialog[open]') || (pop && !pop.hidden)) {
        if (performance.now() - t0 < 1000) setTimeout(go, 100);
        return;
      }
      tourStart();
    };
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => requestAnimationFrame(() => requestAnimationFrame(go)));
}
