/* ---------- boot ---------- */
UI.draw = () => {
  if (AN.mode === 'sim') draw();
};
UI.refresh = refreshAll;
UI.invalidate = anInvalidate;
UI.levelChanged = () => {
  SEL = null;
  searchPlayStop();
  legendShow(false);
  v3CamLevel();
  if (REPLAY.active) {
    REPLAY.active = false;
    logDirty = true;
  }
  REPLAY.playing = false;
  REPLAY.loop = null;
  buildLevels();
  levelLinkPrep(LV);
  applyTabLayers(true);
  plotDefault();
  renderAllPanes();
  hashSoon();
};
UI.mode = () => AN.mode;
buildTabs();
loadLevel(0);
// what nothing else catches goes to the event log (ui/loop.js reportError), from here on: there is a log to write to
window.addEventListener('unhandledrejection', e => reportError('Error', e.reason));
window.addEventListener('error', e => reportError('Error', e.error || e.message));
let linkCfg = null;
{
  const fail = e => logE('Could not restore the setup from the link: ' + e.message, 'warn'),
    apply = c => {
      applyConfig(c);
      logE('Setup restored from the link', 'ok');
      levelForLink(); // a link that sets something Basic hides opens in Advanced (ui/workspace.js)
      return c;
    };
  let c = null;
  try {
    c = configFromHash();
  } catch (e) {
    fail(e);
  }
  // a link that carries a compressed level is read asynchronously, after the page is up
  if (c && c.lz)
    configResolve(c).then(c2 => {
      try {
        apply(c2);
        v3FromLink(c2);
        hashLast = location.hash.slice(1);
        if (c2.mode === 'an') setMode('an');
        else if (c2.t > 0) runToMoment(c2.t);
      } catch (e) {
        fail(e);
      }
    }, fail);
  else if (c) {
    try {
      linkCfg = apply(c);
    } catch (e) {
      fail(e);
    }
  }
}
// 2D or 3D: a setup link's view, else this browser's last choice (ui/v3-cam.js); a compressed link's comes with it
if (!(linkCfg === null && location.hash.includes('lz='))) v3Boot(linkCfg);
custLoadSaved();
safLoadSaved(); // the safety lab's arguments, sheets and sets kept in this browser (ui/argument.js)
syncModeUI();
renderLearn();
lessonFromHash() || chapterFromHash() || (location.hash === '#learn' && setUIMode('learn'));
argFromHash(); // #arg=…: an argument from a link (ui/argument.js)
readTokens();
draw();
drawPlot();
if (linkCfg) {
  hashLast = location.hash.slice(1);
  if (linkCfg.mode === 'an') setMode('an');
  else if (linkCfg.t > 0) runToMoment(linkCfg.t);
}
requestAnimationFrame(loop);
window.__an = {
  AN,
  LEARN,
  anCompute,
  GLOSS,
  LESSON_TERMS,
  glossMark,
  lessonTerms,
  LESSONS_EXTRA,
  LESSON_GROUPS,
  spdCompute,
  runStepTest,
  runInjection,
  setMode,
  setUIMode,
  openLesson,
  lessonBack,
  lessonState,
  lessonItem,
  lessonMinutes,
  openChapter,
  chapterBack,
  get lessonOpen() {
    return lessonOpen;
  },
  lessonGo,
  LESSONS,
  stepMetrics,
  Ljw,
  anBuild
};
window.__runs = {
  RUNS,
  runSnapshot,
  runImport,
  runExportJSON: r => {
    const {_S, id, ...run} = r;
    return JSON.stringify({format: 'nav-stack-lab-run', version: 1, run});
  }
};
window.__plots = {TW, runCSV, plotsImage, PANES, addPane, SIGNALS, sigAt, timeWindow};
window.__nav = {
  setLevel, // 'basic' | 'advanced' (ui/workspace.js)
  level: () => WS.level,
  scatter: () => scatterParticles(),
  kidnapTo,
  get S() {
    return S;
  },
  P,
  LEVELS,
  levelToJSON,
  get world() {
    return [W, H, GW, GH];
  },
  loadLevel,
  switchLevel,
  advance,
  exploredFrac,
  mapAgree,
  scanMatch,
  distanceTransform,
  pgPoints,
  setParam,
  get WPS() {
    return WPS;
  },
  toScreen: (x, y) => toScreen(x, y),
  get VIEW() {
    return VIEW;
  },
  get GHOST() {
    return GHOST;
  },
  LAYERS,
  EXP,
  SAF, // Tools → Safety (ui/safety.js)
  ARG, // its safety argument (ui/argument.js)
  safOpenRun, // a run of a search or of the argument's evidence, opened up to its contact
  get running() {
    return running;
  },
  robotShape, // the robot's drawing onto the map's context (tests/uitest.py: its footprint and its sizes)
  get mapCtx() {
    return ctx;
  },
  safSearch,
  expCSV,
  configURL,
  get LV() {
    return LV;
  },
  SLOTS,
  SLOT_LIBRARY,
  slotLoad,
  slamLandmarks,
  tryGo,
  actuate,
  dynInfo,
  dynSlip,
  health: () => healthNow(null),
  healthNow, // healthNow(frame): the lights of a replayed frame (tests/uitest.py)
  REC,
  SENSORS,
  sensorOn,
  setSensor,
  sensorsBlind,
  gnssTick
};
