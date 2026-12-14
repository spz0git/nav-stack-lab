/* ============================================================
   Headless runner (Web Worker). The same simulation core as the page, no DOM.
   Message in:  {cmd:'run', id, level, seed, overrides:{param:value}, secs, stopWhenDone, models}; level: a built-in
   level's index, a level in the format of core/levels.js or a generator spec (core/worldgen.js)
   Messages out: {id, progress} … {id, done:true, summary, ms}
   The Train tab (ui/train.js) also uses: {cmd:'collect', id, spec, models} → {id, done, data} (core/dataset.js);
   {cmd:'tdata', id, X, Y, model, task} gives a worker its shard of the training set, then {cmd:'tgrad', id, w, idx}
   → {id, done, g, loss, count}, the gradient summed over those samples; {cmd:'teval', id, model, X, Y, block} → {ev}.
   models: {id: model} trained in the page that the run's detModel / polModel may name (core/models-data.js).
   ============================================================ */
function runSummary() {
  const r = S.robot,
    e = S.est,
    F = S.fsm;
  const nees = neesMean(S.nees);
  return {
    t: +S.t.toFixed(2),
    state: F.state,
    goalsDone: WPS.filter(w => w.done && !w.skipped).length,
    goals: WPS.length,
    skipped: WPS.filter(w => w.skipped).length,
    coll: S.coll,
    ped: S.collPed,
    pedStill: S.collPedStill || 0,
    minPed: isFinite(S.minPed) ? +S.minPed.toFixed(3) : null,
    dist: +S.dist.toFixed(2),
    poseRMS: S.errN ? +Math.sqrt(S.errSq / S.errN).toFixed(4) : null,
    poseErrFinal: +hyp(r.x - e.x, r.y - e.y).toFixed(3),
    cteRMS: S.cteN ? +Math.sqrt(S.cteSq / S.cteN).toFixed(4) : null,
    nees: nees == null ? null : +nees.toFixed(2),
    replans: S.log.filter(l => /^Replan/.test(l.msg)).length,
    predErr: predErrors(), // the people predictors' mean error at 1 s and 2 s (core/predict.js)
    mpcMs: S.mpcStats ? +S.mpcStats.ms.toFixed(2) : null,
    ...safeSummary(), // impact speed, clearances, leading indicators and the contact events (core/safety.js)
    ...learnSummary(), // the learned blocks: detection and prediction by slice, out of distribution (core/learnmon.js)
    ...oddSummary(), // the ODD monitor: when it first saw the robot outside, for how long, how often (core/oddmon.js)
    log: S.log
      .slice(0, 12)
      .map(l => l.t.toFixed(1) + ' ' + l.msg)
      .reverse(),
    path: S.trailT.filter((_, i) => i % 2 === 0).map(p => (p ? [+p[0].toFixed(2), +p[1].toFixed(2)] : null))
  }; // the true path every 0.4 s (the trail is kept every 0.2 s; null: a kidnap)
}
// The core's numerics, reachable from the Node tests (tests/node/numerics.test.mjs); unused by the page's worker
self.__core = {
  m3inv,
  m3mul,
  cholSolve,
  boxQP,
  distanceTransform,
  RS,
  astar,
  ekfUpdate,
  icp2d,
  pgComp,
  pgRel,
  pgInit,
  pgOptimize,
  scanMatch,
  initLoc,
  neesMean,
  NEES_WIN,
  NEES_FLAG,
  healthNow,
  recFrame,
  advance,
  REC, // the replay recording and its view, for tests/node/view3d.test.mjs (the worker itself records nothing)
  frameView,
  startMission,
  scanReproject,
  nnForward,
  mlpForward,
  policyFeatures,
  detFeatures,
  collectRun,
  nnInit,
  nnGrad,
  nnFlat,
  nnUnflat,
  nnPredict,
  nnEvaluate,
  predFeatures,
  predErrors,
  learnSummary,
  oodDesc,
  oodRef,
  oodScore,
  MODELS,
  nnTrain,
  NN_ARCH,
  USER_MODELS,
  setGoals,
  randomFree,
  pointAt,
  project,
  LEVELS,
  loadLevel,
  switchLevel,
  setParam,
  wrap,
  clamp,
  get S() {
    return S;
  },
  get WPS() {
    return WPS;
  },
  get P() {
    return P;
  },
  levelOf,
  levelToJSON,
  levelFromJSON,
  levelRef,
  genLevel,
  genSpec,
  GEN_FAMILIES,
  ODD_SHEETS,
  oddSheetError,
  searchPlan,
  searchBatch,
  searchMargin,
  riskRate,
  riskHoursFor,
  poissonCI,
  spiTable,
  argError,
  argJobs,
  argVerdict,
  argStatus,
  ARG_BUILTIN,
  ARG_METRICS,
  makeRng,
  RES,
  get LV() {
    return LV;
  },
  get W() {
    return W;
  },
  get H() {
    return H;
  },
  get GW() {
    return GW;
  },
  get GH() {
    return GH;
  },
  get NC() {
    return NC;
  }
};
const TR = {X: null, Y: null, model: null, task: null};
async function trainMsg(m) {
  if (m.cmd === 'collect') {
    REC.on = false;
    const d = await collectRun(m.spec, p => postMessage({id: m.id, progress: p}));
    postMessage({id: m.id, done: true, data: d}, [d.x.buffer, d.y.buffer]);
  } else if (m.cmd === 'tdata') {
    Object.assign(TR, {X: m.X, Y: m.Y, model: m.model, task: m.task});
    postMessage({id: m.id, done: true});
  } else if (m.cmd === 'tgrad') {
    const r = nnGrad(nnUnflat(TR.model, m.w), TR.X, TR.Y, m.idx, TR.task);
    postMessage({id: m.id, done: true, g: r.g, loss: r.loss, count: r.count}, [r.g.buffer]);
  } else if (m.cmd === 'teval')
    postMessage({id: m.id, done: true, ev: nnEvaluate(m.w ? nnUnflat(m.model, m.w) : m.model, m.X, m.Y, m.block)});
}
self.onmessage = async e => {
  const m = e.data;
  if (m.models) Object.assign(USER_MODELS, m.models);
  if (m.cmd !== 'run') {
    try {
      await trainMsg(m);
    } catch (err) {
      postMessage({id: m.id, done: true, error: String((err && err.stack) || err)});
    }
    return;
  }
  REC.on = false;
  try {
    if (m.seed) P.seed = m.seed;
    loadLevel(m.level);
    for (const [k, v] of Object.entries(m.overrides || {})) if (k !== 'seed') setParam(k, v, false);
    for (const [k, code] of Object.entries(m.codes || {})) {
      if (!code) continue;
      if (!slotLoad(k, code)) throw new Error(SLOTS[k].status.msg);
    }
    if ((S.fsm.state === 'IDLE' || S.fsm.state === 'DONE') && remaining().length) startMission();
    const N = Math.round((m.secs || 120) / DT),
      t0 = performance.now();
    let done = 0;
    while (done < N) {
      const n = Math.min(40, N - done);
      await advance(n);
      done += n;
      if (S.fsm.state === 'DONE' && m.stopWhenDone !== false) break;
      if (done % 400 === 0) postMessage({id: m.id, progress: done / N});
    }
    postMessage({id: m.id, done: true, summary: runSummary(), ms: +(performance.now() - t0).toFixed(0)});
  } catch (err) {
    postMessage({id: m.id, done: true, error: String((err && err.stack) || err)});
  }
};
