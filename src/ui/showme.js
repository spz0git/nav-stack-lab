/* ============================================================
   UI: "Show me" (think-first s18). A lesson Try whose cfg has "show": "<area>" highlights that area of the page in place:
   the rest dims, the area keeps full contrast inside a visible outline, and a one-sentence label sits beside it. It closes
   on a click anywhere, Escape, the next Show me, a scroll, a resize or when the lesson closes, and changes no setting.
   The names are the same list as SHOW_AREAS in tools/lessons.mjs (the build rejects any other).
   sel: the elements outlined (those not on screen are left out); say: the label; gone: the label when none shows, said
   where the area is found; via: what is outlined instead then (a pointer to where to go); part: [selector, text] an
   addition to the label when that part is hidden; clip: part of a tall area is enough.
   ============================================================ */
const SHOW_AREAS = {
  map: {
    sel: ['.mapwrap'],
    say: 'The map: its tools are in the top-left corner (pick Goal, then tap the floor to send the robot there); 2D / 3D and the zoom buttons are on the right.',
    gone: 'The map is hidden while the loop analysis shows. Press “← Back to the simulator” to see it.'
  },
  transport: {
    sel: ['#timeline .controls'],
    say: 'Run starts and pauses the robot, Step moves it half a second, Reset starts over; the speed menu changes how fast it plays.',
    gone: 'Run, Step and Reset are under the map, which is hidden while the loop analysis shows. Press “← Back to the simulator”.'
  },
  status: {
    sel: ['#status', '#health'],
    say: 'The status strip: the mission state, the time, the goals reached, the pose and the collisions, with the health lights beside it.',
    part: ['#health', ' The four health lights show here while a lesson is open on a phone, and in the full simulator.'],
    gone: 'The status strip is above the map, which is hidden while the loop analysis shows. Press “← Back to the simulator”.'
  },
  plots: {
    sel: ['#dock'],
    via: ['#tg-dock'],
    say: 'Telemetry plots one signal against time; the buttons above the plot choose which.',
    gone: 'The telemetry dock is hidden. Turn it on with “Telemetry dock” at the top right, or “Telemetry” in the bar at the bottom of a phone.'
  },
  tabs: {
    sel: ['#tabs'],
    via: ['#mode-sim'],
    say: 'The tabs Localize, Perceive, Plan and Control hold each step’s settings.',
    gone: 'The tabs are on the Simulate side: press Simulate to see Localize, Perceive, Plan and Control, where each step’s settings are.'
  },
  modes: {
    sel: ['#modesel', '#tg-adv'],
    say: 'Simulate and Learn switch the side column; Full simulator opens every tab, setting and plot.',
    gone: 'Simulate, Learn and Full simulator are in the bar at the top of the page.'
  },
  learn: {
    sel: ['#learnview'],
    via: ['#modesel'],
    clip: true,
    say: 'The Learn column: the lesson list behind “← All lessons”, and in a lesson the Before you press question, Run experiment and the After the run question.',
    gone: 'The Learn column is behind the Learn button at the top of the page.'
  },
  layers: {
    sel: ['#mv-layers', '#mv-key'],
    say: 'Layers chooses what the map draws; the ? button is the map key that explains every symbol.',
    gone: 'The Layers and ? buttons are on the map, which is hidden while the loop analysis shows. Press “← Back to the simulator”.'
  },
  // The four below are for the lesson Looks (ui/look.js; Show me has no button for them)
  log: {
    sel: ['.tele-log'],
    say: 'The event log: what the robot and its planner report, with the time of each line.',
    gone: 'The event log is in the telemetry dock, which is hidden. Turn it on with “Telemetry dock” at the top right, or “Telemetry” in the bar at the bottom of a phone.'
  },
  metrics: {
    sel: ['.tele-met'],
    say: 'The Metrics list: the run’s measured numbers, such as distance, clearance and collisions.',
    gone: 'The Metrics list is in the telemetry dock, which is hidden. Turn it on with “Telemetry dock” at the top right, or “Telemetry” in the bar at the bottom of a phone.'
  },
  health: {
    sel: ['#health'],
    say: 'The four health lights: Localize, Perceive, Plan and Control, each green, amber or red.',
    gone: 'The four health lights sit beside the status strip; they show while a lesson is open on a phone, and in the full simulator.'
  },
  settings: {
    sel: ['#tabs', '#panes'],
    via: ['#mode-sim'],
    say: 'The tabs and the settings of the one that is open.',
    gone: 'The settings are on the Simulate side: press Simulate to see the tabs and the settings of the one that is open.'
  }
};
let showMeOn = null; // {nodes, opener, off, opts, place} while a highlight is open
let smGen = 0; // counts starts and closes: a tour step whose placement is still pending is dropped when it changes
const smSVG = 'http://www.w3.org/2000/svg';
const smShown = el => {
  if (!el) return false;
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
};
function showMeClose(focusOpener) {
  const o = showMeOn;
  if (!o) return;
  showMeOn = null;
  smGen++;
  o.off();
  o.nodes.forEach(n => n.remove());
  const live = $('#showme-live');
  if (live) live.textContent = '';
  if (o.opts && o.opts.onClose) o.opts.onClose();
  if (focusOpener && o.opener && o.opener.isConnected) o.opener.focus({preventScroll: true});
}
// The label's place: below, above, right or left of the first outlined box, whichever fits the viewport; else inside it
// v: {top, bottom}, strips of the viewport that are not available (the tour's bar)
function smPlace(label, r, v = {top: 0, bottom: 0}) {
  const m = 8,
    w = label.offsetWidth,
    h = label.offsetHeight,
    cx = Math.max(m, Math.min(innerWidth - w - m, r.x + r.w / 2 - w / 2)),
    cy = Math.max(m + v.top, Math.min(innerHeight - h - m - v.bottom, r.y + r.h / 2 - h / 2)),
    spots = [
      [cx, r.y + r.h + m],
      [cx, r.y - h - m],
      [r.x + r.w + m, cy],
      [r.x - w - m, cy]
    ];
  const at = spots.find(([x, y]) => x >= m && y >= m + v.top && x + w <= innerWidth - m && y + h <= innerHeight - m - v.bottom);
  const [x, y] = at || [cx, Math.max(m + v.top, Math.min(innerHeight - h - m - v.bottom, r.y + r.h - h - m))];
  label.style.left = x + 'px';
  label.style.top = y + 'px';
}
// find: the opener's lookup, for s15's back button on the stacked layout
// opts (the tour, ui/tour.js; without it everything is as above): keep: click, scroll and resize do not close it, and Esc is
// the caller's; onDim(): a click on the dim while kept; head: a first, bold line before the text; closing: the label's last line; extra: [[class, text]] paragraphs between the text and that line; live: (say) => the announcement; view: (pass) => {top, bottom} strips the
// outline and label stay out of; onPlace(boxes, label, pass): after each placement, 'again' on pass 0 places once more;
// onClose: when it closes; the open highlight's place() puts it again (scroll) without a jump
function showMeStart(name, opener, find, backLabel, opts) {
  const A = SHOW_AREAS[name],
    keep = !!(opts && opts.keep);
  showMeClose();
  if (!A) return;
  const gen = ++smGen;
  const els = A.sel.map(s => $(s)).filter(smShown),
    via = els.length || !A.via ? [] : A.via.map(s => $(s)).filter(smShown),
    on = els.length ? els : via;
  let say = els.length ? A.say : A.gone;
  if (els.length && A.part && !smShown($(A.part[0]))) say += A.part[1];
  if (on.length && !gridMQ.matches) tryJump(find, backLabel, {el: on[0], clip: A.clip});
  // the outline is placed once the scroll has landed
  requestAnimationFrame(() =>
    requestAnimationFrame(() => {
      if (keep ? gen !== smGen : showMeOn) return;
      const ZERO = {top: 0, bottom: 0},
        measure = v =>
          on.map(e => {
            const r = e.getBoundingClientRect(),
              x0 = Math.max(3, r.left - 4),
              y0 = Math.max(3 + v.top, r.top - 4),
              x1 = Math.min(innerWidth - 3, r.right + 4),
              y1 = Math.min(innerHeight - 3 - v.bottom, r.bottom + 4);
            return {x: x0, y: y0, w: Math.max(0, x1 - x0), h: Math.max(0, y1 - y0)};
          }),
        paint = boxes => {
          const holes = boxes.map(b => `M${b.x} ${b.y}h${b.w}v${b.h}h${-b.w}z`).join('');
          svg.innerHTML =
            `<path class="sm-dim" fill-rule="evenodd" d="M0 0H${innerWidth}V${innerHeight}H0z${holes}"/>` +
            boxes
              .map(
                b =>
                  `<rect class="sm-out1" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="6"/><rect class="sm-out2" x="${b.x}" y="${b.y}" width="${b.w}" height="${b.h}" rx="6"/>`
              )
              .join('');
        },
        // outline and label, from where the elements are now (the tour places again on a scroll)
        place = () => {
          for (let pass = 0; pass < 2; pass++) {
            const v = (opts && opts.view && opts.view(pass)) || ZERO,
              boxes = measure(v);
            paint(boxes);
            if (boxes.length || !keep) smPlace(label, boxes[0] || {x: innerWidth / 2, y: innerHeight / 2, w: 0, h: 0}, v);
            else {
              // no element on screen: the label sits in the middle
              label.style.left = Math.max(8, (innerWidth - label.offsetWidth) / 2) + 'px';
              label.style.top = Math.max(8 + v.top, (innerHeight - v.bottom - label.offsetHeight) / 2) + 'px';
            }
            if (!opts || !opts.onPlace || opts.onPlace(boxes, label, pass) !== 'again') break;
          }
        };
      const svg = document.createElementNS(smSVG, 'svg');
      svg.setAttribute('class', keep ? 'showme-ov keep' : 'showme-ov');
      svg.setAttribute('aria-hidden', 'true');
      const label = document.createElement('div');
      label.className = 'showme-label';
      label.setAttribute('aria-hidden', 'true');
      label.dataset.area = name;
      label.innerHTML = `${opts && opts.head ? `<p class="sm-head">${esc(opts.head)}</p>` : ''}<p class="sm-say">${esc(say)}</p>${((opts && opts.extra) || []).map(([c, t]) => `<p class="${c}">${esc(t)}</p>`).join('')}<p class="sm-close">${esc((opts && opts.closing) || 'Click anywhere or press Esc to close.')}</p>`;
      label.style.width = Math.min(340, innerWidth - 16) + 'px';
      document.body.append(svg, label);
      place();
      let live = $('#showme-live');
      if (!live) {
        live = document.createElement('div');
        live.id = 'showme-live';
        live.className = 'sr-only';
        live.setAttribute('role', 'status');
        live.setAttribute('aria-live', 'polite');
        document.body.appendChild(live);
      }
      live.textContent = opts && opts.live ? opts.live(say) : say;
      const onKey = e => {
          if (e.key !== 'Escape') return;
          e.preventDefault();
          e.stopPropagation();
          showMeClose(true);
        },
        onScroll = e => {
          const t = e.target;
          if (t === document || t === document.documentElement || t.id === 'learnview' || (t.classList && t.classList.contains('right')))
            showMeClose();
        },
        onSize = () => showMeClose();
      // a click anywhere closes it; one that lands on a Show me button also presses that button
      svg.onclick = e => {
        if (keep) return opts.onDim && opts.onDim(); // the tour closes only by its own buttons and Esc
        showMeClose();
        const b = document.elementFromPoint(e.clientX, e.clientY);
        const sb = b && b.closest && b.closest('button[data-show]');
        if (sb) sb.click();
      };
      if (!keep) {
        document.addEventListener('keydown', onKey, true);
        addEventListener('scroll', onScroll, true);
        addEventListener('resize', onSize);
      }
      showMeOn = {
        nodes: [svg, label],
        opener,
        opts,
        place,
        off: () => {
          document.removeEventListener('keydown', onKey, true);
          removeEventListener('scroll', onScroll, true);
          removeEventListener('resize', onSize);
        }
      };
    })
  );
}
