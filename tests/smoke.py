import asyncio, sys
from playwright.async_api import async_playwright
from _browser import launch, page_url
# The smoke test (about 30 s): the page loads in Basic, whose four tabs fill their panes and say what Advanced adds;
# then in Advanced every tab of Simulate opens and fills its pane, on every level, at a desktop and a phone width; the
# pipeline tabs' row hides nothing (More stays in view); Analyze (from the Control tab) and Learn open; a short run
# steps without a page error; the 3D view's switch, camera segment, key, note and chip at three widths in light and dark; a lesson Look at 375, 760 and 1440 px. run_all.py --changed runs it for every change to the page, before the scoped tests.
TABS = '''() => [...document.querySelectorAll('#tabs .tab[role="tab"]')].map(b => b.id.slice(4))'''
MORE = '''() => [...document.querySelectorAll('.tm-item')].map(b => b.id.slice(4))'''
async def tabs_ok(pg, where, bad):
    for t in await pg.evaluate(TABS):
        await pg.click('#tab-' + t); await pg.wait_for_timeout(60)
        n = await pg.evaluate("document.querySelector('#pane') ? document.querySelector('#pane').innerText.trim().length : 0")
        if n < 20: bad.append(f'{where}: the {t} tab is empty')
    for t in await pg.evaluate(MORE):
        await pg.evaluate(f"document.querySelector('#tab-{t}.tm-item').click()"); await pg.wait_for_timeout(80)  # the menu closes after each pick
        n = await pg.evaluate("document.querySelector('#pane') ? document.querySelector('#pane').innerText.trim().length : 0")
        if n < 20: bad.append(f'{where}: the {t} tab (More) is empty')
    r = await pg.evaluate('''() => {const t = document.querySelector('.console .tabs'), m = document.querySelector('#tab-more').getBoundingClientRect(),
        c = t.getBoundingClientRect(); return [t.scrollWidth, t.clientWidth, Math.round(m.right), Math.round(c.right)]}''')
    if r[0] > r[1] + 1 or r[2] > r[3] + 1: bad.append(f'{where}: the tab row overflows its panel (More hidden): {r}')
# Basic: the row is the four subsystems and More, nothing overflows, each pane has text and its "more in Advanced"
# note; the Advanced switch grows the row to the seven pipeline tabs
async def basic_ok(pg, where, bad):
    row = await pg.evaluate("[...document.querySelectorAll('#tabs .tab')].map(b => b.id.slice(4))")
    if row != ['loc', 'per', 'plan', 'ctl', 'more']: bad.append(f'{where}: Basic shows the tabs {row}')
    for t in row[:-1]:
        await pg.click('#tab-' + t); await pg.wait_for_timeout(60)
        r = await pg.evaluate("[document.querySelector('#pane').innerText.trim().length, !!document.querySelector('#pane .adv-more [data-adv]')]")
        if r[0] < 20 or not r[1]: bad.append(f'{where}: the Basic {t} pane is empty or has no Advanced note: {r}')
    r = await pg.evaluate('''() => {const t = document.querySelector('.console .tabs'), m = document.querySelector('#tab-more').getBoundingClientRect(),
        c = t.getBoundingClientRect(); return [t.scrollWidth, t.clientWidth, Math.round(m.right), Math.round(c.right), document.scrollingElement.scrollWidth, innerWidth]}''')
    if r[0] > r[1] + 1 or r[2] > r[3] + 1 or r[4] > r[5]: bad.append(f'{where}: Basic overflows (tab row, More, page): {r}')
    await pg.evaluate("document.querySelector('#tg-adv').click()"); await pg.wait_for_timeout(150)  # on a phone the sheet is open over the bar: its own check is basicui_ok
    row = await pg.evaluate("[...document.querySelectorAll('#tabs .tab')].map(b => b.id.slice(4))")
    if len(row) != 8 or await pg.evaluate('window.__nav.level()') != 'advanced': bad.append(f'{where}: the Advanced switch shows the tabs {row}')
# On a phone the level menu is a sheet over most of the screen: it clears the bottom bar, a swipe that reaches its end
# does not scroll the page hidden behind it (the page looked stuck), and its × closes it.
async def level_menu_ok(pg, where, bad):
    await pg.evaluate("document.getElementById('lvl-btn').scrollIntoView({block: 'center'})")
    await pg.click('#lvl-btn'); await pg.wait_for_timeout(200)
    await pg.click('.lvl[data-i="3"]'); await pg.wait_for_timeout(400)
    r = await pg.evaluate('''() => {const m = document.getElementById('lvlmenu'), s = getComputedStyle,
        x = document.getElementById('lvl-x').getBoundingClientRect();
        return {open: !m.hidden, bot: m.getBoundingClientRect().bottom, bar: document.querySelector('.bottombar').getBoundingClientRect().top,
          x: x.width > 0, contain: ['.lvlmenu', '.lvl-list', '.brief'].every(q => s(document.querySelector(q)).overscrollBehaviorY === 'contain')}}''')
    if not r['open']: bad.append(f'{where}: the level menu closed when a level was picked')
    if r['bot'] > r['bar'] + 1: bad.append(f'{where}: the level menu runs under the bottom bar: {r}')
    if not r['x'] or not r['contain']: bad.append(f'{where}: the level menu has no close button or lets swipes scroll the page: {r}')
    await pg.click('#lvl-x'); await pg.wait_for_timeout(150)
    if not await pg.evaluate("document.getElementById('lvlmenu').hidden"): bad.append(f'{where}: the level menu × does not close it')
# Idle, the page changes nothing: rewriting the same status and metrics several times a second made iPhone lay the page
# out again each time, the page height moved by 1 px back and forth, and at the bottom of the page that moved the scroll
# position under the finger so it could not scroll up (after a floor switch, the level button being last on the page).
async def idle_quiet(pg, where, bad):
    await pg.evaluate("window.__nav.switchLevel(4)"); await pg.wait_for_timeout(400)
    n = await pg.evaluate('''() => new Promise(res => { const out = []; const mo = new MutationObserver(ms => ms.forEach(m => out.push((m.target.id || m.target.parentElement && m.target.parentElement.id || '?') + ':' + m.type)));
        mo.observe(document.body, {subtree: true, childList: true, characterData: true, attributes: true}); setTimeout(() => { mo.disconnect(); res(out); }, 1000); })''')
    if n: bad.append(f'{where}: idle, the page still rewrites itself ({len(n)} changes in 1 s, e.g. {sorted(set(n))[:6]})')
# The 3D view's controls (docs/specs/3d-view.md s14 r1): at 375, 760 and 1440 px, light and dark, the 2D | 3D switch,
# the camera segment, the key, the note and the degrade chip are each fully on screen (inside the page's width, inside
# the map's frame when they sit in it, nothing on top of their corners) and no two of them overlap.
V3PARTS = {'switch': '#mv-dim', 'camera': '#v3-cam', 'key': '#legend', 'note': '#v3-note', 'chip': '#v3-chip'}
V3BOX = r'''(sels) => { const out = {}, W = innerWidth;
  for (const [k, q] of Object.entries(sels)) { const e = document.querySelector(q); if (!e) { out[k] = null; continue; }
    e.scrollIntoView({block: 'nearest'}); const r = e.getBoundingClientRect(), fr = e.closest('.mapwrap'), f = fr && fr.getBoundingClientRect();
    const d = 2 + 0.3 * (parseFloat(getComputedStyle(e).borderRadius) || 0);  // inside a rounded corner
    const pts = [[r.left + d, r.top + d], [r.right - d, r.top + d], [r.left + d, r.bottom - d], [r.right - d, r.bottom - d], [(r.left + r.right) / 2, (r.top + r.bottom) / 2]];
    const covered = pts.map(([x, y]) => document.elementFromPoint(x, y)).filter(h => !h || !(e === h || e.contains(h))).map(h => h ? h.id || h.className : 'nothing');
    out[k] = {box: [r.left, r.top + scrollY, r.right, r.bottom + scrollY].map(Math.round), shown: !e.hidden && r.width > 0 && r.height > 0,
      inPage: r.left >= -0.5 && r.right <= W + 0.5, inFrame: !f || (r.left >= f.left - 0.5 && r.right <= f.right + 0.5 && r.top >= f.top - 0.5 && r.bottom <= f.bottom + 0.5), covered}; }
  return out; }'''
async def view3d_ok(b, bad):
    for w, h in ((375, 812), (760, 900), (1440, 900)):
        for scheme in ('light', 'dark'):
            where = f'3D at {w} px, {scheme}'
            ctx = await b.new_context(viewport={'width': w, 'height': h}, color_scheme=scheme, has_touch=w < 700, is_mobile=w < 700)
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(page_url('#l=L5&seed=7&view=3d&cam=chase')); await pg.wait_for_timeout(700)
            if await pg.evaluate('window.__v3.state().mode') != '3d': bad.append(f'{where}: a view=3d link did not open the 3D view'); await ctx.close(); continue
            await pg.evaluate('window.__v3.fix(0.75, 30)')
            await pg.click('#mv-key'); await pg.wait_for_timeout(250)
            r = await pg.evaluate(V3BOX, V3PARTS)
            for k, v in r.items():
                if not v or not v['shown'] or not v['inPage'] or not v['inFrame'] or v['covered']: bad.append(f'{where}: the {k} is not fully visible: {v}')
            ks = [k for k in r if r[k]]
            for i, a in enumerate(ks):
                for c in ks[i + 1:]:
                    p, q = r[a]['box'], r[c]['box']
                    if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]: bad.append(f'{where}: the {a} {p} and the {c} {q} overlap')
            bad += [f'{where}: {e}' for e in errs]
            await ctx.close()
    print('3D view checked at 375, 760 and 1440 px')
# think-first s6, s8: the hint fits two lines at 375 px and one at 1440 px; in Basic with no lesson open the four health lights
# are hidden at 760 px and below and shown above; Advanced and an open lesson show them at every width
async def health_ok(b, bad):
    for w, h in ((375, 812), (760, 900), (1440, 900)):
        pg = await b.new_page(viewport={'width': w, 'height': h}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(page_url()); await pg.wait_for_timeout(600)
        vis = "(() => { const e = document.querySelector('#health'); return getComputedStyle(e).display !== 'none' })()"
        lines = await pg.evaluate("(() => { const h = document.querySelector('#firstrun'), s = h.querySelector('.fr-line'), r = document.createRange(); r.selectNodeContents(s); return new Set([...r.getClientRects()].map(x => Math.round(x.top))).size })()")
        if lines > (3 if w < 1000 else 2): bad.append(f'{w}px: the first-run hint line takes {lines} lines')
        hb = await pg.evaluate("(() => { const b = document.querySelector('#firstrun button'); return [b.id, b.getBoundingClientRect().height] })()")
        if hb[0] != 'firstrun-start' or (w == 375 and hb[1] < 44): bad.append(f'{w}px: the hint\'s first button is {hb} (want firstrun-start, 44 px tall at 375)')
        want_basic = w > 760
        if await pg.evaluate(vis) != want_basic: bad.append(f'{w}px Basic, no lesson: health lights shown={not want_basic}, expected {want_basic}')
        await pg.evaluate("document.querySelector('.layout').classList.add('lesson-open')")
        if not await pg.evaluate(vis): bad.append(f'{w}px Basic with a lesson open: health lights hidden')
        await pg.evaluate("document.querySelector('.layout').classList.remove('lesson-open')")
        await pg.evaluate("document.querySelector('#tg-adv').click()"); await pg.wait_for_timeout(200)
        if not await pg.evaluate(vis): bad.append(f'{w}px Advanced: health lights hidden')
        bad += [f'{w}px: {e}' for e in errs]
        await pg.close()
    print('health lights checked at 375, 760 and 1440 px')
# think-first s9 r6, s10, s12 r2, s13 r1, s14 r1: Basic at 375, 760 and 1440 px, light and dark. No lesson open, the speed menu shows; the recording row, Pause on contact and the event log are hidden; Full simulator sits in the app bar, on screen and
# uncovered; the map tools are Select, Goal, Goal with heading and Edit map (on a phone nothing else, no fold button);
# the Edit map menu opens inside the viewport and does not cover Run; Localize offers four estimators.
async def basicui_ok(b, bad):
    for w, h in ((375, 812), (760, 900), (1440, 900)):
        for scheme in ('light', 'dark'):
            where = f'{w}px {scheme}'
            ctx = await b.new_context(viewport={'width': w, 'height': h}, color_scheme=scheme, has_touch=w < 700, is_mobile=w < 700)
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(page_url()); await pg.wait_for_timeout(600)
            vis = "(q) => { const e = document.querySelector(q); return !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0 }"
            hidden = [q for q in ('#scrub', '#pausec', '.tele-log') if await pg.evaluate(vis, q)]
            if hidden: bad.append(f'{where}: Basic with no lesson still shows {hidden}')
            # s13 r1 (C29): the speed menu shows, keeps its options, and Run stays on the bar, on one line, inside the viewport
            r = await pg.evaluate("""() => { const s = document.querySelector('#speed'), run = document.querySelector('#run'), sr = s.getBoundingClientRect(), rr = run.getBoundingClientRect(), tb = run.closest('.transport').getBoundingClientRect();
                return {shown: getComputedStyle(s).display !== 'none' && s.getClientRects().length > 0, opts: s.options.length, inView: sr.left >= 0 && sr.right <= innerWidth && rr.left >= 0 && rr.right <= innerWidth,
                  sameRow: Math.abs((sr.top + sr.bottom) / 2 - (rr.top + rr.bottom) / 2) < rr.height, runIn: tb.width === 0 || (rr.top >= tb.top - 1 && rr.bottom <= tb.bottom + 1)} }""")
            if not (r['shown'] and r['opts'] >= 3 and r['inView'] and r['sameRow'] and r['runIn']): bad.append(f'{where}: Basic speed menu / Run on the transport bar: {r}')
            r = await pg.evaluate("""() => { const e = document.querySelector('#tg-adv'), r = e.getBoundingClientRect(), t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
                return [e.textContent, r.width > 0 && r.left >= 0 && r.right <= innerWidth, e === t || e.contains(t), !!e.closest('#appbar')] }""")
            if r != ['Full simulator', True, True, True]: bad.append(f'{where}: Full simulator in the app bar: {r}')
            shown = await pg.evaluate("[...document.querySelectorAll('#maptools button')].filter(b => getComputedStyle(b).display !== 'none' && b.getClientRects().length).map(b => b.getAttribute('aria-label'))")
            if shown != ['Select', 'Goal', 'Goal with heading', 'Edit map']: bad.append(f'{where}: the map tools show {shown}')
            await pg.click('#mt-edit'); await pg.wait_for_timeout(150)
            r = await pg.evaluate("""() => { const m = document.querySelector('#mt-menu').getBoundingClientRect(), run = document.querySelector('#run').getBoundingClientRect();
                return {inView: m.left >= 0 && m.right <= innerWidth && m.top >= 0 && m.bottom <= innerHeight, h: m.height, coversRun: m.left < run.right && run.left < m.right && m.top < run.bottom && run.top < m.bottom,
                  hit: document.elementFromPoint(m.left + m.width / 2, m.bottom - 20) && document.elementFromPoint(m.left + m.width / 2, m.bottom - 20).closest('#mt-menu') !== null} }""")
            if not r['inView'] or r['coversRun'] or not r['hit']: bad.append(f'{where}: the Edit map menu overflows, covers Run or sits under something: {r}')
            await pg.keyboard.press('Escape')
            await pg.click('#tab-loc'); await pg.wait_for_timeout(100)
            est = await pg.evaluate("[...document.querySelectorAll('#pane .seg[data-k=\"loc\"] button')].map(b => b.textContent)")
            if est != ['Ground truth', 'Dead reckoning', 'EKF', 'Particle filter']: bad.append(f'{where}: Basic estimators {est}')
            bad += [f'{where}: {e}' for e in errs]
            await ctx.close()
    print('Basic first screen checked at 375, 760 and 1440 px, light and dark')
# A lesson Look (think-first s22 r18, r20, r30) at 375, 760 and 1440 px: a map Look and a plots Look, each pressed once. The ring
# is drawn only if at least half of the area is in the viewport less the pinned bars (on the stacked layout; on the desktop grid
# it always is), the label keeps off the map, Run/Step/Reset, the plot and the other areas' boxes, and the Look itself never scrolls.
LOOK_AREAS = {'map': ['.mapwrap'], 'status': ['#status', '#health'], 'plots': ['#dock'], 'layers': ['#mv-layers', '#mv-key'], 'log': ['.tele-log'], 'metrics': ['.tele-met']}
LOOK_JS = """([own, areas]) => {
  const R = e => { const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, ok = e => e && e.getBoundingClientRect().width > 0;
  const tr = document.querySelector('#transport'), bb = document.querySelector('.bottombar');
  const top = tr && getComputedStyle(tr).position === 'sticky' ? Math.ceil(tr.getBoundingClientRect().height) : 0, bot = bb && getComputedStyle(bb).display !== 'none' ? bb.offsetHeight : 0;
  const els = areas[own].map(s => document.querySelector(s)).filter(ok);
  let all = 0, seen = 0;
  for (const e of els) { const r = e.getBoundingClientRect(); all += r.width * r.height;
    seen += Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight - bot) - Math.max(r.top, top)); }
  const others = [];
  for (const [k, l] of Object.entries(areas)) { if (k === own) continue; for (const s of l) { const e = document.querySelector(s); if (ok(e) && !els.some(o => e.contains(o) || o.contains(e))) others.push([k, R(e)]); } }
  for (const s of ['.mapwrap', '#timeline .controls', '#plot']) { const e = document.querySelector(s); if (ok(e)) others.push([s, R(e)]); }
  const lb = document.querySelector('.look-label'), ov = document.querySelector('.look-ov'), ln = document.querySelector('.look-line');
  return {share: all ? seen / all : 0, others, ring: !!ov, label: lb && lb.style.display !== 'none' ? R(lb) : null, boxes: ov ? [...ov.querySelectorAll('rect.sm-out2')].map(e => ({x: +e.getAttribute('x'), y: +e.getAttribute('y'), w: +e.getAttribute('width'), h: +e.getAttribute('height')})) : [],
    line: ln ? ln.textContent : null, sy: scrollY, vw: innerWidth, vh: innerHeight};
}"""
async def look_ok(b, bad):
    hit = lambda a, c: a['x'] < c['x'] + c['w'] + 1 and a['x'] + a['w'] + 1 > c['x'] and a['y'] < c['y'] + c['h'] + 1 and a['y'] + a['h'] + 1 > c['y']
    for w, h in [(375, 812), (760, 900), (1440, 900)]:
        for lesson, key, area in [(2, 'intro:1:0', 'map'), (4, 'intro:3:0', 'plots')]:
            where = f'{w}px Look {key}'
            ctx = await b.new_context(viewport={'width': w, 'height': h}); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(page_url(f'#lesson=intro:{lesson}')); await pg.wait_for_timeout(800)
            if await pg.evaluate("!!document.querySelector('.look-ov, .look-line')"): bad.append(f'{where}: a Look before any press')
            await pg.locator(f'.predict[data-pk="{key}"] .pred-opt').nth(0).click()
            if await pg.evaluate("!!document.querySelector('.look-ov')"): bad.append(f'{where}: a Look after the pick')
            await pg.click(f'#learnview button[data-try="{key}"]'); await pg.wait_for_timeout(1800)
            r = await pg.evaluate(LOOK_JS, [area, LOOK_AREAS])
            want = w >= 961 or r['share'] >= 0.5
            if 0.4 < r['share'] < 0.6 and w < 961: want = r['ring']  # too close to the line to judge
            if r['ring'] != want: bad.append(f'{where}: ring {r["ring"]}, but {r["share"]:.2f} of the area is in view')
            if not r['line'] or 'Show again' not in r['line']: bad.append(f'{where}: no line in the card: {r["line"]}')
            if not r['ring'] and area == 'plots' and 'in the telemetry dock under the map' not in (r['line'] or ''): bad.append(f'{where}: no ring and the line does not say where: {r["line"]}')
            if r['ring']:
                if r['label']:
                    for nm, o in r['others']:
                        if hit(r['label'], o): bad.append(f'{where}: the label covers {nm}')
                    if any(hit(r['label'], x) for x in r['boxes']): bad.append(f'{where}: the label covers its own ring')
                    if r['label']['x'] < 0 or r['label']['x'] + r['label']['w'] > r['vw'] or r['label']['y'] < 0 or r['label']['y'] + r['label']['h'] > r['vh']: bad.append(f'{where}: the label is off screen {r["label"]}')
                elif w >= 961: bad.append(f'{where}: no label on the desktop layout')
                await pg.wait_for_timeout(700)
                r2 = await pg.evaluate(LOOK_JS, [area, LOOK_AREAS])
                if r2['sy'] != r['sy']: bad.append(f'{where}: the Look scrolled the page {r["sy"]} -> {r2["sy"]}')
            bad += [f'{where}: {e}' for e in errs]; await ctx.close()
    print('Look checked at 375, 760 and 1440 px')
async def main():
    async with async_playwright() as p:
        b = await launch(p, args=['--enable-unsafe-swiftshader'])  # WebGL for the 3D view's check (SwiftShader in headless Chromium)
        bad = []
        for name, (w, h) in {'desktop': (1440, 900), 'narrow desktop': (1024, 768), 'phone': (390, 844)}.items():
            pg = await b.new_page(viewport={'width': w, 'height': h}); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append('C:' + m.text) if m.type == 'error' and 'ERR_' not in m.text else None)
            await pg.goto(page_url()); await pg.wait_for_timeout(600)
            if name == 'phone':
                await pg.click('#sheetbtn'); await pg.wait_for_timeout(200)
                await basic_ok(pg, name + ' Basic', bad)
                await tabs_ok(pg, name, bad)
                await pg.click('#sheetbtn'); await pg.wait_for_timeout(200)  # the sheet closed again
                await level_menu_ok(pg, name, bad)
                await idle_quiet(pg, name, bad)
            else:
                await basic_ok(pg, name + ' Basic', bad)
                for lvl in range(await pg.evaluate('window.__nav.LEVELS.length')):
                    await pg.evaluate(f'window.__nav.switchLevel({lvl})'); await pg.wait_for_timeout(150)
                    await tabs_ok(pg, f'{name} L{lvl + 1}', bad)
                    await pg.evaluate('window.__nav.advance(40)')
                await pg.click('#tab-ctl'); await pg.click('#an-open'); await pg.wait_for_timeout(300)
                if await pg.evaluate("[...document.querySelectorAll('#tabs .tab')].map(b => b.id.slice(4)).join()") != 'ctl,veh,more': bad.append(f'{name}: Analyze does not show Control and Vehicle')
                await pg.click('#an-back'); await pg.wait_for_timeout(200)
                if await pg.evaluate('window.__an.AN.mode') != 'sim': bad.append(f'{name}: Back to the simulator does not leave Analyze')
                await pg.click('#tab-learn'); await pg.wait_for_timeout(300)
                await pg.click('#mode-sim'); await pg.wait_for_timeout(200)
            bad += [f'{name}: {e}' for e in errs]
            print(name, 'checked')
            await pg.close()
        await view3d_ok(b, bad)
        await health_ok(b, bad)
        await basicui_ok(b, bad)
        await look_ok(b, bad)
        print('ERRORS', bad); await b.close()
        return bad
sys.exit(1 if asyncio.run(main()) else 0)
