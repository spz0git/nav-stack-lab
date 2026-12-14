// The one consistency test (core/localization.js neesMean, core/constants.js NEES_WIN and NEES_FLAG): the mean of the last
// 100 samples (20 s at one per 0.2 s), flagged above 7.8, in Health (live and in a replayed frame), the status strip's
// number and the Runs record. NEES is dimensionless. Simulation only. `npm test`.
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {loadCore} from './core.mjs';
const core = loadCore();
const C = globalThis.__core;
const ev = s => new Function('C', `with (C) { return ${s}; }`)(C);

test('neesMean: null for none, the mean for 1, 99, 100 and the last 100 of 101', () => {
  assert.equal(ev('NEES_WIN'), 100);
  assert.equal(ev('NEES_FLAG'), 7.8);
  assert.equal(ev('neesMean([])'), null);
  assert.equal(ev('neesMean(null)'), null);
  assert.equal(ev('neesMean([4])'), 4);
  assert.ok(Math.abs(ev('neesMean(Array.from({length: 99}, (_, i) => i))') - 49) < 1e-12);
  assert.ok(Math.abs(ev('neesMean(Array.from({length: 100}, (_, i) => i))') - 49.5) < 1e-12);
  // 101 samples 0..100: the first drops out, the mean of 1..100 is 50.5
  assert.ok(Math.abs(ev('neesMean(Array.from({length: 101}, (_, i) => i))') - 50.5) < 1e-12);
});

function health(nees, frame) {
  C.S.nees = nees;
  if (frame) return C.healthNow(frame);
  return C.healthNow();
}
const consistency = H => H.all.loc.find(c => c.name === 'Consistency');

test('Health Consistency: flags the 20 s mean above 7.8, not at 7.8, with the message', async () => {
  await core.run({level: 2, overrides: {loc: 'ekf'}, secs: 5, seed: 7});
  const at = health(Array(100).fill(7.8));
  assert.equal(consistency(at).on, false, 'exactly 7.8 is not flagged');
  const over = health(Array(100).fill(7.9));
  assert.equal(consistency(over).on, true);
  assert.equal(consistency(over).lvl, 'warn');
  assert.equal(consistency(over).msg, 'overconfident: NEES 7.9, mean of the last 20 s (flag above 7.8; 3 is consistent)');
  // one wild sample no longer flags it (the old test took the last 25 and flagged above 9)
  const spike = health([...Array(99).fill(3), 100]);
  assert.equal(consistency(spike).on, false, 'a single spike moves a 20 s mean by 1 only');
  const few = health([30, 30]);
  assert.equal(consistency(few).on, true, 'fewer than 100 samples: the mean of those present');
  assert.ok(/mean of the last 0 s/.test(consistency(few).msg));
  assert.equal(consistency(health([])).on, false);
});

test('replay: a frame carries sig.neesM and Health uses it; a frame without it gives no flag', async () => {
  await core.run({level: 2, overrides: {loc: 'ekf'}, secs: 5, seed: 7});
  C.REC.on = true;
  C.REC.frames = [];
  await C.advance(600); // 30 s on, recorded
  C.REC.on = false;
  const f = C.REC.frames[C.REC.frames.length - 1];
  assert.ok(f && 'neesM' in f.sig, 'the frame carries sig.neesM');
  assert.ok(f.sig.neesN > 0 && f.sig.neesN <= 100);
  assert.ok(Math.abs(f.sig.neesM - C.neesMean(C.S.nees)) < 0.5, 'the last frame is within a tick or two of the live mean');
  const live = {...f, sig: {...f.sig, nees: 50, neesM: 8.5, neesN: 100}};
  assert.equal(consistency(C.healthNow(live)).on, true, 'neesM 8.5 flags');
  assert.ok(/NEES 8\.5, mean of the last 20 s/.test(consistency(C.healthNow(live)).msg));
  const calm = {...f, sig: {...f.sig, nees: 50, neesM: 3}};
  assert.equal(consistency(C.healthNow(calm)).on, false, 'a single sample of 50 does not flag when the mean is 3');
  const old = {...f, sig: {...f.sig, nees: 50}};
  delete old.sig.neesM;
  assert.equal(consistency(C.healthNow(old)).on, false, 'no neesM, no flag, never the single sample');
});
