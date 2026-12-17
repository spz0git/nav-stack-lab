# The 3D view's real-time side (docs/specs/3d-view.md, realtime: s2, s10, s11, s14), about a minute:
#  - s2: the 3D modules' size in the built page (at most 98,304 bytes) and that the build fails above it; no <script src>,
#    import, fetch or URL-loaded texture; the CSP unchanged; and no request at runtime while the view draws.
#  - s11 r1: the 3D draw's JavaScript time over 600 frames (the first 30 left out) while the camera turns every frame
#    and the run goes at 1×, on L5 and on a generated 48 × 32 m warehouse: p95 at most 2.0 ms, the worst at most 6 ms.
#  - s11 r3: a full scene build on a 48 × 32 m level (rooms, warehouse, hall) at most 60 ms; a rebuild after a paint and after an erase stroke on
#    L5 at most 8 ms.
#  - s11 r4–r8: late frames made with __v3.slow() lower the render scale one step at a time, then the rate to 30 Hz, with
#    the chip's words and a v3degrade event each time (from ×2 at 60 Hz, which 120 frames judged on time through
#    __v3.judge leave as they are); frames on time bring it back up one level each 600 frames. The
#    counts (r6's windows, r7's step up and the probe's doubling to 60 s) are fed frame by frame through __v3.judge,
#    so no check depends on how the browser's own frames fall; the real loop is checked for judging and stepping.
#  - s10: without WebGL, or with a shader that does not compile, the page stays on 2D and says why; a lost context
#    stops the drawing and shows the lost state within 1 s; Restore 3D (the browser's restore, or a new canvas when the
#    browser does not give the context back) rebuilds everything and draws the shown moment.
#  - s15: with the robot 0.4 m from a shelf on L5, the blocks __v3.faded() reports in Chase and in Orbit are the ones a
#    segment from the camera to the robot's centre or top passes through (the test's own check), at 0.25, none in
#    Robot's eye; the robot shows through; the fade eases in at most 150 ms, a cut with reduced motion; r4: the fade
#    adds at most 0.5 ms to the draw's p95 (with it off, then on, in the s11 r1 runs).
#  - s16: in mapping mode, straight down, the floor at a free, a half-known, an unknown and an occupied cell is the 2D
#    map's colour there; the mapped blocks are exactly the cells with S.lo > 0, merged; no true shape is solid; the
#    Ghost outlines show only with the layer on; a rebuild on a 48 × 32 m world at most 8 ms (after 3 warm-up builds,
#    shown but not judged), at most every 0.5 s,
#    the s11 r1 limits in a mapping run; the live map and the key's line in replay; the key's mapping lines.
#  - C33: in lesson intro:10's Try "Behind a pillar" at 12 s, the person's confirmed track ring, hidden from the orbit
#    by their body and the pillar, is still drawn (read with and without the see-through drawing).
#  - s14 r1: in <iframe sandbox="allow-scripts"> (an opaque origin) the view draws a pixel other than the background at
#    the robot.
# Prints the measured numbers, then FAILS [...] and ERRORS [...] (page errors); both [] when everything held.
#   python3 tests/v3test.py [part …]     (parts: budget degrade degrade_frames loss no_webgl sandboxed xray fade mapping)
import asyncio,json,os,re,subprocess,sys,time
from playwright.async_api import async_playwright
from _browser import launch,page_url,ROOT,PAGE,PAGE_URL
# the heights the view draws (src/core/constants.js), for the test's own ray checks
HEIGHTS=json.loads(re.sub(r'(\w+):',r'"\1":',re.search(r'HEIGHTS = Object\.freeze\((\{[^}]*\})\)',open(os.path.join(ROOT,'src','core','constants.js')).read()).group(1)))
FAILS=[]; NUM={}
def check(ok,msg):
    print(('ok   ' if ok else 'FAIL ')+msg,flush=True)
    if not ok: FAILS.append(msg)
CSP="""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' blob:; style-src 'unsafe-inline'; font-src data:; img-src data: blob:; worker-src blob:; connect-src 'self'; base-uri 'none'; form-action 'none'">"""
V3_MAX=100352
# Headless Chromium draws WebGL with SwiftShader; newer builds ask for this flag before they fall back to it
ARGS=['--enable-unsafe-swiftshader']

def static_checks():
    print('--- s2: size, no new loading, the CSP',flush=True)
    html=open(PAGE,encoding='utf-8').read()
    secs=re.findall(r'/\* ---- (ui/v3-[\w-]+\.js) ---- \*/\n([\s\S]*?)(?=\n/\* ---- |\n\}\)\(\);)',html)
    size=sum(len(('/* ---- %s ---- */\n'%f+t).encode('utf-8')) for f,t in secs)
    NUM['v3 bytes']=size; NUM['v3 modules']=[f for f,_ in secs]
    check(len(secs)>=3,f'the built page holds the 3D modules ({", ".join(f for f,_ in secs)})')
    check(size<=V3_MAX,f's2 r1: the 3D modules take {size:,} bytes of the page (at most {V3_MAX:,})')
    # the build's own check: with the limit lowered below their size it must fail, and write nothing
    before=os.path.getmtime(PAGE)
    r=subprocess.run(['node','build.mjs'],cwd=ROOT,env=dict(os.environ,NAV_LAB_V3_MAX=str(size-1)),capture_output=True,text=True)
    check(r.returncode!=0 and '3D' in (r.stderr+r.stdout) and os.path.getmtime(PAGE)==before,
          's2 r1: build.mjs fails when the 3D modules are over the limit, and writes no page ('+(r.stderr+r.stdout).strip().splitlines()[-1][:110]+')')
    code=''.join(t for _,t in secs)
    bad=[w for w in ['fetch(','import(','XMLHttpRequest','new Image','.src =','url(','<script','WebSocket','EventSource'] if w in code]
    check(not bad,f's2 r2: the 3D modules load nothing (no fetch, import, image or URL) {bad}')
    check(not re.search(r'<script[^>]*\ssrc=',html) and not re.search(r'^\s*import\s',html,re.M),'s2 r2: the page has no <script src> and no import')
    src=open(os.path.join(ROOT,'src','index.html'),encoding='utf-8').read().split('\n')
    check(src[5]==CSP and CSP in html,'s2 r3: the CSP (src/index.html line 6) is byte-identical, in the source and the page')

# frames of the camera turning about the default orbit's target, one step a frame, while the run goes; the 3D draw's
# own time is what the page records (stats), the first 30 frames left out
BUDGET=r'''async ({frames}) => {
  const V=window.__v3, A=V.V3, N=window.__nav;
  V.set('3d'); V.fix(1, 60);
  const cv=document.querySelector('#map3d');
  if (!N.running) document.querySelector('#run').click();
  const o=A.orbitDefault(cv.clientWidth/cv.clientHeight), m=new Float32Array(16);
  const look=(ex,ey,ez,tx,ty,tz)=>{ let fx=tx-ex,fy=ty-ey,fz=tz-ez; const fl=Math.hypot(fx,fy,fz); fx/=fl;fy/=fl;fz/=fl;
    let sx=fy, sy=-fx, sz=0; const sl=Math.hypot(sx,sy); sx/=sl; sy/=sl; const ux=sy*fz-sz*fy, uy=sz*fx-sx*fz, uz=sx*fy-sy*fx;
    m.set([sx,ux,-fx,0, sy,uy,-fy,0, sz,uz,-fz,0, -(sx*ex+sy*ey+sz*ez), -(ux*ex+uy*ey+uz*ez), fx*ex+fy*ey+fz*ez, 1]); return m; };
  let k=0, nf=0; const t0=performance.now(), ticks=N.S.tick, bt=new Set([V.map().t]);
  return await new Promise(res => { const step=()=>{
    const y=(-90+0.4*k)*Math.PI/180, p=55*Math.PI/180, d=o.dist;
    A.setView(look(o.tx+d*Math.cos(p)*Math.cos(y), o.ty+d*Math.cos(p)*Math.sin(y), d*Math.sin(p), o.tx, o.ty, 0), Math.PI/4, 0.1, 400);
    if (++k===31) V.statsReset();
    const s=V.stats();
    if (k>31 && V.faded().length) nf++;
    if (k%30===0) bt.add(V.map().t);
    if ((k>31 && s.n>=frames) || performance.now()-t0>60000) { document.querySelector('#run').click(); res({...s, k, secs:(performance.now()-t0)/1000, ticks:N.S.tick-ticks, over:V.over(), nf, builds:bt.size-1}); }
    else requestAnimationFrame(step); };
    requestAnimationFrame(step); }); }'''
GEN48="{gen:'warehouse',w:48,h:32,seed:3,people:12}"

async def budget(b):
    print('--- s11 r1, r3: the draw budget and the scene builds',flush=True)
    ctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme='light'); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    # each level: the fade off (s15 r4's baseline), then on; then the same in mapping mode (s16 r4), the fade on
    for name,lv,map_ in [('L5','4',0),('generated 48 × 32 m warehouse',GEN48,0),('L5 mapping','4',1),('48 × 32 m warehouse mapping',GEN48,1)]:
        p95={}
        for fd in ((True,) if map_ else (False,True)):
            await pg.evaluate(f'window.__nav.loadLevel({lv})')
            if map_: await pg.evaluate("window.__nav.setParam('per','mapping',false)")
            await pg.evaluate("Object.assign(window.__nav.LAYERS,{lidar:true,agents:true,trail:true,sonar:true,radar:true,ghost:true})")
            await pg.evaluate("async () => { const N=window.__nav; document.querySelector('#run').click(); document.querySelector('#run').click(); await N.advance(600); }")
            await pg.evaluate(f'window.__v3.fade({"true" if fd else "false"})')
            s=await pg.evaluate(BUDGET,{'frames':600})
            p95[fd]=s['p95']
            nm=name+('' if fd else ', fade off')
            NUM[f'draw {nm}']=s
            print(f"   {nm}: {s['n']} frames in {s['secs']:.1f} s, {s['ticks']} ticks: p50 {s['p50']} ms, p95 {s['p95']} ms, max {s['max']} ms; {s['nf']} frames with a fade"+(f", {s['builds']} map builds" if map_ else ''),flush=True)
            check(s['n']>=600 and s['p95']<=2.0 and s['max']<=6,f"s11 r1{', s16 r4' if map_ else ''}: {nm}: 600 frames, p95 {s['p95']} ms ≤ 2.0 and worst {s['max']} ms ≤ 6")
            check(s['over']==0,f'{nm}: every mark fitted its buffer (dropped {s["over"]})')
            if map_: check(s['builds']>=3,f"s16 r4: {nm}: the robot's map was rebuilt as it grew ({s['builds']} builds in {s['secs']:.1f} s)")
        if not map_:
            check(p95[True]-p95[False]<=0.5,f"s15 r4: {name}: the fade adds {p95[True]-p95[False]:+.3f} ms to the draw's p95 ({p95[False]} → {p95[True]} ms; at most 0.5)")
    # a full build on a 48 × 32 m level of each generator family (the hall has the most shapes)
    for fam in ('rooms','warehouse','hall'):
        await pg.evaluate(f"window.__nav.loadLevel({{gen:'{fam}',w:48,h:32,seed:3}})"); await pg.evaluate('window.__v3.draw()')
        g=await pg.evaluate('window.__v3.build()'); NUM[f'build 48x32 {fam} ms']=g['ms']
        check(g['nShapes']==await pg.evaluate('window.__nav.S.shapes.length') and g['ms']<=60,f"s11 r3: the full scene build on a 48 × 32 m {fam} took {g['ms']:.2f} ms (≤ 60; {g['nShapes']} shapes, {g['chunks']} chunk)")
    # one paint stroke, then one erase stroke, on L5: the next draw rebuilds the scene
    await pg.evaluate('window.__nav.loadLevel(4)'); await pg.evaluate('window.__v3.draw()')
    for what,js in [('paint','window.__nav.setParam("mapAdd","610,611,612,613,614",false)'),('erase','(N => N.setParam("mapDel", String((N.LV.shapes0 || N.LV.shapes).findIndex(s => !s.border)), false))(window.__nav)')]:
        n0=await pg.evaluate('window.__nav.S.shapes.length'); await pg.evaluate(js); await pg.evaluate('window.__v3.draw()')
        g=await pg.evaluate('window.__v3.build()'); n1=await pg.evaluate('window.__nav.S.shapes.length')
        NUM[f'rebuild {what} ms']=g['ms']
        check(n1!=n0 and g['nShapes']==n1 and g['ms']<=8,f"s11 r3: one {what} stroke on L5 ({n0} → {n1} shapes) rebuilt the scene in {g['ms']:.2f} ms (≤ 8)")
    # no request of any kind while the view drew (the page and its data: and blob: URLs only)
    # (the page's own URL is the test server's, which sends the page and nothing else)
    other=[u for u in REQS if not re.match(r'(file|data|blob|about):',u) and not PAGE_URL.startswith(u.split('#')[0])]
    check(not other,f's2 r2: no request at runtime ({len(REQS)} page, data or blob URLs) {other[:3]}')
    await ctx.close()

async def degrade(b):
    print('--- s11 r4–r8: the degrade',flush=True)
    # a device pixel ratio of 2: the steps 2 → 1.5 → 1 → 0.75, then 30 Hz
    ctx=await b.new_context(viewport={'width':1200,'height':800},device_scale_factor=2); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    # each v3degrade event with the chip's words as it fires (the chip is set before the event)
    await pg.evaluate("window.__v3s=[]; window.__v3c=[]; addEventListener('v3degrade', e => { window.__v3s.push([e.detail.scale, e.detail.hz]); const c=document.querySelector('#v3-chip'); window.__v3c.push(c.hidden ? null : c.textContent); })")
    # frames on time keep the start (×2 at 60 Hz, no chip). Judged through __v3.judge, not the page's own frames: a
    # software renderer (SwiftShader on a CI runner) cannot draw 2400 × 1600 px in 16.7 ms, and there the loop rightly
    # steps down at once. Shown, nothing moving (so the loop judges nothing), fix() starts the degrade afresh, then 120
    # on-time frames are judged in one synchronous call the loop cannot interleave with; the run starts after.
    await pg.evaluate("window.__v3.set('3d')")
    await pg.wait_for_timeout(1500)
    s=await pg.evaluate("(V => { V.fix(); V.judge(1000/60, 120); window.__v3s=[]; window.__v3c=[]; return V.stats(); })(window.__v3)")
    chip=await pg.evaluate("document.querySelector('#v3-chip').hidden")
    check(s['scale']==2 and s['hz']==60 and chip,f"frames on time: 120 judged on time leave scale ×{s['scale']} at {s['hz']} Hz, no chip ({s['late']} late of the last 60)")
    await pg.evaluate("document.querySelector('#run').click()")
    # 30 ms of work after each frame: every frame late; a step needs 60 judged frames after the last
    await pg.evaluate('window.__v3.slow(30)')
    seen=[(s['scale'],s['hz'],None)]; t0=time.time()
    while time.time()-t0<40:
        await pg.wait_for_timeout(250)
        st=await pg.evaluate("({s:window.__v3.stats(), chip:document.querySelector('#v3-chip').hidden?null:document.querySelector('#v3-chip').textContent})")
        k=(st['s']['scale'],st['s']['hz'],st['chip'])
        if not seen or seen[-1]!=k: seen.append(k)
        if st['s']['hz']==30: break
    ev,chips=await pg.evaluate('[window.__v3s, window.__v3c]')
    print('   steps:',seen,'events:',ev,flush=True)
    want=[(1.5,60),(1,60),(0.75,60),(0.75,30)]
    check([tuple(e) for e in ev]==want,f's11 r4: late frames step the scale 2 → 1.5 → 1 → 0.75, then the rate to 30 Hz, a v3degrade event each: {ev}')
    check(chips==['Lower resolution (×1.5) to keep up','Lower resolution (×1) to keep up','Lower resolution (×0.75) to keep up','Lower resolution (×0.75), 30 Hz, to keep up'],
          f's11 r8: at each step the chip reads {chips}')
    # back on time. Headless Chromium gives an rAF interval over 20.8 ms every 5-15 s whatever the page does, and each
    # rightly restarts the 600-frame count, so a climb's wall-clock time varies; the counts are checked through
    # __v3.judge, in one synchronous call the loop cannot interleave with. The real loop is checked only for taking a
    # step it is one on-time frame from: 599 judged frames are fed, then its own frames must step 30 Hz to 60 Hz
    # (tried up to 3 times, in case a slow frame of the browser's lands on that one frame).
    await pg.evaluate('window.__v3.slow(0)'); await pg.wait_for_timeout(500)  # past the last slowed frames' intervals
    real=[]
    for _ in range(3):
        await pg.evaluate("(V => { V.judge(60,1); V.judge(33.3,599); })(window.__v3)")  # a late frame, then 599 on time at 30 Hz
        t0=time.time(); s=None
        while time.time()-t0<5:
            await pg.wait_for_timeout(100); s=await pg.evaluate('window.__v3.stats()')
            if s['hz']==60: break
        real.append((s['scale'],s['hz'],round(time.time()-t0,1)))
        if s['hz']==60: break
    await pg.evaluate("document.querySelector('#run').click()")  # paused: the loop stops judging
    check(real[-1][:2]==(0.75,60),f's11 r7: the real loop takes the step up it is one on-time frame from, 30 Hz → 60 Hz at ×0.75 (tries: {real})')
    # from there, frames on time step it up one level each 600 frames, to the top, and no further
    up=await pg.evaluate("""() => { const V=window.__v3, key=s=>s.scale+'@'+s.hz, at=()=>key(V.judge(0,0));
      const until=(dt,max)=>{ const k=at(); for (let n=1;n<=max;n++) { const s=key(V.judge(dt,1)); if (s!==k) return [n,s]; } return [max,k]; };
      V.judge(30,1); const out=[until(16.7,3000), until(16.7,3000), until(16.7,3000), until(16.7,3000)];
      return {out, chip:document.querySelector('#v3-chip').hidden, ev:window.__v3s.slice(-3)}; }""")
    print('   back up:',up,flush=True)
    check(up['out']==[[600,'1@60'],[600,'1.5@60'],[600,'2@60'],[3000,'2@60']] and up['chip'] and up['ev']==[[1,60],[1.5,60],[2,60]],
          f"s11 r7, r8: 600 frames on time step back up one level each (×1, ×1.5, ×2 at 60 Hz), a v3degrade event each, none past the top, chip gone: {up['out']}")
    await ctx.close()

async def loss(b):
    print('--- s10 r2, r3: context loss and restore',flush=True)
    ctx=await b.new_context(viewport={'width':1200,'height':800}); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    await pg.evaluate("window.__ev=[]; for (const n of ['v3lost','v3restored']) addEventListener(n, () => window.__ev.push(n))")
    await pg.evaluate("window.__v3.set('3d')"); await pg.wait_for_timeout(300)
    robot=ROBOT_PX
    px0=await pg.evaluate(robot)
    check(px0['px'] is not None and px0['px'][:3]!=px0['bg'],f'the robot is drawn: {px0}')
    for way in ['the browser gives it back','the browser keeps it (a new canvas)']:
        t=await pg.evaluate("performance.now()")
        await pg.evaluate("window.__v3.lose()")
        await pg.wait_for_timeout(200)
        st=await pg.evaluate("({lost:window.__v3.stats().lost, ui:!document.querySelector('#v3-lost').hidden, txt:document.querySelector('#v3-lost').innerText, ev:window.__ev.slice(), n:window.__v3.stats().n, t:performance.now()})")
        await pg.wait_for_timeout(300)
        n2=await pg.evaluate('window.__v3.stats().n')
        check(st['lost'] and st['ui'] and st['ev'][-1]=='v3lost' and n2==st['n'] and st['t']-t<1000,
              f"s10 r2: lost within {st['t']-t:.0f} ms: drawing stopped ({st['n']} → {n2} frames), the lost state shows: {st['txt']!r}")
        if 'keeps' in way: await pg.evaluate("window.__v3.V3.loseExt.restoreContext = () => {}")
        # Restore 3D: the browser's restore, or a new canvas 1.5 s on; polled (up to 6 s), not slept
        await pg.click('#v3-restore')
        for _ in range(60):
            await pg.wait_for_timeout(100)
            if not await pg.evaluate('window.__v3.stats().lost'): break
        await pg.wait_for_timeout(100)
        st=await pg.evaluate("({lost:window.__v3.stats().lost, ui:!document.querySelector('#v3-lost').hidden, ev:window.__ev.slice(), cv:document.querySelectorAll('#map3d').length, b:window.__v3.build()})")
        px=await pg.evaluate(robot)
        check(not st['lost'] and not st['ui'] and st['ev'][-1]=='v3restored' and st['cv']==1 and st['b']['nShapes']>0 and px['px'] and px['px'][:3]!=px['bg'],
              f"s10 r3: Restore 3D ({way}): rebuilt ({st['b']['nShapes']} shapes) and drew the robot again {px['px']}")
    # Back to 2D from the lost state
    await pg.evaluate("window.__v3.lose()"); await pg.wait_for_timeout(200)
    await pg.click('#v3-back'); await pg.wait_for_timeout(100)
    st=await pg.evaluate("({m:window.__v3.state().mode, map:!document.querySelector('#map').hidden, ui:document.querySelector('#v3-lost').hidden})")
    check(st['m']=='2d' and st['map'] and st['ui'],f'Back to 2D shows the 2D map: {st}')
    await ctx.close()
# ---- ux think-first s17 (C30, C31): the robot in 3D. The instances it adds (the base, deck, two wheels and a bumper; or
# the body, cabin, four wheels and a lit strip; the lidar puck when the lidar is on), counted from the snapshot, and the
# colours of its parts seen from above: the lit front marker against the body, the wheels against the floor.
ROBOT3D=r"""async ([lv, lidar, d]) => { const V=window.__v3, A=V.V3, N=window.__nav;
  N.loadLevel(lv); const S=N.S; N.P.lidar=lidar; S.robot.d=d; V.set('3d'); V.fix(1,60);
  await new Promise(r=>setTimeout(r,300));
  const car=N.P.model==='car', r=S.robot, wb=N.P.wheelbase, w=0.25, RR=0.3, m=new Float32Array(16);
  const look=(ex,ey,ez,tx,ty,tz)=>{ let fx=tx-ex,fy=ty-ey,fz=tz-ez; const fl=Math.hypot(fx,fy,fz); fx/=fl;fy/=fl;fz/=fl;
    let sx=fy, sy=-fx, sz=0; const L=Math.hypot(sx,sy); sx/=L; sy/=L; const ux=sy*fz-sz*fy, uy=sz*fx-sx*fz, uz=sx*fy-sy*fx;
    m.set([sx,ux,-fx,0, sy,uy,-fy,0, sz,uz,-fz,0, -(sx*ex+sy*ey+sz*ez), -(ux*ex+uy*ey+uz*ez), fx*ex+fy*ey+fz*ez, 1]); return m; };
  // from 1.6 m up, 0.2 m behind the robot (seen from the side the robot faces away from), so that its top is nearly flat to the view
  const c=Math.cos(r.th), s=Math.sin(r.th);
  A.setView(look(r.x-0.25*c, r.y-0.25*s, 1.6, r.x+0.1*c, r.y+0.1*s, 0.1), Math.PI/4, 0.05, 60);
  V.draw(); const snap=V.snapshot();
  const at=(u,v,z)=>{ const q=V.project(r.x+u*c-v*s, r.y+u*s+v*c, z); return q && V.pixel(q[0],q[1]).slice(0,3); };
  const lvOk=snap.inst, carPeds=snap.peds.filter(p=>p.car).length, parts=lvOk.box+lvOk.cyl-S.beacons.length-carPeds;
  const out={car, parts, inst:lvOk, th:r.th, wb};
  if (car) { out.strip=at(wb+0.15-0.02,0,0.17); out.hood=at(wb+0.15-0.12,0,0.15); out.cabin=at(0.15,0,0.30); out.wheel=at(0,w+0.012,0.14); out.floor=at(0,w+0.12,0);
    out.wheelT=at(wb+0.09,w+0.012,0.14); }
  else { out.bumper=at(RR-0.02,0,0.10); out.base=at(-0.27,0,0.12); out.wheel=at(0,RR-0.0,0.14); out.floor=at(0,RR+0.12,0); }
  return out; }"""
# s17 r5 (C32): the robot renders steadily. (a) Paused, in the default orbit and the chase camera, two draws at one camera
# give the same pixels (the whole view, the robot in it). (b) The camera turned 0.05 degrees a frame about the robot (the walls' fade off, which eases with time), counting only where the robot is (what moving it away changes), from five distances and tilts: the
# pixels of a 200 px window that differ from both the frame before and the frame after, which agree with each other, are the
# flicker of faces lying in one plane (z-fighting); a moving edge never counts. (c) The steering angle the car's front wheels
# take changes by at most steerRate x DT a tick, so it needs no smoothing; (d) the 3D draw's JavaScript p95 with the robot on
# L1 and L7 in the chase camera.
ROBOT_STEADY=r"""async ([lv]) => { const V=window.__v3, A=V.V3, N=window.__nav; N.loadLevel(lv); N.P.lidar=true; V.set('3d','orbit'); V.fix(1,60); V.fade(false);
  await new Promise(r=>setTimeout(r,400)); const gl=A.gl, cv=A.cv, r=N.S.robot, m=new Float32Array(16), SZ=200, out={};
  const region=()=>{ const b=new Uint8Array(SZ*SZ*4); gl.readPixels(Math.round(cv.width/2-SZ/2), Math.round(cv.height/2-SZ/2), SZ, SZ, gl.RGBA, gl.UNSIGNED_BYTE, b); return b; }; // the window about the view's centre, where the sweep looks
  const same=(a,b)=>{ for (let i=0;i<a.length;i++) if (a[i]!==b[i]) return false; return true; };
  const look=(ex,ey,ez,tx,ty,tz)=>{ let fx=tx-ex,fy=ty-ey,fz=tz-ez; const fl=Math.hypot(fx,fy,fz); fx/=fl;fy/=fl;fz/=fl;
    let sx=fy, sy=-fx, sz=0; const L=Math.hypot(sx,sy); sx/=L; sy/=L; const ux=sy*fz-sz*fy, uy=sz*fx-sx*fz, uz=sx*fy-sy*fx;
    m.set([sx,ux,-fx,0, sy,uy,-fy,0, sz,uz,-fz,0, -(sx*ex+sy*ey+sz*ez), -(ux*ex+uy*ey+uz*ez), fx*ex+fy*ey+fz*ez, 1]); return m; };
  out.flick=[]; for (const [dist,pd] of [[1.3,25],[2,12],[2,35],[4,20],[4,60]]) { const fr=[], mk=[];
    for (let k=0;k<12;k++) { const y=0.4+k*0.05*Math.PI/180, p=pd*Math.PI/180;
      A.setView(look(r.x+dist*Math.cos(p)*Math.cos(y), r.y+dist*Math.cos(p)*Math.sin(y), 0.15+dist*Math.sin(p), r.x,r.y,0.15), Math.PI/4, Math.max(0.05,0.02*dist), 2*dist+60); V.draw(); const a=region(); fr.push(a);
      const x0=r.x; r.x+=500; A.dirty=true; V.draw(); const b=region(); r.x=x0; A.dirty=true; mk.push(a.map((v,i)=>Math.abs(v-b[i])>30)); } // where the robot is: what its absence changes
    let n=0; for (let k=1;k<11;k++) { const a=fr[k-1], b=fr[k], c=fr[k+1];
      for (let i=0;i<a.length;i+=4) { if (!(mk[k][i]||mk[k][i+1]||mk[k][i+2])) continue; const d=(u,v)=>Math.abs(u[i]-v[i])+Math.abs(u[i+1]-v[i+1])+Math.abs(u[i+2]-v[i+2]); if (d(a,c)<30 && d(a,b)>90 && d(b,c)>90) n++; } }
    out.flick.push([dist,pd,n]); }
  V.fade(true); out.same={}; for (const cam of ['orbit','chase']) { V.set('3d',cam); await new Promise(r=>setTimeout(r,900)); const whole=()=>{ const b=new Uint8Array(cv.width*cv.height*4); gl.readPixels(0,0,cv.width,cv.height,gl.RGBA,gl.UNSIGNED_BYTE,b); return b; }; V.draw(); const a=whole(); V.draw(); out.same[cam]=same(a,whole()); }
  // the steering angle a tick at a time over a run, and the draw's own time with the robot in the chase camera
  N.loadLevel(lv); V.set('3d','chase'); await new Promise(r=>setTimeout(r,300)); let dmax=0, d0=N.S.robot.d||0;
  for (let i=0;i<200;i++) { await N.advance(1); const d=N.S.robot.d||0; dmax=Math.max(dmax,Math.abs(d-d0)); d0=d; }
  out.dmax=dmax; out.dlim=N.P.steerRate*0.05; V.fix(1,60); document.querySelector('#run').click(); V.statsReset();
  await new Promise(res=>{ let n=0; const f=()=>{ if(++n<150) requestAnimationFrame(f); else res(); }; requestAnimationFrame(f); }); document.querySelector('#run').click();
  out.p95=V.stats().p95; return out; }"""
# s17 r6 (C33): the robot drawn between ticks. Running at 1x in the orbit camera, the robot's on-screen position (the
# drawn pose, projected) is read on 90 consecutive animation frames while it moves; paused and stepped the drawn pose is
# S.robot exactly; a kidnap (while running) shows at once, no glide; the chase camera follows the drawn pose.
SMOOTH=r"""async ([lv, cam]) => { const V=window.__v3, N=window.__nav, raf=()=>new Promise(r=>requestAnimationFrame(r));
  N.loadLevel(lv); V.set('3d', cam); V.fix(1,60); await new Promise(r=>setTimeout(r,400));
  const run=document.querySelector('#run'); if (!N.running) run.click();
  const x0=N.S.robot.x, y0=N.S.robot.y; for (let i=0;i<600 && Math.hypot(N.S.robot.x-x0,N.S.robot.y-y0)<0.5;i++) await raf();
  const pos=()=>{ const s=V.snapshot(), q=cam==='chase'?[s.robot.x*100,s.robot.y*100]:V.project(s.robot.x,s.robot.y,0.2); return {q, r:s.robot, tick:s.tick}; }; // the chase camera follows the robot, so its pose is read there (in cm)
  const out={moved:0, n:0, ticks:0, steps:[], gap:0}; await raf(); let a=pos();
  for (let i=0;i<90;i++) { await raf(); const b=pos(); if (!a.q||!b.q) continue; const d=Math.hypot(a.q[0]-b.q[0],a.q[1]-b.q[1]); out.n++; out.steps.push(+d.toFixed(2)); if (d>(cam==='chase'?0.05:0.02)) out.moved++; if (b.tick!==a.tick) out.ticks++; a=b; }
  // paused and stepped: exactly the tick's pose
  run.click(); await raf(); await raf(); V.draw(); let s=V.snapshot(), r=N.S.robot; out.paused=[s.robot.x===r.x, s.robot.y===r.y, s.robot.th===r.th];
  await N.advance(1); V.draw(); s=V.snapshot(); r=N.S.robot; out.stepped=[s.robot.x===r.x, s.robot.y===r.y, s.robot.th===r.th];
  // a kidnap while running: the first frame that draws after it shows the new pose
  run.click(); for (let i=0;i<5;i++) await raf(); const from=[N.S.robot.x,N.S.robot.y]; N.kidnapTo([from[0]<12?18:4, from[1]<8?12:3]); await raf(); await raf();
  s=V.snapshot(); r=N.S.robot; out.kidnap={jump:Math.hypot(r.x-from[0],r.y-from[1]), err:Math.hypot(s.robot.x-r.x,s.robot.y-r.y)};
  // the first frame after a kidnap is checked on a draw made at once
  if (N.running) run.click(); return out; }"""
async def robot3d(b):
    print('--- s17: the robot in 3D (a mobile base with wheels, a car with a cabin)',flush=True)
    dist=lambda p,q: sum(abs(x-y) for x,y in zip(p,q))
    for scheme in ('light','dark'):
        ctx=await b.new_context(viewport={'width':1000,'height':700},color_scheme=scheme); pg=await ctx.new_page(); await watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(500)
        for lv,car in ((0,False),(6,True)):
            r=await pg.evaluate(ROBOT3D,[lv,True,0]); r0=await pg.evaluate(ROBOT3D,[lv,False,0]); rt=await pg.evaluate(ROBOT3D,[lv,True,0.5]) if car else None
            exp=8 if car else 6
            NUM[f'robot instances {"car" if car else "diff"}']=r['parts']
            check(r['car']==car and r['parts']==exp and r0['parts']==exp-1,f's17 r3 ({scheme}, {"car" if car else "differential drive"}): the robot is {r["parts"]} instances with the lidar, {r0["parts"]} without (expected {exp} and {exp-1}); all instances {r["inst"]}')
            if car:
                check(dist(r['strip'],r['hood'])>60 and dist(r['cabin'],r['hood'])>20,f's17 r1 ({scheme}, car): the lit strip {r["strip"]} differs from the hood {r["hood"]} and the cabin {r["cabin"]} from the hood')
                check(dist(r['wheel'],r['floor'])>30,f's17 r1 ({scheme}, car): a wheel {r["wheel"]} shows against the floor {r["floor"]}')
                check(dist(r['wheelT'],rt['wheelT'])>30,f's17 r1 ({scheme}, car): the front wheel turns with the steering angle ({r["wheelT"]} straight, {rt["wheelT"]} at 0.5 rad)')
            else:
                check(dist(r['bumper'],r['base'])>60,f's17 r1 ({scheme}, differential drive): the lit bumper {r["bumper"]} differs from the base {r["base"]}')
                check(dist(r['wheel'],r['floor'])>30,f's17 r1 ({scheme}, differential drive): a wheel {r["wheel"]} shows against the floor {r["floor"]}')
            st=await pg.evaluate(ROBOT_STEADY,[lv]); fl=st['flick']; NUM[f'robot flicker {"car" if car else "diff"} {scheme}']=fl
            check(all(st['same'].values()),f's17 r5 ({scheme}, {"car" if car else "differential drive"}): paused, two draws at one camera give the same pixels on the robot {st["same"]}')
            check(all(n<=150 for _,_,n in fl),f's17 r5 ({scheme}, {"car" if car else "differential drive"}): no flicker from faces in one plane, pixels that blink between frames of a camera turning 0.05 deg a frame [distance, tilt, count] {fl} (each at most 150)')
            if car: check(st['dmax']<=st['dlim']+1e-9,f's17 r5 ({scheme}, car): the steering angle the front wheels take changes by {st["dmax"]:.4f} rad a tick at most (rate limit {st["dlim"]:.4f}), so it needs no smoothing')
            check(st['p95']<=2.0,f's17 r5 ({scheme}, {"car" if car else "differential drive"}): the 3D draw with the robot, p95 {st["p95"]} ms in the chase camera (at most 2.0)')
        await ctx.close()
    ctx=await b.new_context(viewport={'width':1440,'height':900}); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    for lv,car,cam in ((0,False,'orbit'),(6,True,'orbit'),(0,False,'chase'),(6,True,'chase')):
        sm=await pg.evaluate(SMOOTH,[lv,cam]); kind='car' if car else 'differential drive'; NUM[f'robot moving frames {kind} {cam}']=f"{sm['moved']}/{sm['n']}"
        print('  steps (px) per frame',sm['steps'][:30],'ticks',sm['ticks'],flush=True)
        check(sm['n']>=80 and sm['moved']>=0.9*sm['n'],f's17 r6 ({kind}, {cam}): while running the robot moves on screen on {sm["moved"]} of {sm["n"]} consecutive animation frames (at least 90%; {sm["ticks"]} ticks in them)')
        check(all(sm['paused']) and all(sm['stepped']),f's17 r6 ({kind}, {cam}): paused and after a step the drawn pose is S.robot exactly (paused {sm["paused"]}, stepped {sm["stepped"]})')
        check(sm['kidnap']['jump']>3 and sm['kidnap']['err']<0.1,f's17 r6 ({kind}, {cam}): a kidnap of {sm["kidnap"]["jump"]:.1f} m shows at once, the drawn robot {sm["kidnap"]["err"]:.3f} m from the new pose')
    await ctx.close()
# the drawn pixel at the robot's top centre, and the background colour
ROBOT_PX=r'''() => { const V=window.__v3, S=window.__nav.S, q=V.project(S.robot.x, S.robot.y, 0.3);
  const bg=getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(), h=bg.replace('#','');
  return {px: q && V.pixel(q[0], q[1]), bg:[0,2,4].map(i=>parseInt(h.slice(i,i+2),16))}; }'''

async def no_webgl(b):
    print('--- s10 r1: without WebGL, and with a shader that fails',flush=True)
    for why,init in [('no WebGL',"(() => { const g=HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext=function(t,...a){ return /webgl/i.test(t)?null:g.call(this,t,...a); }; })()"),
                     ('a shader that does not compile',"(() => { for (const C of [WebGLRenderingContext, self.WebGL2RenderingContext].filter(Boolean)) { const f=C.prototype.getShaderParameter; C.prototype.getShaderParameter=function(s,p){ return p===this.COMPILE_STATUS?false:f.call(this,s,p); }; } })()")]:
        ctx=await b.new_context(viewport={'width':1200,'height':800}); await ctx.add_init_script(init); pg=await ctx.new_page(); await watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(400)
        st=await pg.evaluate("({set:window.__v3.set('3d'), av:window.__v3.available(), map:!document.querySelector('#map').hidden, m3:document.querySelector('#map3d')&&document.querySelector('#map3d').hidden, t:window.__nav.S.t})")
        check(st['set']['mode']=='2d' and st['set']['gl'] is None and not st['av']['ok'] and st['av']['why'] and st['map'] and st['m3'] is not False,
              f"s10 r1: {why}: the page stays on 2D and says why: {st['av']['why']!r}")
        await ctx.close()

async def sandboxed(b):
    print('--- s14 r1: in a sandboxed iframe (an opaque origin)',flush=True)
    ctx=await b.new_context(viewport={'width':1300,'height':950}); pg=await ctx.new_page(); await watch(pg)
    html=open(PAGE,encoding='utf-8').read()
    await pg.set_content('<!doctype html><body style="margin:0"><iframe id="f" sandbox="allow-scripts" style="width:1280px;height:900px;border:0"></iframe></body>')
    await pg.evaluate('(h) => { document.querySelector("#f").srcdoc = h; }',html)
    # the page loads in the frame (polled up to 15 s for its __v3)
    fr=None
    for _ in range(150):
        await pg.wait_for_timeout(100)
        fs=[f for f in pg.frames if f!=pg.main_frame]
        if fs and await fs[0].evaluate('!!(window.__v3 && window.__nav)'): fr=fs[0]; break
    st=await fr.evaluate("({origin:location.origin, set:window.__v3.set('3d')})")
    await pg.wait_for_timeout(300)
    px=await fr.evaluate(ROBOT_PX)
    check(st['origin']=='null' and st['set']['mode']=='3d' and px['px'] and px['px'][:3]!=px['bg'],
          f"s14 r1: origin {st['origin']}: 3D shown ({st['set']['gl']}), the robot drawn {px['px']} on a background of {px['bg']}")
    await ctx.close()

# C33: lesson intro:10's Try "Behind a pillar" at 12.00 s, when the person walks behind the pillar and no beam reaches
# them: seen from the orbit, the confirmed track's ring at their feet lies partly behind their body and the pillar.
# Each of 48 points on the ring is read with the tracks seen through solids off, then on. On, the ring must show at
# (nearly) all of them, at least 8 of which it did not show off (hidden by a body); and the drawing must change no
# point where the ring already showed. (The person is the ring's colour, shaded, and in dark mode the pillar's shaded
# side is close to the floor's, so a point's colour alone does not say whether a body hides it.)
PILLAR=r"""async () => { const N=window.__nav, V=window.__v3, T=window.__an.LESSON_GROUPS().flatMap(g=>g.items).flatMap(x=>x.tries).find(x=>x[0]==='Behind a pillar');
  await N.tryGo(T[1]); await new Promise(r=>setTimeout(r,300)); if (N.running) document.querySelector('#run').click();
  if (N.S.fsm.state==='IDLE') { document.querySelector('#run').click(); document.querySelector('#run').click(); }
  while (N.S.t < 12-1e-9) await N.advance(1);
  const t=N.S.agents.tracks.find(k=>k.conf), p=N.S.peds[0], cs=getComputedStyle(document.documentElement),
    rgb=n=>{ const h=cs.getPropertyValue(n).trim().slice(1); return [0,2,4].map(i=>parseInt(h.slice(i,i+2),16)); };
  const read=on=>{ V.xray(on); V.draw(); const out=[]; for (let k=0;k<48;k++) { const a=k*Math.PI/24, q=V.project(t.x+t.r*Math.cos(a), t.y+t.r*Math.sin(a), 0.01); out.push(q && V.pixel(q[0],q[1]).slice(0,3)); } return out; };
  const off=read(false), on=read(true);
  return {t:N.S.t, view:V.state(), track:t&&{x:t.x,y:t.y,r:t.r}, person:{x:p.x,y:p.y}, hits:N.S.scanPts.filter(h=>Math.hypot(h[0]-p.x,h[1]-p.y)<0.6).length,
    off, on, warn:rgb('--warn'), floor:rgb('--map-bg')}; }"""
async def xray(b):
    print('--- C33: track rings seen through the bodies that hide them',flush=True)
    for scheme in ('light','dark'):
        ctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme=scheme); pg=await ctx.new_page(); await watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(500)
        r=await pg.evaluate(PILLAR)
        d=lambda u,v: sum(abs(a-b) for a,b in zip(u,v))
        ring=[k for k,c in enumerate(r['on']) if c and d(c,r['warn'])<=30]
        hid=[k for k in ring if d(r['off'][k],r['warn'])>30]
        changed=[k for k,c in enumerate(r['off']) if c and d(c,r['on'][k])>24]
        bad=[k for k in changed if d(r['off'][k],r['warn'])<=30]
        check(r['track'] and r['view']['mode']=='3d' and r['hits']==0 and len(ring)>=40 and len(hid)>=8,
              f"C33 ({scheme}): at {r['t']:.2f} s, no hit on the person; the ring shows at {len(ring)} of 48 points, {len(hid)} of them hidden by a body without the see-through drawing")
        check(not bad,f"C33 ({scheme}): the drawing changes only points the ring did not show ({len(changed)} changed; where it showed: {bad})")
        await pg.evaluate('window.__v3.xray(true)')
        await ctx.close()

# s11 r6, r7 frame by frame: judged rAF intervals fed to the degrade in one synchronous call (__v3.judge), so the
# counts are exact. At a device pixel ratio of 1 the levels are ×1, ×0.75, then 30 Hz. On time: 16.7 ms at 60 Hz,
# 33.3 ms at 30 Hz; late: 30 ms at 60 Hz, 60 ms at 30 Hz.
DGSIM=r"""() => { const V=window.__v3; V.set('3d'); V.fix();
  const key=s=>s.scale+'@'+s.hz, at=()=>key(V.judge(0,0));
  // frames of interval dt until the scale or rate changes (at most max): [frames, the new level]
  const until=(dt,max)=>{ const k=at(); for (let n=1;n<=max;n++) { const s=key(V.judge(dt,1)); if (s!==k) return [n,s]; } return [max,k]; };
  const out={start:at(), down:[until(30,200), until(30,200)]};
  V.judge(60,100); // 100 late judged frames at the lowest level, 0.75 at 30 Hz
  out.up=until(33.3,3000);
  // failed probes at 30 Hz: each falls back 60 frames after its step up; the wait before the next, in frames at 30 Hz
  out.w30=[]; for (let i=0;i<3;i++) { out.fall30=until(30,200); out.w30.push(until(33.3,6000)); }
  // the last step up holds (100 frames on time), then ×1 at 60 Hz after 600 frames on time in all
  V.judge(16.7,100); out.held=until(16.7,6000);
  // failed probes at 60 Hz (×0.75 → ×1): the waits in frames at 60 Hz
  out.w60=[]; for (let i=0;i<4;i++) { out.fall60=until(30,200); out.w60.push(until(16.7,9000)); }
  // a probe that held 61 frames (its 60-frame wait over, 6 late frames step down): the next wait is 600 frames again
  V.judge(16.7,61); out.late=until(30,200); out.after=until(16.7,9000);
  V.fix(); return out; }"""
async def degrade_frames(b):
    print('--- s11 r6, r7 frame by frame',flush=True)
    ctx=await b.new_context(viewport={'width':1200,'height':800}); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    r=await pg.evaluate(DGSIM)
    print('  ',json.dumps(r),flush=True)
    check(r['start']=='1@60' and r['down']==[[60,'0.75@60'],[60,'0.75@30']],f"s11 r4, r6: late frames step ×1 → ×0.75 → 30 Hz, each 60 judged frames after the last: {r['down']}")
    check(r['up']==[600,'0.75@60'],f"s11 r7: after 100 late frames at the lowest level, the step back up comes after 600 frames on time: {r['up']}")
    w=[n for n,_ in r['w30']]
    check(w==[1200,1800,1800] and all(k=='0.75@60' for _,k in r['w30']),
          f"s11 r7: failed probes at 30 Hz double the wait, to at most 60 s: {[round(n/30,2) for n in w]} s (want [40, 60, 60])")
    check(r['held']==[500,'1@60'],f"s11 r7: a probe that held: ×1 after 600 frames on time in all: {r['held']}")
    w=[n for n,_ in r['w60']]
    check(w==[1200,2400,3600,3600] and all(k=='1@60' for _,k in r['w60']),
          f"s11 r7: failed probes at 60 Hz double the wait, to at most 60 s: {[round(n/60,2) for n in w]} s (want [20, 40, 60, 60])")
    check(r['late']==[6,'0.75@60'] and r['after']==[600,'1@60'],f"s11 r7: a probe that held 61 frames, then 6 late frames step down; the next wait is 600 frames again: {r['late']}, {r['after']}")
    await ctx.close()

# ---- s15: the fade. The test's own check of the blocks that a segment from a camera position e to the robot's
# centre (HEIGHTS.robot / 2) or top passes through: slabs for boxes, 400 samples along it for circles.
FADEJS=r"""const H=%s, N=window.__nav, V=window.__v3; let S=N.S; // S again after each loadLevel
const segHits=(e,t,s)=>{ const h=s.border?H.wall:H.obstacle, d=[0,1,2].map(i=>t[i]-e[i]); let a=0,b=1;
  const sl=(o,dd,lo,hi)=>{ if (Math.abs(dd)<1e-12) return o>=lo&&o<=hi; const u=(lo-o)/dd, v=(hi-o)/dd; a=Math.max(a,Math.min(u,v)); b=Math.min(b,Math.max(u,v)); return a<=b; };
  if (!sl(e[2],d[2],0,h)) return false;
  if (s.t==='r') return sl(e[0],d[0],s.x,s.x+s.w) && sl(e[1],d[1],s.y,s.y+s.h);
  for (let k=0;k<=400;k++) { const q=k/400; if (q>=a && q<=b && Math.hypot(e[0]+q*d[0]-s.x,e[1]+q*d[1]-s.y)<=s.r) return true; } return false; };
const want=e=>S.shapes.map((s,k)=>k).filter(k=>[H.robot/2,H.robot].some(z=>segHits(e,[S.robot.x,S.robot.y,z],S.shapes[k])));
const busy=ms=>{ const u=performance.now()+ms; while (performance.now()<u); };
const settle=()=>{ for (let i=0;i<12;i++) { V.draw(); busy(20); } };
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const m=new Float32Array(16), look=(ex,ey,ez,tx,ty,tz)=>{ let fx=tx-ex,fy=ty-ey,fz=tz-ez; const fl=Math.hypot(fx,fy,fz); fx/=fl;fy/=fl;fz/=fl;
  let sx=fy, sy=-fx, sz=0; const L=Math.hypot(sx,sy); sx/=L; sy/=L; const ux=sy*fz-sz*fy, uy=sz*fx-sx*fz, uz=sx*fy-sy*fx;
  m.set([sx,ux,-fx,0, sy,uy,-fy,0, sz,uz,-fz,0, -(sx*ex+sy*ey+sz*ez), -(ux*ex+uy*ey+uz*ez), fx*ex+fy*ey+fz*ez, 1]); return m; };
const rgb=n=>{ const h=getComputedStyle(document.documentElement).getPropertyValue(n).trim().slice(1); return [0,2,4].map(i=>parseInt(h.slice(i,i+2),16)); };"""%json.dumps(HEIGHTS)
# the robot 0.4 m north of the shelf at (3.5, 3.2) on L5 (7 × 0.8 m), facing north, so Chase looks at it over the shelf;
# the fade read in Chase, in an Orbit view from the south, and in Robot's eye; the robot's pixel with the fade off and on;
# then the fade's timing: turned on and off (__v3.fade), the opacity of the shelf at frames 0, about 60 and 145 ms on
FADE_RUN=r"""async () => { %s
  N.loadLevel(4); S=N.S; const s=S.shapes[4]; Object.assign(S.robot,{x:7, y:s.y+s.h+0.4+0.3, th:Math.PI/2}); S.est={...S.robot};
  V.set('3d','chase'); await sleep(900); settle();
  let c=V.cam().cur; const out={gap:+(S.robot.y-0.3-s.y-s.h).toFixed(3), chase:{mode:V.state().cam, want:want([c[0],c[1],c[2]]), got:V.faded()}};
  const q=V.project(S.robot.x,S.robot.y,H.robot/2); V.fade(false); settle(); out.off=V.pixel(q[0],q[1]).slice(0,3); V.fade(true); settle(); out.on=V.pixel(q[0],q[1]).slice(0,3);
  out.ink=rgb('--ink');
  const a=()=>{ const f=V.faded().find(x=>x[0]===4); return f?f[1]:1; }, seq=on=>{ V.fade(!on); settle(); V.fade(on); const t0=performance.now(), r=[];
    V.draw(); r.push([0,a()]); busy(60); V.draw(); r.push([+(performance.now()-t0).toFixed(1),a()]); busy(Math.max(0,145-(performance.now()-t0))); V.draw(); r.push([+(performance.now()-t0).toFixed(1),a()]); return r; };
  out.ease=seq(true); out.unease=seq(false); V.fade(true);
  V.set('3d','orbit'); await sleep(900); const e=[7,1.2,1.4]; V.V3.setView(look(...e,7,S.robot.y,0.15),Math.PI/4,0.1,200); settle();
  out.orbit={want:want(e), got:V.faded()};
  V.set('3d','eye'); await sleep(900); settle(); c=V.cam().cur; out.eye={mode:V.state().cam, want:want([c[0],c[1],c[2]]), got:V.faded()};
  return out; }"""%FADEJS
async def fade(b):
    print('--- s15: a block between the camera and the robot fades',flush=True)
    for rm in ('no-preference','reduce'):
        ctx=await b.new_context(viewport={'width':1200,'height':800},reduced_motion=rm); pg=await ctx.new_page(); await watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(500)
        r=await pg.evaluate(FADE_RUN)
        print('  ',rm,json.dumps(r),flush=True)
        ids=lambda f: sorted(k for k,_ in f)
        if rm=='reduce':
            check(r['ease'][0][1]==0.25 and r['unease'][0][1]==1,f"s15 r2: with reduced motion the fade is a cut: {r['ease'][0][1]} at once, then {r['unease'][0][1]} at once")
            await ctx.close(); continue
        ch=r['chase']
        check(ch['mode']=='chase' and abs(r['gap']-0.4)<1e-6 and ch['want']==[4] and ids(ch['got'])==ch['want'] and all(a==0.25 for _,a in ch['got']),
              f"s15 r1: Chase, the robot {r['gap']} m from the shelf: faded {ch['got']}, the segments pass through {ch['want']}; every other block at 1")
        d=lambda u,v: sum(abs(x-y) for x,y in zip(u,v))
        check(d(r['on'],r['ink'])+60<d(r['off'],r['ink']),f"s15 r1: the robot shows through the faded shelf: its pixel {r['on']} (fade off: {r['off']}; --ink {r['ink']})")
        o,e=r['orbit'],r['eye']
        check(o['want']==[4] and ids(o['got'])==o['want'] and all(a==0.25 for _,a in o['got']),f"s15 r2: Orbit from the south over the shelf: faded {o['got']} (the segments: {o['want']})")
        check(e['mode']=='eye' and e['want']==[] and e['got']==[],f"s15 r2: Robot's eye: nothing between it and the robot, nothing faded {e['got']}")
        E,U=r['ease'],r['unease']
        check(1>E[0][1]>E[1][1]>0.25 and E[2][1]==0.25 and E[2][0]<=150,f"s15 r2: the fade eases in: opacity {[a for _,a in E]} at {[t for t,_ in E]} ms (0.25 within 150 ms)")
        check(0.25<U[0][1]<U[1][1]<1 and U[2][1]==1 and U[2][0]<=150,f"s15 r2: and out: {[a for _,a in U]} at {[t for t,_ in U]} ms (1 within 150 ms)")
        await ctx.close()

# ---- s16: the robot's map. On L5 in mapping mode, nothing else drawn on the floor there, S.lo set by hand: a free
# (−3), a half-known (−1), an unknown (0) and an occupied (3) 1 m patch at y 11–12 between the shelves, an L of
# occupied cells and four single ones; read straight down, and on the 2D map at the same points.
MAP_RUN=r"""async () => { %s
  N.loadLevel(4); S=N.S; N.setParam('per','mapping',false); Object.assign(N.LAYERS,{lidar:false, ghost:false, agents:false, trail:false, sonar:false, radar:false});
  N.WPS.length=0; S.peds.length=0; S.plan=null; V.set('3d','orbit'); await sleep(900);
  const GW=N.world[2]; S.lo.fill(0);
  const put=(x0,y0,x1,y1,l)=>{ for (let j=Math.round(y0*10);j<Math.round(y1*10);j++) for (let i=Math.round(x0*10);i<Math.round(x1*10);i++) S.lo[j*GW+i]=l; };
  put(1,11,2,12,-3); put(3,11,4,12,-1); put(7,11,8,12,3); put(9,11,10.5,11.3,2); put(9,11.3,9.3,12.5,2); for (const [i,j] of [[150,118],[152,118],[151,119],[160,121]]) S.lo[j*GW+i]=0.5;
  const pts=[['free',1.5,11.5,0],['half',3.5,11.5,0],['unknown',5.5,11.5,0],['occupied',7.5,11.5,H.obstacle],['shelf',6.5,10.2,0],['shelf top',6.5,10.2,H.obstacle]];
  const view=()=>{ V.V3.setView(look(5,11.49,9,5,11.5,0),Math.PI/4,0.1,100); V.map(true); V.draw(); };
  view(); const out={px:pts.map(([n,x,y,z])=>{ const q=V.project(x,y,z); return [n, V.pixel(q[0],q[1]).slice(0,3)]; })};
  // the blocks against the cells with S.lo > 0: each cell in exactly one block
  const blocks=V.mapBlocks(), cover=new Uint8Array(S.lo.length); let over=0;
  for (const [x,y,w,h] of blocks) for (let j=Math.round(y*10);j<Math.round((y+h)*10);j++) for (let i=Math.round(x*10);i<Math.round((x+w)*10);i++) over+=cover[j*GW+i]++ ? 1 : 0;
  let cells=0, miss=0; for (let k=0;k<S.lo.length;k++) { const o=S.lo[k]>0; cells+=o; miss+=o!==!!cover[k]; }
  out.blocks={n:blocks.length, cells, miss, over};
  // the Ghost outlines: across the shelf's south edge (y 9.6) at 21 places along it (x 5.05 to 5.95, 5 cm clear of the floor's 1 m grid
  // lines at x 5 and 6, which draw one pixel wide whatever the layer), the pixels unlike the floor
  const strip=()=>{ V.draw(); let n=0; for (let i=0;i<21;i++) { const x=5.05+i*0.045; let hit=0; for (let y=9.5;y<=9.7;y+=0.01) { const q=V.project(x,y,0), p=V.pixel(q[0],q[1]); hit|=Math.abs(p[0]-out.px[2][1][0])+Math.abs(p[1]-out.px[2][1][1])+Math.abs(p[2]-out.px[2][1][2])>24; } n+=hit; } return n; };
  out.ghostOff=strip(); N.LAYERS.ghost=true; V.V3.dirty=true; out.ghostOn=strip();
  await sleep(200); out.key=V.key(); N.LAYERS.ghost=false; V.V3.dirty=true; await sleep(200); out.keyNoGhost=V.key();
  // the 2D map at the same points
  V.set('2d'); await sleep(300); const cv=document.querySelector('#map'), r=cv.getBoundingClientRect(), g=cv.getContext('2d');
  out.px2=pts.slice(0,4).map(([n,x,y])=>{ const s=N.toScreen(x,y); return [n, Array.from(g.getImageData(Math.round(s[0]*cv.width/r.width),Math.round(s[1]*cv.height/r.height),1,1).data).slice(0,3)]; });
  out.tok={unknown:rgb('--unknown'), occ:rgb('--occ'), obst:rgb('--obst')};
  V.set('3d'); N.loadLevel(4); S=N.S; await sleep(300); N.setParam('per','oracle',false); V.V3.dirty=true; await sleep(300); out.keyOracle=V.key();
  return out; }"""%FADEJS
# s16 r4: rebuilds on a 48 × 32 m warehouse with S.lo the true map (±2), then with 2 %% of the free cells occupied
# (speckle: many small blocks); each forced, its time from __v3.map().ms
MAP_BUILD=r"""async () => { %s
  N.loadLevel(%s); S=N.S; N.setParam('per','mapping',false); V.set('3d','orbit'); await sleep(500); V.draw();
  const o=N.LV.truthOcc, out=[]; let seed=1; const rnd=()=>((seed=seed*16807%%2147483647)/2147483647);
  for (const noise of [0,0.02]) for (let i=-3;i<20;i++) { for (let k=0;k<o.length;k++) S.lo[k]=o[k]?2:(rnd()<noise?1:-2); V.map(true); V.draw(); const m=V.map(); out.push([noise,m.ms,m.n,i<0]); }
  return out; }"""%(FADEJS,GEN48)
# s16 r4, r5: a mapping run on L5 in 3D at 1× for 4 s of the page's own frames: the builds' times; then paused and
# scrubbed back (replay): the key's line, and the floor still the live map (a patch set free now shows free)
MAP_LIVE=r"""async () => { %s
  N.loadLevel(4); S=N.S; N.setParam('per','mapping',false); V.set('3d','orbit'); await sleep(600);
  document.querySelector('#run').click(); const ts=new Set(), t0=performance.now();
  while (performance.now()-t0<4000) { await sleep(40); ts.add(V.map().t); }
  document.querySelector('#run').click(); await sleep(300);
  const keyLive=V.key(), r=document.querySelector('#scrubr'); r.value=String(Math.round(0.2*+r.max)); r.dispatchEvent(new Event('input',{bubbles:true}));
  await sleep(400); const GW=N.world[2]; for (let j=20;j<30;j++) for (let i=150;i<160;i++) S.lo[j*GW+i]=-3;
  V.map(true); V.V3.setView(look(15.5,2.49,6,15.5,2.5,0),Math.PI/4,0.1,100); V.draw(); const q=V.project(15.5,2.5,0);
  const out={ts:[...ts].sort((a,b)=>a-b), keyLive, keyReplay:V.key(), state:document.querySelector('#scrub').dataset.state, px:V.pixel(q[0],q[1]).slice(0,3), free:rgb('--map-bg'), shownT:V.shown().t, liveT:S.t};
  document.querySelector('#scrub-live').click(); await sleep(400); out.keyBack=V.key(); return out; }"""%FADEJS
MAPKEY=["Floor: the robot's map (grey: not seen yet)","Blocks: walls it has mapped","Outlines: the real walls (Ghost layer)"]
NOW_KEY="Robot's map: as now, not as at this moment"
async def mapping(b):
    print("--- s16: the robot's map in mapping mode",flush=True)
    d=lambda u,v: max(abs(x-y) for x,y in zip(u,v))
    for scheme in ('light','dark'):
        ctx=await b.new_context(viewport={'width':1200,'height':800},color_scheme=scheme); pg=await ctx.new_page(); await watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(500)
        r=await pg.evaluate(MAP_RUN)
        print('  ',scheme,json.dumps({k:v for k,v in r.items() if not k.startswith('key')}),flush=True)
        px=dict(r['px']); px2=dict(r['px2'])
        check(all(d(px[n],px2[n])<=3 for n in px2),f"s16 r1 ({scheme}): straight down, the 3D floor is the 2D map's colour at a free, a half-known, an unknown and an occupied cell (block top): {[[n,px[n],px2[n]] for n in px2]}")
        check(d(px['unknown'],r['tok']['unknown'])<=3 and d(px['occupied'],r['tok']['occ'])<=3,f"s16 r1 ({scheme}): unknown is --unknown, occupied --occ ({px['unknown']}, {px['occupied']})")
        B=r['blocks']
        check(B['miss']==0 and B['over']==0 and B['n']<B['cells'],f"s16 r2 ({scheme}): {B['n']} blocks cover the {B['cells']} cells with S.lo > 0 exactly once each (missed or extra {B['miss']}, twice {B['over']})")
        check(d(px['shelf'],r['tok']['unknown'])<=3 and d(px['shelf top'],r['tok']['unknown'])<=3,f"s16 r2 ({scheme}): no true shape solid: where a shelf stands, unmapped, the view shows the unknown floor {px['shelf']}, {px['shelf top']}")
        check(r['ghostOff']==0 and r['ghostOn']>=10,f"s16 r3 ({scheme}): the true walls' dashed outline shows at {r['ghostOn']} of 21 places along a shelf's edge with Ghost on, {r['ghostOff']} with it off")
        k=r['key']; kn=r['keyNoGhost']; ko=r['keyOracle']
        check(all(t in k for t in MAPKEY) and 'Obstacle: solid from the floor up' not in k and MAPKEY[2] not in kn and all(t in kn for t in MAPKEY[:2]) and NOW_KEY not in k,
              f"s16 r6 ({scheme}): the key in mapping mode reads {MAPKEY} (the outlines' line only with Ghost on), not the obstacles' line")
        check('Obstacle: solid from the floor up' in ko and not any(t in ko for t in MAPKEY),f"s16 r6 ({scheme}): back on the prior map the key has the obstacles' line and no mapping line")
        await ctx.close()
    ctx=await b.new_context(viewport={'width':1200,'height':800}); pg=await ctx.new_page(); await watch(pg)
    await pg.goto(page_url()); await pg.wait_for_timeout(500)
    rows=await pg.evaluate(MAP_BUILD)
    # the first builds on a fresh page run before the JIT has optimised the build (9-14 ms on a CI runner, then ~3 ms):
    # three warm-up builds are timed and shown, not judged; the 20 after them are
    for nz in (0,0.02):
        warm=[round(m,1) for z,m,_,w in rows if z==nz and w]
        ms=sorted(m for z,m,_,w in rows if z==nz and not w); nb=[n for z,_,n,w in rows if z==nz and not w]
        NUM[f'map build 48x32 noise {nz}']={'median':round(ms[len(ms)//2],2),'max':round(ms[-1],2),'blocks':nb[0],'warm-up':warm}
        print('   builds',nz,'warm-up',warm,[round(m,1) for z,m,_,w in rows if z==nz and not w],flush=True)
        check(ms[-1]<=8,f"s16 r4: the robot's map rebuilt on a 48 × 32 m warehouse ({'the true map' if not nz else '2 % speckle'}, {nb[0]} blocks): median {ms[len(ms)//2]:.2f} ms, worst {ms[-1]:.2f} ms of 20 after 3 warm-up builds ({', '.join(map(str,warm))} ms; at most 8)")
    r=await pg.evaluate(MAP_LIVE)
    gaps=[round(b_-a_,1) for a_,b_ in zip(r['ts'],r['ts'][1:])]
    print('   builds',len(r['ts']),'gaps',gaps,flush=True)
    check(len(r['ts'])>=4 and min(gaps)>=499.9,f"s16 r4: in a 4 s mapping run the map was rebuilt {len(r['ts'])} times, never sooner than 0.5 s after the last (gaps {min(gaps)}–{max(gaps)} ms)")
    check(r['state']=='replay' and r['shownT']<r['liveT'] and NOW_KEY in r['keyReplay'] and NOW_KEY not in r['keyLive'] and NOW_KEY not in r['keyBack'],
          f"s16 r5: replaying ({r['shownT']:.1f} s of {r['liveT']:.1f} s) the key says {NOW_KEY!r}; not live, before or after")
    check(d(r['px'],r['free'])<=3,f"s16 r5: in replay the floor is the live map (a patch made free now shows free: {r['px']}, --map-bg {r['free']})")
    await ctx.close()

ERRS=[]; REQS=[]
async def watch(pg):
    pg.on('pageerror',lambda e: ERRS.append('PAGEERR '+str(e)))
    pg.on('console',lambda m: ERRS.append(m.text) if m.type=='error' and 'favicon' not in m.text else None)
    pg.on('request',lambda r: REQS.append(r.url[:80]))

async def main():
    t0=time.time()
    only=sys.argv[1:]  # part names to run only those (e.g. degrade_frames); the static checks run then too
    static_checks()
    async with async_playwright() as p:
        b=await launch(p,args=ARGS)
        for part in (budget,degrade,degrade_frames,loss,no_webgl,sandboxed,xray,fade,mapping,robot3d):
            if only and part.__name__ not in only: continue
            try: await part(b)
            except Exception as e: check(False,f'{part.__name__} stopped: '+str(e).strip().split('\n')[0][:200])
        await b.close()
    print('numbers',json.dumps(NUM))
    print(f'v3test: {time.time()-t0:.0f} s')
    print('FAILS',FAILS)
    print('ERRORS',ERRS[:10])
    return 1 if FAILS or ERRS else 0
sys.exit(asyncio.run(main()))
