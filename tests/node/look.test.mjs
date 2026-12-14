// A Try's "Look:" line (spec think-first s22 r1-r5): parsed onto the explained object, never into cfg, and the build refuses
// every bad form with the file and the Try. `npm test`.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {parseLesson, SHOW_AREAS, LOOK_BANNED} from '../../tools/lessons.mjs';

const GOOD = 'Look: map | Watch the two trails on the map.';
const lesson = ({cfg = {sim: true, level: 0}, look = GOOD, body = 'Setup: S.\nPredict: Which?\n- a\n- b\nAnswer: 1'} = {}) =>
  `group: intro\ntitle: A test lesson\n\n<p>Body.</p>\n\n## Try: One\ncfg: ${JSON.stringify(cfg)}\n${look ? look + '\n' : ''}${body}\n`;
const parse = o => parseLesson(lesson(o), 'test.md').L.tries[0];
const fails = (o, re) => assert.throws(() => parse(o), re);

test('a Look parses onto the explained object, not into cfg', () => {
  const t = parse();
  assert.deepEqual(t[2].look, {area: 'map', label: 'Watch the two trails on the map.'});
  assert.deepEqual(t[1], {sim: true, level: 0});
  assert.equal(t[2].predict.a, 1);
  assert.equal(parseLesson(lesson({look: ''}), 'test.md').L.tries[0][2].look, undefined);
});

test('the area is one of SHOW_AREAS, which now has the four Look areas after the eight', () => {
  assert.deepEqual(SHOW_AREAS.slice(0, 8), ['map', 'transport', 'status', 'plots', 'tabs', 'modes', 'learn', 'layers']);
  assert.deepEqual(SHOW_AREAS.slice(8), ['log', 'metrics', 'health', 'settings']);
  for (const a of SHOW_AREAS.filter(a => a !== 'plots')) assert.doesNotThrow(() => parse({look: `Look: ${a} | Watch the part.`}));
  fails({look: 'Look: dock | Watch the dock.'}, /test\.md: Try "One": Look: the area is one of .*not "dock"/);
});

test('an empty label, a line without "|", and two Look lines fail, naming file and Try', () => {
  fails({look: 'Look: map |'}, /test\.md: Try "One": Look has an empty label/);
  fails({look: 'Look: map Watch the map.'}, /test\.md: Try "One": a Look is "Look: <area> \| <label>"/);
  fails({look: GOOD + '\nLook: map | Watch it again.'}, /test\.md: Try "One": two Look lines/);
});

test('a Try with "show", or without an explained object, cannot carry a Look', () => {
  fails({cfg: {show: 'map'}}, /a Try with "show" cannot also have a Look/);
  fails({body: ''}, /a Look needs an explained Try/);
});

test('a Look on the plots needs "plot" in the cfg and names that plot', () => {
  const pl = (plot, label) => ({cfg: {sim: true, level: 0, ...(plot ? {plot} : {})}, look: `Look: plots | ${label}`});
  fails(pl(null, 'Watch the Position error plot.'), /needs "plot" in the cfg/);
  for (const [k, n] of Object.entries({pos: 'Position error', cte: 'Cross-track', turn: 'Steering', st: 'ST graph'})) {
    assert.doesNotThrow(() => parse(pl(k, `Watch the ${n} plot.`)));
    fails(pl(k, 'Watch the plot.'), new RegExp(`names "${n}"`));
  }
  fails(pl('pos', 'Watch the Steering plot.'), /names "Position error"/);
});

test('a label is one line of at most 14 words and 100 characters, plain text, and starts with "Watch"', () => {
  const l = label => ({look: `Look: map | ${label}`});
  fails(l('See the map.'), /starts with "Watch"/);
  fails(l('Watching the map.'), /starts with "Watch"/);
  fails(l('Watch the <b>map</b>.'), /no HTML or TeX/);
  fails(l('Watch $x$ on the map.'), /no HTML or TeX/);
  fails(l('Watch ' + 'word '.repeat(14).trim()), /at most 14 words/);
  fails(l('Watch the ' + 'a'.repeat(100)), /at most 14 words and 100 characters/);
  assert.doesNotThrow(() => parse(l('Watch ' + 'word '.repeat(13).trim())));
});

test('a label has no digit and none of the direction and amount words', () => {
  const l = label => ({look: `Look: map | ${label}`});
  fails(l('Watch the 2 trails.'), /no digit/);
  assert.equal(LOOK_BANNED.length, 22);
  for (const w of LOOK_BANNED) fails(l(`Watch it ${w} here.`), /must not state a direction or an amount/);
  fails(l('Watch it Rise.'), /\(rise\)/);
  assert.doesNotThrow(() => parse(l('Watch the surprise and the stayed-at-home map.'))); // whole words only
});

test('the Foundations lessons carry Looks in at least eight lessons, none on lesson 11 or the tour, no repeated label', () => {
  const dir = new URL('../../docs/lessons/intro/', import.meta.url),
    labels = [];
  let lessons = 0;
  for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.md'))) {
    const L = parseLesson(fs.readFileSync(new URL(f, dir), 'utf8'), f).L,
      looks = L.tries.filter(t => t[2] && t[2].look);
    if (/^(11|12)-/.test(f)) assert.equal(looks.length, 0, `${f} has no Look`);
    for (const t of looks) assert.equal(t[1].look, undefined);
    if (looks.length) lessons++;
    labels.push(...looks.map(t => t[2].look.label));
  }
  assert.ok(lessons >= 8, `${lessons} lessons with a Look`);
  assert.equal(new Set(labels).size, labels.length);
});

// The page's areas (src/ui/showme.js, spec s22 r8-r12): read from the source; the eight keep their names and order, the four are new
const areas = () => {
  const src = fs.readFileSync(new URL('../../src/ui/showme.js', import.meta.url), 'utf8'),
    m = /const SHOW_AREAS = (\{[\s\S]*?\n\});\nlet showMeOn/.exec(src);
  return new Function(`return (${m[1]})`)();
};
const GONE_DOCK =
  'is in the telemetry dock, which is hidden. Turn it on with “Telemetry dock” at the top right, or “Telemetry” in the bar at the bottom of a phone.';

test('showme.js and tools/lessons.mjs name the same areas, the eight first', () => {
  assert.deepEqual(Object.keys(areas()), SHOW_AREAS);
});

test('the four Look areas have the selectors and the words of the spec', () => {
  const A = areas();
  assert.deepEqual(A.log.sel, ['.tele-log']);
  assert.equal(A.log.gone, 'The event log ' + GONE_DOCK);
  assert.deepEqual(A.metrics.sel, ['.tele-met']);
  assert.equal(A.metrics.gone, 'The Metrics list ' + GONE_DOCK);
  assert.deepEqual(A.health.sel, ['#health']);
  assert.equal(
    A.health.gone,
    'The four health lights sit beside the status strip; they show while a lesson is open on a phone, and in the full simulator.'
  );
  assert.deepEqual(A.settings.sel, ['#tabs', '#panes']);
  assert.deepEqual(A.settings.via, ['#mode-sim']);
  assert.equal(
    A.settings.gone,
    'The settings are on the Simulate side: press Simulate to see the tabs and the settings of the one that is open.'
  );
});
