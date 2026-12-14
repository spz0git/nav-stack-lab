/* ============================================================
   UI: lesson "Look" (think-first s22). A Try whose explained object has `look: {area, label}` (a "Look:" line in its lesson)
   draws a ring around a part of the page when its run starts, with a label beside it that names what to watch and never the
   result; the Try's card gets the same line with a "Show again" link. The ring dims nothing, never takes focus, scrolls or
   catches a click, and goes after LOOK_MS, on Reset or a new run, another Try, the lesson closing, a mode switch or Escape.
   The areas are SHOW_AREAS (ui/showme.js; the build rejects any other name); a Show me and a Look are never open together.
   ============================================================ */
const LOOK_MS = 12000;
// Where an area is found, for the card's line when no ring is drawn (the others say it in their `gone` text)
const LOOK_WHERE = {plots: 'in the telemetry dock under the map', settings: 'in the tab panel beside the map'};
let lookOn = null; // {nodes, els, find, area, S0, timer, raf, key, svg, label, off} while a ring shows
let lookToken = {}; // a press or Show again takes a new one; a Look that is still waiting for the page to settle checks it
const lookOf = (id, j) => {
  const it = lessonItem(id),
    x = it && it.L.tries[j] && it.L.tries[j][2];
  return (x && x.look) || null;
};
// The dock folds to its toolbar strip rather than hiding: the plots are shown only while the plot itself has a box
const lookShown = (area, e) => smShown(e) && (area !== 'plots' || smShown($('#plot')));
const lookTourOpen = () => {
  const t = $('#tour-bar');
  return !!t && smShown(t);
};
// The card's line under the Run button: real text, with the link; `extra` says where to find the area when no ring shows
function lookLineHTML(look, id, j, extra) {
  const k = `${id}:${j}`;
  return `<p class="look-line" data-lk="${k}"><b>Look:</b> ${esc(look.label)}<span class="look-where">${extra ? ' ' + esc(extra) : ''}</span> <button type="button" class="linklike" data-look="${k}" aria-label="Show again: ${esc(look.label)}">Show again</button></p>`;
}
function lookLineSet(id, j, extra) {
  const look = lookOf(id, j),
    b = $('#learnview') && $('#learnview').querySelector(`[data-try="${id}:${j}"]`),
    li = b && b.closest('li');
  if (!look || !li) return;
  const old = li.querySelector('.look-line');
  if (old) {
    // already there (Show again, or the card drawn with it after a reload): only the where text may change, so the link keeps focus
    old.querySelector('.look-where').textContent = extra ? ' ' + extra : '';
    return;
  }
  const host = li.querySelector('.predict') || li.querySelector('.exp-head');
  if (!host) return;
  const t = document.createElement('div');
  t.innerHTML = lookLineHTML(look, id, j, extra);
  if (host.classList.contains('predict')) host.appendChild(t.firstChild);
  else host.after(t.firstChild);
}
// The share of the areas' boxes that is inside the viewport less the pinned bars (the stacked layout's rule)
function lookVisibleShare(els) {
  const pin = tryPinned();
  let all = 0,
    seen = 0;
  for (const e of els) {
    const r = e.getBoundingClientRect(),
      w = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)),
      h = Math.max(0, Math.min(r.bottom, innerHeight - pin.bottom) - Math.max(r.top, pin.top));
    all += r.width * r.height;
    seen += w * h;
  }
  return all ? seen / all : 0;
}
const lookBox = e => {
  const r = e.getBoundingClientRect(),
    x0 = Math.max(3, r.left - 4),
    y0 = Math.max(3, r.top - 4),
    x1 = Math.min(innerWidth - 3, r.right + 4),
    y1 = Math.min(innerHeight - 3, r.bottom + 4);
  return {
    x: x0,
    y: y0,
    w: Math.max(0, x1 - x0),
    h: Math.max(0, y1 - y0),
    vis: r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth
  };
};
// What the label must keep clear of: the map, the transport row with Run/Step/Reset and the search player, and the plot, every other area's boxes (not one that holds or
// sits in the Look's own box, nor the Learn column and the mode switch), and the Try's question with its Run button
function lookProtected(own, area, card) {
  const out = [],
    rect = r => ({x: r.left, y: r.top, w: r.width, h: r.height});
  for (const s of ['.mapwrap', '#timeline', '#timeline .controls', '#searchchip', '#plot']) {
    const e = $(s);
    if (smShown(e)) out.push(rect(e.getBoundingClientRect()));
  }
  for (const [name, A] of Object.entries(SHOW_AREAS)) {
    if (name === area || name === 'learn' || name === 'modes') continue;
    for (const s of A.sel) {
      const e = $(s);
      if (smShown(e) && !own.some(o => e.contains(o) || o.contains(e))) out.push(rect(e.getBoundingClientRect()));
    }
  }
  if (card) out.push(rect(card.getBoundingClientRect()));
  return out;
}
// The label's place: below, above, right or left of the ring, sliding along that side until it clears everything it must
// not cover; null when no side fits (then only the card's line says it)
function lookPlace(label, boxes, prot, keep) {
  const m = 8,
    w = label.offsetWidth,
    h = label.offsetHeight,
    pin = tryPinned(),
    bar = $('#appbar') && $('#appbar').getBoundingClientRect(), // the label does not sit on the app bar
    x0 = m,
    x1 = innerWidth - m - w,
    y0 = Math.max(m, pin.top + m, (bar ? bar.bottom : 0) + m),
    y1 = innerHeight - Math.max(m, pin.bottom + m) - h,
    ux0 = Math.min(...boxes.map(b => b.x)),
    uy0 = Math.min(...boxes.map(b => b.y)),
    ux1 = Math.max(...boxes.map(b => b.x + b.w)),
    uy1 = Math.max(...boxes.map(b => b.y + b.h)),
    hit = (a, b, g) => a.x < b.x + b.w + g && a.x + a.w + g > b.x && a.y < b.y + b.h + g && a.y + a.h + g > b.y,
    ok = (x, y) => {
      const l = {x, y, w, h};
      return !boxes.some(b => hit(l, b, 2)) && !prot.some(p => hit(l, p, 2));
    },
    slide = (lo, hi, mid) => {
      if (hi < lo) return [];
      const c = Math.max(lo, Math.min(hi, mid)),
        out = [c];
      for (let d = 24; c - d >= lo || c + d <= hi; d += 24) {
        if (c - d >= lo) out.push(c - d);
        if (c + d <= hi) out.push(c + d);
      }
      return out;
    },
    cx = (ux0 + ux1) / 2 - w / 2,
    cy = (uy0 + uy1) / 2 - h / 2,
    sides = [
      () => (uy1 + m + h <= innerHeight - m ? slide(x0, x1, cx).map(x => [x, uy1 + m]) : []),
      () => (uy0 - m - h >= y0 ? slide(x0, x1, cx).map(x => [x, uy0 - m - h]) : []),
      () => (ux1 + m + w <= innerWidth - m ? slide(y0, y1, cy).map(y => [ux1 + m, y]) : []),
      () => (ux0 - m - w >= m ? slide(y0, y1, cy).map(y => [ux0 - m - w, y]) : [])
    ];
  if (keep && keep[0] >= x0 && keep[0] <= x1 + 0.5 && keep[1] >= y0 && keep[1] + h <= innerHeight - m && ok(keep[0], keep[1])) return keep;
  for (const side of sides) {
    const at = side().find(([x, y]) => x >= x0 && y >= y0 && x <= x1 + 0.5 && y + h <= innerHeight - m && ok(x, y));
    if (at) return at;
  }
  return null;
}
function lookHide() {
  const o = lookOn;
  if (!o) return;
  lookOn = null;
  clearTimeout(o.timer);
  cancelAnimationFrame(o.raf);
  o.off();
  o.nodes.forEach(n => n.remove());
  const live = $('#look-live');
  if (live) live.textContent = '';
}
// Closes the Look and cancels one still waiting to be drawn
function lookClose() {
  lookToken = {};
  lookHide();
}
// One frame: the ring follows its elements (and hides while all are wholly off screen); the label is placed again when a box moved
function lookFrame() {
  const o = lookOn;
  if (!o) return;
  o.raf = requestAnimationFrame(lookFrame);
  if (S !== o.S0 || lookTourOpen() || showMeOn) return lookClose(); // Reset or a new run; the tour or a Show me
  const els = o.els.filter(e => e.isConnected && lookShown(o.area, e)),
    boxes = els.map(lookBox).filter(b => b.vis),
    card = (() => {
      const b = o.find();
      return b && (b.closest('.predict') || b.closest('.exp-head'));
    })(),
    prot = lookProtected(els, o.area, card),
    num = v => Math.round(v),
    key =
      boxes.map(b => [b.x, b.y, b.w, b.h].map(num).join(',')).join(';') +
      `|${innerWidth}x${innerHeight}|` +
      prot.map(r => [r.x, r.y, r.w, r.h].map(num).join(',')).join(';');
  if (key === o.key) return;
  o.key = key;
  o.svg.style.display = o.label.style.display = boxes.length ? '' : 'none';
  if (!boxes.length) return;
  // the rects are moved, not rebuilt, so the pulses are not restarted by a scroll
  while (o.svg.children.length > boxes.length * 2) o.svg.lastChild.remove();
  boxes.forEach((b, k) => {
    for (const c of ['sm-out1', 'sm-out2']) {
      let r = o.svg.children[2 * k + (c === 'sm-out1' ? 0 : 1)];
      if (!r) {
        r = document.createElementNS(smSVG, 'rect');
        r.setAttribute('class', c);
        r.setAttribute('rx', '6');
        o.svg.appendChild(r);
      }
      r.setAttribute('x', b.x);
      r.setAttribute('y', b.y);
      r.setAttribute('width', b.w);
      r.setAttribute('height', b.h);
    }
  });
  const at = lookPlace(o.label, boxes, prot, o.at);
  o.at = at;
  if (at) {
    o.label.style.left = at[0] + 'px';
    o.label.style.top = at[1] + 'px';
  } else o.label.style.display = 'none';
}
// manual: Show again (it may scroll, and draws the ring wherever the area is); else the press's Look, drawn only if the area
// is at least half in view on the stacked layout, and never scrolling
function lookStart(id, j, manual, tok) {
  const look = lookOf(id, j);
  lookHide();
  if (!look || lookTourOpen()) return;
  showMeClose();
  const A = SHOW_AREAS[look.area],
    find = () => $('#learnview').querySelector(`[data-try="${id}:${j}"]`),
    shownEls = () => A.sel.map(s => $(s)).filter(e => lookShown(look.area, e)),
    draw = () => {
      if (tok !== lookToken || lookOn || lookTourOpen()) return;
      const els = shownEls(),
        ring = els.length > 0 && (manual || gridMQ.matches || lookVisibleShare(els) >= 0.5);
      lookLineSet(id, j, ring ? '' : els.length ? (LOOK_WHERE[look.area] ? `It is ${LOOK_WHERE[look.area]}.` : '') : A.gone);
      if (!ring) return;
      const svg = document.createElementNS(smSVG, 'svg'),
        label = document.createElement('div');
      svg.setAttribute('class', 'look-ov');
      svg.setAttribute('aria-hidden', 'true');
      label.className = 'look-label';
      label.setAttribute('aria-hidden', 'true');
      label.dataset.area = look.area;
      label.textContent = look.label;
      label.style.left = label.style.top = '0px';
      document.body.append(svg, label);
      let live = $('#look-live');
      if (!live) {
        live = document.createElement('div');
        live.id = 'look-live';
        live.className = 'sr-only';
        live.setAttribute('role', 'status');
        live.setAttribute('aria-live', 'polite');
        document.body.appendChild(live);
      }
      live.textContent = 'Look: ' + look.label;
      const onKey = e => {
        if (e.key === 'Escape') lookClose();
      };
      document.addEventListener('keydown', onKey);
      lookOn = {
        nodes: [svg, label],
        els,
        find,
        area: look.area,
        S0: S,
        svg,
        label,
        key: '',
        timer: setTimeout(lookClose, LOOK_MS),
        raf: 0,
        off: () => document.removeEventListener('keydown', onKey)
      };
      lookFrame();
    },
    raf2 = f => requestAnimationFrame(() => requestAnimationFrame(f));
  if (manual) {
    const els = shownEls();
    if (els.length && !gridMQ.matches) tryJump(find, `Back to experiment ${j + 1}`, {el: els[0], clip: A.clip});
    raf2(draw);
  } else if (gridMQ.matches) requestAnimationFrame(draw);
  else {
    // the press's own jump to the map may still be scrolling: look once the page has been still for a moment
    let last = scrollY,
      still = performance.now();
    const t0 = still,
      tick = () => {
        if (tok !== lookToken) return;
        const now = performance.now();
        if (scrollY !== last) {
          last = scrollY;
          still = now;
        }
        if (now - still > 120 || now - t0 > 800) draw();
        else requestAnimationFrame(tick);
      };
    requestAnimationFrame(tick);
  }
}
// "Show again" on a card's line (also after a reload, when the line is drawn with the card)
document.addEventListener('click', e => {
  const b = e.target.closest && e.target.closest('button[data-look]');
  if (!b) return;
  const [g, i, j] = b.dataset.look.split(':');
  lookClose();
  lookStart(`${g}:${i}`, +j, true, lookToken);
});
