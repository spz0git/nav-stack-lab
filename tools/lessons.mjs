// Lessons: docs/lessons/<group>/<nn>-<slug>.md → the lesson objects the Learn column renders. Build-time only.
// A lesson file is front matter ("key: value" lines: group, title, and extra: true for the control lessons that
// were added after the first ten), then the body (HTML, kept verbatim up to the first "## " line), then sections:
//   ## Try: <label>          one experiment; the lines that follow, each "Key: value" on one line:
//     cfg: {json}              the Try configuration (tryGo when it has "sim": true, lessonGo otherwise); "view": "2d" |
//                              "3d" opens that view of the map, "cam": "orbit" | "chase" | "eye" the 3D camera (only
//                              with "view": "3d"); without "view" the view stays (tryGo, ui/panes.js)
//     Setup: … / See: … / Shows: …    the explanation (optional; all three make an explained Try)
//     Predict: <question>      then one "- option" line per answer and "Answer: <index>" (0-based)
//     Why: <question>          after the run, "Why did …?": then three "- cause :: reason" lines (the reason says why that
//                              cause is right, or why the run contradicts it) and "Answer: <index>" (0-based). Exactly three
//                              causes, one answer, a cause of at most 12 words, a reason of at most 25, no "all of the
//                              above" or "none"; the build fails otherwise. "Answer:" belongs to the block above it
//                              (Predict or Why). The page asks it only once the Try has been pressed (ui/learn.js).
//     Look: <area> | <label>   at most one: a ring on that part of the page when the run starts, with the label beside it
//                              ("Look", ui/look.js). It sits on the explained object as look: {area, label}, never in cfg, so
//                              "show" stays Show me only. The area is one of SHOW_AREAS below; the label starts with "Watch",
//                              names what to watch and never the result (at most 14 words and 100 characters, no digit, none of
//                              LOOK_BANNED), and a Look on the plots needs "plot" in the cfg and names that plot's channel. A Try
//                              with "show", or without Setup, See, Shows or Predict, cannot carry one; the build names file and Try.
//     About: …                 a plain paragraph in the card (no "Setup." lead); the tour lesson's Show me cards use it
//     | a | b |                a pipe table right after Setup, See or Shows (header row, a |---| row, then one row
//                              per line) joins that field; plain lines after the table continue the same field.
//                              The field is printed inside a <p>, so the table closes it and opens a new one.
//   ## Code: <title>         the code behind the lesson (optional, one per lesson): the lines that follow
//     snippet: <id>            a "// @code <id>" snippet in the source (tools/code.mjs)
//     focus: <text>            a line of the snippet to mark, by a substring (repeatable); "focus: a … b" marks the
//                              lines from the first match of a to the first match of b
//     example: <slot>/<id>     the slot example "Edit and run" loads (src/examples/<slot>/<nn>-<id>.js)
//     Note: …                  what to look at, what to change
//   ## Think about           "Q: …" and "A: …" pairs
//   ## Check yourself        Q: … / Answer: <number> / Tolerance: <number> (optional, 0 = exact; the page also takes
//                            anything within 5 % of a non-exact answer, ui/learn.js SC_NEAR) / Unit: … / How: …
// Math is TeX, as in the companion notes: $ … $ inline, $$ … $$ display (in the body it may span lines; in a one-line
// field it stays on that line). The build turns it into MathML (tools/tex.mjs); the page never sees the TeX.
// "show": in a Try's cfg names an area of the page that its button highlights ("Show me", ui/showme.js); the names are
// SHOW_AREAS below, and an unknown one fails the build. With "sim": true the Try runs as well, then highlights.
// "tour": true in a Try's cfg starts the tour on open's eight steps (ui/tour.js); it runs and changes nothing else.
// first: true in the front matter lists the lesson first in its group while its id (the position among the files, which
// stored progress and #lesson= links use) stays where its file sorts: the files are never renumbered.
// Optional front matter: level: 1 | 2 | 3 (1 the Foundations lessons, 2 the default, 3 shows "advanced" in the list);
// math: keep (the body's math is not folded, below).
// Show the math: the build folds a body's derivations into <details class="math"><summary>Show the math</summary>,
// so the text reads without them (foldMath). The body is split into its top-level blocks (<p>, <div class="math">
// from a $$ … $$, a table, a list); a block's lead is the text of a leading <b>…</b> in a <p>, without its period.
// A fold starts at the first block that is display math or whose lead is in MATH_LEADS, and runs up to, not
// including, the next block with another lead (unlabelled paragraphs stay in the fold); a body can have several.
// <!-- math --> … <!-- /math --> around blocks in the body sets the folds by hand: the heuristic is then off for
// that lesson, and only the marked blocks fold. "math: keep" in the front matter folds nothing.
// The output has the same shape as the objects the JS files used to hold: {t, b, tries:[[label, cfg, {setup, see,
// shows, predict:{q, opts, a}, why:{q, opts:[{t, r}], a}}]], q:[[question, answer]], check:{q, a, tol, unit, how}}.
import fs from 'node:fs';
import path from 'node:path';
import {texText} from './tex.mjs';
const GROUPS = ['intro', 'loc', 'per', 'plan', 'ctl', 'saf']; // intro: Foundations, the first group in the list
export const SHOW_AREAS = [
  'map',
  'transport',
  'status',
  'plots',
  'tabs',
  'modes',
  'learn',
  'layers',
  'log',
  'metrics',
  'health',
  'settings'
]; // ui/showme.js
// A Look's label names what to watch and never the result. These words state or imply a direction or an amount; the rest
// of the rule (no answer, read beside the Try's Predict) is the review's.
export const LOOK_BANNED = [
  'rise', 'rises', 'grow', 'grows', 'fall', 'falls', 'drop', 'drops', 'flat', 'zero', 'stay', 'stays', 'never', 'always',
  'wider', 'narrower', 'larger', 'smaller', 'more', 'fewer', 'faster', 'slower'
]; // prettier-ignore
export const LOOK_PLOTS = {pos: 'Position error', cte: 'Cross-track', turn: 'Steering', st: 'ST graph'};
export function checkLook(look, cfg, x, file, label) {
  const at = `${file}: Try "${label}": Look`;
  if (!look.label) throw new Error(`${at} has an empty label`);
  if (!SHOW_AREAS.includes(look.area))
    throw new Error(`${at}: the area is one of ${SHOW_AREAS.join(', ')}, not ${JSON.stringify(look.area)}`);
  if (cfg.show != null) throw new Error(`${at}: a Try with "show" cannot also have a Look`);
  if (!Object.keys(x).length) throw new Error(`${at}: a Look needs an explained Try (Setup, See, Shows or Predict)`);
  const l = look.label;
  if (/[\r\n<>$\\]|&\w+;/.test(l)) throw new Error(`${at}: the label is one line of plain text, no HTML or TeX: "${l}"`);
  if (!/^Watch\b/.test(l)) throw new Error(`${at}: the label starts with "Watch": "${l}"`);
  if (l.length > 100 || l.split(/\s+/).length > 14) throw new Error(`${at}: the label is at most 14 words and 100 characters: "${l}"`);
  if (/\d/.test(l)) throw new Error(`${at}: the label has no digit: "${l}"`);
  const bad = (l.toLowerCase().match(/[a-z]+/g) || []).filter(w => LOOK_BANNED.includes(w));
  if (bad.length) throw new Error(`${at}: the label must not state a direction or an amount (${bad.join(', ')}): "${l}"`);
  if (look.area === 'plots') {
    if (!cfg.plot) throw new Error(`${at}: a Look on the plots needs "plot" in the cfg`);
    const ch = LOOK_PLOTS[cfg.plot];
    if (!ch) throw new Error(`${at}: unknown plot ${JSON.stringify(cfg.plot)}`);
    if (!l.includes(ch)) throw new Error(`${at}: a label on the ${cfg.plot} plot names "${ch}": "${l}"`);
  }
  return look;
}
export const MATH_LEADS = ['The math', 'Where it comes from'];
// A Try's view keys (tryGo in ui/panes.js): what is wrong with them, or null
export function tryViewError(cfg) {
  if (cfg.view != null && !['2d', '3d'].includes(cfg.view)) return `view is "2d" or "3d", not ${JSON.stringify(cfg.view)}`;
  if (cfg.cam != null && !['orbit', 'chase', 'eye'].includes(cfg.cam))
    return `cam is "orbit", "chase" or "eye", not ${JSON.stringify(cfg.cam)}`;
  if (cfg.cam != null && cfg.view !== '3d') return 'cam needs "view": "3d"';
  return null;
}
// A Why block: three causes with a reason each, one answer (the spec's s3 r1, r2)
const words = h =>
  h
    .replace(/<[^>]+>/g, ' ')
    .split(/\s+/)
    .filter(Boolean).length;
export function checkWhy(why, file, label) {
  const at = `${file}: Try "${label}": Why`;
  if (!why.q.trim()) throw new Error(`${at} has no question`);
  if (why.opts.length !== 3) throw new Error(`${at} needs exactly three causes, has ${why.opts.length}`);
  if (why.a === null || !Number.isInteger(why.a) || why.a < 0 || why.a > 2) throw new Error(`${at} needs one Answer: 0, 1 or 2`);
  for (const o of why.opts) {
    if (words(o.t) > 12) throw new Error(`${at}: a cause is at most 12 words: "${o.t}"`);
    if (words(o.r) > 25) throw new Error(`${at}: a reason is at most 25 words: "${o.r}"`);
    if (/all of the above|none of the above|^none\b/i.test(o.t)) throw new Error(`${at}: no "all of the above" or "none": "${o.t}"`);
  }
  return why;
}
export function parseLesson(md, file) {
  const lines = md.split('\n');
  let i = 0;
  const meta = {};
  while (i < lines.length && /^\w+:\s/.test(lines[i])) {
    const m = /^(\w+):\s*(.*)$/.exec(lines[i]);
    meta[m[1]] = m[2];
    i++;
  }
  if (!meta.title || !meta.group) throw new Error(`${file}: front matter needs group and title`);
  while (i < lines.length && !lines[i].trim()) i++;
  const body = [];
  while (i < lines.length && !/^## /.test(lines[i])) body.push(lines[i++]);
  const L = {t: meta.title, b: body.join('\n').replace(/\n+$/, ''), tries: []};
  const kv = l => {
    const m = /^([A-Za-z]+):\s?(.*)$/.exec(l);
    return m ? [m[1], m[2]] : null;
  };
  while (i < lines.length) {
    const h = /^## (.*)$/.exec(lines[i]);
    if (!h) {
      i++;
      continue;
    }
    const sec = h[1].trim();
    i++;
    const buf = [];
    while (i < lines.length && !/^## /.test(lines[i])) buf.push(lines[i++]);
    const items = buf.filter(l => l.trim());
    if (/^Try:/.test(sec)) {
      const label = sec.replace(/^Try:\s*/, ''),
        x = {};
      let cfg = null,
        predict = null,
        why = null,
        look = null,
        cur = null, // the block "- " and "Answer:" lines belong to: predict or why
        field = null,
        rows = null;
      const flush = () => {
        if (rows) x[field] = (x[field] || '') + runTable(rows, file, label);
        rows = null;
      };
      for (const l of items) {
        if (/^\|/.test(l)) {
          if (!field) throw new Error(`${file}: Try "${label}": a table must follow Setup, See or Shows`);
          (rows = rows || []).push(l);
          continue;
        }
        if (rows) {
          flush();
          const p = kv(l);
          if (!/^- /.test(l) && !(p && /^(cfg|Setup|See|Shows|About|Look|Predict|Why|Answer)$/.test(p[0]))) {
            x[field] += l;
            continue;
          }
        }
        field = null;
        if (/^- /.test(l)) {
          if (cur === 'why') {
            const m = /^(.*?)\s+::\s+(.*)$/.exec(l.slice(2));
            if (!m) throw new Error(`${file}: Try "${label}": a Why cause is "- cause :: reason", not "${l.slice(0, 60)}"`);
            why.opts.push({t: m[1].trim(), r: m[2].trim()});
          } else if (predict) predict.opts.push(l.slice(2));
          continue;
        }
        const p = kv(l);
        if (!p) throw new Error(`${file}: Try "${label}": cannot read "${l.slice(0, 60)}"`);
        const [k, v] = p;
        if (k === 'cfg') cfg = JSON.parse(v);
        else if (k === 'Setup') x[(field = 'setup')] = v;
        else if (k === 'See') x[(field = 'see')] = v;
        else if (k === 'Shows') x[(field = 'shows')] = v;
        else if (k === 'About') x[(field = 'about')] = v;
        else if (k === 'Look') {
          if (look) throw new Error(`${file}: Try "${label}": two Look lines`);
          const bar = v.indexOf('|');
          if (bar < 0) throw new Error(`${file}: Try "${label}": a Look is "Look: <area> | <label>", not "${v.slice(0, 60)}"`);
          look = {area: v.slice(0, bar).trim(), label: v.slice(bar + 1).trim()};
        } else if (k === 'Predict') ((predict = {q: v, opts: [], a: 0}), (cur = 'predict'));
        else if (k === 'Why') {
          if (why) throw new Error(`${file}: Try "${label}": two Why blocks`);
          why = {q: v, opts: [], a: null};
          cur = 'why';
        } else if (k === 'Answer') {
          if (cur === 'why') {
            if (why.a !== null) throw new Error(`${file}: Try "${label}": a Why block has one Answer`);
            why.a = /^\d+$/.test(v.trim()) ? +v : NaN;
          } else if (!predict) throw new Error(`${file}: Answer without Predict`);
          else predict.a = +v;
        } else throw new Error(`${file}: Try "${label}": unknown key ${k}`);
      }
      flush();
      if (!cfg) throw new Error(`${file}: Try "${label}" has no cfg`);
      if (cfg.show != null && !SHOW_AREAS.includes(cfg.show))
        throw new Error(`${file}: Try "${label}": show is one of ${SHOW_AREAS.join(', ')}, not ${JSON.stringify(cfg.show)}`);
      if (cfg.tour != null && cfg.tour !== true) throw new Error(`${file}: Try "${label}": tour is true, not ${JSON.stringify(cfg.tour)}`);
      const vw = tryViewError(cfg);
      if (vw) throw new Error(`${file}: Try "${label}": ${vw}`);
      if (predict) x.predict = predict;
      if (look) {
        const had = {...x, ...(predict ? {predict} : {}), ...(why ? {why} : {})};
        x.look = checkLook(look, cfg, had, file, label);
      }
      if (why) x.why = checkWhy(why, file, label);
      L.tries.push(Object.keys(x).length ? [label, cfg, x] : [label, cfg]);
    } else if (/^Code:/.test(sec)) {
      const c = {t: sec.replace(/^Code:\s*/, ''), focus: []};
      for (const l of items) {
        const p = kv(l);
        if (!p) throw new Error(`${file}: Code: cannot read "${l.slice(0, 60)}"`);
        const [k, v] = p;
        if (k === 'snippet') c.snip = v.trim();
        else if (k === 'focus') {
          const m = /^(.*?)\s+…\s+(.*)$/.exec(v);
          c.focus.push(m ? [m[1], m[2]] : [v]);
        } else if (k === 'example') c.ex = v.trim();
        else if (k === 'Note') c.note = v;
        else throw new Error(`${file}: Code: unknown key ${k}`);
      }
      if (!c.snip) throw new Error(`${file}: Code section without a snippet`);
      L.code = c;
    } else if (sec === 'Think about') {
      L.q = [];
      let q = null;
      for (const l of items) {
        const p = kv(l);
        if (!p) throw new Error(`${file}: Think about: cannot read "${l.slice(0, 60)}"`);
        if (p[0] === 'Q') q = p[1];
        else if (p[0] === 'A') {
          L.q.push([q, p[1]]);
          q = null;
        }
      }
    } else if (sec === 'Check yourself') {
      const c = {};
      for (const l of items) {
        const p = kv(l);
        if (!p) continue;
        const [k, v] = p;
        if (k === 'Q') c.q = v;
        else if (k === 'Answer') c.a = +v;
        else if (k === 'Tolerance') c.tol = +v;
        else if (k === 'Unit') c.unit = v;
        else if (k === 'How') c.how = v;
      }
      // no Tolerance line: the answer must match exactly (an undefined tol would reject every answer)
      if (!isFinite(c.a)) console.warn(`WARNING ${file}: Check yourself has no numeric Answer`);
      L.check = {q: c.q, a: c.a, tol: isFinite(c.tol) ? c.tol : 0, unit: c.unit || '', how: c.how};
    } else throw new Error(`${file}: unknown section "${sec}"`);
  }
  if (/class="eq"/.test(L.b)) throw new Error(`${file}: a <div class="eq"> block: write the formula in TeX ($$ … $$)`);
  texLesson(L, file);
  const f = foldMath(L.b, {keep: meta.math === 'keep'});
  L.b = f.html;
  L.level = meta.level ? +meta.level : 2;
  if (![1, 2, 3].includes(L.level)) throw new Error(`${file}: level must be 1, 2 or 3`);
  if (meta.first === 'true') L.first = true;
  return {group: meta.group, extra: meta.extra === 'true', L, folds: f.report};
}
// The body's top-level blocks: each element with its matching end tag (nested elements of the same name are
// counted), an HTML comment, or a run of loose text. Lesson HTML is flat, so this need not be a parser.
export function splitBlocks(html) {
  const out = [];
  let i = 0;
  const n = html.length;
  while (i < n) {
    const ws = /^\s*/.exec(html.slice(i))[0].length;
    if (ws) {
      i += ws;
      continue;
    }
    if (html.startsWith('<!--', i)) {
      const j = html.indexOf('-->', i);
      const e = j < 0 ? n : j + 3;
      out.push(html.slice(i, e));
      i = e;
      continue;
    }
    const m = /^<([a-zA-Z][\w-]*)\b[^>]*>/.exec(html.slice(i));
    if (!m) {
      const j = html.indexOf('<', i + 1);
      const e = j < 0 ? n : j;
      out.push(html.slice(i, e));
      i = e;
      continue;
    }
    const tag = m[1].toLowerCase(),
      re = new RegExp(`<(/?)${tag}\\b[^>]*>`, 'gi');
    re.lastIndex = i;
    let depth = 0,
      e = n,
      t;
    while ((t = re.exec(html))) {
      depth += t[1] ? -1 : 1;
      if (depth === 0) {
        e = t.index + t[0].length;
        break;
      }
    }
    out.push(html.slice(i, e));
    i = e;
  }
  return out;
}
const blockLead = b => {
  const m = /^<p\b[^>]*>\s*<b>([\s\S]*?)<\/b>/.exec(b);
  return m
    ? m[1]
        .replace(/<[^>]+>/g, '')
        .trim()
        .replace(/[.:]$/, '')
    : null;
};
const isMath = b => /^<div class="math"/.test(b);
const FOLD_OPEN = '<details class="math"><summary>Show the math</summary>',
  FOLD_CLOSE = '</details>';
// Folds a lesson body's math (see the header). Returns the new HTML and a report: the leads kept visible, and per fold
// its leads and the number of display equations in it.
export function foldMath(html, {keep = false} = {}) {
  const blocks = splitBlocks(html),
    report = {visible: [], folds: [], marked: false, colon: []};
  const isOpen = b => /^<!--\s*math\s*-->$/.test(b),
    isClose = b => /^<!--\s*\/math\s*-->$/.test(b);
  const marked = blocks.some(isOpen);
  report.marked = marked;
  const inFold = new Array(blocks.length).fill(-1);
  if (keep) {
    // nothing folds
  } else if (marked) {
    let k = -1,
      on = false;
    blocks.forEach((b, j) => {
      if (isOpen(b)) {
        on = true;
        k++;
      } else if (isClose(b)) on = false;
      else if (on) inFold[j] = k;
    });
  } else {
    let k = -1,
      on = false;
    blocks.forEach((b, j) => {
      const lead = blockLead(b);
      if (on && lead && !MATH_LEADS.includes(lead)) on = false;
      if (!on && (isMath(b) || (lead && MATH_LEADS.includes(lead)))) {
        on = true;
        k++;
      }
      if (on) inFold[j] = k;
    });
  }
  let out = '',
    cur = -1;
  blocks.forEach((b, j) => {
    if (isOpen(b) || isClose(b)) return;
    const f = inFold[j];
    if (f !== cur) {
      if (cur >= 0) out += FOLD_CLOSE + '\n';
      let pj = j - 1;
      while (pj >= 0 && (isOpen(blocks[pj]) || isClose(blocks[pj]))) pj--;
      if (f >= 0 && pj >= 0 && inFold[pj] < 0) {
        // the visible block before a fold does not end a sentence: it introduces, or runs on into, what the fold hides
        const txt = blocks[pj]
          .replace(/<math[\s\S]*?<\/math>/g, 'M')
          .replace(/<[^>]+>/g, '')
          .trim();
        if (!/[.!?”]$/.test(txt)) report.colon.push((blockLead(blocks[pj]) || '') + ' “…' + txt.slice(-70) + '”');
      }
      if (f >= 0) {
        out += FOLD_OPEN;
        report.folds.push({leads: [], eqs: 0});
      }
      cur = f;
    }
    const lead = blockLead(b);
    if (f >= 0) {
      const r = report.folds[report.folds.length - 1];
      if (lead) r.leads.push(lead);
      if (isMath(b)) r.eqs++;
    } else if (lead) report.visible.push(lead);
    out += b + (f >= 0 ? '' : '\n');
  });
  if (cur >= 0) out += FOLD_CLOSE;
  return {html: out.replace(/\n+$/, ''), report};
}
// A run log as a table: the first row is the header, the second the |---| separator, then the rows. It closes the
// field's paragraph and opens the next, and takes the workspace's numeric table style (.exptab: first column left,
// the rest right-aligned in tabular figures, scrolling sideways on a phone).
function runTable(lines, file, label) {
  const rows = lines.map(l =>
    l
      .trim()
      .replace(/^\||\|$/g, '')
      .split('|')
      .map(c => c.trim())
  );
  if (rows.length < 3 || !rows[1].every(c => /^:?-+:?$/.test(c)))
    throw new Error(`${file}: Try "${label}": a table needs a header row, a |---| row and at least one row`);
  const n = rows[0].length;
  for (const r of rows)
    if (r.length !== n) throw new Error(`${file}: Try "${label}": table row "${r.join(' | ')}" has ${r.length} cells, the header ${n}`);
  const head = `<thead><tr>${rows[0].map(c => `<th>${c}</th>`).join('')}</tr></thead>`,
    body = `<tbody>${rows
      .slice(2)
      .map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`)
      .join('')}</tbody>`;
  return `</p><div class="exptab"><table>${head}${body}</table></div><p>`;
}
// Every text field of a parsed lesson: TeX → MathML
function texLesson(L, file) {
  const t = s => texText(s, file);
  L.b = t(L.b);
  for (const tr of L.tries) {
    const x = tr[2];
    if (!x) continue;
    for (const k of ['setup', 'see', 'shows', 'about']) if (x[k]) x[k] = t(x[k]);
    if (x.why) {
      x.why.q = t(x.why.q);
      x.why.opts = x.why.opts.map(o => ({t: t(o.t), r: t(o.r)}));
    }
    if (x.predict) {
      x.predict.q = t(x.predict.q);
      x.predict.opts = x.predict.opts.map(t);
    }
  }
  if (L.code && L.code.note) L.code.note = t(L.code.note);
  if (L.q) L.q = L.q.map(([q, a]) => [t(q), t(a)]);
  if (L.check) for (const k of ['q', 'how']) if (L.check[k]) L.check[k] = t(L.check[k]);
}
export function buildLessons(dir = 'docs/lessons', {report} = {}) {
  const out = {};
  for (const g of GROUPS) out[g] = [];
  out.ctlExtra = [];
  for (const g of GROUPS) {
    const d = path.join(dir, g);
    if (!fs.existsSync(d)) continue;
    for (const f of fs
      .readdirSync(d)
      .filter(f => f.endsWith('.md'))
      .sort()) {
      const r = parseLesson(fs.readFileSync(path.join(d, f), 'utf8'), path.join(d, f));
      if (r.group !== g) throw new Error(`${f}: group ${r.group} in folder ${g}`);
      if (report) report.push({file: path.join(g, f), t: r.L.t, ...r.folds});
      (g === 'ctl' && r.extra ? out.ctlExtra : out[g]).push(r.L);
    }
  }
  return out;
}
