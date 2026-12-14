/* ============================================================
   UI: the modes (Simulate · Learn; Analyze opens from the Control tab) and the Learn column
   ============================================================ */
// uiMode is what the switch shows. The left side is AN.mode (map or loop analysis); in Learn it follows the lesson.
let uiMode = 'sim',
  lessonOpen = null,
  userLayers = null,
  userView = null; // the view and 3D camera before the first lesson was opened, as userLayers (V3.state())
// Analyze is no longer a mode button (v84): it is a view of the simulator's steering loop, opened from the Control tab
// (Analyze this loop), the A key, lessons and chapters; while it shows, the switch shows Simulate pressed.
const MODES = [
  ['sim', 'Simulate', 'mode-sim'],
  ['learn', 'Learn', 'tab-learn']
]; // Learn keeps the old tab's id
const MODE_HINT = {
  sim: 'Run the stack on the map; tune it in the tabs on the right',
  an: 'Linear analysis of the tracking loop: margins, Bode, Nyquist, poles',
  learn: 'Guided lessons: open one, read it, press its Try buttons'
};
function setUIMode(m) {
  if (m === 'learn') {
    if (uiMode === 'learn' && lessonOpen) lessonBack();
    if (uiMode === 'learn' && chapterOpen) chapterBack();
    uiMode = 'learn';
  } else {
    uiMode = m;
    setMode(m);
  }
  syncModeUI();
  hashSoon();
}
function syncModeUI() {
  $('#modesel')
    .querySelectorAll('button')
    .forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === (uiMode === 'an' ? 'sim' : uiMode))));
  $('.layout').dataset.mode = uiMode;
  $('#learnview').hidden = uiMode !== 'learn';
  lookClose(); // a mode switch ends a Look
  if (uiMode !== 'learn') {
    tryBackHide();
    showMeClose();
  }
  $('#modesel').title = MODE_HINT[uiMode];
  const lb = $('#bb-learn');
  if (lb) lb.textContent = uiMode === 'learn' ? 'Simulate' : 'Learn';
  tabsFollowMode();
}
$('#modesel').innerHTML = MODES.map(
  ([v, l, id]) => `<button type="button" id="${id}" data-v="${v}" aria-pressed="${v === uiMode}">${l}</button>`
).join('');
$('#modesel')
  .querySelectorAll('button')
  .forEach(b => (b.onclick = () => setUIMode(b.dataset.v)));

// Map layers each lesson is about (Layers tab keys); opening a lesson shows only these, Back restores the user's set.
const LESSON_LAYERS = {
  intro: [
    ['trail', 'look'], // the loop: the path and the carrot
    ['belief', 'trail'],
    ['belief', 'beam', 'trail'],
    ['belief', 'trail'],
    ['lidar', 'ghost'],
    ['cost', 'trail'],
    ['search', 'cost'],
    ['trail', 'look'],
    ['trail', 'look'],
    ['agents', 'lidar'],
    ['agents', 'lidar'] // what the robot sees: the slice and the tracks
  ],
  loc: [
    ['belief', 'trail'],
    ['belief', 'beam', 'trail'],
    ['belief', 'beam', 'trail'],
    ['belief', 'beam', 'lidar'],
    ['belief', 'beam', 'trail'],
    ['belief', 'trail'],
    ['belief', 'lidar', 'trail'],
    ['belief', 'graph', 'trail']
  ],
  per: [
    ['lidar', 'ghost'],
    ['cost', 'lidar', 'ghost'],
    ['lidar', 'agents'],
    ['lidar', 'agents'],
    ['agents', 'lidar'],
    ['agents', 'vo', 'trail'],
    ['lidar', 'agents'],
    null, // lesson 8 keeps the default layers
    ['sonar', 'ghost', 'trail'] // lesson 9, the ultrasonic ring
  ],
  plan: [
    ['search', 'cost'],
    ['search', 'cost'],
    ['search', 'cost', 'trail'],
    ['search', 'cost', 'trail'],
    ['search', 'agents'],
    ['frontier', 'lidar', 'trail'],
    ['search', 'cost', 'trail'],
    ['cost', 'lidar', 'trail']
  ],
  ctl: [],
  saf: []
};
// The previous run is not one of them: it stays as the user set it, so that a Try can be compared with the run before.
function lessonLayers(id) {
  const [g, i] = id.split(':');
  const L = (LESSON_LAYERS[g] || [])[+i] || ['trail', 'dwa', 'look'];
  return Object.fromEntries(Object.keys(LAYERS).map(k => [k, k === 'ghostrun' ? (userLayers || LAYERS).ghostrun : L.includes(k)]));
}
// The positions of a group's lessons in list order: those marked `first` (the tour) lead, the rest keep file order
const lessonOrder = G => {
  const ix = G.items.map((_, i) => i);
  return [...ix.filter(i => G.items[i].first), ...ix.filter(i => !G.items[i].first)];
};
// The number the list shows: the lesson's place in list order (its id and #lesson= number are its file position)
const lessonNum = (G, i) => lessonOrder(G).indexOf(i) + 1;
const lessonItem = id => {
  const [g, i] = id.split(':'),
    G = LESSON_GROUPS().find(x => x.id === g);
  return G && G.items[+i] ? {G, i: +i, L: G.items[+i]} : null;
};
// Opening a lesson also sets the stage up as its first experiment would, without running it: the simulator on
// the lesson's level with its settings, tab and plot (sim lessons), or the Analyze view (control lessons), so the
// left side shows what the text talks about before any button is pressed. Not when a lesson is restored (Back from
// a chapter) or when a Try button opens it, since the Try sets the stage itself.
function openLesson(id, opts) {
  const it = lessonItem(id);
  if (!it) return false;
  const fresh = lessonOpen !== id && !(opts && opts.restore);
  if (lessonOpen !== id) {
    searchPlayStop();
    lookClose();
  }
  if (!userLayers) userLayers = {...LAYERS};
  if (!userView) userView = V3.state();
  lessonOpen = id;
  Object.assign(LAYERS, lessonLayers(id));
  if (!LEARN.seen[id]) {
    LEARN.seen[id] = 1;
    learnSave();
  }
  renderLearn();
  if (fresh) lessonStage(id);
  else draw();
  hashSoon();
  const v = $('#learnview');
  if (v.getBoundingClientRect().top < 0) v.scrollIntoView({block: 'start'});
  return true;
}
function lessonStage(id) {
  const it = lessonItem(id),
    t = it && it.L.tries[0],
    cfg = t && t[1];
  if (!cfg) return draw();
  // the tour's first step only highlights: the stage is L1, paused
  if (cfg.show && !cfg.sim) return void tryGo({sim: true, level: 0, hold: true, layers: lessonLayers(id)});
  // The stage sets the first Try up without running it: a search Try's run flag and an argument Try's check flag are
  // dropped here, so a search or a check starts only when the button is pressed.
  if (cfg.sim)
    tryGo({
      ...cfg,
      saf: cfg.saf && {...cfg.saf, run: false, check: false},
      layers: {...lessonLayers(id), ...(cfg.layers || {})},
      hold: true
    });
  else lessonGo({...cfg, test: undefined});
}
function lessonBack() {
  showMeClose();
  lookClose();
  searchPlayStop();
  lessonOpen = null;
  if (userLayers) {
    Object.assign(LAYERS, userLayers);
    userLayers = null;
  }
  if (userView) {
    V3.set(userView.mode, userView.cam);
    userView = null;
  }
  renderLearn();
  draw();
  if (activeTab === 'view') renderAllPanes();
  hashSoon();
}
function lessonLink(id) {
  const [g, i] = id.split(':');
  return location.href.split('#')[0] + `#lesson=${g}:${+i + 1}`;
}
// The open lesson's progress strip: the same circle as in the list, what fills it (each experiment, the self-check)
// and a reset. Pressing an experiment or passing the check updates it in place (lessonProgRefresh).
function lessonProgHTML(id) {
  const s = lessonState(id),
    it = lessonItem(id),
    tried = LEARN.tried[id] || [];
  if (!it) return '';
  const steps = it.L.tries
    .map(
      (t, j) =>
        `<span class="lp-step${tried.includes(j) ? ' ok' : ''}" title="${tried.includes(j) ? 'Run' : 'Not run yet'}: ${t[0].replace(/<[^>]+>/g, '').replace(/"/g, '&quot;')}">${tried.includes(j) ? '✓' : '○'} Experiment ${j + 1}</span>`
    )
    .concat(it.L.check ? [`<span class="lp-step${s.chk ? ' ok' : ''}">${s.chk ? '✓' : '○'} Check yourself</span>`] : [])
    .join('');
  return `<i class="ldot" data-st="${s.st}" aria-hidden="true"></i><span class="lp-txt">${s.st === 'done' ? 'Lesson done' : 'To complete this lesson:'}</span>${steps}<button type="button" class="btn small lp-reset" title="Clear this lesson's experiments, predictions and self-check in this browser, so its circle is empty again">Reset</button>`;
}
function wireLessonProg(v) {
  const b = v.querySelector('.lp-reset');
  if (b)
    b.onclick = () => {
      const id = lessonOpen;
      if (!id) return;
      learnReset(id); // back in the list it shows empty until it is opened again
      renderLearn();
    };
}
function lessonProgRefresh(id) {
  const v = $('#learnview'),
    d = v && v.querySelector(`details.lesson[data-l="${id}"]`);
  if (!d) return;
  const p = d.querySelector('.lprog');
  if (p) p.innerHTML = lessonProgHTML(id);
  wireLessonProg(v);
  const s = d.querySelector('summary');
  s.title = lessonStateText(id);
  s.querySelector('.ldot').dataset.st = lessonState(id).st;
  d.querySelectorAll('[data-try]').forEach(b => {
    const j = +b.dataset.try.split(':')[2];
    b.classList.toggle('tried', whyTried(id, j));
    if (whyTried(id, j)) whyShow(id, j);
  });
  d.querySelectorAll('.predict').forEach(p => predApply(p, false));
}
// After a Try: on the stacked layout (phones and tablets, where the map sits above the lesson) the page scrolls to the
// map, and a fixed "Back to experiment <n>" button returns to the Try, where its why question waits. Where the map is
// beside the lesson (the desktop grid) nothing scrolls. The jump leaves keyboard focus where it was.
const gridMQ = matchMedia('(min-width: 961px) and (min-height: 600px)');
const reducedMQ = matchMedia('(prefers-reduced-motion: reduce)');
let tryBack = null; // {find, io} while the back button is armed: find() gives the Try's button
// Where the Try's result shows: the stage's rendered top (.stage has a box on tablets; on phones it is display: contents
// and the map is its first box), or in Analyze the response and pole plots
function stageTopEl() {
  const an = $('#anview:not([hidden])'),
    st = $('.stage');
  if (an) return $('.an-main', an) || an;
  return st.getBoundingClientRect().height > 0 ? st : $('#simview:not([hidden]) > .mapwrap');
}
function tryBackHide() {
  if (tryBack) tryBack.io.disconnect();
  tryBack = null;
  const b = $('#try-back');
  if (b) b.hidden = true;
}
gridMQ.addEventListener('change', e => e.matches && tryBackHide());
const tryScroll = (y, now) => scrollTo({top: Math.max(0, y), behavior: now || reducedMQ.matches ? 'instant' : 'smooth'});
// The height of what stays pinned over the page's top (the sticky transport) and bottom (the phone's bottom bar)
function tryPinned() {
  const tr = $('#transport'),
    bb = $('.bottombar'),
    r = tr && tr.getBoundingClientRect();
  return {
    top: tr && getComputedStyle(tr).position === 'sticky' ? Math.ceil(r.height) : 0, // it sticks once the lesson is in view
    bottom: bb && getComputedStyle(bb).display !== 'none' ? bb.offsetHeight : 0
  };
}
// find() returns the Try's button (a lesson's is looked up again, since opening its lesson rebuilds the card)
// at: {el, clip} scrolls to that element instead of the stage (Show me, instantly so its outline can be placed): only if it
// is not in view (clip: if no part of it is)
function tryJump(find, label, at) {
  tryBackHide();
  if (gridMQ.matches) return;
  if (at) {
    const r = at.el.getBoundingClientRect(),
      pin = tryPinned(),
      inTransport = !!at.el.closest('#transport'),
      top = inTransport ? 0 : pin.top,
      ok = at.clip ? r.bottom > top && r.top < innerHeight - pin.bottom : r.top >= top && r.bottom <= innerHeight - pin.bottom;
    if (!ok) tryScroll(scrollY + r.top - top - 8, true);
  } else {
    const t = stageTopEl();
    if (t) {
      const to = Math.max(0, scrollY + t.getBoundingClientRect().top - 4); // 4 px of margin: the status line above may still change height
      tryScroll(to);
      // if what is above changed height during the scroll, put the stage's top back at 4 px once the scroll has reached
      // its target (a scrollend before that, from an earlier scroll, is ignored; after 3 s nothing is corrected)
      const fix = () => {
        if (Math.abs(scrollY - to) > 2) return;
        removeEventListener('scrollend', fix);
        const e = stageTopEl(),
          y = e && e.getBoundingClientRect().top;
        if (e && Math.abs(y - 4) > 2) tryScroll(scrollY + y - 4, true);
      };
      addEventListener('scrollend', fix);
      setTimeout(() => removeEventListener('scrollend', fix), 3000);
    }
  }
  const b = find();
  if (!b) return;
  let bk = $('#try-back');
  if (!bk) {
    bk = document.createElement('button');
    bk.type = 'button';
    bk.id = 'try-back';
    bk.className = 'btn tryback';
    bk.title = 'Scroll back to the experiment button and its question';
    bk.onclick = tryBackGo;
    document.body.appendChild(bk);
  }
  bk.textContent = label;
  // shown while the button is out of view: above the pinned bars, not behind them
  const pin = tryPinned() || {},
    io = new IntersectionObserver(es => (bk.hidden = es[es.length - 1].isIntersecting), {
      rootMargin: `-${pin.top || 0}px 0px -${pin.bottom || 0}px 0px`
    });
  io.observe(b);
  tryBack = {find, io};
  bk.hidden = true;
}
function tryBackGo() {
  const b = tryBack && tryBack.find();
  if (!b) return tryBackHide();
  tryScroll(scrollY + b.getBoundingClientRect().top - tryPinned().top - 12);
  const li = b.closest('li'),
    f = (li && li.querySelector('.why-opt')) || b;
  f.focus({preventScroll: true});
}
const NUDGE_TITLE = 'Pick an answer above first, or press to just run it';
// The why question after a run: three causes, one right; a pick marks the pick and the right cause and says why
const whyTried = (id, j) => (LEARN.tried[id] || []).includes(j);
const whyCause = t => t.replace(/\.\s*$/, '');
const whyResText = (w, k) => (k === w.a ? `Right: ${w.opts[k].r}` : `Not quite. ${w.opts[k].r} The cause is: ${whyCause(w.opts[w.a].t)}.`);
function whyHTML(w, id, j) {
  const wk = `${id}:${j}`,
    ch = LEARN.why[wk] >= 0 && LEARN.why[wk] < w.opts.length ? LEARN.why[wk] : null; // a stored pick outside this why's causes is ignored
  return `<div class="why" data-wk="${wk}" role="group" aria-label="Why question"><p><b>After the run.</b> ${w.q}</p><div class="pred-opts">${w.opts.map((o, k) => `<button type="button" class="why-opt${ch == null ? '' : k === w.a ? ' ok' : k === ch ? ' no' : ''}" data-k="${k}" aria-pressed="${ch === k}">${o.t}</button>`).join('')}</div><p class="why-res" aria-live="polite">${ch == null ? '' : whyResText(w, ch)}</p></div>`;
}
// The Try's why block in the page, after its first press (the card is not rebuilt)
function whyShow(id, j) {
  const it = lessonItem(id),
    w = it && it.L.tries[j][2] && it.L.tries[j][2].why,
    li = $('#learnview') && $('#learnview').querySelector(`[data-try="${id}:${j}"]`);
  if (!w || !li || !li.closest('li') || li.closest('li').querySelector('.why')) return;
  li.closest('li').insertAdjacentHTML('beforeend', whyHTML(w, id, j));
  wireWhy(li.closest('li'));
}
function wireWhy(root) {
  root.querySelectorAll('.why-opt').forEach(b => (b.onclick = () => whyPick(b.closest('.why'), +b.dataset.k)));
}
function whyPick(div, k) {
  const wk = div.dataset.wk,
    [g, i, j] = wk.split(':'),
    it = lessonItem(g + ':' + i),
    w = it && it.L.tries[+j][2] && it.L.tries[+j][2].why;
  if (!w) return;
  LEARN.why[wk] = k;
  learnSave();
  div.querySelectorAll('.why-opt').forEach(b => {
    const kk = +b.dataset.k;
    b.setAttribute('aria-pressed', String(kk === k));
    b.classList.toggle('ok', kk === w.a);
    b.classList.toggle('no', kk === k && k !== w.a);
  });
  div.querySelector('.why-res').innerHTML = whyResText(w, k); // the lesson's own HTML (MathML from its TeX)
}
// A lesson body: the text, its experiments, questions, then its terms. A try is [label, cfg] or, explained,
// [label, cfg, {setup, see, shows}]; explained tries render as numbered cards. L.q = [[question, answer], …].
function lessonBodyHTML(L, id) {
  const explained = L.tries.some(t => t[2]),
    // A Try with a Predict has its button below the answers, "Run experiment <n>", dimmed (nudge) until the pick is made
    // (predPick undims it); it still runs. The label is fixed text, so it needs no marking. Others: the lesson's label.
    btn = (j, below) => {
      const tried = (LEARN.tried[id] || []).includes(j) ? ' tried' : '';
      if (!below)
        return `<button class="btn${tried}" data-try="${id}:${j}"${L.tries[j][1].show ? ` data-show="${L.tries[j][1].show}"` : ''}>\u0002${j}\u0002</button>`;
      const nudge = LEARN.pred[`${id}:${j}`] == null && !tried;
      return `<button class="btn${nudge ? ' nudge' : ''}${tried}" data-try="${id}:${j}"${nudge ? ` aria-label="Run experiment ${j + 1}, pick an answer first" title="${NUDGE_TITLE}"` : ''}>Run experiment ${j + 1}</button>`;
    };
  // Predict first: an experiment with a `predict` question hides "What you will see" until the learner has picked an
  // answer (or opens it); the pick is remembered in this browser. Without a question the text shows as before.
  const tries = explained
    ? `<h4 class="exph">Experiments</h4><ol class="experiments">` +
      L.tries
        .map((t, j) => {
          const x = t[2] || {},
            pr = x.predict,
            pk = `${id}:${j}`,
            ch = pr ? LEARN.pred[pk] : undefined,
            ran = whyTried(id, j);
          const shows = x.shows ? `<p><b>What it shows.</b> ${x.shows}</p>` : '',
            see = (x.see ? `<p><b>What you will see.</b> ${x.see}</p>` : '') + shows;
          return (
            `<li><div class="exp-head">${pr ? '' : btn(j)}</div>` +
            (x.look && !pr && whyTried(id, j) ? lookLineHTML(x.look, id, j) : '') +
            (t[1].saf ? `<div class="saf-embed" data-safk="${id}:${j}"></div>` : '') + // its search or argument (ui/safety.js)
            (x.about ? `<p>${x.about}</p>` : '') +
            (x.setup ? `<p><b>Setup.</b> ${x.setup}</p>` : '') +
            (pr
              ? `<div class="predict" data-pk="${pk}"><p><b>Before you press.</b> ${pr.q}</p><div class="pred-opts">${pr.opts.map((o, k) => `<button type="button" class="pred-opt${ran && ch != null ? (k === pr.a ? ' ok' : k === ch ? ' no' : '') : ''}" data-k="${k}" aria-pressed="${ch === k}">${o}</button>`).join('')}</div>${btn(j, true)}<p class="pred-res">${predResText(pr, ch, ran, !!LEARN.pre[pk], j)}</p>${x.look && whyTried(id, j) ? lookLineHTML(x.look, id, j) : ''}</div>` +
                `<details class="see"${ran ? ' open' : ''}><summary>What you will see</summary>${x.see ? `<p>${x.see}</p>` : ''}${shows}</details>`
              : see) +
            (x.why && whyTried(id, j) ? whyHTML(x.why, id, j) : '') +
            `</li>`
          );
        })
        .join('') +
      `</ol>`
    : `<div class="tries">${L.tries.map((t, j) => btn(j)).join('')}</div>`;
  const triesAndCode = tries + '\u0003'; // the code block is inserted after the glossary marking (it must not be marked)
  const code = lessonCodeHTML(L, id);
  const c = L.check,
    done = c && LEARN.check[id];
  const check = c
    ? `<h4 class="exph">Check yourself</h4><div class="selfcheck" data-ck="${id}"><p>${c.q}</p><div class="sc-row"><input type="text" inputmode="decimal" autocomplete="off" aria-label="Your answer"${done ? ` value="${c.a}"` : ''}>${c.unit ? `<span class="unit">${c.unit}</span>` : ''}<button type="button" class="btn sc-go">Check</button></div><p class="sc-res${done ? ' ok' : ''}">${done ? `Right. ${c.how}` : ''}</p></div>`
    : '';
  const q =
    L.q && L.q.length
      ? `<h4 class="exph">Think about</h4><div class="questions">${L.q.map(([qq, a]) => `<details class="q"><summary>${qq}</summary><p>${a}</p></details>`).join('')}</div>`
      : '';
  return (
    glossMarkFor(L, L.b + triesAndCode + check + q)
      .replace(/\u0002(\d+)\u0002/g, (_, j) => L.tries[+j][0])
      .replace('\u0003', () => code) + glossTermsHTML(L)
  );
}
// The code behind a lesson (L.code from "## Code:" in its markdown): the marked snippet of the page's own source,
// read-only, the lesson's focus lines tinted, with "Edit and run" (the slot example into the Code tab, the matching
// parameter on "Your code", the lesson's level set up and paused) and the whole module in the source viewer.
function lessonCodeHTML(L, id) {
  const c = L.code,
    sn = c && lessonOpen === id && codeSnippet(c.snip); // only the open lesson's: every lesson body is in the DOM
  if (!sn) return '';
  const lines = sn.text.split('\n'),
    focus = new Set();
  for (const f of c.focus) {
    const a = lines.findIndex(l => l.includes(f[0]));
    if (a < 0) continue;
    const b = f[1] ? lines.findIndex((l, k) => k >= a && l.includes(f[1])) : a;
    for (let k = a; k <= (b < 0 ? a : b); k++) focus.add(k + 1);
  }
  const ex = c.ex ? slotExample(c.ex.split('/')[0], c.ex.split('/')[1]) : null,
    slot = c.ex ? SLOT_DEFS[c.ex.split('/')[0]] : null;
  return (
    `<h4 class="exph">The code</h4><div class="lcode"><div class="lcode-head"><span class="lcode-fn">${esc(c.t)}</span><span class="lbl">${sn.file} · lines ${sn.from}–${sn.to}</span></div>` +
    `<pre class="codehl lcode-pre" tabindex="0" aria-label="${esc(c.t)}">${codeHighlight(sn.text, 0, focus)}</pre>` +
    (c.note ? `<p class="note">${c.note}</p>` : '') +
    `<div class="tries">${ex && ex.code ? `<button class="btn small" data-ex="${c.ex}" data-exl="${id}" title="Open the Code tab with this example as your ${slot.name.toLowerCase()}, on this lesson's level">Edit and run: ${esc(ex.name)} as your ${slot.name.toLowerCase()}</button>` : ''}<button class="btn small" data-src="${sn.file}">Whole module</button></div></div>`
  );
}
// "Edit and run": the example into the editor and the worker, the parameter on "Your code", the lesson's level
// (its first simulator experiment, or the vehicle's level for an Analyze lesson) set up on the Code tab, paused.
function codeOpen(exId, lessonId) {
  const [k, eid] = exId.split('/'),
    ex = slotExample(k, eid),
    D = SLOT_DEFS[k];
  if (!ex.code) return;
  const it = lessonId && lessonItem(lessonId),
    t = it && it.L.tries.find(x => x[1].sim),
    cfg0 = t ? t[1] : it ? {sim: true, level: LV_DIFF} : {sim: true, keep: true}; // an Analyze lesson: the unicycle's level (the examples are written for it)
  SLOTS[k].code = ex.code;
  codeSlot = k;
  tryGo({
    ...cfg0,
    set: {...(cfg0.set || {}), [D.param]: 'custom'},
    tab: 'code',
    hold: true,
    layers: lessonId ? lessonLayers(lessonId) : undefined
  });
  if (uiMode === 'learn') setUIMode('sim'); // the console with the Code tab is the Simulate layout's; Learn brings the lesson back
  if (slotLoad(k, ex.code))
    logE(`Loaded the example "${ex.name}" as your ${D.name.toLowerCase()}: Run drives with it; edit, Load and use, Run again to compare`);
  renderAllPanes();
  refreshAll();
}
// The Predict's line under its options, by state: no pick and not run: nothing (the prompt above stands); picked, not
// run: the pick and what to press; run: the verdict (or "ran without a pick") and the measurement; a pick made after the
// run says it does not count. The options are the lesson's own HTML (MathML from its TeX).
function predResText(pr, k, ran, pre, j) {
  if (k == null) return ran ? `You ran this without a pick. The measurement says: ${pr.opts[pr.a]}.` : '';
  if (!ran) return `Picked: "${pr.opts[k]}". Press Run experiment ${j + 1}; the answer comes after the run.`;
  const v = k === pr.a ? `You predicted right: ${pr.opts[k]}.` : `You predicted "${pr.opts[k]}". The measurement says: ${pr.opts[pr.a]}.`;
  return pre ? v : `${v} This pick came after the run and does not count towards the lesson.`;
}
// A Predict block in the state LEARN gives it: the marks, the line, the Run button's nudge; open = also open "What you will see"
function predApply(div, open) {
  const pk = div.dataset.pk,
    [g, i, j] = pk.split(':'),
    it = lessonItem(g + ':' + i),
    pr = it && it.L.tries[+j][2] && it.L.tries[+j][2].predict;
  if (!pr) return;
  const k = LEARN.pred[pk] >= 0 && LEARN.pred[pk] < pr.opts.length ? LEARN.pred[pk] : null,
    ran = whyTried(g + ':' + i, +j);
  div.querySelectorAll('.pred-opt').forEach(b => {
    const kk = +b.dataset.k;
    b.setAttribute('aria-pressed', String(kk === k));
    b.classList.toggle('ok', ran && k != null && kk === pr.a);
    b.classList.toggle('no', ran && kk === k && k !== pr.a);
  });
  div.querySelector('.pred-res').innerHTML = predResText(pr, k, ran, !!LEARN.pre[pk], +j);
  const d = div.nextElementSibling;
  if (open && ran && d && d.classList.contains('see')) d.open = true;
  const nb = div.querySelector('button[data-try]');
  if (nb && (k != null || ran)) {
    nb.classList.remove('nudge');
    nb.removeAttribute('aria-label');
    nb.removeAttribute('title');
  }
}
// A prediction picked: remember it (and, before the run, that it came first), show its state. Before the run nothing
// is marked and "What you will see" stays closed; after it the verdict shows at once.
function predPick(div, k) {
  const pk = div.dataset.pk,
    [g, i, j] = pk.split(':'),
    it = lessonItem(g + ':' + i),
    pr = it && it.L.tries[+j][2] && it.L.tries[+j][2].predict;
  if (!pr) return;
  LEARN.pred[pk] = k;
  if (!whyTried(g + ':' + i, +j)) LEARN.pre[pk] = true;
  learnSave();
  predApply(div, true);
}
// The numeric self-check: right within the tolerance, or the working after a second miss. A worked answer need not be
// exact: anything within SC_NEAR of it counts, with the exact value shown, unless the question asks for an exact
// count (Tolerance 0).
const SC_NEAR = 0.05;
const scTries = {};
function selfCheck(div) {
  const id = div.dataset.ck,
    it = lessonItem(id),
    c = it && it.L.check,
    inp = div.querySelector('input'),
    res = div.querySelector('.sc-res');
  if (!c) return;
  const x = parseFloat(
    String(inp.value)
      .replace(',', '.')
      .replace(/[^\d.eE+-]/g, '')
  );
  if (!isFinite(x)) {
    res.className = 'sc-res';
    res.textContent = 'Type a number.';
    return;
  }
  const err = Math.abs(x - c.a);
  if (err <= (c.tol ? Math.max(c.tol, SC_NEAR * Math.abs(c.a)) : 0)) {
    res.className = 'sc-res ok';
    // c.how is the lesson's own HTML (MathML from its TeX)
    res.innerHTML = err <= c.tol ? `Right. ${c.how}` : `Close enough: the exact answer is ${c.a}${c.unit ? ` ${c.unit}` : ''}. ${c.how}`;
    LEARN.check[id] = true;
    learnSave();
    lessonProgRefresh(id);
    return;
  }
  scTries[id] = (scTries[id] || 0) + 1;
  res.className = 'sc-res no';
  res.innerHTML = scTries[id] < 2 ? 'Not quite. Check the units and try once more.' : `Not quite. ${c.how}`;
}
// Previous: back along the first pass while the open lesson is on it (and not its first), otherwise the previous lesson in the list
function learnPrevId(id) {
  const k = LEARN_PATH.findIndex(p => p[0] === id);
  if (k > 0) return LEARN_PATH[k - 1][0];
  const all = allLessonIds(),
    i = all.indexOf(id);
  return i > 0 ? all[i - 1] : null;
}
// Renders the Learn column: the list (Start here, progress, the groups, the chapters) or the open lesson, and wires every control.
function renderLearn() {
  tryBackHide();
  showMeClose();
  const v = $('#learnview');
  v.classList.remove('chapter');
  if (chapterOpen) return renderChapter();
  const cur = lessonOpen && lessonItem(lessonOpen);
  const all = allLessonIds(),
    k = cur ? all.indexOf(lessonOpen) : -1,
    nextId = cur ? learnNextId(lessonOpen) : null,
    prevId = cur ? learnPrevId(lessonOpen) : null;
  v.classList.toggle('reading', !!cur);
  $('.layout').classList.toggle('lesson-open', !!cur); // the dock shows the log and every metric while a lesson is open
  v.innerHTML =
    (cur
      ? // two rows when narrow (back, label, Copy link; then Previous and Next), one when wide: see .lhead in styles.css
        `<div class="learn-head lesson-head"><div class="lhead"><button class="btn small" id="learn-back" type="button" title="Back to the list; your map layers and view come back">← All lessons</button><span class="lbl" data-sys="${cur.G.id}">${cur.G.title} · ${lessonNum(cur.G, cur.i)} of ${cur.G.items.length}</span><span class="lnav">${prevId ? `<button class="linkbtn" id="learn-prev" type="button" title="${onPath(lessonOpen) && onPath(prevId) ? 'The previous lesson of the first pass' : 'The previous lesson in the list'}">${onPath(lessonOpen) && onPath(prevId) ? '← Previous<span class="lp-long"> in the first pass</span>' : '← Previous lesson'}</button>` : ''}${nextId ? `<button class="linkbtn" id="learn-next" type="button" title="${onPath(lessonOpen) && onPath(nextId) ? 'The next lesson of the first pass' : 'The next lesson in the list'}">${onPath(lessonOpen) && onPath(nextId) ? 'Next<span class="lp-long"> in the first pass</span> →' : 'Next lesson →'}</button>` : ''}</span><button class="btn small" id="learn-link" type="button" title="A link that opens this lesson">Copy link</button><span class="lbl" id="learn-msg"></span></div></div>`
      : `<div class="learn-head"><h2>Lessons</h2></div>`) +
    (cur ? '' : startHereHTML() + progressHTML()) +
    LESSON_GROUPS()
      .map(
        G =>
          `<section class="lgroup${cur && cur.G.id === G.id ? ' cur' : ''}" data-sys="${G.id}"><h3>${G.title}${lgProg(G)}</h3>${G.note ? `<p class="note">${G.note}</p>` : ''}` +
          lessonOrder(G)
            .map(i => {
              const L = G.items[i],
                id = `${G.id}:${i}`;
              return `<details class="lesson" data-l="${id}" ${lessonOpen === id ? 'open' : ''}><summary title="${lessonStateText(id)}"><span class="lnum">${lessonNum(G, i)}</span><i class="ldot" data-st="${lessonState(id).st}" aria-hidden="true"></i><span class="ltitle">${L.t}<span class="sr-only">, ${lessonState(id).st === 'none' ? 'not started' : lessonState(id).st === 'done' ? 'done' : 'started'}</span>${L.level === 3 ? '<span class="llevel" title="Advanced: assumes the lessons before it in this group">advanced</span>' : ''}</span><span class="lmin">${lessonMinutes(L)} min</span></summary><div class="how-body">${lessonOpen === id ? `<div class="lprog" role="status">${lessonProgHTML(id)}</div>` : ''}${lessonBodyHTML(L, id)}</div></details>`;
            })
            .join('') +
          `</section>`
      )
      .join('') +
    (cur ? '' : chaptersListHTML());
  wireStartHere(v);
  const rs = v.querySelector('#learn-reset');
  // Confirmed in the page, by a second click: a sandboxed frame (the published artifact) blocks confirm(), which then
  // returns false without asking, so the reset never ran
  if (rs)
    rs.onclick = () => {
      if (!rs.dataset.armed) {
        rs.dataset.armed = '1';
        rs.textContent = 'Click again to clear every lesson’s progress';
        setTimeout(() => {
          if (!rs.isConnected) return;
          delete rs.dataset.armed;
          rs.textContent = 'Reset all progress';
        }, 4000);
        return;
      }
      learnReset(null);
      renderLearn();
    };
  wireLessonProg(v);
  v.querySelectorAll('.pred-opt').forEach(b => (b.onclick = () => predPick(b.closest('.predict'), +b.dataset.k)));
  wireWhy(v);
  v.querySelectorAll('.selfcheck').forEach(d => {
    d.querySelector('.sc-go').onclick = () => selfCheck(d);
    d.querySelector('input').onkeydown = e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        selfCheck(d);
      }
    };
  });
  v.querySelectorAll('.chapter-open').forEach(b => (b.onclick = () => openChapter(b.dataset.ch)));
  v.querySelectorAll('[data-ex]').forEach(b => (b.onclick = () => codeOpen(b.dataset.ex, b.dataset.exl)));
  v.querySelectorAll('[data-src]').forEach(b => (b.onclick = () => showSource(b.dataset.src)));
  v.querySelectorAll('a.chref').forEach(
    a =>
      (a.onclick = e => {
        e.preventDefault();
        const m = /^#notes=([\w-]+)(?:\/([\w-]+))?$/.exec(a.getAttribute('href')); // "Derivation: chapter 2 §4" links in lessons
        if (!m) return;
        try {
          history.replaceState(null, '', a.getAttribute('href'));
        } catch (_) {}
        openChapter(m[1], m[2]);
      })
  );
  v.querySelectorAll('a.lsref').forEach(
    a =>
      (a.onclick = e => {
        e.preventDefault();
        const m = /^#lesson=(\w+):(\d+)$/.exec(a.getAttribute('href'));
        if (m) openLesson(`${m[1]}:${+m[2] - 1}`);
      })
  ); // links to another lesson
  v.querySelectorAll('details.lesson>summary').forEach(
    s =>
      (s.onclick = e => {
        e.preventDefault();
        const id = s.parentNode.dataset.l;
        if (lessonOpen === id) lessonBack();
        else openLesson(id);
      })
  );
  v.querySelectorAll('[data-try]').forEach(
    b =>
      (b.onclick = () => {
        const [g, i, j] = b.dataset.try.split(':'),
          id = g + ':' + i;
        if (lessonOpen !== id) openLesson(id, {restore: true});
        const cfg = lessonItem(id).L.tries[+j][1];
        lookClose(); // another Try's press, a new run: the last Look goes
        const tok = lookToken;
        learnTried(id, +j);
        lessonProgRefresh(id);
        const pd = $('#learnview').querySelector(`.predict[data-pk="${id}:${j}"]`);
        if (pd) predApply(pd, true); // the verdict and "What you will see" open with the run
        const ex = lessonItem(id).L.tries[+j][2],
          find = () => $('#learnview').querySelector(`[data-try="${id}:${j}"]`),
          back = ex ? `Back to experiment ${+j + 1}` : 'Back to the lesson';
        if (cfg.tour) return void tourStart({opener: find() || b}); // "Take the tour" (ui/tour.js): the eight steps in a row, nothing else runs
        if (cfg.show) {
          // "Show me": highlights an area in place (ui/showme.js); with "sim" it first runs the Try as well
          const first = cfg.sim ? tryGo({...cfg, layers: {...lessonLayers(id), ...(cfg.layers || {})}}) : Promise.resolve();
          first.then(() => showMeStart(cfg.show, find(), find, back));
          return;
        }
        Promise.resolve(cfg.sim ? tryGo({...cfg, layers: {...lessonLayers(id), ...(cfg.layers || {})}}) : lessonGo(cfg)).then(() => {
          tryJump(find, back);
          if (ex && ex.look) lookStart(id, +j, false, tok); // the run has started: the Look (ui/look.js)
        });
      })
  ); // loading the level must not undo the lesson's layers
  safEmbedFill(); // a safety Try's search or argument, back under its button
  const bk = $('#learn-back');
  if (bk) bk.onclick = lessonBack;
  const pv = $('#learn-prev');
  if (pv) pv.onclick = () => openLesson(prevId);
  const nx = $('#learn-next');
  if (nx) nx.onclick = () => openLesson(nextId);
  const lk = $('#learn-link');
  if (lk)
    lk.onclick = () => {
      const u = lessonLink(lessonOpen),
        msg = $('#learn-msg');
      try {
        history.replaceState(null, '', '#' + u.split('#')[1]);
      } catch (_) {}
      if (navigator.clipboard)
        navigator.clipboard.writeText(u).then(
          () => {
            msg.textContent = 'Link copied.';
          },
          () => {
            msg.textContent = u;
          }
        );
      else msg.textContent = u;
    };
}
// #lesson=loc:3 opens Learn on that lesson: the number is the lesson's id plus one, its file position (in Foundations the
// tour is listed first but is #lesson=intro:12, so every older link still opens the lesson it did)
function lessonFromHash() {
  const m = /^lesson=(\w+):(\d+)$/.exec(location.hash.slice(1));
  if (!m) return false;
  const id = `${m[1]}:${+m[2] - 1}`;
  if (!lessonItem(id)) return false;
  setUIMode('learn');
  return openLesson(id);
}
window.addEventListener('hashchange', lessonFromHash);
// Term pop-ups: hover (mouse), tap or keyboard focus on a dotted term shows its short definition
const termTip = document.createElement('div');
termTip.className = 'termtip';
termTip.id = 'termtip';
termTip.setAttribute('role', 'tooltip');
termTip.hidden = true;
document.body.appendChild(termTip);
let termAt = null;
function showTerm(el) {
  const id = el.dataset.g;
  if (!GLOSS[id]) return;
  if (termAt && termAt !== el) termAt.removeAttribute('aria-describedby');
  termAt = el;
  el.setAttribute('aria-describedby', 'termtip');
  termTip.innerHTML = `<b${glossWord(id) ? ' class="w"' : ''}>${GLOSS[id][0]}</b> ${glossDef(id)}`;
  termTip.hidden = false;
  const r = el.getBoundingClientRect(),
    w = termTip.offsetWidth,
    h = termTip.offsetHeight;
  termTip.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 8)) + 'px';
  termTip.style.top = (r.bottom + 6 + h > innerHeight - 8 ? Math.max(8, r.top - h - 6) : r.bottom + 6) + 'px';
}
function hideTerm() {
  if (termAt) termAt.removeAttribute('aria-describedby');
  termAt = null;
  termTip.hidden = true;
}
{
  const v = $('#learnview'),
    term = e => e.target.closest && e.target.closest('.term');
  v.addEventListener('pointerover', e => {
    const t = term(e);
    if (t && e.pointerType === 'mouse') showTerm(t);
  });
  v.addEventListener('pointerout', e => {
    const t = term(e);
    if (t && e.pointerType === 'mouse' && !t.contains(e.relatedTarget)) hideTerm();
  });
  v.addEventListener('click', e => {
    const t = term(e);
    if (t) showTerm(t);
  });
  v.addEventListener('focusin', e => {
    const t = term(e);
    if (t) showTerm(t);
  });
  v.addEventListener('focusout', e => {
    if (term(e) === termAt) hideTerm();
  });
  document.addEventListener(
    'pointerdown',
    e => {
      if (termAt && !term(e)) hideTerm();
    },
    true
  );
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && termAt) hideTerm();
  });
  addEventListener(
    'scroll',
    () => {
      if (termAt) hideTerm();
    },
    true
  );
  addEventListener('resize', () => {
    if (termAt) hideTerm();
  });
}
