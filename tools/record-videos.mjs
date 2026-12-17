// Records the short intro videos from the built page: node tools/record-videos.mjs [name …]
//
// Each clip is a script of steps run on dist/nav-stack-lab.html in headless Chromium at 1280 × 720 (drawn at 1.5×, so the
// video is 1920 × 1080). The script moves a drawn pointer to what it presses and shows a caption for each step; the page
// itself is not changed (the pointer and the captions are added only in the recording). Frames come from the browser's
// screencast with their timestamps and are encoded at 30 fps to H.264 MP4, with a poster (JPEG): a moment the clip
// picks (a 3D frame), else the first second. Output: docs/videos/<name>.mp4 and <name>.jpg (the Pages workflow
// publishes docs/videos/ under videos/). The browser gets software WebGL (SwiftShader) for the 3D view.
//
// Needs Playwright for Node (require('playwright'), e.g. npm i -g playwright, with its Chromium) and ffmpeg with libx264.
// Re-record after a change to the page that the clips show (a moved control, a renamed tab); the scripts find controls by
// id, role and name, and stop with an error when one is gone.
/* global document */ // in the page.evaluate callbacks, which run in the browser
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const require = createRequire(import.meta.url);
const {chromium} = require('playwright');
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const PAGE = 'file://' + path.join(ROOT, 'dist', 'nav-stack-lab.html');
const OUT = path.join(ROOT, 'docs', 'videos');
const W = 1280,
  H = 720,
  SCALE = 1.5,
  FPS = 30;

// The pointer, the click ring and the caption: added to the recorded page only
const OVERLAY = `(() => {
  const st = document.createElement('style');
  st.textContent = \`
    #rv-ptr { position: fixed; left: 0; top: 0; z-index: 100000; pointer-events: none; width: 26px; height: 26px;
      transform: translate(-100px, -100px); filter: drop-shadow(0 1px 2px rgba(0,0,0,.5)); }
    .rv-ring { position: fixed; z-index: 99999; pointer-events: none; width: 44px; height: 44px; margin: -22px 0 0 -22px;
      border-radius: 50%; border: 3px solid #f5a623; animation: rv-ring .5s ease-out forwards; }
    @keyframes rv-ring { from { transform: scale(.3); opacity: 1 } to { transform: scale(1.2); opacity: 0 } }
    #rv-cap { position: fixed; left: 50%; z-index: 99998; pointer-events: none; max-width: 820px; box-sizing: border-box;
      transform: translateX(-50%); padding: 12px 20px; border-radius: 12px; background: rgba(20, 24, 30, .9); color: #fff;
      font: 500 22px/1.35 system-ui, sans-serif; text-align: center; box-shadow: 0 6px 24px rgba(0,0,0,.35); }
    #rv-cap[hidden] { display: none }
    #rv-card { position: fixed; inset: 0; z-index: 99997; display: flex; flex-direction: column; align-items: center;
      justify-content: center; gap: 14px; background: #14181e; color: #fff; font: 500 24px/1.4 system-ui, sans-serif;
      text-align: center; padding: 40px }
    #rv-card b { font-size: 44px } #rv-card span { color: #9fb3c8; font-size: 22px }
    #rv-card[hidden] { display: none }\`;
  document.head.appendChild(st);
  const p = document.createElement('div');
  p.id = 'rv-ptr';
  p.innerHTML = '<svg viewBox="0 0 26 26" width="26" height="26"><path d="M3 2l18 11-8 1.5L9.5 23z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>';
  const c = document.createElement('div');
  c.id = 'rv-cap';
  c.hidden = true;
  const k = document.createElement('div');
  k.id = 'rv-card';
  k.hidden = true;
  document.body.append(p, c, k);
  addEventListener('mousemove', e => (p.style.transform = 'translate(' + (e.clientX - 3) + 'px,' + (e.clientY - 2) + 'px)'), true);
  addEventListener('mousedown', e => {
    const r = document.createElement('div');
    r.className = 'rv-ring';
    r.style.left = e.clientX + 'px';
    r.style.top = e.clientY + 'px';
    document.body.appendChild(r);
    setTimeout(() => r.remove(), 600);
  }, true);
})()`;

// The steps a clip script uses
function director(page, name) {
  let at = {x: W / 2, y: H / 2};
  const wait = ms => page.waitForTimeout(ms);
  const box = async target => {
    const loc = typeof target === 'string' ? page.locator(target).first() : target;
    await loc.waitFor({state: 'visible', timeout: 5000});
    const b = await loc.boundingBox();
    return {x: b.x + b.width / 2, y: b.y + b.height / 2};
  };
  const d = {
    wait,
    // a caption; where: 'top' or 'bottom' of the map area, or a y in px; it stays until the next caption or hide()
    async say(text, {where = 'top', hold} = {}) {
      const y = where === 'top' ? 104 : where === 'bottom' ? 560 : where;
      await page.evaluate(
        ([t, y]) => {
          const c = document.getElementById('rv-cap');
          c.textContent = t;
          c.style.top = y + 'px';
          c.hidden = false;
        },
        [text, y]
      );
      // reading time: about 15 characters a second, at least 2.2 s
      await wait(hold ?? Math.max(2200, 900 + text.length * 66));
    },
    hide: () => page.evaluate(() => (document.getElementById('rv-cap').hidden = true)),
    // a full-screen title card; keep: it stays up (the clip's last card, so the video ends on it)
    async card(title, sub, ms = 3000, keep = false) {
      await page.evaluate(
        ([t, s]) => {
          const k = document.getElementById('rv-card');
          k.innerHTML = '<b></b><div></div>';
          k.firstChild.textContent = t;
          k.lastChild.innerHTML = s;
          k.hidden = false;
        },
        [title, sub]
      );
      await wait(ms);
      if (!keep) await page.evaluate(() => (document.getElementById('rv-card').hidden = true));
    },
    // move the pointer smoothly to a target (a selector, a locator or {x, y})
    async move(target, ms = 650) {
      const to = target.x != null ? target : await box(target);
      const n = Math.max(8, Math.round(ms / 16));
      for (let i = 1; i <= n; i++) {
        const t = i / n,
          e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        await page.mouse.move(at.x + (to.x - at.x) * e, at.y + (to.y - at.y) * e);
        await wait(ms / n);
      }
      at = to;
      return to;
    },
    async click(target, pause = 350) {
      const to = await d.move(target);
      await wait(pause);
      await page.mouse.click(to.x, to.y);
      await wait(250);
    },
    // press at from, move by dx, dy over ms, release (turns the 3D view)
    async drag(from, dx, dy, ms = 2000) {
      await d.move(from);
      await page.mouse.down();
      const n = Math.round(ms / 16);
      for (let i = 1; i <= n; i++) {
        at = {x: from.x + (dx * i) / n, y: from.y + (dy * i) / n};
        await page.mouse.move(at.x, at.y);
        await wait(ms / n);
      }
      await page.mouse.up();
    },
    // scroll what is under the point by dy px over ms, in small wheel steps (a list or the lesson's text)
    async wheel(over, dy, ms = 1200) {
      await d.move(over);
      const n = Math.max(6, Math.round(ms / 40));
      for (let i = 0; i < n; i++) {
        await page.mouse.wheel(0, dy / n);
        await wait(ms / n);
      }
    },
    // the poster: this moment, without the caption and the pointer (else the first second's frame is used)
    async poster() {
      await page.evaluate(() => ['rv-cap', 'rv-ptr'].forEach(i => (document.getElementById(i).style.visibility = 'hidden')));
      await page.screenshot({path: path.join(OUT, name + '.jpg'), type: 'jpeg', quality: 82});
      await page.evaluate(() => ['rv-cap', 'rv-ptr'].forEach(i => (document.getElementById(i).style.visibility = '')));
      d.posted = true;
    }
  };
  return d;
}

// The three clips. Times are what the page takes at 1× speed on a desktop window.
const CLIPS = {
  'intro-1-first-run': {
    title: 'Your first run',
    async run(d, page) {
      await d.card('Nav Stack Lab', 'A robot simulator in your browser.<br><span>1 · Your first run</span>', 3200);
      await d.move({x: 420, y: 470}, 700);
      await d.say('This is the robot’s floor, seen from above. The grey shapes are pillars.');
      await d.move('#mv-3d', 800);
      await d.say('Press 3D to see the same floor in three dimensions.', {hold: 2000});
      await d.click('#mv-3d');
      await d.wait(1600);
      await d.say('Drag to turn it.', {hold: 500});
      await d.drag({x: 560, y: 470}, 260, -40, 2600);
      await d.wait(600);
      await d.click('#mv-2d');
      await d.say('Back in 2D, the whole floor fits on screen: the easiest place to set things up.');
      await d.move({x: 347, y: 252}, 800);
      await d.say('The numbered circles are the robot’s goals. It visits them in order.');
      await d.move({x: 84, y: 568}, 800);
      await d.say('The robot starts here, bottom left.', {where: 'top'});
      await d.click('[data-tool="wp"]');
      await d.say('To add a goal, pick Goal in the map’s top-left corner…', {where: 'bottom'});
      await d.click({x: 262, y: 560});
      await d.say('…then tap the floor. It becomes goal 5.', {where: 'top'});
      await d.click('#run');
      await d.say('Press Run: the robot drives to each goal in turn.', {where: 'top'});
      await d.click('#mv-3d');
      await d.wait(2000);
      await d.click('[data-cam="chase"]');
      await d.say('In 3D, Chase rides along behind the robot.', {where: 'top', hold: 2000});
      await d.hide();
      await d.poster();
      await d.wait(3600);
      await d.click('#mv-2d');
      await d.say('2D shows the whole floor again.', {where: 'top', hold: 1800});
      await d.move('#speed', 700);
      await page.selectOption('#speed', '4');
      await d.say('The speed menu beside Run plays it faster.', {where: 'top'});
      await d.move('#status', 800);
      await d.say('The strip above the map shows the state, the time, the goals reached and any collisions.', {where: 'top'});
      await d.hide();
      await page.waitForFunction(() => /DONE/.test(document.querySelector('#status').textContent), null, {timeout: 60000});
      await d.say('DONE: all five goals reached.', {where: 'top', hold: 2600});
      await d.click('#resetb');
      await d.say('Reset puts it back at the start, ready for another run.', {where: 'top'});
      await d.hide();
      await d.card('Next', 'Change one setting and watch the path change.<br><span>spz0git.github.io/nav-stack-lab</span>', 3500, true);
    }
  },
  'intro-2-change-a-setting': {
    title: 'Change one setting',
    async run(d, page) {
      await d.card('Nav Stack Lab', 'Change one setting, watch the path change.<br><span>2 · Settings</span>', 3200);
      await d.move('#lvl-btn', 800);
      await d.say('The level menu at the top picks the floor.');
      await d.click('#lvl-btn');
      await d.click(page.locator('#lvlmenu .lvl', {hasText: 'Warehouse aisles'}));
      await d.say('L2, Warehouse aisles: rows of shelves. The menu describes each floor.', {where: 620});
      await page.keyboard.press('Escape');
      await d.wait(400);
      await d.click('#mv-3d');
      await d.say('In 3D, the aisles between the shelves.', {hold: 1400});
      await d.drag({x: 560, y: 470}, -220, -30, 2200);
      await d.click('#mv-2d');
      await d.wait(400);
      await d.move('#tabs', 700);
      await d.say('These tabs hold the settings of each part of the robot: where am I, what is around me, which way, how to steer.');
      await d.click('#tab-plan');
      await d.say('Plan decides the path. Try the simplest planner first.');
      await d.click(page.getByRole('button', {name: 'Straight line', exact: true}));
      await d.say('Straight line just aims at the goal.', {hold: 2000});
      await d.click('#run');
      await d.say('…and drives straight into a shelf.', {where: 'bottom'});
      await d.wait(3500);
      await d.move('#status', 700);
      await d.say('CONTACT: the strip shows the collision.', {where: 'bottom'});
      await d.click('#resetb');
      await d.say('Now switch the planner to A*.', {hold: 1800});
      await d.click(page.getByRole('button', {name: 'A*', exact: true}));
      await d.click('#run');
      await d.say('A* searches the grid for a way around. The blue area is what it searched.', {where: 'bottom'});
      await d.wait(4000);
      await d.say('The dotted line is the previous run, kept for comparison.', {where: 'bottom'});
      await d.wait(3000);
      await d.click('#mv-3d');
      await d.say('And the same run in 3D, between the shelves.', {where: 'bottom', hold: 2200});
      await d.hide();
      await d.poster();
      await d.wait(2600);
      await d.card(
        'Change one thing, press Run, compare.',
        'Every tab works this way. Next: the lessons, which guide you through each idea.<br><span>spz0git.github.io/nav-stack-lab</span>',
        4000,
        true
      );
    }
  },
  'intro-3-lessons': {
    title: 'Lessons',
    async run(d, page) {
      await d.card('Nav Stack Lab', 'Predict, run, look.<br><span>3 · Lessons</span>', 3200);
      const learn = page.getByRole('button', {name: 'Learn', exact: true}).first();
      await d.move(learn, 800);
      await d.say('Learn switches the side column to the lessons.', {where: 'bottom'});
      await d.click(learn);
      await d.wait(500);
      await d.move('#path-start', 800);
      await d.say('Start with lesson 1 begins at the beginning. Each lesson is a short read with experiments you run on the robot.', {
        where: 'bottom'
      });
      await d.wheel({x: 980, y: 500}, 520, 1600);
      await d.say('Foundations: twelve lessons of a few minutes each. The circle fills once you have run a lesson’s experiments.', {
        where: 'bottom'
      });
      await d.say('Below them, deeper groups: localization, perception, planning, the control loop and safety.', {where: 'bottom'});
      const row = page.locator('#learnview summary', {hasText: 'Why controllers wobble'}).first();
      await d.move(row, 800);
      await d.say('Open one: lesson 10, Why controllers wobble.', {where: 'bottom', hold: 2000});
      await d.click(row);
      await d.wait(600);
      await d.say('It starts with why it matters and the idea, in plain words.', {where: 'bottom'});
      await d.move(page.locator('.lp-step:visible').first(), 800);
      await d.say('The checklist shows what is left; each item jumps to its experiment.', {where: 'bottom'});
      await d.click(page.locator('.lp-step:visible').first());
      await d.wait(500);
      await d.move(page.locator('.pred-opt:visible').first(), 800);
      await d.say('Before you press, predict: what will the steering do with 0.2 s of delay?', {where: 'bottom'});
      await d.click(page.locator('.pred-opt:visible', {hasText: 'swings back and forth'}));
      await d.say('Pick an answer…', {where: 'bottom', hold: 1400});
      await d.click('button[data-try="intro:8:0"]');
      await d.say('…then Run experiment: it sets up the lab and runs it.', {where: 'bottom'});
      await d.move({x: 220, y: 660}, 900);
      await d.say('The Steering plot swings from one limit to the other, and the path zigzags.', {where: 'bottom', hold: 3600});
      await d.click('#mv-3d');
      await d.wait(2000);
      await d.click('[data-cam="chase"]');
      await d.say('In 3D, you can watch it weave.', {where: 'top', hold: 2400});
      await page.locator('.pred-res.verdict:visible').first().waitFor({timeout: 30000});
      await d.move(page.locator('.pred-res.verdict:visible').first(), 800);
      await d.say('The lesson then says whether you predicted right, and what to look at.', {where: 'top'});
      await d.hide();
      await d.poster();
      await d.wait(1800);
      await d.wheel({x: 980, y: 500}, 330, 1400);
      await d.say('What you will see gives the measured numbers…', {where: 'top'});
      const math = page.locator('#learnview summary:visible', {hasText: 'Show the math'}).first();
      await math.scrollIntoViewIfNeeded();
      await d.wait(300);
      await d.click(math);
      await d.say('…and Show the math opens the derivation, with links into the chapter.', {where: 'top'});
      await d.wheel({x: 980, y: 500}, -6000, 1200);
      await d.move(page.getByRole('button', {name: 'Next in the first pass →'}), 800);
      await d.say('Next in the first pass goes on to lesson 11; Copy link shares this one.', {where: 'bottom'});
      await d.hide();
      await d.card(
        'Predict, run, look.',
        'Sixty-six lessons, from first steps to the maths of each part.<br><span>spz0git.github.io/nav-stack-lab</span>',
        4000,
        true
      );
    }
  }
};
async function record(browser, name, clip) {
  const ctx = await browser.newContext({viewport: {width: W, height: H}, deviceScaleFactor: SCALE, colorScheme: 'light'});
  // a first visit with the tour and the first-run hint already seen, so the clip starts on the plain page
  await ctx.addInitScript(() => {
    localStorage.setItem('nav-stack-lab.tour', 'off');
    localStorage.setItem('nav-stack-lab.firstrun', '1');
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(PAGE);
  await page.waitForTimeout(1500);
  await page.evaluate(OVERLAY);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rv-'));
  const frames = [];
  const cdp = await ctx.newCDPSession(page);
  cdp.on('Page.screencastFrame', f => {
    const file = path.join(dir, String(frames.length).padStart(5, '0') + '.jpg');
    fs.writeFileSync(file, Buffer.from(f.data, 'base64'));
    frames.push({file, t: f.metadata.timestamp});
    cdp.send('Page.screencastFrameAck', {sessionId: f.sessionId}).catch(() => {});
  });
  await cdp.send('Page.startScreencast', {format: 'jpeg', quality: 92, maxWidth: W * SCALE, maxHeight: H * SCALE});
  const steps = director(page, name);
  await clip.run(steps, page);
  await page.waitForTimeout(300);
  await cdp.send('Page.stopScreencast');
  await ctx.close();
  if (errors.length) throw new Error(`${name}: page errors ${errors.join('; ')}`);
  // each frame lasts until the next one; the last for a second
  const list = frames.map((f, i) => `file '${f.file}'\nduration ${((frames[i + 1] ? frames[i + 1].t : f.t + 1) - f.t).toFixed(4)}`);
  list.push(`file '${frames[frames.length - 1].file}'`);
  fs.writeFileSync(path.join(dir, 'list.txt'), list.join('\n') + '\n');
  fs.mkdirSync(OUT, {recursive: true});
  const mp4 = path.join(OUT, name + '.mp4');
  const vf = `fps=${FPS},scale=${W * SCALE}:${H * SCALE}:flags=lanczos,format=yuv420p`;
  const enc = ['-c:v', 'libx264', '-preset', 'slow', '-crf', '24', '-tune', 'stillimage', '-movflags', '+faststart'];
  execFileSync('ffmpeg', ['-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', path.join(dir, 'list.txt'), '-vf', vf, ...enc, mp4]);
  // the poster: the moment the clip chose, else the opening card
  if (!steps.posted)
    execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', '1', '-i', mp4, '-frames:v', '1', '-q:v', '4', path.join(OUT, name + '.jpg')]);
  fs.rmSync(dir, {recursive: true, force: true});
  const secs = frames[frames.length - 1].t - frames[0].t;
  console.log(`${name}: ${frames.length} frames, ${secs.toFixed(1)} s, ${(fs.statSync(mp4).size / 1e6).toFixed(2)} MB`);
}

const want = process.argv.slice(2);
const browser = await chromium.launch({args: ['--enable-unsafe-swiftshader']}); // WebGL for the 3D view
try {
  for (const [name, clip] of Object.entries(CLIPS)) if (!want.length || want.includes(name)) await record(browser, name, clip);
} finally {
  await browser.close();
}
