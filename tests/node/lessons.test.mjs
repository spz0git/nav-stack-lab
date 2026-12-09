// A lesson's Try can open the 3D view and its camera (spec 3d-view s13 r1): the build reads "view" and "cam" from a
// Try's cfg and refuses a camera without "view": "3d", or a value the page does not have. `npm test`.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parseLesson} from '../../tools/lessons.mjs';

const lesson = cfg => `group: intro\ntitle: A test lesson\n\n<p>Body.</p>\n\n## Try: One\ncfg: ${JSON.stringify(cfg)}\n`;
const parse = cfg => parseLesson(lesson(cfg), 'test.md').L.tries[0][1];

test('a Try keeps view and cam in its cfg', () => {
  assert.deepEqual(parse({sim: true, level: 0, view: '3d', cam: 'eye'}), {sim: true, level: 0, view: '3d', cam: 'eye'});
  assert.equal(parse({sim: true, level: 0, view: '2d'}).view, '2d');
  assert.equal(parse({sim: true, level: 0, view: '3d'}).cam, undefined);
});

test('cam without "view": "3d" is refused at build time', () => {
  assert.throws(() => parse({sim: true, level: 0, cam: 'chase'}), /cam needs "view": "3d"/);
  assert.throws(() => parse({sim: true, level: 0, view: '2d', cam: 'orbit'}), /cam needs "view": "3d"/);
});

test('unknown views and cameras are refused', () => {
  assert.throws(() => parse({sim: true, level: 0, view: '4d'}), /view is "2d" or "3d"/);
  assert.throws(() => parse({sim: true, level: 0, view: '3d', cam: 'top'}), /cam is "orbit", "chase" or "eye"/);
});
