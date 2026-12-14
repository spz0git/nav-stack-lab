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

// The why block (spec think-first s3 r1, r2): three "cause :: reason" lines and one Answer, checked at build time
const whyLesson = why =>
  `group: intro\ntitle: A test lesson\n\n<p>Body.</p>\n\n## Try: One\ncfg: {"sim":true,"level":0}\nPredict: Which?\n- a\n- b\nAnswer: 1\n${why}\n`;
const GOOD =
  'Why: Why did it happen?\n- First cause :: Because of this.\n- Second cause :: Because of that.\n- Third cause :: Not this one.\nAnswer: 2';
const parseWhy = why => parseLesson(whyLesson(why), 'test.md').L.tries[0][2];

test("a Why block parses into the Try, and its Answer is not the Predict's", () => {
  const x = parseWhy(GOOD);
  assert.equal(x.predict.a, 1);
  assert.deepEqual(x.why, {
    q: 'Why did it happen?',
    opts: [
      {t: 'First cause', r: 'Because of this.'},
      {t: 'Second cause', r: 'Because of that.'},
      {t: 'Third cause', r: 'Not this one.'}
    ],
    a: 2
  });
});

test('a Try without a Why parses as before', () => {
  assert.equal(parseLesson(whyLesson(''), 'test.md').L.tries[0][2].why, undefined);
});

test('a Why block with other than three causes, or not one Answer, fails the build', () => {
  const two = 'Why: Q?\n- A :: a.\n- B :: b.\nAnswer: 0';
  const four = GOOD.replace('Answer: 2', '- Fourth :: d.\nAnswer: 2');
  assert.throws(() => parseWhy(two), /exactly three causes, has 2/);
  assert.throws(() => parseWhy(four), /exactly three causes, has 4/);
  assert.throws(() => parseWhy(GOOD.replace('\nAnswer: 2', '')), /one Answer/);
  assert.throws(() => parseWhy(GOOD + '\nAnswer: 1'), /one Answer/);
  assert.throws(() => parseWhy(GOOD.replace('Answer: 2', 'Answer: 3')), /one Answer/);
  assert.throws(() => parseWhy(GOOD.replace('First cause :: Because of this.', 'First cause')), /cause :: reason/);
});

test('causes and reasons are short, and never "all of the above"', () => {
  const long = n => Array(n).fill('word').join(' ');
  assert.throws(() => parseWhy(GOOD.replace('First cause', long(13))), /at most 12 words/);
  assert.throws(() => parseWhy(GOOD.replace('Because of this.', long(26))), /at most 25 words/);
  assert.throws(() => parseWhy(GOOD.replace('Third cause', 'All of the above')), /all of the above/);
  assert.throws(() => parseWhy(GOOD.replace('Third cause', 'None')), /none/);
  assert.doesNotThrow(() => parseWhy(GOOD.replace('First cause', long(12)).replace('Because of this.', long(25))));
});

// A lesson with a "## Check yourself" section fails the build, naming its file (spec ux-edu-review s4 r9)
test('a "## Check yourself" section is a build error that names the file', () => {
  const md = lesson({sim: true, level: 0}) + '\n## Check yourself\nQ: How many?\nAnswer: 3\nHow: Count.\n';
  assert.throws(() => parseLesson(md, 'docs/lessons/intro/99-test.md'), /docs\/lessons\/intro\/99-test\.md: a "## Check yourself" section/);
  assert.equal(parseLesson(lesson({sim: true, level: 0}), 'x.md').L.check, undefined);
});
