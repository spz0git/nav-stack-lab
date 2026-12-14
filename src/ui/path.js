/* ============================================================
   UI: the learning path. A "Start here" card at the top of the Learn column (who the lessons are for, what they
   assume, how lessons, chapters, levels and Symbols relate) and a recommended first pass: the Foundations group.
   What the reader has opened is remembered in this browser (localStorage, guarded).
   ============================================================ */
const LEARN_KEY = 'nav-stack-lab.learn';
// start: the Start here card is unfolded; pred: the latest pick per experiment; pre: picks made before their experiment's first run
// ("g:i:j": true; only these count towards a lesson); why: why causes picked; check: the old self-check passes (read by the
// migration only, never written); done: lessons that were done under the old rule stay done ({id: 1}); seen: lessons opened;
// tried: the experiments pressed per lesson; v: the state's version (2: pre and done exist)
const LEARN = {start: true, pred: {}, pre: {}, why: {}, check: {}, seen: {}, tried: {}, done: {}, v: 0};
try {
  const s = JSON.parse(localStorage.getItem(LEARN_KEY) || 'null');
  if (s && typeof s === 'object') Object.assign(LEARN, s);
} catch (_) {}
for (const k of ['pred', 'pre', 'why', 'check', 'seen', 'tried', 'done']) if (!LEARN[k] || typeof LEARN[k] !== 'object') LEARN[k] = {};
// why: only picks 0-2 survive (a why block has three causes); tried: only arrays
for (const k of Object.keys(LEARN.why)) if (!(LEARN.why[k] === 0 || LEARN.why[k] === 1 || LEARN.why[k] === 2)) delete LEARN.why[k];
for (const k of Object.keys(LEARN.tried)) if (!Array.isArray(LEARN.tried[k])) delete LEARN.tried[k];
// State version 2 (completion needs a pick before the run). State stored before it: a lesson that met the old rule (every
// experiment pressed and its Check yourself passed; every lesson had one) is done for good, and a pick stored for an
// experiment that was run counts as made first. Runs once, on the first lessonState call after the load.
function learnMigrate() {
  if (LEARN.v === 2) return;
  for (const id of Object.keys(LEARN.tried)) {
    const it = lessonItem(id);
    if (!it) continue;
    const n = it.L.tries.length,
      ran = LEARN.tried[id].filter(j => j < n);
    if (n > 0 && new Set(ran).size >= n && LEARN.check[id]) LEARN.done[id] = 1;
    for (const j of ran) if (LEARN.pred[`${id}:${j}`] != null) LEARN.pre[`${id}:${j}`] = true;
  }
  LEARN.v = 2;
  learnSave();
}
// Progress: a lesson is started once opened, done once every experiment has been run and every experiment that has a Predict
// had a pick stored before its run (or it was done under the old rule: LEARN.done)
const hasPredict = (it, j) => !!(it.L.tries[j][2] && it.L.tries[j][2].predict);
function lessonState(id) {
  learnMigrate();
  const it = lessonItem(id);
  if (!it) return {st: 'none'};
  const n = it.L.tries.length,
    ran = new Set((LEARN.tried[id] || []).filter(j => j < n)),
    legacy = !!LEARN.done[id],
    js = [...Array(n).keys()],
    pj = js.filter(j => hasPredict(it, j)),
    firstPick = j => legacy || !!LEARN.pre[`${id}:${j}`],
    p = pj.filter(j => ran.has(j) && firstPick(j)).length,
    missed = pj.filter(j => ran.has(j) && !firstPick(j)); // run without a counted pick
  const done = legacy || (n > 0 && ran.size >= n && missed.length === 0),
    started = !!LEARN.seen[id] || ran.size > 0;
  return {st: done ? 'done' : started ? 'part' : 'none', n, tried: ran.size, p, q: pj.length, missed};
}
// What the circle in front of a lesson means, in words: its tooltip in the list and the strip in the open lesson
function lessonStateText(id) {
  const s = lessonState(id);
  if (s.st === 'none') return 'Not started: open the lesson to start it';
  const exp = `${s.tried} of ${s.n} experiment${s.n === 1 ? '' : 's'} run`,
    pre = s.q ? `, ${s.p} of ${s.q} prediction${s.q === 1 ? '' : 's'} made first` : '',
    miss = s.missed.length ? `; no pick before the run: experiment ${s.missed.map(j => j + 1).join(', ')}` : '';
  return `${s.st === 'done' ? 'Done' : 'Started'}: ${exp}${pre}${miss}`;
}
function learnTried(id, j) {
  const a = LEARN.tried[id] || (LEARN.tried[id] = []);
  if (!a.includes(j)) {
    a.push(j);
    learnSave();
  }
}
// Reset: one lesson back to not started (its experiments, its predictions, its done mark), or every lesson
function learnReset(id) {
  const keys = id ? [id] : null;
  for (const k of ['seen', 'tried', 'check', 'done']) {
    if (!keys) LEARN[k] = {};
    else delete LEARN[k][id];
  }
  for (const pk of Object.keys(LEARN.pred)) if (!keys || pk.startsWith(id + ':')) delete LEARN.pred[pk];
  for (const pk of Object.keys(LEARN.pre)) if (!keys || pk.startsWith(id + ':')) delete LEARN.pre[pk];
  for (const wk of Object.keys(LEARN.why)) if (!keys || wk.startsWith(id + ':')) delete LEARN.why[wk];
  learnSave();
}
// Every lesson id in the order the list shows them (a group's `first` lessons lead; ids stay the file positions)
const allLessonIds = () => LESSON_GROUPS().flatMap(G => lessonOrder(G).map(i => `${G.id}:${i}`));
// "n of m done" on a group's heading (s19)
function lgProg(G) {
  const done = G.items.filter((_, i) => lessonState(`${G.id}:${i}`).st === 'done').length;
  return `<span class="lg-prog">${done} of ${G.items.length} done</span>`;
}
// Next: along the first pass while the open lesson is on it, otherwise the next lesson in the list
function learnNextId(id) {
  const k = LEARN_PATH.findIndex(p => p[0] === id);
  if (k >= 0 && k < LEARN_PATH.length - 1) return LEARN_PATH[k + 1][0];
  const all = allLessonIds(),
    i = all.indexOf(id);
  return i >= 0 && i < all.length - 1 ? all[i + 1] : null;
}
const onPath = id => LEARN_PATH.some(p => p[0] === id);
function progressHTML() {
  const groups = LESSON_GROUPS().map(G => {
    const ids = G.items.map((_, i) => `${G.id}:${i}`),
      st = ids.map(lessonState);
    return {G, n: ids.length, done: st.filter(x => x.st === 'done').length, part: st.filter(x => x.st === 'part').length};
  });
  const n = groups.reduce((a, g) => a + g.n, 0),
    done = groups.reduce((a, g) => a + g.done, 0),
    part = groups.reduce((a, g) => a + g.part, 0);
  const path = LEARN_PATH.filter(([id]) => lessonState(id).st === 'done').length;
  const key = `<p class="note pkey"><span><i class="ldot" data-st="none" aria-hidden="true"></i>not started</span><span><i class="ldot" data-st="part" aria-hidden="true"></i>started</span><span><i class="ldot" data-st="done" aria-hidden="true"></i>done</span> A lesson's circle fills once you have run each of its experiments, with a pick made before the run wherever the experiment asks for a prediction.${done || part ? ' <button type="button" class="btn small" id="learn-reset" title="Clear every lesson\'s progress and predictions in this browser">Reset all progress</button>' : ''}</p>`;
  if (!done && !part) return `<div class="progress" role="group" aria-label="Your progress">${key}</div>`;
  return (
    `<div class="progress" role="group" aria-label="Your progress"><p class="note">${done} of ${n} lessons done${part ? `, ${part} started` : ''} · first pass ${path} of ${LEARN_PATH.length}</p>${key}<div class="pbars">` +
    groups
      .map(
        g =>
          `<div class="pbar" data-sys="${g.G.id}" title="${g.G.title}: ${g.done} of ${g.n} done${g.part ? `, ${g.part} started` : ''}"><i style="width:${(100 * g.done) / g.n}%"></i><i class="part" style="width:${(100 * (g.done + g.part)) / g.n}%"></i></div>`
      )
      .join('') +
    `</div></div>`
  );
}
function learnSave() {
  try {
    localStorage.setItem(LEARN_KEY, JSON.stringify(LEARN));
  } catch (_) {}
}
// The first pass: the Foundations group, one idea each, in the order the robot's loop runs (for an engineering
// undergraduate); the graduate groups follow it.
// The ids are positions among the group's lesson files and never change: the tour "Find your way around" is the last
// file (intro:11) and is listed first (lesson.first, ui/learn.js lessonOrder), so stored progress and #lesson= links
// to the other lessons still mean what they did.
const LEARN_PATH = [
  ['intro:11', 'what each part of the screen is for, one look at a time'],
  ['intro:0', 'sense, localize, perceive, plan, control, every 50 ms'],
  ['intro:1', 'why counting wheel turns slowly gets the robot lost'],
  ['intro:2', 'how a landmark reading stops the drift'],
  ['intro:3', 'how sure the robot is, and how to check it is honest'],
  ['intro:4', 'how lidar beams become a map'],
  ['intro:5', 'how the map becomes costs that keep the robot off the shelves'],
  ['intro:6', 'the search that finds the path, and what greed buys'],
  ['intro:7', 'how the controller follows the path, and its one knob'],
  ['intro:8', 'why a little delay makes a stiff controller wobble'],
  ['intro:9', 'tracking people and slowing down for them'],
  ['intro:10', 'what one flat lidar slice sees, and what hides behind things']
];
const NUM_WORDS = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];
// Minutes for a lesson: all its prose read at 170 words a minute (the body, each experiment's setup, what to see, what
// it shows and its prediction, the code note and Think about; a formula counts as one word), plus a
// minute per experiment for pressing it and watching the run. The math folded under Show the math is not counted: the
// time is the read without it. Cached per lesson object.
const LESSON_WPM = 170,
  TRY_MIN = 1,
  lessonMinCache = new WeakMap();
function lessonMinutes(L) {
  if (lessonMinCache.has(L)) return lessonMinCache.get(L);
  const parts = [L.b.replace(/<details class="math">[\s\S]*?<\/details>/g, ' ')];
  for (const t of L.tries || []) {
    const x = t[2] || {};
    parts.push(x.setup, x.see, x.shows, x.about);
    if (x.predict) parts.push(x.predict.q, ...x.predict.opts);
  }
  if (L.code) parts.push(L.code.note);
  for (const [q, a] of L.q || []) parts.push(q, a);
  const words = parts
    .filter(Boolean)
    .join(' ')
    .replace(/<math[\s\S]*?<\/math>/g, ' formula ')
    .replace(/<[^>]+>/g, ' ')
    .split(/\s+/)
    .filter(Boolean).length;
  // a Show me (a Try that highlights an area, with or without a run after it) is a few seconds, not a run to watch
  const runs = (L.tries || []).filter(t => !t[1].show && !t[1].tour).length,
    looks = (L.tries || []).length - runs;
  const m = Math.max(3, Math.round(words / LESSON_WPM + TRY_MIN * runs + 0.2 * looks));
  lessonMinCache.set(L, m);
  return m;
}
// The first pass's length: the sum of its lessons' minutes (Start here and the first-run hint both show it)
const firstPassMinutes = () =>
  LEARN_PATH.reduce((a, [id]) => {
    const it = lessonItem(id);
    return a + (it ? lessonMinutes(it.L) : 0);
  }, 0);
function startHereHTML() {
  const steps = LEARN_PATH.map(([id, why], n) => {
    const it = lessonItem(id);
    if (!it) return '';
    const [g, i] = id.split(':');
    const st = lessonState(id).st;
    return `<li class="${st}"><a class="lsref" href="#lesson=${g}:${+i + 1}" data-sys="${g}">${it.L.t}</a> <span class="note">${why} · ${lessonMinutes(it.L)} min</span>${st === 'done' ? ' <span class="ldone" title="done">✓</span>' : ''}</li>`;
  }).join('');
  const mins = firstPassMinutes();
  const first = `<p><b>Who this is for.</b> Anyone who wants to see localization, perception, planning and control work together on one robot, change one thing, and watch what happens. The first group, Foundations, is written for an engineering undergraduate. You know vectors, derivatives and what a probability distribution is. Nothing else is assumed.</p>
<p><b>How the pieces fit.</b> A <b>lesson</b> is a short read with experiments: each button sets the lab up and runs it, and the numbers in the text were measured in this simulator. A <b>chapter</b> (the companion notes at the end of this list) derives the formulas a lesson uses; the <i>Derivation</i> links go there and Back returns. The <b>levels</b> L1 to L7 are the floors the robot drives on; each has quick one-click experiments in its own panel under Simulate. The <b>Symbols</b> tab under Reference lists every symbol with its meaning; dotted terms in a lesson show their definition on hover or tap.</p>
<p><b>A first pass, about ${mins} minutes with the experiments.</b> ${NUM_WORDS[LEARN_PATH.length] || LEARN_PATH.length} lessons: a short tour of the screen, then ${(NUM_WORDS[LEARN_PATH.length - 1] || LEARN_PATH.length - 1).toLowerCase()} that visit every part of the stack once, one idea each. The math behind each one is folded away under <i>Show the math</i>; open it when you want the derivation.</p>
<ol class="path">${steps}</ol>
<p><b>After the first pass.</b> The groups below Foundations are written at graduate level: they use linear algebra, probability and differential equations, and the control group also assumes transfer functions and Bode plots (chapter 6 builds them). Lessons marked <i>advanced</i> assume the ones before them in their group. The chapters at the end of the list derive every formula the lessons use; the <i>Derivation</i> links in the lessons go there.</p>`;
  // Basic's first look: three sentences and one button; everything else is folded under "More about Start here"
  return `<details class="starthere" id="starthere" ${LEARN.start ? 'open' : ''}><summary><h3>Start here</h3></summary><div class="sh-body">
<p>Lessons are short reads with experiments you run on the robot.</p>
<p>Each takes a few minutes; together they visit every part of the stack once.</p>
<p>Press the button to begin.</p>
<button class="btn primary" type="button" id="path-start">${pathNextLabel()}</button>
<details class="sh-more" id="sh-more"><summary>More about Start here</summary><div class="sh-more-body">${first}</div></details></div></details>`;
}
// the first lesson of the pass not yet done
// A learner who is already past the tour (any other lesson of the pass started) resumes there, not at the tour
const pathNext = () => {
  const past = LEARN_PATH.slice(1).some(([id]) => lessonState(id).st !== 'none'),
    p = (past ? LEARN_PATH.slice(1) : LEARN_PATH).find(([id]) => lessonState(id).st !== 'done');
  return p ? p[0] : null;
};
function pathNextLabel() {
  const id = pathNext();
  if (!id) return 'Start again from lesson 1';
  const k = LEARN_PATH.findIndex(p => p[0] === id);
  return k === 0 ? 'Start with lesson 1' : `Continue with lesson ${k + 1}`;
}
function wireStartHere(v) {
  const d = v.querySelector('#starthere');
  if (!d) return;
  d.ontoggle = () => {
    LEARN.start = d.open;
    learnSave();
  };
  const b = v.querySelector('#path-start');
  if (b) b.onclick = () => openLesson(pathNext() || LEARN_PATH[0][0]);
}
