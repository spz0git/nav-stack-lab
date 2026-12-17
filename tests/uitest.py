# The workspace around the simulation, at 1440 × 900 (about 30 s): the timeline's replay and loop region, Runs (keep,
# compare, export and import, the previous-run ghost), the command palette, Layers, the URL hash round trip, the
# keyboard sheet's keys, dark mode's contrast, What's new, the How-it-works panels' MathML, the plot dock and its CSV,
# a replayed moving car drawn as a car, a replayed goal as it was then (2D and 3D), the 3D view (it draws exactly the shown state, live and in replay, and leaves
# the run byte-identical), the 3D view's controls (the 2D | 3D switch, the cameras by mouse, touch and keys, the tools
# in 3D, the hash, no WebGL, a lost context, contrast, focus order), the Changed badge, Response to agents' dimmed options for each controller, and the Basic level. The checks run in
# Advanced (the level is kept in the context's storage, so every page after the first opens in Advanced too). Each check asserts what the page
# shows or holds after the action, not only that nothing threw.
# Prints one summary line per area, then FAILS [...] (checks that did not hold) and ERRORS [...] (page and console
# errors); both [] when everything held.
#   python3 tests/uitest.py
import asyncio,json,os,re,sys,tempfile,time
from playwright.async_api import async_playwright
from _browser import launch,page_url,ROOT
FAILS=[]; AREA={'name':'','n':0,'bad':0}; SUMMARY=[]
def area(name):
    if AREA['name']: SUMMARY.append(f"{AREA['name']:16s} {AREA['n']-AREA['bad']}/{AREA['n']} checks held")
    AREA.update(name=name,n=0,bad=0)
    if name: print(f'--- {name}',flush=True)
def check(ok,msg):
    AREA['n']+=1; print(('ok   ' if ok else 'FAIL ')+msg,flush=True)
    if not ok: AREA['bad']+=1; FAILS.append(f"{AREA['name']}: {msg}")
VERSION=json.load(open(os.path.join(ROOT,'src','version.json')))['version']
# what the timeline and the status strip show
TL=r'''() => { const st=document.querySelector('#scrub').dataset.state, txt=document.querySelector('#scrubt').textContent,
  kv=[...document.querySelectorAll('#status .kv')].find(k=>k.firstChild.textContent==='t'), lp=document.querySelector('#tl-loop');
  const m=/^([\d.]+) \/ ([\d.]+) s/.exec(txt);
  return {state:st, txt, shown:m?+m[1]:null, end:m?+m[2]:null, statusT:kv?kv.querySelector('b').textContent:null,
    badge:!!document.querySelector('#status .st-replay'), hash:location.hash, loop:lp.hidden?null:lp.title,
    playing:document.querySelector('#scrub-play').getAttribute('aria-pressed'), t:window.__nav.S.t}; }'''
SCRUB=r'''(u) => { const r=document.querySelector('#scrubr'); r.value=String(Math.round(u*+r.max)); r.dispatchEvent(new Event('input',{bubbles:true})); }'''
START=r'''async (n) => { const N=window.__nav; document.querySelector('#run').click(); document.querySelector('#run').click(); await N.advance(n); return N.S.t; }'''
LAYERS=r'''() => ({...window.__nav.LAYERS})'''
# the contrast of an element's text against the background it sits on (the first opaque ancestor background, with
# translucent ones composited over it)
CONTRAST=r'''(sels) => {
  const rgba=s=>{const m=s.match(/[\d.]+/g)||[0,0,0,0]; return [+m[0],+m[1],+m[2],m[3]==null?1:+m[3]];};
  const lum=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
  const over=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1);
  const bgOf=el=>{const L=[]; for(let e=el;e;e=e.parentElement){const c=rgba(getComputedStyle(e).backgroundColor); if(c[3]>0) L.push(c); if(c[3]>=1) break;}
    let b=[255,255,255,1]; if(!L.length||L[L.length-1][3]<1) b=rgba(getComputedStyle(document.documentElement).backgroundColor); for(const c of L.reverse()) b=over(c,b); return b;};
  return sels.map(s=>{const el=document.querySelector(s); if(!el) return [s,null];
    const bg=bgOf(el), fg=over(rgba(getComputedStyle(el).color),bg), a=lum(fg), b=lum(bg);
    return [s,+((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)).toFixed(2)];});
}'''
async def blur(pg): await pg.evaluate('document.activeElement && document.activeElement.blur && document.activeElement.blur()')
# the page is 4 MB: after a long run with the 3D view drawing, loading it again takes over 8 s (the default timeout) on
# a CI runner, so a load gets 30 s
ADV=[]  # the pages whose checks need Advanced after every load
async def fresh(pg,h=''):
    await pg.goto(page_url(h),timeout=30000); await pg.wait_for_timeout(700)
    # On the CI runner Chromium has come back from a load with the file: page's storage empty (nightly, 2026-12-15): the main
    # page is put back in Advanced and the log says so. That the level is kept has its own check ("Advanced is kept across a reload").
    if pg in ADV and await pg.evaluate("document.querySelector('.layout').dataset.level")!='advanced':
        print('note the stored level was lost on this load; keys left:',await pg.evaluate("Object.keys(localStorage)"))
        await pg.evaluate("window.__nav.setLevel('advanced')"); await pg.wait_for_timeout(150)
async def tab(pg,t):
    await pg.click('#tab-'+t); await pg.wait_for_timeout(80)
# the 3D draw's snapshot against the shown state (exact numbers; a person's x, y; a car's th, len, wid)
def same3d(a,b,run=False):
    # run: the robot is drawn between ticks (think-first s17 r6), so it may lie up to one tick's motion from S.robot
    if not a or not b: return False
    if run:
        ra,rb=a['robot'],b['robot']
        if abs(ra['x']-rb['x'])>0.1 or abs(ra['y']-rb['y'])>0.1 or abs((ra['th']-rb['th']+3.1416)%6.2832-3.1416)>0.15: return False
        a=dict(a,robot=rb)
    k=lambda o:[o['x'],o['y'],o['th']]
    pe=lambda L:[[p['x'],p['y']]+([p['th'],p['len'],p['wid']] if p.get('car') else []) for p in L]
    return a['t']==b['t'] and a['tick']==b['tick'] and k(a['robot'])==k(b['robot']) and k(a['est'])==k(b['est']) and pe(a['peds'])==pe(b['peds'])
# Looking straight down from 6 m above the first car (1 m ≈ 150 px), the drawn pixels 3 cm inside its top's corners and
# 10 cm outside each corner and the middle of each edge: a box len × wid at th fills the first and none of the second
# (a disc of r 0.5 would miss the corners and cover the sides' outside points). A sample within 0.4 m of another
# person is left out: people walk the cars' lanes, and a person (1.7 m) covers a car (1.5 m) seen from above.
CAR_PX=r"""() => { const V=window.__v3, s=V.snapshot(), c=s && s.peds.find(p=>p.car);
  if (!c) return null;
  V.V3.setView(new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, -c.x,-c.y,-6,1]), Math.PI/4, 0.1, 50);
  const at=(a,b)=>{ const x=c.x+a*Math.cos(c.th)-b*Math.sin(c.th), y=c.y+a*Math.sin(c.th)+b*Math.cos(c.th), q=V.project(x,y,1.5);
    return s.peds.some(p=>p!==c && Math.hypot(p.x-x,p.y-y)<0.4) ? null : q && V.pixel(q[0],q[1]).slice(0,3); };
  const L=c.len/2, Wd=c.wid/2, top=[], out=[];
  for (const [sa,sb] of [[1,1],[1,-1],[-1,1],[-1,-1]]) { top.push(at(sa*(L-0.03),sb*(Wd-0.03))); out.push(at(sa*(L+0.1),sb*(Wd+0.1))); }
  for (const [a,b] of [[L+0.1,0],[-L-0.1,0],[0,Wd+0.1],[0,-Wd-0.1]]) out.push(at(a,b));
  V.V3.defaultView(); V.draw();
  return {car:c, top:top.filter(Boolean), floor:out.filter(Boolean), sides:out.slice(6).filter(Boolean).length}; }"""
def car_ok(px,cars):
    far=lambda p,q: sum(abs(a-b) for a,b in zip(p,q))>90
    c=px and px['car']
    return bool(c and cars) and all(abs(c[k]-cars[0][k])<1e-9 for k in ('x','y','th','len','wid')) and len(px['top'])>=2 and len(px['floor'])>=4 and px['sides']>=1 and all(far(t,f) for t in px['top'] for f in px['floor'])
# one run of s4 r1: seed 7, the level, advance(4) to secs, 3D drawn after each when on; the state as in
# tests/node/view3d.test.mjs, the planner's wall-clock " · N ms" masked. With per 'mapping' (s16 r7) the robot's map
# S.lo is compared too, and builds counts the 3D view's builds of it
S4RUN=r"""async ({lv,secs,on,per}) => { const N=window.__nav, V=window.__v3; N.P.seed=7; N.loadLevel(lv);
  if (per) N.setParam('per', per, false);
  if (on) V.set('3d');
  document.querySelector('#run').click(); document.querySelector('#run').click();
  let draws=0, builds=new Set(); const n=Math.round(secs/0.05);
  for (let k=N.S.tick; k<n; k+=4) { await N.advance(4); if (on && V.draw()) draws++; if (on && per) builds.add(V.map().t); }
  const S=N.S, json=v=>JSON.stringify(v,(k,x)=>ArrayBuffer.isView(x)?Array.from(x):x);
  const rngs=Object.keys(S).filter(k=>/^rng/.test(k)).sort().map(k=>[k,S[k]?S[k].u():null]);
  const state=json({robot:S.robot, est:S.est, t:S.t, tick:S.tick, coll:S.coll, collPed:S.collPed, dist:S.dist, errSq:S.errSq, cteSq:S.cteSq,
    log:S.log.map(l=>({...l, msg:l.msg.replace(/ · \d+ ms\b/g,' · _ ms')})), scan:S.scan, plan:S.plan, rngs, lo: per ? S.lo : null});
  const gl=V.state().gl; V.set('2d');
  return {state, draws, builds: builds.size, gl: on ? gl : true}; }"""
# ---- 3D controls (docs/specs/3d-view.md, ux: s1, s7–s10, s12 r4–r6): the switch, the cameras by mouse, touch and
# keyboard, the tools in 3D, the hash and the remembered view, no WebGL and a lost context, contrast and focus order
CAMS=r'''() => window.__v3.cam()'''
# the shown camera pose against the robot: where the camera is, where it looks (unit vector), its field of view
POSE=r'''() => { const c=window.__v3.cam(), [ex,ey,ez,tx,ty,tz,fov]=c.cur, d=Math.hypot(tx-ex,ty-ey,tz-ez), r=window.__nav.S.robot;
  return {e:[ex,ey,ez], f:[(tx-ex)/d,(ty-ey)/d,(tz-ez)/d], fov, r:[r.x,r.y,r.th], mode:c.mode, tween:c.tween, c}; }'''
FRAMES=r'''(n) => new Promise(res => { let k=0; const f=()=>(++k>=n ? res() : requestAnimationFrame(f)); requestAnimationFrame(f); })'''
TOAST=r'''() => { const t=document.querySelector('#toast'); return t && !t.hidden ? t.textContent : ''; }'''
CENTER=r'''() => { const r=document.querySelector('#map3d').getBoundingClientRect(); return [r.x+r.width/2, r.y+r.height/2, r.width, r.height, r.x, r.y]; }'''
NOTE_3D='The simulation is flat (2D). Heights are drawn, not sensed: the lidar sees one flat slice at 0.40 m; the sonar and radar are flat too.'
LABEL_3D='3D view of the robot and its world. Drag to turn, pinch or scroll to zoom, tap the floor to add a goal; arrows turn, plus and minus zoom.'
# contrast of two CSS colours (WCAG)
LUM=r'''(pairs) => { const cv=document.createElement('canvas').getContext('2d');
  const rgb=s=>{cv.fillStyle='#000'; cv.fillStyle=s; const h=cv.fillStyle; if(h[0]==='#') return [1,3,5].map(i=>parseInt(h.slice(i,i+2),16)); return h.match(/[\d.]+/g).slice(0,3).map(Number);};
  const L=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
  const cs=getComputedStyle(document.documentElement), tok=n=>cs.getPropertyValue('--'+n).trim();
  return pairs.map(([a,b])=>{const x=L(rgb(tok(a))), y=L(rgb(tok(b))); return [a,b,+((Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)).toFixed(2)];}); }'''
def near(a,b,tol=1e-6): return all(abs(x-y)<=tol for x,y in zip(a,b))
async def frames(pg,n=3): await pg.evaluate(FRAMES,n)
async def settle(pg): await pg.wait_for_timeout(380); await frames(pg,2)
async def drag(pg,x0,y0,dx,dy,button='left',steps=8):
    await pg.mouse.move(x0,y0); await pg.mouse.down(button=button)
    await pg.mouse.move(x0+dx,y0+dy,steps=steps); await pg.mouse.up(button=button); await frames(pg,2)
# think-first s6, s9, s10, s11, s12, s13, s14: the Basic level's first screen, the Edit map menu, the estimator seg, the
# links that open Advanced. Each context is fresh, so the page opens in Basic with the hint not yet dismissed.
VIS="""(q) => { const e = document.querySelector(q); return !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0 }"""
async def basicux(b,watch):
    area('Basic UX')
    async def new(w=1440,h=900,scheme='light',hash=''):
        ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme=scheme,has_touch=w<700,is_mobile=w<700); pg=await ctx.new_page(); watch(pg)
        await pg.goto(page_url(hash)); await pg.wait_for_timeout(700); return ctx,pg
    # s6 r1-r3: the hint's controls; Start lesson 1 opens the same lesson as Start here's button and hides the hint for good
    ctx,pg=await new()
    r=await pg.evaluate("(()=>{const h=document.querySelector('#firstrun'),b=[...h.querySelectorAll('button')];return {first:b[0].id,vis:getComputedStyle(h).display!=='none',adv:!!document.querySelector('#firstrun-adv[data-adv]')}})()")
    check(r['first']=='firstrun-start' and r['vis'] and r['adv'],f's6 r1: the hint shows in Basic with the button first in tab order ({r})')
    await pg.click('#firstrun-start'); await pg.wait_for_timeout(400)
    a=await pg.evaluate("[window.__an.lessonOpen, getComputedStyle(document.querySelector('#firstrun')).display, localStorage.getItem('nav-stack-lab.firstrun')]")
    await ctx.close(); ctx,pg=await new(); await pg.click('#tab-learn'); await pg.wait_for_timeout(300); await pg.click('#path-start'); await pg.wait_for_timeout(300)
    b0=await pg.evaluate('window.__an.lessonOpen')
    check(a[0] and a[0]==b0 and a[1]=='none' and a[2]=='1',f's6 r2: Start lesson 1 opens the lesson Start here\'s button opens ({a[0]} vs {b0}), hides the hint and stores it ({a})')
    await ctx.close()
    ctx,pg=await new(); await pg.click('#firstrun-x'); await pg.wait_for_timeout(100)
    g1=await pg.evaluate("document.querySelector('#firstrun').hidden"); await pg.reload(); await pg.wait_for_timeout(700)
    g2=await pg.evaluate("document.querySelector('#firstrun').hidden")
    check(g1 and g2,f's6 r3: Got it hides the hint, and it stays hidden after a reload ({g1}, {g2})')
    await ctx.close()
    # fonts loaded and two frames drawn first, so the layout no longer moves under the click; then the stored flag, then a reload
    ctx,pg=await new(); await pg.evaluate("document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))")
    await pg.click('#run')
    try: await pg.wait_for_function("localStorage.getItem('nav-stack-lab.firstrun')==='1'",timeout=3000)
    except Exception: pass
    r0=await pg.evaluate("[document.querySelector('#run').textContent, localStorage.getItem('nav-stack-lab.firstrun'), document.querySelector('#firstrun').hidden]")
    await pg.reload(); await pg.wait_for_timeout(700)
    r1=await pg.evaluate("document.querySelector('#firstrun').hidden")
    check(r0[1]=='1' and r1,f's6 r3: Run hides the hint for later visits too (after the click: button, stored, hidden {r0}; after a reload hidden {r1})')
    await ctx.close()
    # s6 r5, s14 r2: Advanced hides the hint; Open full simulator switches to Advanced
    ctx,pg=await new(); await pg.click('#firstrun-adv'); await pg.wait_for_timeout(200)
    r=await pg.evaluate("[window.__nav.level(), getComputedStyle(document.querySelector('#firstrun')).display]")
    check(r==['advanced','none'],f's14 r2: Open full simulator switches to Advanced and the hint goes ({r})')
    # s14 r4: the switch stays: aria-pressed in Advanced, again returns to Basic
    r=[await pg.evaluate(VIS,'#tg-adv'), await pg.get_attribute('#tg-adv','aria-pressed'), await pg.inner_text('#tg-adv')]
    await pg.click('#tg-adv'); await pg.wait_for_timeout(150); r.append(await pg.evaluate('window.__nav.level()'))
    check(r==[True,'true','Full simulator','basic'],f's14 r1, r4: Full simulator is visible, pressed in Advanced, and pressing it again returns to Basic ({r})')
    r=await pg.evaluate("[document.querySelector('#tg-adv').title, document.querySelector('#vm-adv').textContent]")
    check(r==['Advanced: every tab, setting, plot and the event log','Full simulator (Advanced): every tab, setting and plot'],f's14 r3: the switch and View\'s row use the same words ({r})')
    r=await pg.evaluate("document.querySelector('#pane .adv-more').textContent")
    check(r=='More tabs (Sensors, Mission, Vehicle) and plots in the full simulator','s14 r3: the pane note says "'+r+'"')
    # s14 r4 and s6 r5: with a lesson open the switch is still there, the hint is not
    await pg.evaluate("window.__an.setUIMode('learn'); window.__an.openLesson('intro:0')"); await pg.wait_for_timeout(300)
    r=[await pg.evaluate(VIS,'#tg-adv'), await pg.evaluate("getComputedStyle(document.querySelector('#firstrun')).display")]
    check(r==[True,'none'],f's6 r5, s14 r4: with a lesson open Full simulator shows and the hint does not ({r})')
    r=[await pg.evaluate(VIS,q) for q in ('#speed','#scrub','#pausec','.tele-log')]
    check(all(r),f's13 r2: with a lesson open the speed menu, recording row, Pause on contact and event log show ({r})')
    await ctx.close()
    # s13 r1 at the three widths; s14 r1 at 375 and 1440; light and dark
    for w,h in ((375,812),(760,900),(1440,900)):
        for scheme in ('light','dark'):
            ctx,pg=await new(w,h,scheme)
            r=[await pg.evaluate(VIS,q) for q in ('#speed','#scrub','#pausec','.tele-log')]
            check(r==[True,False,False,False],f's13 r1: Basic with no lesson shows the speed menu and hides the scrubber, Pause on contact and event log at {w} px, {scheme} ({r})')
            if w!=760:
                r=await pg.evaluate("(()=>{const e=document.querySelector('#tg-adv'),r=e.getBoundingClientRect(),h=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return [getComputedStyle(e).display!=='none',r.width>0&&r.right<=innerWidth&&r.left>=0,e===h||e.contains(h),!!e.closest('#appbar')]})()")
                check(all(r),f's14 r1: Full simulator is in the app bar, on screen and not covered at {w} px, {scheme} ({r})')
                await pg.focus('#modesel button')
                order=[]
                for _ in range(6):
                    await pg.keyboard.press('Tab'); order.append(await pg.evaluate("document.activeElement.id"))
                check('tg-adv' in order,f's14 r1: Tab reaches Full simulator at {w} px, {scheme} ({order})')
            await ctx.close()
    # s9, s12 r1: the Edit map menu at 1440 px
    ctx,pg=await new()
    r=await pg.evaluate("""(()=>{const bar=document.querySelector('#maptools'),vis=e=>getComputedStyle(e).display!=='none'&&e.getClientRects().length>0,
      shown=[...bar.querySelectorAll('button')].filter(vis).map(b=>b.getAttribute('aria-label')),e=document.querySelector('#mt-edit');
      return {shown,hp:e.getAttribute('aria-haspopup'),ex:e.getAttribute('aria-expanded'),menuVis:document.querySelector('#mt-menu').classList.contains('open')}})()""")
    check(r['shown']==['Select','Goal','Goal with heading','Edit map'] and r['hp']=='menu' and r['ex']=='false' and not r['menuVis'],f's9 r1: Basic shows Select, Goal, Goal with heading and Edit map ({r})')
    order=[]; await pg.focus('#maptools [data-tool="select"]')
    order.append(await pg.evaluate("document.activeElement.getAttribute('aria-label')"))
    for _ in range(3):
        await pg.keyboard.press('Tab'); order.append(await pg.evaluate("document.activeElement.getAttribute('aria-label')"))
    ring=await pg.evaluate("(()=>{const e=document.activeElement,c=getComputedStyle(e);return [c.outlineStyle,parseFloat(c.outlineWidth)]})()")
    check(order==['Select','Goal','Goal with heading','Edit map'] and ring[0]!='none' and ring[1]>=2,f's12 r1: tab order Select, Goal, Goal with heading, Edit map, with a focus ring ({order}, {ring})')
    await pg.keyboard.press('Enter'); await pg.wait_for_timeout(100)
    r=await pg.evaluate("""(()=>{const m=document.querySelector('#mt-menu');return {open:m.classList.contains('open'),role:m.getAttribute('role'),ex:document.querySelector('#mt-edit').getAttribute('aria-expanded'),
      items:[...m.querySelectorAll('button')].map(b=>[b.getAttribute('aria-label'),b.dataset.tool||b.id,b.getAttribute('role')])}})()""")
    want=[['Kidnap','kidnap','menuitem'],['Beacon on/off','beacon','menuitem'],['Paint obstacles','paint','menuitem'],['Erase obstacles','erase','menuitem'],['Clear goals and trails','clearwp','menuitem']]
    check(r['open'] and r['role']=='menu' and r['ex']=='true' and r['items']==want,f's9 r2: Enter opens the menu with the five existing buttons, each named ({r})')
    seq=[]
    for k in ('ArrowDown','ArrowDown','ArrowUp','End','Home'):
        await pg.keyboard.press(k); seq.append(await pg.evaluate("document.activeElement.getAttribute('aria-label')"))
    check(seq==['Beacon on/off','Paint obstacles','Beacon on/off','Clear goals and trails','Kidnap'],f's9 r3: the arrow keys, Home and End move between items ({seq})')
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
    r=await pg.evaluate("[document.querySelector('#mt-menu').classList.contains('open'),document.activeElement.id,document.querySelector('#map').dataset.tool]")
    check(r==[False,'mt-edit','wp'],f's9 r3: Esc closes the menu, focus returns to Edit map, the tool stays Goal ({r})')
    await pg.click('#mt-edit'); await pg.mouse.click(700,500); await pg.wait_for_timeout(80)
    check(not await pg.evaluate("document.querySelector('#mt-menu').classList.contains('open')"),'s9 r3: a tap outside closes the menu')
    await pg.click('#mt-edit'); await pg.click('#mt-menu [data-tool="paint"]'); await pg.wait_for_timeout(100)
    r=await pg.evaluate("[document.querySelector('#mt-menu').classList.contains('open'),document.activeElement.id,document.querySelector('#mt-edit').getAttribute('aria-pressed'),document.querySelector('#mt-edit').getAttribute('aria-label'),document.querySelector('#map').dataset.tool]")
    check(r==[False,'mt-edit','true','Edit map: Paint obstacles is on','paint'],f's9 r3, r4: choosing Paint closes the menu, focus returns, Edit map is pressed with its name ({r})')
    await pg.keyboard.press('Escape')
    got=[]
    for key,tool in (('k','kidnap'),('b','beacon'),('w','paint'),('e','erase')):
        await blur(pg); await pg.keyboard.press(key); await pg.wait_for_timeout(60)
        got.append((tool,await pg.evaluate("[document.querySelector('#map').dataset.tool,document.querySelector('#mt-edit').getAttribute('aria-pressed'),document.querySelector('#mt-edit').getAttribute('aria-label')]")))
        await pg.keyboard.press('Escape')
    check(all(t[1][0]==t[0] and t[1][1]=='true' and t[1][2].startswith('Edit map: ') for t in got),f's9 r5: K, B, W and E pick their tools in Basic and Edit map shows them ({got})')
    await blur(pg); await pg.keyboard.press('Control+k'); await pg.wait_for_timeout(200); await pg.keyboard.type('Tool: Kidnap'); await pg.wait_for_timeout(200); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(150)
    check(await pg.evaluate("document.querySelector('#map').dataset.tool")=='kidnap','s9 r5: the palette\'s Kidnap command selects the tool in Basic')
    await pg.keyboard.press('Escape')
    await pg.evaluate("window.__nav.setLevel('advanced')"); await pg.wait_for_timeout(150)
    r=await pg.evaluate("""(()=>{const vis=e=>getComputedStyle(e).display!=='none'&&e.getClientRects().length>0,bar=document.querySelector('#maptools');
      return [[...bar.querySelectorAll('button')].filter(vis).map(b=>b.getAttribute('aria-label')),vis(document.querySelector('#mt-edit')),document.querySelector('#clearwp').getAttribute('role')]})()""")
    check(r[0]==['Select','Goal','Goal with heading','Kidnap','Beacon on/off','Paint obstacles','Erase obstacles','Clear goals and trails'] and not r[1] and r[2] is None,f's9 r1: Advanced keeps today\'s toolbar and has no Edit map ({r})')
    await ctx.close()
    # s10: the estimator seg in Basic and Advanced, and a hidden estimator that a Try selects
    ctx,pg=await new()
    seg="[...document.querySelectorAll('#pane .seg[data-k=\"loc\"] button')].map(b=>b.textContent+(b.getAttribute('aria-pressed')==='true'?'*':''))"
    r=await pg.evaluate(seg)
    check(r==['Ground truth*','Dead reckoning','EKF','Particle filter'],f's10 r1: Basic offers four estimators ({r})')
    await pg.evaluate("window.__nav.tryGo({set:{loc:'slam'}})"); await pg.wait_for_timeout(300)
    r=await pg.evaluate(seg)
    check(r==['Ground truth','Dead reckoning','EKF','Particle filter','EKF-SLAM*'] and await pg.evaluate('window.__nav.level()')=='basic',f's10 r2: a Try that selects EKF-SLAM shows it pressed in Basic, and the level stays Basic ({r})')
    await pg.evaluate("window.__nav.tryGo({set:{loc:'ekf'}})"); await pg.wait_for_timeout(200)
    check(len(await pg.evaluate(seg))==4,'s10 r2: choosing a Basic estimator again drops the hidden button')
    await pg.evaluate("window.__nav.setLevel('advanced')"); await pg.wait_for_timeout(200)
    r=await pg.evaluate(seg)
    check(len(r)==7 and r[-1]=='Your code',f's10 r1: Advanced shows all seven estimators ({r})')
    await ctx.close()
    # s11 r2: a link that sets EKF-SLAM opens Advanced with the new toast
    h='#l=L1&seed=7&loc=slam'
    ctx,pg=await new(hash=h)
    r=[await pg.evaluate('window.__nav.level()'),await pg.evaluate(TOAST)]
    check(r==['advanced','Switched to the full simulator (Advanced) to show “Estimator: EKF-SLAM” from the link'],f's11 r2: a link that sets EKF-SLAM opens Advanced with its toast ({r}; link {h})')
    await ctx.close()
    ctx,pg=await new(hash='#l=L5')
    check(await pg.evaluate('window.__nav.level()')=='basic','s11 r2: a link that sets nothing hidden stays in Basic')
    await ctx.close()

async def controls3d(b,watch):
    area('3D controls')
    ctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme='light'); pg=await ctx.new_page(); watch(pg)
    await fresh(pg)
    # s1 r1, r2: the switch first in the view buttons, with its words and tooltips
    sw=await pg.evaluate('''() => { const v=document.querySelector('.mapview:not(.mv-top)'), d=v.firstElementChild;
      return {id:d.id, cls:d.className, role:d.getAttribute('role'), label:d.getAttribute('aria-label'),
        b:[...d.querySelectorAll('button')].map(x=>[x.id,x.textContent,x.title,x.getAttribute('aria-pressed')])}; }''')
    check(sw['id']=='mv-dim' and sw['cls']=='seg sm' and sw['role']=='group' and sw['label']=='Map view'
          and sw['b']==[['mv-2d','2D','2D map (D)','true'],['mv-3d','3D','3D view (D)','false']],f's1 r1, r2: the view bar begins with the 2D | 3D switch: {sw}')
    box2=await pg.evaluate("(r => [r.x,r.y,r.width,r.height])(document.querySelector('#map').getBoundingClientRect())")
    st=await pg.evaluate("(document.querySelector('#mv-3d').click(), [document.querySelector('#v3-wait') && !document.querySelector('#v3-wait').hidden, document.querySelector('#v3-wait') && document.querySelector('#v3-wait').textContent])")
    check(st==[True,'Building the 3D view…'],f's1 r4: pressing 3D shows "Building the 3D view…" until the first frame ({st})')
    await frames(pg,4)
    r=await pg.evaluate('''() => { const m=document.querySelector('#map'), c=document.querySelector('#map3d'), w=document.querySelector('#v3-wait'), r=c.getBoundingClientRect(), wr=w.getBoundingClientRect();
      return {mapHidden:m.hidden, box:[r.x,r.y,r.width,r.height], wait:w.hidden, pressed:[document.querySelector('#mv-2d').getAttribute('aria-pressed'), document.querySelector('#mv-3d').getAttribute('aria-pressed')], state:window.__v3.state()}; }''')
    check(r['mapHidden'] and near(r['box'],box2,0.5),f's1 r3: in 3D #map is hidden and #map3d takes its box {[round(v) for v in r["box"]]} (2D {[round(v) for v in box2]})')
    check(r['wait'] and r['pressed']==['false','true'] and r['state']['mode']=='3d',f's1 r4: the wait is gone after the first frame; the switch shows 3D pressed {r["pressed"]}')
    # s1 r3: only the shown view draws: the 2D map's pixels stay while 3D runs; 3D draws nothing in 2D, Analyze or the phone's Learn
    px0=await pg.evaluate("document.querySelector('#map').toDataURL().length+':'+document.querySelector('#map').toDataURL().slice(-64)")
    await pg.evaluate("document.querySelector('#run').click()"); await pg.wait_for_timeout(800); await pg.evaluate("document.querySelector('#run').click()")
    px1=await pg.evaluate("document.querySelector('#map').toDataURL().length+':'+document.querySelector('#map').toDataURL().slice(-64)")
    n3=await pg.evaluate('window.__v3.stats().n')
    check(px0==px1 and n3>5,f's1 r3: while 3D shows and the robot drives, the 2D map draws nothing (its pixels unchanged); 3D drew {n3} frames')
    async def n3d_while(setup,undo):
        await pg.evaluate(setup); await pg.evaluate('window.__v3.statsReset()')
        await pg.evaluate("document.querySelector('#run').click()"); await pg.wait_for_timeout(700); await pg.evaluate("document.querySelector('#run').click()")
        n=await pg.evaluate('window.__v3.stats().n'); await pg.evaluate(undo); await frames(pg,2); return n
    await blur(pg)
    n_an=await n3d_while("window.__an.setMode('an')","window.__an.setMode('sim')")
    await pg.evaluate("window.__v3.set('2d')")
    n_2d=await n3d_while("0","0")
    await pg.evaluate("window.__v3.set('3d')")
    check(n_an==0 and n_2d==0,f's1 r3: 3D draws 0 frames in Analyze ({n_an}) and while 2D shows ({n_2d})')
    # s1 r2: D toggles, not from a text field nor in Analyze
    await blur(pg); await pg.keyboard.press('d'); await frames(pg,2); d1=await pg.evaluate('window.__v3.state().mode')
    await pg.keyboard.press('d'); await frames(pg,2); d2=await pg.evaluate('window.__v3.state().mode')
    await pg.evaluate("(() => { const i=document.createElement('input'); i.id='uit-in'; document.body.appendChild(i); i.focus(); })()")
    await pg.keyboard.press('d'); d3=await pg.evaluate('window.__v3.state().mode')
    await pg.evaluate("document.querySelector('#uit-in').remove()"); await blur(pg)
    await pg.keyboard.press('a'); await pg.wait_for_timeout(200); await pg.keyboard.press('d'); d4=await pg.evaluate('window.__v3.state().mode')
    await pg.keyboard.press('a'); await pg.wait_for_timeout(200)
    check([d1,d2,d3,d4]==['2d','3d','3d','3d'],f's1 r2: D toggles 3D → 2D → 3D; typed in a text field or in Analyze it does nothing ({[d1,d2,d3,d4]})')

    # s7 r1: the camera segment at the view's bottom left, its words; C cycles
    seg=await pg.evaluate('''() => { const s=document.querySelector('#v3-cam'), r=s.getBoundingClientRect(), m=document.querySelector('#map3d').getBoundingClientRect();
      return {txt:[...s.querySelectorAll('button')].map(b=>b.innerText.trim()).join(' · '), left:r.left-m.left, bottom:m.bottom-r.bottom, w:m.width, h:m.height, hidden:s.hidden, pressed:s.querySelector('[aria-pressed="true"]').dataset.cam}; }''')
    check(not seg['hidden'] and seg['txt']=="Orbit · Chase · Robot's eye" and seg['pressed']=='orbit',f's7 r1: the camera segment reads "{seg["txt"]}", Orbit pressed')
    check(seg['left']<seg['w']*0.25 and 0<=seg['bottom']<seg['h']*0.3,f"s7 r1: it sits at the view's bottom left ({seg['left']:.0f} px from the left, {seg['bottom']:.0f} px from the bottom)")
    # s7 r2: the default orbit: the world's centre, 45°, pitch 55°, from the south, the least distance that shows the whole world
    W,H=(await pg.evaluate('window.__nav.world'))[:2]
    o=await pg.evaluate('''([W,H]) => { const c=window.__v3.cam(), cv=document.querySelector('#map3d').getBoundingClientRect(), A=window.__v3.V3, hw=window.__nav.HEIGHTS ? window.__nav.HEIGHTS.wall : 2.2;
      const ins=()=>{ let ok=true; for (let i=0;i<8;i++) { const q=A.project(i&1?W:0, i&2?H:0, i&4?hw:0); ok=ok && q && q[0]>=cv.left-1 && q[0]<=cv.right+1 && q[1]>=cv.top-1 && q[1]<=cv.bottom+1; } return ok; };
      return {o:c.orbit, d0:c.d0, fov:c.cur[6], all:ins()}; }''',[W,H])
    oo=o['o']
    check(oo['yaw']==-90 and oo['pitch']==55 and o['fov']==45 and abs(oo['tx']-W/2)<1e-9 and abs(oo['ty']-H/2)<1e-9 and o['all'],
          f"s7 r2: Orbit's default: yaw {oo['yaw']} (from the south), pitch {oo['pitch']}°, 45° field ({o['fov']}), target the centre ({oo['tx']}, {oo['ty']}), every corner of the world on screen")
    tight=await pg.evaluate('''([W,H]) => { const A=window.__v3.V3, c=window.__v3.cam(), o=c.orbit, cv=document.querySelector('#map3d').getBoundingClientRect(), hw=2.2, m=new Float32Array(16);
      const p=o.pitch*Math.PI/180, y=o.yaw*Math.PI/180, d=o.dist*0.97, ex=o.tx+d*Math.cos(p)*Math.cos(y), ey=o.ty+d*Math.cos(p)*Math.sin(y), ez=d*Math.sin(p);
      let fx=o.tx-ex,fy=o.ty-ey,fz=-ez; const fl=Math.hypot(fx,fy,fz); fx/=fl;fy/=fl;fz/=fl; let sx=fy,sy=-fx; const sl=Math.hypot(sx,sy); sx/=sl; sy/=sl; const ux=-sy*fz, uy=sx*fz, uz=sx*fy-sy*fx;
      m.set([sx,ux,-fx,0, sy,uy,-fy,0, 0,uz,-fz,0, -(sx*ex+sy*ey), -(ux*ex+uy*ey+uz*ez), fx*ex+fy*ey+fz*ez, 1]); A.setView(m, Math.PI/4, 0.1, 400);
      let out=0; for (let i=0;i<8;i++) { const q=A.project(i&1?W:0, i&2?H:0, i&4?hw:0); if (!q || q[0]<cv.left-1 || q[0]>cv.right+1 || q[1]<cv.top-1 || q[1]>cv.bottom+1) out++; }
      return out; }''',[W,H])
    await pg.evaluate("window.__v3.V3.defaultView()")
    check(tight>0,f's7 r2: 3 % closer, {tight} corner(s) leave the view: the default is the least distance')
    # s7 r6: mouse: left-drag turns, Shift-drag and right-drag pan, the wheel 1.1 a notch
    cx,cy,cw,ch,cl,ct=await pg.evaluate(CENTER)
    c0=(await pg.evaluate(CAMS))['orbit']
    await drag(pg,cx,cy,120,0)
    c1=(await pg.evaluate(CAMS))['orbit']
    check(abs(c1['yaw']-c0['yaw'])>20 and c1['tx']==c0['tx'] and c1['ty']==c0['ty'],f's7 r6: a left-drag of 120 px turns the orbit (yaw {c0["yaw"]:.1f} → {c1["yaw"]:.1f}°), target kept')
    await pg.keyboard.down('Shift'); await drag(pg,cx,cy,-80,40); await pg.keyboard.up('Shift')
    c2=(await pg.evaluate(CAMS))['orbit']
    check(c2['yaw']==c1['yaw'] and (abs(c2['tx']-c1['tx'])+abs(c2['ty']-c1['ty']))>0.5,f"s7 r6: Shift-drag pans (target ({c1['tx']:.2f}, {c1['ty']:.2f}) → ({c2['tx']:.2f}, {c2['ty']:.2f})), yaw kept")
    await drag(pg,cx,cy,60,-40,button='right')
    c3=(await pg.evaluate(CAMS))['orbit']
    check(c3['yaw']==c2['yaw'] and (abs(c3['tx']-c2['tx'])+abs(c3['ty']-c2['ty']))>0.3,'s7 r6: a right-drag pans too, yaw kept')
    d0=c3['dist']; await pg.mouse.move(cx,cy); await pg.mouse.wheel(0,-100); await frames(pg,2)
    d1=(await pg.evaluate(CAMS))['orbit']['dist']
    check(abs(d0/d1-1.1)<1e-9,f's7 r6: one wheel notch zooms 1.1× ({d0:.3f} → {d1:.3f} m)')
    # s7 r3: the orbit's limits
    await drag(pg,cx,cy,0,900,steps=20); p_hi=(await pg.evaluate(CAMS))['orbit']['pitch']
    await drag(pg,cx,cy-200,0,-900,steps=20); p_lo=(await pg.evaluate(CAMS))['orbit']['pitch']
    await pg.mouse.move(cx,cy)
    for _ in range(40): await pg.mouse.wheel(0,-300)
    await frames(pg,2); dn=await pg.evaluate(CAMS)
    for _ in range(40): await pg.mouse.wheel(0,300)
    await frames(pg,2); df=await pg.evaluate(CAMS)
    await pg.keyboard.down('Shift')
    for _ in range(6): await drag(pg,cx-300,cy,600,300,steps=6)
    await pg.keyboard.up('Shift'); tg=(await pg.evaluate(CAMS))['orbit']
    check(p_hi==89 and p_lo==10,f's7 r3: the orbit tilts between 10° and 89° (dragged to {p_lo}° and {p_hi}°)')
    check(abs(dn['orbit']['dist']-0.25*dn['d0'])<1e-9 and abs(df['orbit']['dist']-1.5*df['d0'])<1e-9,f"s7 r3: it zooms between 0.25 and 1.5 × the default ({dn['orbit']['dist']/dn['d0']:.3f}, {df['orbit']['dist']/df['d0']:.3f})")
    check(0<=tg['tx']<=W and 0<=tg['ty']<=H and (tg['tx'] in (0,W) or tg['ty'] in (0,H)),f"s7 r3: a long pan stops with the target on the world's edge ({tg['tx']:.2f}, {tg['ty']:.2f})")
    # s7 r1: 0 and ⤢ reset the camera (eased), ⤢ dimmed at the default
    await blur(pg); await pg.keyboard.press('0'); await settle(pg)
    o2=await pg.evaluate(CAMS)
    check(o2['orbit']['yaw']==-90 and o2['orbit']['pitch']==55 and abs(o2['orbit']['dist']-o2['d0'])<1e-9 and await pg.evaluate("document.querySelector('#mv-fit').disabled"),
          "s7 r1: 0 resets the orbit to its default, and ⤢ (Reset the camera) is dimmed there")
    await drag(pg,cx,cy,90,30); fit_on=await pg.evaluate("!document.querySelector('#mv-fit').disabled && document.querySelector('#mv-fit').title")
    await pg.click('#mv-fit'); await settle(pg); o3=await pg.evaluate(CAMS)
    check(fit_on=='Reset the camera (0)' and o3['orbit']['yaw']==-90 and o3['orbit']['pitch']==55,f"s7 r1: ⤢ ({fit_on!r}) resets it too")
    # s7 r8: keys with the canvas focused: ← → 15°, ↑ ↓ 5°, + − 1.25×, Shift+arrows 1 m
    await pg.focus('#map3d'); k0=(await pg.evaluate(CAMS))['orbit']
    for k in ['ArrowLeft','ArrowUp','+']: await pg.keyboard.press(k)
    await settle(pg); k1=(await pg.evaluate(CAMS))['orbit']
    await pg.keyboard.press('Shift+ArrowRight'); await pg.keyboard.press('Shift+ArrowUp'); await settle(pg); k2=(await pg.evaluate(CAMS))['orbit']
    await pg.keyboard.press('-'); await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowDown'); await settle(pg); k3=(await pg.evaluate(CAMS))['orbit']
    import math
    y=math.radians(k1['yaw']); want=(k1['tx']-math.sin(y)-math.cos(y), k1['ty']+math.cos(y)-math.sin(y))
    check(k1['yaw']==k0['yaw']-15 and k1['pitch']==k0['pitch']+5 and abs(k0['dist']/k1['dist']-1.25)<1e-9,f"s7 r8: ← turns 15° ({k0['yaw']} → {k1['yaw']}), ↑ tilts 5° ({k0['pitch']} → {k1['pitch']}), + zooms 1.25×")
    check(abs(k2['tx']-want[0])<1e-9 and abs(k2['ty']-want[1])<1e-9,f"s7 r8: Shift+→ and Shift+↑ pan 1 m right and 1 m ahead (target ({k2['tx']:.3f}, {k2['ty']:.3f}), expected ({want[0]:.3f}, {want[1]:.3f}))")
    check(k3['yaw']==k2['yaw']+15 and k3['pitch']==k2['pitch']-5 and abs(k3['dist']/k2['dist']-1.25)<1e-9,'s7 r8: → ↓ − undo the turn, the tilt and the zoom')
    # s7 r9: a change eases over 300 ms
    await pg.keyboard.press('0'); await settle(pg)
    await blur(pg); await pg.keyboard.press('c'); await pg.wait_for_timeout(90)
    e1=await pg.evaluate(POSE); await pg.wait_for_timeout(330); await frames(pg,2); e2=await pg.evaluate(POSE)
    mid=e1['tween'] and not near(e1['c']['cur'][:3],e1['c']['goal'][:3],1e-3)
    check(e1['mode']=='chase' and mid and not e2['tween'] and near(e2['c']['cur'],e2['c']['goal'],1e-9),f's7 r9: C moves to Chase over 300 ms (mid-way at 90 ms: {mid}; there at 420 ms: {not e2["tween"]})')
    # s7 r4: Chase: 4 m behind and 2.5 m above the true pose, pitch 25°, 60°
    p=e2; rx,ry,rth=p['r']
    behind=[rx-4*math.cos(rth),ry-4*math.sin(rth),2.5]
    pitch=-math.degrees(math.asin(p['f'][2])); hd=math.degrees(math.atan2(p['f'][1],p['f'][0])-rth)
    check(near(p['e'],behind,1e-6) and abs(pitch-25)<1e-6 and abs(((hd+180)%360)-180)<1e-6 and p['fov']==60 and await pg.evaluate("document.querySelector('#mv-follow').getAttribute('aria-pressed')")=='true',
          f"s7 r4: Chase sits 4 m behind and 2.5 m above the robot ({[round(v,3) for v in p['e']]} vs {[round(v,3) for v in behind]}), looks 25° down ({pitch:.2f}) along the heading, 60°; ◎ pressed")
    await drag(pg,cx,cy,1400,0,steps=30); y1=(await pg.evaluate(CAMS))['chase']['yaw']
    await drag(pg,cx,cy,-2800,0,steps=60); y2=(await pg.evaluate(CAMS))['chase']['yaw']
    await pg.mouse.move(cx,cy)
    for _ in range(30): await pg.mouse.wheel(0,-300)
    await frames(pg,2); dn=(await pg.evaluate(CAMS))['chase']['dist']
    for _ in range(30): await pg.mouse.wheel(0,300)
    await frames(pg,2); df=(await pg.evaluate(CAMS))['chase']['dist']
    check(y1==-180 and y2==180 and dn==1.5 and df==12,f's7 r4: dragging turns Chase up to ±180° about the robot ({y1}, {y2}); its distance stays 1.5–12 m ({dn}, {df})')
    # F and ◎ choose Chase (and again: back to Orbit)
    await blur(pg); await pg.keyboard.press('0'); await pg.keyboard.press('f'); await settle(pg); f1=(await pg.evaluate(CAMS))['mode']
    await pg.click('#mv-follow'); await settle(pg); f2=(await pg.evaluate(CAMS))['mode']
    await pg.click('#mv-follow'); await settle(pg); f3=(await pg.evaluate(CAMS))['mode']
    check([f1,f2,f3]==['orbit','chase','orbit'] or [f1,f2,f3]==['chase','orbit','chase'],f's7 r1: F and ◎ toggle Chase ({[f1,f2,f3]})')
    # s7 r5: Robot's eye
    await pg.evaluate("window.__v3.set('3d','eye')"); await pg.wait_for_timeout(10); await settle(pg)
    p=await pg.evaluate(POSE); rx,ry,rth=p['r']
    hd=math.degrees(math.atan2(p['f'][1],p['f'][0])-rth)
    check(near(p['e'],[rx,ry,0.6],1e-6) and abs(p['f'][2])<1e-9 and abs(((hd+180)%360)-180)<1e-6 and p['fov']==75,
          f"s7 r5: Robot's eye sits at the true pose at 0.6 m ({[round(v,3) for v in p['e']]}), looks along the heading, 75°")
    await drag(pg,cx,cy,2000,1200,steps=30); e1=(await pg.evaluate(CAMS))['eye']
    await drag(pg,cx,cy,-4000,-2400,steps=60); e2=(await pg.evaluate(CAMS))['eye']
    check(e1['yaw']==60 and e1['pitch']==30 and e2['yaw']==-60 and e2['pitch']==-30,f"s7 r5: dragging looks at most ±60° and ±30° ({e1['yaw']}/{e1['pitch']}, {e2['yaw']}/{e2['pitch']})")
    n0=await pg.evaluate('window.__nav.WPS.length')
    await pg.mouse.dblclick(cx,cy); await settle(pg); e3=(await pg.evaluate(CAMS))['eye']
    await pg.wait_for_timeout(350)
    check(e3['yaw']==0 and e3['pitch']==0 and await pg.evaluate('window.__nav.WPS.length')==n0,f"s7 r5: a double-click recentres the eye ({e3['yaw']}, {e3['pitch']}) and adds no goal")
    # s7 r9: with prefers-reduced-motion, cuts; Chase follows rigidly
    await pg.emulate_media(reduced_motion='reduce')
    await pg.evaluate("window.__v3.set('3d','orbit')"); await frames(pg,2); q=await pg.evaluate(CAMS)
    await pg.evaluate("window.__v3.set('3d','chase')"); await frames(pg,1)
    await pg.evaluate("document.querySelector('#run').click()")
    bad=await pg.evaluate('''async () => { let worst=0; for (let i=0;i<40;i++) { await new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0)));
        const c=window.__v3.cam(), rb=window.__v3.rb(); const ex=rb[0]-4*Math.cos(rb[2]), ey=rb[1]-4*Math.sin(rb[2]);
        worst=Math.max(worst, Math.hypot(c.cur[0]-ex, c.cur[1]-ey), c.tween?9:0); } return worst; }''')
    await pg.evaluate("document.querySelector('#run').click()")
    check(not q['tween'] and near(q['cur'],q['goal'],1e-9) and bad<1e-6,f's7 r9: with reduced motion a change cuts, and Chase follows the robot rigidly (largest offset {bad:.2e} m over 40 frames)')
    await pg.emulate_media(reduced_motion='no-preference')
    await pg.evaluate("window.__v3.set('3d','orbit')"); await settle(pg)

    # s8 r1: Goal: a tap adds a goal where its ray meets the floor, through the 2D handler
    await pg.evaluate("window.__nav.loadLevel(0)"); await settle(pg)
    cx,cy,cw,ch,cl,ct=await pg.evaluate(CENTER)
    pt=[cl+cw*0.62,ct+ch*0.72]
    want=await pg.evaluate('([x,y]) => window.__v3.pick(x,y)',pt)
    n0=await pg.evaluate('window.__nav.WPS.length')
    await pg.mouse.move(*pt); await pg.mouse.down(); await pg.mouse.move(pt[0]+3,pt[1]+1); await pg.mouse.up(); await frames(pg,2)
    w=await pg.evaluate('([x,y]) => window.__nav.WPS.find(w=>Math.abs(w.x-x)<1e-3 && Math.abs(w.y-y)<1e-3) || null',want)
    check(w is not None and await pg.evaluate('window.__nav.WPS.length')==n0+1,f"s8 r1, s7 r6: a click that moves 3 px adds a goal at the floor point under it ({w and round(w['x'],3)}, {w and round(w['y'],3)})")
    n1=await pg.evaluate('window.__nav.WPS.length')
    await drag(pg,pt[0],pt[1],8,0); n2=await pg.evaluate('window.__nav.WPS.length')
    check(n2==n1,f's7 r6: a press that moves 8 px turns instead and adds no goal ({n1} → {n2})')
    # s8 r2: a ray above the horizon adds nothing and says so for 2 s
    await pg.evaluate("window.__v3.set('3d','eye')"); await settle(pg)
    await pg.mouse.click(cx,ct+8); await pg.wait_for_timeout(400)
    tst=await pg.evaluate(TOAST); n3=await pg.evaluate('window.__nav.WPS.length')
    await pg.wait_for_timeout(2000); tst2=await pg.evaluate(TOAST)
    check(n3==n2 and tst=='Tap the floor to add a goal' and tst2=='',f's8 r2: a tap on the sky adds nothing and toasts "{tst}" for 2 s (then "{tst2}")')
    await pg.evaluate("window.__v3.set('3d','orbit')"); await settle(pg)
    # Select: the robot under the pointer, through mapPick(x, y, 18)
    await blur(pg); await pg.keyboard.press('v')
    rp=await pg.evaluate("(r => window.__v3.project(r.x, r.y, 0))(window.__nav.S.robot)")
    await pg.mouse.click(rp[0]+6,rp[1]-4); await pg.wait_for_timeout(150)
    sel=await pg.evaluate("[!document.querySelector('#selcard').hidden, document.querySelector('#sel-title').textContent]")
    check(sel==[True,'True pose'],f's8 r1: Select on the robot in 3D pins its card ({sel})')
    await pg.keyboard.press('Escape'); await pg.keyboard.press('Escape'); await pg.keyboard.press('g')
    # s8 r3: the other tools open the 2D map with the tool, and say so; their tooltips say it first
    tips=await pg.evaluate("[...document.querySelectorAll('#maptools [data-tool]')].map(b=>[b.dataset.tool,b.title])")
    ok=all(t.endswith('(opens the 2D map)')==(k not in ('select','wp')) for k,t in tips)
    check(ok,'s8 r3: in 3D the tooltips of Goal with heading, Kidnap, Beacon, Paint and Erase add "(opens the 2D map)": '+'; '.join(t for _,t in tips[2:4]))
    res=[]
    for key,tool,name in [('k','kidnap','Kidnap'),('w','paint','Paint obstacles')]:
        await pg.evaluate("window.__v3.set('3d')"); await blur(pg); await pg.keyboard.press(key); await pg.wait_for_timeout(100)
        res.append([await pg.evaluate("[window.__v3.state().mode, document.querySelector('#map').dataset.tool]"), await pg.evaluate(TOAST), tool, name])
        await pg.keyboard.press('Escape')
    await pg.evaluate("window.__v3.set('3d')"); await pg.click('#mt-edit'); await pg.click('#mt-menu [data-tool="erase"]'); await pg.wait_for_timeout(100)  # Basic folds Erase into Edit map
    res.append([await pg.evaluate("[window.__v3.state().mode, document.querySelector('#map').dataset.tool]"), await pg.evaluate(TOAST), 'erase', 'Erase obstacles'])
    await pg.keyboard.press('Escape')
    for (st,tool),t,want_tool,name in res:
        check(st=='2d' and tool==want_tool and t==f'{name} works on the 2D map',f's8 r3: {name} in 3D shows the 2D map with it active ({st}, {tool}) and toasts "{t}"')
    t2=await pg.evaluate("document.querySelector('#maptools [data-tool=\"kidnap\"]').title")
    check(t2=='Kidnap (K)','s8 r3: back in 2D the tooltips lose the note: '+t2)

    # s9 r1: the hash ends with view and cam in 3D, has neither in 2D
    await pg.evaluate("window.__v3.set('3d','orbit')"); await pg.wait_for_timeout(350); h1=await pg.evaluate('location.hash')
    await blur(pg); await pg.keyboard.press('c'); await pg.wait_for_timeout(350); h2=await pg.evaluate('location.hash')
    await pg.keyboard.press('d'); await pg.wait_for_timeout(350); h3=await pg.evaluate('location.hash')
    check(h1.endswith('&view=3d&cam=orbit') and h2.endswith('&view=3d&cam=chase') and 'view=' not in h3 and 'cam=' not in h3,f's9 r1: the hash ends "&view=3d&cam=orbit", then "…cam=chase" after C; in 2D neither ({h3[-30:]})')
    # s9 r3: the choice is kept in nav-stack-lab.layout
    await pg.keyboard.press('d'); await pg.wait_for_timeout(100)
    ws=await pg.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.layout')||'{}')")
    check(ws.get('view')=='3d' and ws.get('cam')=='chase',f"s9 r3: WS.view and WS.cam are saved in nav-stack-lab.layout ({ws.get('view')}, {ws.get('cam')})")
    # s9 r2: no setup hash: the remembered view; a setup hash decides (no view: 2D); invalid values are ignored
    out=[]
    for h in ['', '#learn', '#l=L1&seed=7', '#l=L2&seed=3&view=3d&cam=eye', '#l=L1&seed=7&view=4d&cam=eye', '#l=L1&seed=7&view=3d&cam=top']:
        await fresh(pg,h); out.append([h,(await pg.evaluate('window.__v3.state()'))])
    exp=[('3d','chase'),('3d','chase'),('2d',None),('3d','eye'),('2d',None),('3d','orbit')]
    good=all(s['mode']==m and (c is None or s['cam']==c) for (h,s),(m,c) in zip(out,exp))
    check(good,'s9 r2: remembered 3D/Chase opens with no setup hash and with #learn; a setup hash without view opens 2D; view=3d&cam=eye opens Eye; view=4d is 2D; cam=top is Orbit: '+str([(h,s['mode'],s['cam']) for h,s in out]))
    # a pasted link while open applies its view
    await pg.evaluate("location.hash='#l=L1&seed=7&view=3d&cam=eye'"); await pg.wait_for_timeout(500)
    s=await pg.evaluate('window.__v3.state()')
    check(s['mode']=='3d' and s['cam']=='eye',f's9 r2: a pasted link with view=3d&cam=eye shows Eye ({s})')
    # the first open is 2D
    ctx2=await b.new_context(viewport={'width':1440,'height':900}); pg2=await ctx2.new_page(); watch(pg2)
    await fresh(pg2); s=await pg2.evaluate('window.__v3.state()')
    check(s['mode']=='2d',f"s9: a browser's first open shows 2D ({s['mode']})")
    await ctx2.close()

    # s1 r4: a level change frames the new world and keeps the camera
    await fresh(pg,'#l=L1&seed=7&view=3d&cam=orbit'); await settle(pg)
    cx,cy,cw,ch,cl,ct=await pg.evaluate(CENTER)
    await drag(pg,cx,cy,100,40); await pg.evaluate("window.__v3.set('3d','chase')"); await settle(pg)
    await pg.evaluate("window.__nav.loadLevel(4)"); await settle(pg)
    a=await pg.evaluate(CAMS); W5,H5=(await pg.evaluate('window.__nav.world'))[:2]
    check(a['mode']=='chase' and a['orbit']['yaw']==-90 and a['orbit']['tx']==W5/2 and a['chase']=={'yaw':0,'pitch':25,'dist':4},f"s1 r4: after a level change the camera stays Chase and the framing is the new world's default")

    # s12 r4, r5, r6: the key in 3D; contrast in light and dark; the canvas's label and the focus order
    await pg.evaluate("window.__v3.set('3d','orbit')"); await pg.click('#mv-key'); await frames(pg,3)
    k=await pg.evaluate('''() => { const k=document.querySelector('#legend3d'), r=k.getBoundingClientRect(); return {first:k.firstElementChild && k.firstElementChild.textContent, n:k.querySelectorAll('span').length, shown:r.height>0}; }''')
    check(k['shown'] and k['first']==NOTE_3D and k['n']>=4,f"s12 r4: in 3D the key shows the note first, then {k['n']} entries")
    await pg.click('#mv-key')
    for scheme in ('light','dark'):
        await pg.emulate_media(color_scheme=scheme); await pg.wait_for_timeout(120)
        await pg.evaluate("window.__v3.fix(0.75, 30)"); await frames(pg,2)
        await pg.evaluate("document.querySelector('#v3-wait').hidden=false")
        txt=await pg.evaluate('''() => { const rgba=s=>{const m=s.match(/[\\d.]+/g)||[0,0,0,0]; return [+m[0],+m[1],+m[2],m[3]==null?1:+m[3]];};
          const lum=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
          const raise=rgba(getComputedStyle(document.querySelector('#v3-note')).getPropertyValue('--raise').trim().replace(/^#(..)(..)(..)$/,(m,a,b,c)=>`rgb(${parseInt(a,16)},${parseInt(b,16)},${parseInt(c,16)})`));
          const bgOf=el=>{for(let e=el;e;e=e.parentElement){const c=rgba(getComputedStyle(e).backgroundColor); if(c[3]>=1) return [c,e];} return [[255,255,255,1],null];};
          return ['#v3-note','#v3-chip','#v3-wait','#v3-cam button[aria-pressed="false"]','#v3-cam button[aria-pressed="true"]','#mv-2d','#mv-3d','.v3lost-box p'].map(s=>{const el=document.querySelector(s); if(!el) return [s,null];
            const [bg,host]=bgOf(el), fg=rgba(getComputedStyle(el).color), a=lum(fg), b=lum(bg), sel=el.closest('#v3-cam,#mv-dim');
            const onRaise=[...[0,1,2]].every(i=>Math.abs(bg[i]-raise[i])<1.5) || (host && host.matches('button[aria-pressed="true"]'));
            return [s,+((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)).toFixed(2), onRaise];}); }''')
        await pg.evaluate("document.querySelector('#v3-wait').hidden=true"); await pg.evaluate("window.__v3.fix()")
        bad=[t for t in txt if t[1] is None or t[1]<4.5 or not t[2]]
        check(not bad,f's12 r5 ({scheme}): text over the 3D view sits on --raise at ≥ 4.5:1: '+', '.join(f'{s} {c}' for s,c,_ in txt)+(f' — FAILING {bad}' if bad else ''))
        marks=await pg.evaluate(LUM,[[t,'map-bg'] for t in ['ink','accent','warn','amber','beacon','ok','radar','rose','muted','obst-edge']])
        lowm=[m for m in marks if m[2]<3]
        check(not lowm,f's12 r5 ({scheme}): every mark ≥ 3:1 against the lit floor: '+', '.join(f'{a} {c}' for a,_,c in marks)+(f' — FAILING {lowm}' if lowm else ''))
    await pg.emulate_media(color_scheme='light')
    a=await pg.evaluate("[document.querySelector('#map3d').getAttribute('tabindex'), document.querySelector('#map3d').getAttribute('aria-label')]")
    check(a==['0',LABEL_3D],f's12 r6: #map3d has tabindex 0 and its label ({a[0]})')
    order=await pg.evaluate('''() => { const all=[...document.querySelectorAll('.mapwrap button, .mapwrap canvas[tabindex], .mapwrap [tabindex="0"]')].filter(e=>e.offsetParent!==null && !e.disabled && e.tabIndex>=0);
      const tag=e=>e.closest('#maptools')?'tools':e.id==='map3d'?'canvas':e.closest('#v3-cam')?'camera':e.closest('.mapview')?'view':'other:'+(e.id||e.className);
      const out=[]; for (const e of all) { const t=tag(e); if (out[out.length-1]!==t) out.push(t); } return out; }''')
    check(order==['tools','canvas','view','camera'],f's12 r6: focus order in the view: {" → ".join(order)}')
    # the help sheet and the palette
    await blur(pg); await pg.keyboard.press('?'); await pg.wait_for_timeout(100)
    rows=await pg.evaluate('''() => [...document.querySelectorAll('#keysdlg section')].flatMap(s=>[...s.querySelectorAll('dt')].map(t=>[s.querySelector('h4').textContent, t.innerText.replace(/\\s+/g,' ').trim(), t.nextElementSibling.innerText]))''')
    await pg.keyboard.press('Escape')
    want=[['Map','D','2D ⇄ 3D'],['3D','Drag · wheel','Turn · zoom (Shift-drag pans)'],['3D','← → ↑ ↓ · + −','Turn, tilt, zoom (focus the 3D view)'],['3D','C','Next camera']]
    have=[r for r in want if r in rows]; we=[r for r in rows if r[0]=='Map' and r[1]=='W E']
    check(len(have)==4 and we,f'the keyboard sheet lists D, the 3D keys and W E ({len(have)}/4; W E: {we})')
    await pg.keyboard.press('Control+k'); await pg.wait_for_timeout(150)
    names=await pg.evaluate("window.__palItems ? window.__palItems().map(i=>i.name) : null")
    shown=[]
    for q in ('3D','2D map'):
        await pg.fill('#pal-q',q); await pg.wait_for_timeout(150)
        shown+=await pg.evaluate("[...document.querySelectorAll('#pal-list [role=option], #pal-list li')].map(e=>e.innerText.replace(/\\s+/g,' ').trim())")
    await pg.keyboard.press('Escape')
    need=['3D view','2D map','3D camera: Orbit','3D camera: Chase',"3D camera: Robot's eye"]
    check(all(any(s.startswith(n) for s in shown) for n in need),f'the palette offers {need}: {shown[:8]}')
    await ctx.close()

    # s7 r7: touch: one finger turns, pinch zooms, two fingers pan, a tap acts as the tool; and the phone's words
    ctx=await b.new_context(viewport={'width':375,'height':812},has_touch=True,is_mobile=True,color_scheme='light'); pg=await ctx.new_page(); watch(pg)
    await fresh(pg,'#l=L1&seed=7&view=3d&cam=orbit'); await settle(pg)
    cdp=await ctx.new_cdp_session(pg)
    cx,cy,cw,ch,cl,ct=await pg.evaluate(CENTER)
    ta=await pg.evaluate("getComputedStyle(document.querySelector('#map3d')).touchAction")
    seg=await pg.evaluate("[...document.querySelectorAll('#v3-cam button')].map(b=>b.innerText.trim()).join(' · ')")
    check(ta=='none' and seg=='Orbit · Chase · Eye',f's7 r1, r7: on a phone #map3d has touch-action {ta}; the segment reads "{seg}"')
    async def touch(kind,pts): await cdp.send('Input.dispatchTouchEvent',{'type':kind,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
    async def gesture(a,b,steps=8):
        await touch('touchStart',a)
        for s in range(1,steps+1): await touch('touchMove',[(p[0]+(q[0]-p[0])*s/steps,p[1]+(q[1]-p[1])*s/steps) for p,q in zip(a,b)])
        await touch('touchEnd',[]); await frames(pg,2)
    t0=(await pg.evaluate(CAMS))['orbit']
    await gesture([(cx-40,cy)],[(cx+40,cy)]); t1=(await pg.evaluate(CAMS))['orbit']
    await gesture([(cx-30,cy),(cx+30,cy)],[(cx-60,cy),(cx+60,cy)]); t2=(await pg.evaluate(CAMS))['orbit']
    await gesture([(cx-40,cy),(cx+40,cy)],[(cx-10,cy+30),(cx+70,cy+30)]); t3=(await pg.evaluate(CAMS))['orbit']
    check(abs(t1['yaw']-t0['yaw'])>5 and t1['dist']==t0['dist'],f"s7 r7: one finger turns ({t0['yaw']:.1f} → {t1['yaw']:.1f}°)")
    check(abs(t1['dist']/t2['dist']-2)<0.05 and t2['yaw']==t1['yaw'],f"s7 r7: a pinch from 60 to 120 px zooms 2× ({t1['dist']:.2f} → {t2['dist']:.2f} m)")
    check(abs(t3['tx']-t2['tx'])+abs(t3['ty']-t2['ty'])>0.2 and abs(t3['dist']-t2['dist'])<1e-9 and t3['yaw']==t2['yaw'],f"s7 r7: two fingers moving together pan ({t2['tx']:.2f}, {t2['ty']:.2f}) → ({t3['tx']:.2f}, {t3['ty']:.2f})")
    await pg.evaluate("document.querySelector('#mv-fit').click()"); await settle(pg)
    pt=tuple(await pg.evaluate("(r => window.__v3.project(r.x+1, r.y+0.5, 0))(window.__nav.S.robot)")); want=await pg.evaluate('([x,y]) => window.__v3.pick(x,y)',list(pt)); n0=await pg.evaluate('window.__nav.WPS.length')
    await touch('touchStart',[pt]); await touch('touchEnd',[]); await frames(pg,2)
    w=await pg.evaluate('([x,y]) => window.__nav.WPS.find(w=>Math.abs(w.x-x)<1e-3 && Math.abs(w.y-y)<1e-3) || null',want)
    check(await pg.evaluate('window.__nav.WPS.length')==n0+1 and w is not None,f"s7 r7: a tap adds a goal at the floor under it ({want[0]:.2f}, {want[1]:.2f})")
    # s1 r3: the phone's Learn hides the map: 3D draws nothing
    await pg.evaluate("window.__an.setUIMode('learn')"); await pg.evaluate('window.__v3.statsReset()'); await pg.wait_for_timeout(500)
    n=await pg.evaluate('window.__v3.stats().n'); await pg.evaluate("window.__an.setUIMode('sim')")
    check(n==0,f"s1 r3: in the phone's Learn the 3D view draws {n} frames")
    await ctx.close()

    # s10 r1: without WebGL: the switch is disabled and says why; a press and a view=3d link stay on 2D and toast
    NOGL='''(() => { const g=HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext=function(k,...a){ return /webgl/.test(k) || (window.__noGL && /gl/.test(k)) ? null : g.call(this,k,...a); }; })()'''
    MSG='3D needs WebGL, which this browser does not offer. The 2D map shows the same run.'
    ctx=await b.new_context(viewport={'width':1440,'height':900}); await ctx.add_init_script(NOGL); pg=await ctx.new_page(); watch(pg)
    await fresh(pg,'#l=L1&seed=7&view=3d&cam=chase'); t=await pg.evaluate(TOAST)
    s=await pg.evaluate('window.__v3.state()'); dis=await pg.evaluate("document.querySelector('#mv-3d').getAttribute('aria-disabled')")
    check(s['mode']=='2d' and t==MSG and dis=='true',f's10 r1: without WebGL a view=3d link opens 2D, toasts "{t[:40]}…", and the 3D button is aria-disabled ({dis})')
    await pg.evaluate("document.querySelector('#toast').hidden=true"); await pg.click('#mv-3d',force=True); await pg.wait_for_timeout(100)
    s=await pg.evaluate('window.__v3.state()'); t=await pg.evaluate(TOAST)
    tip=await pg.evaluate("document.querySelector('#mv-3d').title")
    check(s['mode']=='2d' and t==MSG and 'WebGL' in tip,f's10 r1: pressing it stays on 2D and toasts the same; its tooltip: "{tip}"')
    ctx2=await b.new_context(viewport={'width':1440,'height':900}); await ctx2.add_init_script(NOGL); pg2=await ctx2.new_page(); watch(pg2)
    await fresh(pg2); await pg2.wait_for_timeout(2800)
    dis=await pg2.evaluate("document.querySelector('#mv-3d').getAttribute('aria-disabled')")
    check(dis=='true',f's10 r1: without WebGL the switch is disabled soon after the start, before any press ({dis})')
    await ctx2.close(); await ctx.close()
    # s10 r2, r3: a lost context: the lost state's words and buttons; three failed restores go back to 2D
    ctx=await b.new_context(viewport={'width':1440,'height':900}); await ctx.add_init_script(NOGL.replace('/webgl/.test(k) || ','')); pg=await ctx.new_page(); watch(pg)
    await fresh(pg,'#l=L1&seed=7&view=3d&cam=orbit'); await settle(pg)
    await pg.evaluate('window.__v3.lose()'); await pg.wait_for_timeout(500)
    L=await pg.evaluate('''() => { const l=document.querySelector('#v3-lost'); return {shown:!l.hidden && l.offsetHeight>0, p:l.querySelector('p').textContent, b:[...l.querySelectorAll('button')].map(b=>b.textContent)}; }''')
    check(L['shown'] and L['p']=='The 3D view stopped: the browser took back its graphics memory.' and L['b']==['Restore 3D','Back to 2D'],f"s10 r2: the lost state reads \"{L['p']}\" with {L['b']}")
    await pg.click('#v3-restore'); await pg.wait_for_timeout(700)
    s=await pg.evaluate("[window.__v3.state().mode, window.__v3.V3.lost, document.querySelector('#v3-lost').hidden]")
    check(s==['3d',False,True],f's10 r2: Restore 3D brings the view back ({s})')
    await pg.evaluate('window.__v3.lose()'); await pg.wait_for_timeout(300)
    await pg.evaluate('window.__noGL=true; window.__v3.V3.loseExt=null')  # the browser gives nothing back, and no new context comes
    msgs=[]
    for i in range(3):
        await pg.click('#v3-restore'); await pg.wait_for_timeout(1800)
        msgs.append(await pg.evaluate("document.querySelector('#v3-lostmsg').textContent"))
    s=await pg.evaluate('window.__v3.state().mode'); t=await pg.evaluate(TOAST)
    check(s=='2d' and t=='The 3D view could not restart. The 2D map shows the same run.' and 'try 1 of 3' in msgs[0],f's10 r3: after 3 failed restores the page shows 2D and toasts "{t}" (messages {msgs[:2]})')
    await ctx.close()
    await raise3d(b,watch)
# the 3D key's words for each kind of mark (spec 3d-view, explainer s6 r2)
KEY3D={'obstacles':'Obstacle: solid from the floor up','robot':'Robot: where it really is','est':'Outline: where it thinks it is',
  'people':'Person','lidar':'Lidar: the one slice it sees','hits':'Hits, placed where it thinks it is; off the wall = pose error',
  'sonar':'Sonar ring','radar':'Radar: field of view and detections with their radial velocity','goals':'Goal, numbered','plan':'Path',
  'beacons':'Beacon','trails':'Trails: solid = truth, dashed = estimate','tracks':'Agents: tracks (grey dotted while tentative)',
  'predictions':'Predictions: where each track will be in 1 s, 2 s, …'}
KEY=r'''() => { const k=document.querySelector('#legend3d');
  return {on:[...k.querySelectorAll('span[data-k]:not(.lg3-2d)')].map(s=>[s.dataset.k,s.textContent]),
    only:[...k.querySelectorAll('span.lg3-2d')].map(s=>[s.dataset.k,s.textContent]),
    drawn:Object.entries(window.__v3.V3.layers).filter(([,v])=>v).map(([k])=>k)}; }'''
async def lessons3d(b,watch):
    area('3D in lessons')
    ctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme='light'); pg=await ctx.new_page(); watch(pg)
    await fresh(pg,'#l=L1&seed=7'); await settle(pg)
    # explainer s6 r1, r2: every kind of mark drawn has its key entry, in the spec's words: L5 with the tracker, the
    # sonar ring, the radar and the EKF, every layer 3D draws on, run until a track is confirmed (rings and predictions)
    await pg.evaluate("window.__v3.set('3d','orbit')"); await settle(pg)
    await pg.evaluate("async()=>{const N=window.__nav; await N.tryGo({sim:true,level:4,set:{agents:'lidar',sonar:true,radar:true,loc:'ekf'},hold:true}); for(const k of Object.keys(N.LAYERS)) N.LAYERS[k]=['lidar','sonar','radar','trail','agents'].includes(k);}")
    await pg.evaluate(START,20)
    await pg.evaluate("async()=>{const N=window.__nav,S=N.S; while(S.t<120&&!(S.agents&&S.agents.tracks.some(t=>t.conf))) await N.advance(2);}")
    await pg.click('#mv-key'); await settle(pg); await frames(pg,6)
    k=await pg.evaluate(KEY)
    wrong=[(a,t) for a,t in k['on'] if KEY3D.get(a)!=t]
    check(len(k['drawn'])>=13 and sorted(a for a,_ in k['on'])==sorted(k['drawn']) and not wrong,
          f"s6 r1, r2: the key names each of the {len(k['drawn'])} kinds of mark drawn, in the spec's words ({sorted(k['drawn'])}; wrong: {wrong})")
    # explainer s6 r3: a layer that is on and has something to show, but is not drawn in 3D, is keyed "<name>: in 2D only"
    await pg.evaluate("window.__nav.LAYERS.belief=true; window.__nav.LAYERS.ghost=false"); await frames(pg,6)
    k=await pg.evaluate(KEY)
    check(['belief','Belief: in 2D only'] in k['only'] and not any(a in KEY3D for a,_ in k['only']),f"s6 r3: Belief on (the EKF's ellipse) is keyed {k['only']}")
    await pg.evaluate("window.__nav.LAYERS.belief=false"); await frames(pg,6)
    k=await pg.evaluate(KEY)
    check(not any(a=='belief' for a,_ in k['only']),f"s6 r3: with Belief off it leaves the key ({k['only']})")
    await pg.click('#mv-key')
    # s13 r3: opening a lesson keeps the user's view and camera; All lessons gives them back. The new lesson's first Try
    # opens 3D with Chase; the remembered choice (nav-stack-lab.layout) is the user's, untouched by the lesson.
    LS="(()=>{try{const w=JSON.parse(localStorage.getItem('nav-stack-lab.layout')||'{}');return [w.view||null,w.cam||null]}catch(e){return null}})()"
    for mode,cam in (('3d','eye'),('2d','orbit')):
        await pg.evaluate(f"window.__v3.set('{mode}','{cam}')"); await settle(pg)
        ws0=await pg.evaluate(LS)
        await pg.click('#tab-learn'); await pg.wait_for_timeout(150)
        await pg.click('details.lesson[data-l="intro:10"] > summary'); await settle(pg)
        s1=await pg.evaluate('window.__v3.state()')
        await pg.click('#learn-back'); await settle(pg)
        s2=await pg.evaluate('window.__v3.state()'); ws2=await pg.evaluate(LS)
        check(s1['mode']=='3d' and s1['cam']=='chase' and s2['mode']==mode and s2['cam']==cam and ws2==ws0,
              f"s13 r3: from {mode}/{cam}, the lesson opens {s1['mode']}/{s1['cam']}; All lessons gives back {s2['mode']}/{s2['cam']}; the remembered choice stays {ws2}")
        await pg.click('#mode-sim'); await pg.wait_for_timeout(100)
    # s13 r1, r2 through the page's own Try buttons: the new lesson's Tries open 3D with their cameras; a Try without a view
    # keeps 3D unless it turns on a layer 3D does not draw (Foundations' A fix from outside: Belief)
    await pg.evaluate("window.__v3.set('2d','orbit')"); await pg.click('#tab-learn'); await pg.wait_for_timeout(150)
    await pg.click('details.lesson[data-l="intro:10"] > summary'); await settle(pg)
    seen=[]
    for j in range(3):
        await pg.click(f'button[data-try="intro:10:{j}"]'); await settle(pg)
        s=await pg.evaluate('window.__v3.state()'); seen.append((s['mode'],s['cam'])); await pg.keyboard.press('Space')
    check(seen==[('3d','chase'),('3d','orbit'),('3d','orbit')],f"s13 r1: the lesson's Tries open {seen}")
    await pg.evaluate("window.__an.openLesson('intro:2')"); await settle(pg)
    s=await pg.evaluate('window.__v3.state()')
    check(s['mode']=='2d',f"s13 r2: a lesson whose Try turns Belief on (2D only) brings back the 2D map ({s['mode']})")
    await pg.evaluate("window.__an.openLesson('intro:9')"); await settle(pg)
    await pg.evaluate("window.__v3.set('3d','eye')"); await settle(pg)
    await pg.click('button[data-try="intro:9:0"]'); await settle(pg)
    s=await pg.evaluate('window.__v3.state()'); await pg.keyboard.press('Space')
    check(s['mode']=='3d' and s['cam']=='eye',f"s13 r2: a Try without a view and with only 3D layers keeps 3D and the camera ({s['mode']}/{s['cam']})")
    await ctx.close()
# s12 r5: the text over the 3D view sits on --raise. Each box's own computed background is --raise (the key, the
# caption, the chip, the wait and lost messages, the camera segment), and the text inside it finds --raise as the first
# opaque background behind it (no translucent layer between), at ≥ 4.5:1; at 375, 760 and 1440 px, light and dark.
RAISE_BOX=['#legend','#v3-note','#v3-chip','#v3-wait','.v3lost-box','#v3-cam']
RAISE_TXT=['#legend3d .lg3-note','#legend3d > span','#v3-cam button[aria-pressed="false"]','.v3lost-box p','#v3-lostmsg']
ON_RAISE=r'''([boxes, txts]) => { const rgba=s=>{const m=s.match(/[\d.]+/g)||[0,0,0,0]; return [+m[0],+m[1],+m[2],m[3]==null?1:+m[3]];};
  const lum=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
  const pr=document.body.appendChild(document.createElement('div')); pr.style.background='var(--raise)'; const raise=rgba(getComputedStyle(pr).backgroundColor); pr.remove();
  const same=(a,b)=>a[3]>=1 && [0,1,2].every(i=>Math.abs(a[i]-b[i])<0.5);
  const under=el=>{for(let e=el;e;e=e.parentElement){const c=rgba(getComputedStyle(e).backgroundColor); if(c[3]>0) return c;} return [255,255,255,1];};
  const out=[];
  for (const q of boxes) { const el=document.querySelector(q); out.push(el ? [q, same(rgba(getComputedStyle(el).backgroundColor),raise), null] : [q, false, 'missing']); }
  for (const q of txts) { const el=document.querySelector(q); if(!el){out.push([q,false,'missing']); continue;}
    const bg=under(el), fg=rgba(getComputedStyle(el).color), a=lum(fg), b=lum(bg);
    out.push([q, same(bg,raise), +((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)).toFixed(2)]); }
  return out; }'''
# think-first s15 (C27, C28): a Try brings the simulator into view where the map sits above the lesson (every viewport
# but the desktop grid), and "Back to experiment <n>" returns to it. The stage's rendered top is .stage itself on tablets;
# on phones .stage is display: contents, so it is the map's top (the same rule as stageTopEl in src/ui/learn.js).
# s15: a Try's jump is a smooth scroll of up to several thousand px that ends with a correction; wait until the page has
# stopped scrolling (the same scrollY over 4 frames, at most 3 s) before measuring where the stage landed
SETTLED="""() => new Promise(res => { let y=scrollY, n=0, t0=performance.now(); const f=()=>{ if(scrollY===y) n++; else { n=0; y=scrollY; }
    if(n>=4 || performance.now()-t0>3000) res(scrollY); else requestAnimationFrame(f); }; requestAnimationFrame(f); })"""
STAGE_TOP="""() => { const st=document.querySelector('.stage');
  const e=st.getBoundingClientRect().height>0?st:document.querySelector('#simview:not([hidden]) > .mapwrap'); return e.getBoundingClientRect().top; }"""
TRYB="""() => { const k=document.querySelector('#try-back'), cs=k&&getComputedStyle(k);
  return {shown:!!k && !k.hidden && k.getClientRects().length>0, txt:k&&k.textContent, pos:cs&&cs.position}; }"""
VISBTN="""(sel) => { const b=[...document.querySelectorAll(sel)].find(e=>e.offsetParent), r=b.getBoundingClientRect(), tr=document.querySelector('#transport'),
  top=tr&&getComputedStyle(tr).position==='sticky'?tr.getBoundingClientRect().height:0, bb=document.querySelector('.bottombar'), bot=bb&&getComputedStyle(bb).display!=='none'?bb.offsetHeight:0;
  return r.top>=top-1 && r.bottom<=innerHeight-bot+1; }"""
# ---- ux think-first s16 (C30, C31): the robot drawn as a vehicle. robotShape is drawn alone onto the map's context at a
# known scale (px per m) on the map's own background, its pixels read at once (before the loop redraws), at the origin.
# A pixel is the robot's if it differs from the background by more than 24 (sum over R, G, B).
ROBOT_LOOK=r"""(o) => { const N=window.__nav, g=N.mapCtx, cv=document.querySelector('#map'), cs=getComputedStyle(document.documentElement),
  tok=n=>cs.getPropertyValue('--'+n).trim(), hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)), bg=hex(tok('map-bg')), acc=hex(tok('accent')),
  W=cv.width, H=cv.height, k=o.k, px=n=>n/k, th=o.th, c=Math.cos(th), s=Math.sin(th), RR=0.3, CARW=0.5, a=-0.15, wb=N.P.wheelbase, b=wb+0.15, lc=b-a, h=CARW/2;
  const sub=(p,q)=>Math.abs(p[0]-q[0])+Math.abs(p[1]-q[1])+Math.abs(p[2]-q[2]);
  N.S.robot.d=o.d||0;
  g.save(); g.setTransform(1,0,0,1,0,0); g.fillStyle=tok('map-bg'); g.fillRect(0,0,W,H); g.setTransform(k,0,0,-k,W/2,H/2);
  N.robotShape(0,0,th,o.truth,px); g.restore();
  const d=g.getImageData(0,0,W,H).data, at=(i,j)=>[d[4*(j*W+i)],d[4*(j*W+i)+1],d[4*(j*W+i)+2]];
  // the pixel at the world point (u ahead, v left) of the pose
  const ap=(u,v)=>{ const x=u*c-v*s, y=u*s+v*c; return at(Math.round(W/2+x*k), Math.round(H/2-y*k)); };
  let i0=1e9,i1=-1,j0=1e9,j1=-1,over=0,rmax=0,umax=-9,umin=9,vmax=0,n=0;
  for (let j=0;j<H;j++) for (let i=0;i<W;i++) { if (sub(at(i,j),bg)<=24) continue;
    n++; i0=Math.min(i0,i); i1=Math.max(i1,i); j0=Math.min(j0,j); j1=Math.max(j1,j);
    const x=(i-W/2)/k, y=(H/2-j)/k, u=x*c+y*s, v=-x*s+y*c, r=Math.hypot(x,y); rmax=Math.max(rmax,r);
    umax=Math.max(umax,u); umin=Math.min(umin,u); vmax=Math.max(vmax,Math.abs(v));
    over=Math.max(over, o.car ? Math.hypot(Math.max(0,a-u,u-b), Math.max(0,Math.abs(v)-h)) : r-RR); }
  // the jumps in colour along a chord inside the body: across it, 0.4 to 0.85 R out on each side, behind the centre (diff: where the
  // wheels are) or along it, off the axis (car)
  let jumps=0, prev=null;
  const L=o.car?[a+0.05*lc,b-0.02*lc]:[-0.9*RR,0.9*RR];
  for (let t=L[0]; t<=L[1]; t+=1/k) { if (!o.car && (Math.abs(t)<0.4*RR || Math.abs(t)>0.85*RR)) { prev=null; continue; }
    const q=o.car?ap(t,0.1):ap(-0.2*RR,t); if (prev && sub(q,prev)>25) jumps++; prev=q; }
  const lum=q=>{ const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(q[0])+0.7152*f(q[1])+0.0722*f(q[2]); };
  const body=o.car?ap(a+0.4*lc,0.1):ap(-0.45*RR,0), l1=lum(body), l2=lum(bg);
  let accent=0; for (let j=0;j<H;j++) for (let i=0;i<W;i++) if (sub(at(i,j),acc)<60) accent++;
  return {w:i1-i0+1, h:j1-j0+1, n, over:+over.toFixed(4), rmax:+rmax.toFixed(4), umax:+umax.toFixed(3), umin:+umin.toFixed(3), vmax:+vmax.toFixed(3), jumps,
    contrast:+((Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05)).toFixed(2), centre:sub(o.car?ap(0.3,0.12):ap(0,0.3*RR),bg), accent,
    steer:N.S.robot.d}; }"""
ROBOT_COST=r"""() => { const N=window.__nav, g=N.mapCtx, k=40, px=n=>n/k, S=N.S;
  g.save(); g.setTransform(k,0,0,-k,300,300);
  for (let i=0;i<2000;i++) { N.robotShape(S.est.x,S.est.y,S.est.th,false,px); N.robotShape(S.robot.x,S.robot.y,S.robot.th,true,px); }
  const t0=performance.now(), M=5000;
  for (let i=0;i<M;i++) { N.robotShape(S.est.x,S.est.y,S.est.th,false,px); N.robotShape(S.robot.x,S.robot.y,S.robot.th,true,px); }
  const ms=(performance.now()-t0)/M; g.restore(); return ms; }"""
async def robotlook(b,watch):
    area('Robot look')
    src=open(os.path.join(ROOT,'src','ui','map.js')).read()
    body=src[src.index('function carShape('):src.index('function ellipse(')]
    check(not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(\s*[\d'\"`]",body),'s16 r5: the robot is drawn with the map\'s tokens only: no hard-coded colour in carShape or robotShape')
    for scheme in ('light','dark'):
        ctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme=scheme); pg=await ctx.new_page(); watch(pg)
        await pg.goto(page_url()); await pg.wait_for_timeout(700)
        await pg.evaluate("window.__nav.setLevel('advanced')")
        for car,lv,nm in ((False,0,'differential drive'),(True,6,'car')):
            await pg.evaluate(f"window.__nav.loadLevel({lv})"); await pg.wait_for_timeout(200)
            await pg.evaluate("window.__nav.P.lidar=true")
            isc=await pg.evaluate("window.__nav.P.model==='car'")
            check(isc==car,f'level {lv} is a {nm} level ({scheme})')
            R=lambda **kw: pg.evaluate(ROBOT_LOOK,{'car':car,'th':0.7,'truth':True,**kw})
            big=await R(k=200)
            tol=0.03+2/200
            check(big['n']>200 and big['over']<=tol,f's16 r1 ({scheme}, {nm}): nothing drawn sticks out of the footprint by more than 0.03 m (most: {big["over"]} m, limit {tol:.3f}; {big["w"]}×{big["h"]} px)')
            if car:
                check(big['umax']>=0.73 and big['umin']<=-0.13 and big['vmax']>=0.23,f's16 r1 ({scheme}, car): the body still reaches the footprint\'s ends and sides (u {big["umin"]}…{big["umax"]}, |v| {big["vmax"]})')
                st=await R(k=200,d=0.55)
                check(st['over']<=tol,f's16 r1 ({scheme}, car): with the front wheels at {st["steer"]:.2f} rad nothing sticks out by more than 0.03 m (most {st["over"]} m)')
            else:
                check(big['rmax']>=0.29,f's16 r1 ({scheme}, differential drive): the base reaches the circle of radius RR (r {big["rmax"]})')
            check(big['jumps']>=(6 if car else 4),f's16 r2 ({scheme}, {nm}): at {200*(0.9 if car else 0.6):.0f} px the detail is drawn ({big["jumps"]} colour changes along the chord)')
            sm=await R(k=26.7 if not car else 17.8)        # 16 px across: the simple glyph
            lg=await R(k=40 if not car else 26.7)          # 24 px across: the full robot
            check(sm['jumps']==0 and lg['jumps']>=(2 if car else 2),f's16 r3 ({scheme}, {nm}): 16 px across is the simple glyph ({sm["jumps"]} changes), 24 px the full robot ({lg["jumps"]})')
            tiny=await R(k=10 if car else 16.7,th=0)
            check(tiny['w']>=13,f's16 r3 ({scheme}, {nm}): a robot that would be 10 px across is still drawn 14 px ({tiny["w"]} px wide)')
            check(big['contrast']>=3,f's16 r5 ({scheme}, {nm}): the body against the map has contrast {big["contrast"]}:1 (3:1 or more)')
            est=await R(k=200,truth=False)
            check(est['centre']<=24 and est['n']>100 and est['accent']>=50,f's16 r4 ({scheme}, {nm}): the estimate is an outline, no fill (centre differs from the map by {est["centre"]}; {est["n"]} px drawn; {est["accent"]} px in the accent colour)')
        ms=await pg.evaluate(ROBOT_COST)
        check(ms<=0.3,f's16 r6 ({scheme}): the estimate and the true robot draw in {ms:.3f} ms a frame (at most 0.3 ms more than before; before it was about 0.02)')
        await ctx.close()

# think-first s18 (Show me) and s19 (the group headings)
TOUR_AREAS=[('map',['.mapwrap']),('transport',['#timeline .controls']),('status',['#status','#health']),('plots',['#dock']),('tabs',['#mode-sim']),('modes',['#modesel','#tg-adv']),('learn',['#learnview']),('layers',['#mv-layers','#mv-key'])]
SM_STATE=r'''() => { const N=window.__nav; return JSON.stringify([N.P,N.LV.id,N.S.t]); }'''
SM_OPEN=r'''() => { const l=document.querySelector('.showme-label'), v=document.querySelector('#showme-live');
  const outs=[...document.querySelectorAll('.showme-ov .sm-out2')].map(r=>{const b=r.getBBox(); return {x:b.x,y:b.y,w:b.width,h:b.height};});
  const lr=l&&l.getBoundingClientRect(), bg=getComputedStyle(document.documentElement).backgroundColor.match(/[\d.]+/g).map(Number);
  const lum=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
  const dim=lum(bg.slice(0,3).map(x=>x*0.42)); // the page under the 58 % black dimming
  return {open:!!l, text:l?l.firstElementChild.textContent:'', live:v?v.textContent:'', outs, vp:[innerWidth,innerHeight], n:document.querySelectorAll('.showme-ov').length,
    label:lr?{x:lr.left,y:lr.top,r:lr.right,b:lr.bottom}:null, outline:+((1.05)/(dim+0.05)).toFixed(2), labelAria:l?l.getAttribute('aria-hidden'):null,
    liveAttr:v?v.getAttribute('aria-live'):null}; }'''
SM_EL=r'''(sels) => sels.map(s=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); return r.width>0&&r.height>0?{x:r.left,y:r.top,r:r.right,b:r.bottom}:null;})'''
SM_SCROLL=r'''() => [scrollY,document.querySelector('#learnview').scrollTop,document.querySelector('.right').scrollTop]'''
SM_BACK=r'''() => { const b=document.querySelector('#try-back'); return b&&!b.hidden?b.textContent:null; }'''
async def tour(b,watch):
    area('Show me')
    async def new(w,h,scheme='light',hash='#lesson=intro:12'):
        ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme=scheme,has_touch=w<700,is_mobile=w<700); pg=await ctx.new_page(); watch(pg)
        await pg.goto(page_url(hash)); await pg.wait_for_timeout(900); return ctx,pg
    SB='#learnview button[data-show]'
    for w,h in [(375,812),(760,900),(1440,900)]:
        stacked=not (w>=961 and h>=600)
        for scheme in ('light','dark'):
            ctx,pg=await new(w,h,scheme)
            n=await pg.locator(SB).count()
            check(n==8,f's18 r3: the lesson has 8 Show me buttons ({n}) at {w} px {scheme}')
            for k,(nm,sels) in enumerate(TOUR_AREAS):
                btn=pg.locator(SB).nth(k)
                await btn.evaluate("b=>b.scrollIntoView({block:'center'})"); await pg.wait_for_timeout(150)
                st0=await pg.evaluate(SM_STATE); sy=await pg.evaluate(SM_SCROLL)
                await btn.focus(); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(700)
                o=await pg.evaluate(SM_OPEN); els=await pg.evaluate(SM_EL,sels)
                vis=[e for e in els if e]
                # the element as the viewport clips it (the outline keeps 3 px inside the edge)
                cl=lambda e:{'x':max(e['x'],3),'y':max(e['y'],3),'r':min(e['r'],o['vp'][0]-3),'b':min(e['b'],o['vp'][1]-3)}
                if nm=='learn': inside=len(o['outs'])==1 and o['outs'][0]['x']<=vis[0]['x']+8
                else: inside=all(any(q['x']-1<=cl(e)['x'] and q['y']-1<=cl(e)['y'] and q['x']+q['w']+1>=cl(e)['r'] and q['y']+q['h']+1>=cl(e)['b'] for q in o['outs']) for e in vis)
                inview=all(q['x']>=0 and q['y']>=0 and q['x']+q['w']<=o['vp'][0] and q['y']+q['h']<=o['vp'][1] for q in o['outs'])
                lb=o['label']; lin=bool(lb) and lb['x']>=0 and lb['y']>=0 and lb['r']<=o['vp'][0] and lb['b']<=o['vp'][1]
                check(o['open'] and o['n']==1 and len(o['outs'])==len(vis) and inside and inview and lin,f's18 r4: {nm} at {w} px {scheme}: {len(o["outs"])} outline(s) on its {len(vis)} element(s), inside the viewport, label inside it ({lb and [round(v) for v in lb.values()]})')
                if k<7:
                    st1=await pg.evaluate(SM_STATE)
                    check(st0==st1,f's18 r4: {nm} at {w} px {scheme} changes no setting, level or time')
                check(o['live']==o['text'] and o['liveAttr']=='polite' and o['labelAria']=='true' and len(o['text'])>20,f's18 r5: {nm}: the label is in an aria-live region ({o["live"][:40]!r})')
                foc=await pg.evaluate("document.activeElement.dataset.show||document.activeElement.tagName")
                check(foc==nm,f's18 r5: {nm}: the highlight leaves focus on its Show me button ({foc})')
                if scheme=='dark' or nm=='map':
                    cc=await pg.evaluate(CONTRAST,['.showme-label'])
                    check(cc[0][1] and cc[0][1]>=4.5 and o['outline']>=3,f's18 r5: {nm} {scheme}: the label text has contrast {cc[0][1]}, the white outline against the dimmed page {o["outline"]}')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)
                o2=await pg.evaluate(SM_OPEN); foc=await pg.evaluate("document.activeElement.dataset.show||document.activeElement.tagName")
                check(not o2['open'] and o2['n']==0 and o2['live']=='' and foc==nm,f's18 r4, r5: Escape closes {nm} and returns focus to its Show me button ({foc})')
                bk=await pg.evaluate(SM_BACK); sy2=await pg.evaluate(SM_SCROLL)
                if stacked:
                    if sy2[0]!=sy[0]: check(bk==f'Back to experiment {k+1}',f's18 r4: {nm} at {w} px: the page scrolled to the area ({sy[0]:.0f} -> {sy2[0]:.0f}) and offers s15\'s back button ({bk!r})')
                    else: check(bk is None or bk==f'Back to experiment {k+1}',f's18 r4: {nm} at {w} px: the area was in view, no scroll; back button {bk!r}')
                else:
                    check(sy==sy2 and bk is None,f's18 r4: {nm} at {w} px: neither the page nor the lesson column scrolls, no back button ({sy} -> {sy2})')
            # the next Show me replaces the open one; a click anywhere closes; closing the lesson closes it
            await pg.locator(SB).nth(0).evaluate("b=>{b.scrollIntoView({block:'center'}); b.click()}"); await pg.wait_for_timeout(500)
            await pg.locator(SB).nth(1).evaluate("b=>b.click()"); await pg.wait_for_timeout(500)
            o=await pg.evaluate(SM_OPEN)
            check(o['n']==1 and 'Run starts' in o['text'],f's18 r4: the next Show me replaces the open one ({o["n"]} open: {o["text"][:20]!r})')
            await pg.mouse.click(o['vp'][0]/2,o['vp'][1]/2); await pg.wait_for_timeout(250)
            check(not (await pg.evaluate(SM_OPEN))['open'],f's18 r4: a click anywhere closes it at {w} px')
            if not stacked and scheme=='light':
                await pg.locator(SB).nth(0).evaluate("b=>b.click()"); await pg.wait_for_timeout(400)
                bb=await pg.locator(SB).nth(2).bounding_box()
                await pg.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2); await pg.wait_for_timeout(500)
                o=await pg.evaluate(SM_OPEN)
                check(o['n']==1 and 'status strip' in o['text'],f's18 r4: clicking another Show me button while one is open closes it and opens that one ({o["text"][:24]!r})')
            await pg.locator(SB).nth(3).evaluate("b=>b.click()"); await pg.wait_for_timeout(500)
            await pg.evaluate("document.querySelector('#learn-back').click()"); await pg.wait_for_timeout(300)
            check(not (await pg.evaluate(SM_OPEN))['open'],f's18 r4: closing the lesson closes the highlight at {w} px')
            await ctx.close()
    # areas not on screen: the label says where they are; the tabs are on the Simulate side; a hidden dock
    ctx,pg=await new(1440,900)
    await pg.locator(SB).nth(4).evaluate("b=>b.click()"); await pg.wait_for_timeout(500)
    o=await pg.evaluate(SM_OPEN); sim=(await pg.evaluate(SM_EL,['#mode-sim']))[0]
    check('press Simulate' in o['text'] and len(o['outs'])==1 and o['outs'][0]['x']<=sim['x'] and o['outs'][0]['x']+o['outs'][0]['w']>=sim['r'],f's18 r4: the tabs are not on screen in Learn: the label says where they are ({o["text"][:50]!r}) and the outline points at Simulate')
    await pg.keyboard.press('Escape')
    await pg.evaluate("window.__an.lessonGo(window.__an.LESSONS[0].tries[0][1])"); await pg.wait_for_timeout(500)   # the loop analysis hides the map
    await pg.locator(SB).nth(0).evaluate("b=>b.click()"); await pg.wait_for_timeout(500)
    o=await pg.evaluate(SM_OPEN)
    check(o['open'] and len(o['outs'])==0 and 'Back to the simulator' in o['text'],f's18 r4: with the map hidden (loop analysis) nothing is outlined and the label says where to find it ({o["text"][:60]!r})')
    await ctx.close()
    # Start lesson 1 (the first-run hint) and Start here's button open the tour; it has no Predict and no why (s18 r1, r6)
    ctx,pg=await new(1440,900,hash='')
    await pg.click('#firstrun-start'); await pg.wait_for_timeout(600)
    h=await pg.evaluate("location.hash"); check(h=='#lesson=intro:12',f's18 r1: "Start lesson 1" opens the tour (hash {h})')
    check(await pg.evaluate("!document.querySelector('#learnview details.lesson[data-l=\"intro:11\"] .predict, #learnview details.lesson[data-l=\"intro:11\"] .why')"),'s18 r6: the tour has no Predict and no why question')
    await ctx.close()
    ctx,pg=await new(1440,900,hash='#learn')
    await pg.click('#path-start'); await pg.wait_for_timeout(600)
    h=await pg.evaluate("location.hash"); check(h=='#lesson=intro:12',f's18 r1: Start here\'s button opens the tour first ({h})')
    await ctx.close()

# think-first s20, s21: the tour on open, from empty storage (a browser launched with tour=True; every other script opens with it seen)
TOUR_M=r"""() => { const bar=document.querySelector('#tour-bar'); if(!bar) return null;
  const R=e=>{const r=e.getBoundingClientRect(); return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height};};
  const ov=(a,b)=>Math.max(0,Math.min(a.r,b.r)-Math.max(a.l,b.l))*Math.max(0,Math.min(a.b,b.b)-Math.max(a.t,b.t));
  const B=R(bar), lab=document.querySelector('.showme-label'), L=lab&&R(lab), cs=getComputedStyle(bar);
  const outs=[...document.querySelectorAll('.showme-ov .sm-out2')].map(r=>{const b=r.getBBox(); return {l:b.x,t:b.y,r:b.x+b.width,b:b.y+b.height,w:b.width,h:b.height};});
  const live=document.querySelector('#showme-live'), a=document.activeElement;
  return {step:bar.querySelector('.tb-step').textContent, label:lab?lab.querySelector('.sm-say').textContent:null, head:lab&&lab.querySelector('.sm-head')?lab.querySelector('.sm-head').textContent:'', closing:lab?lab.lastElementChild.textContent:null,
    live:live?live.textContent:'', bar:B, vp:[innerWidth,innerHeight], outs, lab:L,
    overlap:Math.round(outs.reduce((s,o)=>s+ov(B,o),0)+(L?ov(B,L):0)),
    labIn:!!L&&L.l>=0&&L.t>=0&&L.r<=innerWidth&&L.b<=innerHeight, outIn:outs.every(o=>o.l>=0&&o.t>=0&&o.r<=innerWidth&&o.b<=innerHeight),
    btns:[...bar.querySelectorAll('button')].filter(b=>!b.hidden).map(b=>[b.textContent,b.disabled,Math.round(b.getBoundingClientRect().width),Math.round(b.getBoundingClientRect().height)]),
    q:!!(lab&&lab.querySelector('.tb-q')), qIn:!!bar.querySelector('.tb-q,.tb-note'), qText:lab&&lab.querySelector('.tb-q')?lab.querySelector('.tb-q').textContent:'', note:lab&&lab.querySelector('.tb-note')?lab.querySelector('.tb-note').textContent:'',
    active:a===bar?'bar':(a&&a.closest&&a.closest('#tour-bar')?a.textContent:(a?a.tagName+(a.id?'#'+a.id:''):null)),
    role:bar.getAttribute('role'), aria:bar.getAttribute('aria-label'), pos:cs.position, z:cs.zIndex, tabi:bar.getAttribute('tabindex'), inert:!!document.querySelector('[inert]'),
    tr:cs.transitionDuration, an:cs.animationName, top:bar.classList.contains('top'), hintHidden:document.querySelector('#firstrun').hidden}; }"""
TOUR_SNAP=r"""() => { const N=window.__nav; return JSON.stringify([N.P,N.LV.id,N.S.t,N.running,N.level(),location.hash,[...document.querySelectorAll('#modesel button')].map(b=>b.getAttribute('aria-pressed')),N.S.goals&&N.S.goals.length]); }"""
TOUR_KEY="nav-stack-lab.tour"
VIDEOS_URL='https://spz0git.github.io/nav-stack-lab/videos/'
TOUR_CLOSE='The page waits while the tour runs. Skip (or Esc) ends it.'
TOUR_NUDGE='The page is paused for the tour. Press Skip to use it now, or Next to see the rest.'
TOUR_SAY=['The map:','Run starts','The status strip','Telemetry plots','The tabs Localize','Simulate and Learn switch','The Learn column is behind the Learn button','Layers chooses']
async def tourlive(p,watch):
    area('Tour')
    src=open(os.path.join(ROOT,'src','ui','tour.js')).read(); sm=open(os.path.join(ROOT,'src','ui','showme.js')).read()
    texts=re.findall(r"(?:say|gone): '((?:[^'\\]|\\.)*)'",sm)
    check(len(texts)>=16 and not any(t[:30] in src for t in texts),f's20 r1: the tour holds none of the {len(texts)} area texts of showme.js; it reads its steps from the lesson')
    bt=await launch(p,tour=True,args=['--enable-unsafe-swiftshader'])
    async def new(w,h,scheme='light',hash='',init=None):
        ctx=await bt.new_context(viewport={'width':w,'height':h},color_scheme=scheme,has_touch=w<700,is_mobile=w<700)
        if init: await ctx.add_init_script(init)
        pg=await ctx.new_page(); watch(pg); pg.set_default_timeout(8000)
        t0=time.time(); await pg.goto(page_url(hash)); return ctx,pg,t0
    st=lambda pg,k:pg.evaluate("k=>localStorage.getItem(k)",k)
    SEEN="try{if(localStorage.getItem('nav-stack-lab.tour')===null)localStorage.setItem('nav-stack-lab.tour','off')}catch(e){}"
    for w,h in [(1440,900),(760,900),(375,812)]:
        for scheme in ('light','dark'):
            ctx,pg,t0=await new(w,h,scheme)
            await pg.wait_for_selector('#tour-bar',state='visible',timeout=2500); dt=time.time()-t0
            check(dt<=2.0,f's20 r15: at {w} px {scheme} the tour starts by itself, {dt:.2f} s after load')
            snap0=await pg.evaluate(TOUR_SNAP); await pg.wait_for_timeout(300)
            m=await pg.evaluate(TOUR_M)
            check(m['step']=='Tour · Step 1 of 8' and m['active']=='Next' and [b[0] for b in m['btns']]==['Back','Next','Skip'] and m['btns'][0][1],f's20 r8, r11, r18: Step 1 of 8, buttons in tab order {[b[0] for b in m["btns"]]}, Back disabled, focus on {m["active"]!r}')
            check(m['role']=='region' and m['aria']=='Tour' and m['pos']=='fixed' and m['z']=='72' and m['tabi']=='-1' and not m['inert'],f's20 r8, r10, r18: the bar is a fixed region "Tour", z 72, tabindex -1, nothing inert')
            check(m['tr'] in ('0s','') and m['an']=='none',f's20 r22: no transition ({m["tr"]}) or animation ({m["an"]}) on the bar')
            check(m['hintHidden'] and await st(pg,'nav-stack-lab.firstrun') is None,f's20 r15: the first-run hint is hidden while the tour runs, its stored value untouched')
            vid=await pg.evaluate("(()=>{const a=document.querySelector('#tour-bar .tb-video'); if(!a) return null; const r=a.getBoundingClientRect(); return [a.hidden,a.getAttribute('href'),a.target,a.rel,r.width>0&&r.height>=36,a.textContent.trim(),a.classList.contains('btn')]})()")
            check(vid and vid[0] is False and vid[1]==VIDEOS_URL and vid[2]=='_blank' and 'noopener' in vid[3] and vid[4] and vid[5].endswith('Watch the intro') and vid[6],f'feedback: step 1 offers the intro videos in the bar as a button-shaped link to the site in a new tab ({vid})')
            for k in range(8):
                m=await pg.evaluate(TOUR_M)
                ok_txt=m['step']==f'Tour · Step {k+1} of 8' and m['label'] and m['live'].startswith(f'Step {k+1} of 8. ') and m['closing']==TOUR_CLOSE and (m['head'].startswith('Welcome to Nav Stack Lab.') if k==0 else m['head']=='')
                check(ok_txt,f's20 r4, r21: {w} px {scheme} step {k+1}: {m["step"]!r}, label {((m["label"] or "")[:34])!r}, announced, step 1 opens with the welcome line, the last line says the page waits')
                check(m['overlap']==0 and m['labIn'] and m['outIn'],f's20 r9: {w} px {scheme} step {k+1}: the bar ({"top" if m["top"] else "bottom"}) overlaps outline and label by {m["overlap"]} px², all inside the viewport')
                if scheme=='light': check(m['label'].startswith(TOUR_SAY[k]) or (k in (3,4) and 'hidden' in m['label'] or k in (3,4) and 'Simulate' in m['label']),f's20 r1, r4: step {k+1}\'s text is the area\'s ({m["label"][:50]!r})')
                bh=m['bar']['h']; narrow=w<=760
                if k<7: check((bh<=96 if narrow else bh<=56) and (m['bar']['w']<=560 and abs((m['bar']['l']+m['bar']['r'])/2-w/2)<2 if not narrow else abs(m['bar']['w']-(w-16))<2),f's20 r8: {w} px step {k+1}: bar {m["bar"]["w"]:.0f} × {bh:.0f} px')
                else: check(m['q'] and [b[0] for b in m['btns']]==['Back','Don’t show again','Show every time'] and (bh<=96 if narrow else bh<=56) and not m['qIn'] and m['qText']=='Show this tour the next time you open the page?' and m['live'].endswith(' Show this tour the next time you open the page?'),f's20 r8, s21 r1: {w} px step 8: the question is in the label (not the bar), the buttons {[b[0] for b in m["btns"]]}, bar {m["bar"]["w"]:.0f} × {bh:.0f} px')
                if narrow: check(all(b[2]>=44 and b[3]>=44 for b in m['btns']),f's20 r8: {w} px step {k+1}: every button is at least 44 × 44 px ({[(b[2],b[3]) for b in m["btns"]]})')
                if k==0 and narrow and m['vp'][0]==375 and scheme=='light': pass
                if k>0: check(await pg.evaluate("document.querySelector('#tour-bar .tb-video').hidden"),f'feedback: step {k+1} does not show the videos link')
                if k<7: await pg.click('.tb-next'); await pg.wait_for_timeout(230)
            m=await pg.evaluate(TOUR_M)
            check(m['active']=='bar' and m['note']=='' ,f's20 r18: on step 8 focus is on the bar, not on a choice ({m["active"]!r}); with storage no note')
            cc=await pg.evaluate(CONTRAST,['#tour-bar .tb-step','.showme-label .tb-q','.showme-label'])
            bc=await pg.evaluate("""() => { const rgba=s=>(s.match(/[\\d.]+/g)||[]).map(Number), lum=c=>{const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);}; return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2]);};
                const bar=document.querySelector('#tour-bar'), cs=getComputedStyle(bar), a=lum(rgba(cs.borderTopColor)), b=lum(rgba(cs.backgroundColor)); return +((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05)).toFixed(2); }""")
            check(all(c[1] and c[1]>=4.5 for c in cc) and bc>=3,f's20 r10: {w} px {scheme}: contrast of the step text {cc[0][1]}, the question {cc[1][1]}, the label {cc[2][1]}; the border {bc}')
            await pg.click('.tb-back'); await pg.wait_for_timeout(200)
            m=await pg.evaluate(TOUR_M); check(m['step']=='Tour · Step 7 of 8' and m['active']=='Back',f's20 r18: Back from step 8 is step 7 and focus stays on Back ({m["step"]}, {m["active"]!r})')
            if w==1440 and scheme=='light':
                # shots: step 8 buttons are the choices; the screenshots of the report are taken in tests' scratch by tour-shots
                for i in range(6): await pg.click('.tb-back'); await pg.wait_for_timeout(120)
                m=await pg.evaluate(TOUR_M); check(m['step']=='Tour · Step 1 of 8' and m['btns'][0][1] and m['active']=='Next',f's20 r11: back at step 1 Back is disabled and focus moved to Next ({m["active"]!r})')
                # a click on the dim, in the outline's hole or anywhere else, neither closes it nor reaches the map; it says the page is paused
                snapc=await pg.evaluate(TOUR_SNAP)
                await pg.mouse.click(700,400); await pg.mouse.click(1300,700); await pg.wait_for_timeout(200)
                m=await pg.evaluate(TOUR_M); check(m and m['step']=='Tour · Step 1 of 8' and await pg.evaluate(TOUR_SNAP)==snapc,f's20 r2: a click on the dim and in the lit map leaves the tour open at step 1 and changes nothing')
                nud=await pg.evaluate("[document.querySelector('#tour-bar').classList.contains('nudge'),getComputedStyle(document.querySelector('.tb-skip')).outlineStyle,document.querySelector('#showme-live').textContent]")
                check(m['closing']==TOUR_NUDGE and nud[0] and nud[1]=='solid' and nud[2]==TOUR_NUDGE and m['overlap']==0 and m['labIn'],f'feedback: a click on the paused page says so in the label ({m["closing"][:40]!r}), rings Skip and announces it; no overlap')
                await pg.click('.tb-next'); await pg.wait_for_timeout(150); m=await pg.evaluate(TOUR_M)
                check(m['closing']==TOUR_NUDGE and m['head']=='',f'feedback: the paused message stays on the next step ({m["closing"][:30]!r})')
                await pg.click('.tb-back'); await pg.wait_for_timeout(150)
                for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(120)
                await pg.keyboard.press('ArrowLeft'); await pg.wait_for_timeout(200)
                check((await pg.evaluate(TOUR_M))['step']=='Tour · Step 7 of 8','s20 r19: ArrowLeft goes back one step')
                await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(200)
                check((await pg.evaluate(TOUR_M))['step']=='Tour · Step 8 of 8','s20 r19: ArrowRight goes on one step')
                await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab'); await pg.keyboard.press('Tab'); await pg.wait_for_timeout(100)
                m=await pg.evaluate(TOUR_M); check(m['active'] not in ('bar','Back','Don’t show again','Show every time'),f's20 r18: no focus trap: Tab leaves the bar ({m["active"]!r})')
                for i in range(2): await pg.keyboard.press('Shift+Tab')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)
                check(await pg.locator('#tour-bar').count()==0 and (await pg.evaluate('document.querySelector("#showme-live").textContent'))=='Tour skipped.','s20 r19, r21: Esc skips from anywhere and announces "Tour skipped."')
                snap1=await pg.evaluate(TOUR_SNAP)
                check(snap0==snap1,f's20 r3: after the tour the settings, level, run state, mode and hash equal their values before ({len(snap1)} bytes compared)')
                check(await st(pg,TOUR_KEY) is None and await st(pg,'nav-stack-lab.firstrun') is None and not await pg.evaluate('document.querySelector("#firstrun").hidden'),'s21 r3, r7: Esc writes nothing and the first-run hint is as it was')
                check(await pg.evaluate("document.activeElement===document.body"),'s20 r20: after an automatic start focus is on the page (body)')
            await ctx.close()
    # a skip, and the reload shows it again; the resize, the scroll
    ctx,pg,_=await new(1440,900)
    await pg.wait_for_selector('#tour-bar'); await pg.wait_for_timeout(300)
    for i in range(2): await pg.click('.tb-next'); await pg.wait_for_timeout(150)
    await pg.set_viewport_size({'width':375,'height':800}); await pg.wait_for_timeout(300)
    m=await pg.evaluate(TOUR_M); stt=(await pg.evaluate("(()=>{const r=document.querySelector('#status').getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}})()"))
    near=any(o['l']<=stt['r'] and o['r']>=stt['l'] and o['t']<=stt['b'] and o['b']>=stt['t'] for o in m['outs'])
    check(m['step']=='Tour · Step 3 of 8' and near and m['outIn'] and m['overlap']==0,f's20 r13: step 3 at 1440 × 900 then 375 × 800: still {m["step"]}, outline on #status, in the viewport')
    await pg.set_viewport_size({'width':800,'height':375}); await pg.wait_for_timeout(300)
    m=await pg.evaluate(TOUR_M); stt=(await pg.evaluate("(()=>{const r=document.querySelector('#status').getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}})()"))
    near=any(o['l']<=stt['r'] and o['r']>=stt['l'] and o['t']<=stt['b'] and o['b']>=stt['t'] for o in m['outs'])
    check(m['step']=='Tour · Step 3 of 8' and near and m['outIn'] and m['overlap']==0,f's20 r13: then 800 × 375: still {m["step"]}, outline on #status, in the viewport, no overlap')
    await pg.set_viewport_size({'width':375,'height':812}); await pg.wait_for_timeout(300)
    y0=await pg.evaluate("scrollY"); await pg.evaluate("window.scrollBy(0,200)"); await pg.wait_for_timeout(250)
    m=await pg.evaluate(TOUR_M); sy=await pg.evaluate("scrollY"); ty=await pg.evaluate("document.querySelector('#status').getBoundingClientRect().top")
    oy=m['outs'][0]['t'] if m['outs'] else None
    check(m and m['step']=='Tour · Step 3 of 8' and sy>y0+100 and oy is not None and abs(oy-max(3,ty-4))<=2,f's20 r12: at 375 px a scroll of 200 keeps the tour at step 3 and the outline follows #status (top {oy} vs {ty-4:.0f}); the page was not jumped back ({y0:.0f} -> {sy:.0f})')
    await pg.click('.tb-skip'); await pg.wait_for_timeout(250)
    check(await pg.locator('#tour-bar').count()==0 and (await pg.evaluate('document.querySelector("#showme-live").textContent'))=='Tour skipped.' and await st(pg,TOUR_KEY) is None,'s21 r3: Skip closes it, announces it and writes nothing')
    await pg.goto(page_url()); await pg.wait_for_selector('#tour-bar',timeout=3000)
    check(True,'s21 r3: after a Skip the next bare open shows the tour again')
    await ctx.close()
    # the hashes never start it
    for hs in ['#lesson=intro:12','#lesson=loc:1','#learn','#notes=ch1','#x']:
        ctx,pg,_=await new(1440,900,hash=hs); await pg.wait_for_timeout(2500)
        check(await pg.locator('#tour-bar').count()==0,f's20 r14: {hs} opened on empty storage: no tour after 2.5 s')
        if hs=='#x':
            await pg.evaluate("location.hash=''"); await pg.wait_for_timeout(600)
            check(await pg.locator('#tour-bar').count()==0,'s20 r14: nor a later hashchange to an empty hash')
        await ctx.close()
    # the last-step buttons, with reload; the pref row; the lesson's and the menu's start
    ctx,pg,_=await new(1440,900); await pg.wait_for_selector('#tour-bar')
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(100)
    await pg.click('.tb-off'); await pg.wait_for_timeout(250)
    check(await st(pg,TOUR_KEY)=='off' and await st(pg,'nav-stack-lab.firstrun')=='1' and await pg.locator('#tour-bar').count()==0 and (await pg.evaluate('document.querySelector("#showme-live").textContent'))=='Tour closed. It will not show again.' and await pg.evaluate('document.querySelector("#firstrun").hidden'),"s21 r2, r16: Don't show again writes 'off', marks the hint done, closes and announces it")
    await pg.goto(page_url()); await pg.wait_for_timeout(1800)
    check(await pg.locator('#tour-bar').count()==0,"s21 r2: after 'off' the next open shows no tour")
    await pg.click('#tg-view'); await pg.wait_for_timeout(100)
    items=await pg.evaluate("""() => { const m=document.querySelector('#viewmenu'), h=[...m.querySelectorAll('.vm-h')].find(x=>x.textContent==='Help'), a=[]; for(let e=h.nextElementSibling;e;e=e.nextElementSibling) a.push(e.id); const p=document.querySelector('#vm-tourpref');
      return {ids:a, pressed:p.getAttribute('aria-pressed'), val:p.querySelector('span').textContent, name:p.querySelector('b').textContent, tour:document.querySelector('#vm-tour b').textContent+' / '+document.querySelector('#vm-tour span').textContent}; }""")
    vm=await pg.evaluate("(()=>{const a=document.querySelector('#vm-videos'); return a&&[a.tagName,a.getAttribute('href'),a.target,a.querySelector('b').textContent]})()")
    check(vm==['A',VIDEOS_URL,'_blank','Watch the intro videos'],f'feedback: View → Help links to the intro videos in a new tab ({vm})')
    check(items['ids'][0]=='vm-tour' and items['tour']=='Take the tour / 8 steps' and 'vm-tourpref' in items['ids'] and items['pressed']=='false' and items['val']=='Off' and items['name']=='Show the tour when the page opens',f's21 r4, r5: Help lists {items["ids"]}; the row reads {items["name"]!r}: {items["val"]}, aria-pressed {items["pressed"]}')
    await pg.click('#vm-tourpref'); await pg.wait_for_timeout(100)
    v=await pg.evaluate("[document.querySelector('#vm-tourpref').getAttribute('aria-pressed'),document.querySelector('#vm-tourpref span').textContent]")
    check(await st(pg,TOUR_KEY)=='every' and v==['true','On'],f's21 r5: pressing the row writes \'every\' and reads {v}')
    await pg.click('#vm-tourpref'); check(await st(pg,TOUR_KEY)=='off','s21 r5: pressing it again writes \'off\'')
    await pg.click('#vm-tourpref'); await pg.keyboard.press('Escape')
    await pg.goto(page_url()); await pg.wait_for_selector('#tour-bar',timeout=3000)
    check(True,"s21 r2, r5: after 'every' the next bare open shows the tour")
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(100)
    await pg.click('.tb-every'); await pg.wait_for_timeout(250)
    check(await st(pg,TOUR_KEY)=='every' and (await pg.evaluate('document.querySelector("#showme-live").textContent'))=='Tour closed. It will show every time.',"s21 r2: Show every time writes 'every' and announces it")
    await pg.goto(page_url()); await pg.wait_for_selector('#tour-bar',timeout=3000); check(True,"s21 r2: after 'every' the tour shows on the next open")
    await ctx.close()
    # a start from the lesson (Try 9) and from the View menu, on a visit where it is off
    ctx,pg,_=await new(1440,900,hash='#lesson=intro:12',init=SEEN); await pg.wait_for_timeout(900)
    n=await pg.locator('#learnview button[data-try^="intro:11:"]').count()
    check(n==9,f's21 r4: the lesson has 9 experiment buttons ({n})')
    snap0=await pg.evaluate(TOUR_SNAP); b9=pg.locator('#learnview button[data-try="intro:11:8"]')
    await b9.evaluate("b=>b.scrollIntoView({block:'center'})"); await b9.focus(); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(500)
    m=await pg.evaluate(TOUR_M); check(m and m['step']=='Tour · Step 1 of 8' and await st(pg,TOUR_KEY)=='off',f's21 r4: "Take the tour" starts at Step 1 of 8; the stored choice is as it was')
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(120)
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(250)
    foc=await pg.evaluate("document.activeElement.dataset.try||document.activeElement.tagName")
    check(foc=='intro:11:8' and await st(pg,TOUR_KEY)=='off',f's20 r20: after a manual start focus returns to the Try button ({foc})')
    check(await pg.evaluate(TOUR_SNAP)==snap0,'s20 r3: the lesson\'s start, all eight steps and Esc: settings, level, run and mode unchanged (step 8 does not run L1)')
    await ctx.close()
    ctx,pg,_=await new(1440,900,init=SEEN); await pg.wait_for_timeout(900)
    check(await pg.locator('#tour-bar').count()==0,'s21 r2: with the choice stored as off a bare open shows no tour')
    await pg.click('#tg-view'); await pg.click('#vm-tour'); await pg.wait_for_timeout(500)
    m=await pg.evaluate(TOUR_M); menu_closed=await pg.evaluate("document.querySelector('#viewmenu').hidden")
    check(m and m['step']=='Tour · Step 1 of 8' and menu_closed and await st(pg,TOUR_KEY)=='off',"s21 r4: View → Help → Take the tour closes the menu and starts at Step 1 of 8")
    # the areas that are not on screen on a bare open: step 7 (Learn) points at Simulate / Learn; the dock off gives step 4's text
    for i in range(6): await pg.click('.tb-next'); await pg.wait_for_timeout(150)
    m=await pg.evaluate(TOUR_M); mod=await pg.evaluate("(()=>{const r=document.querySelector('#modesel').getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}})()")
    check(m['step']=='Tour · Step 7 of 8' and 'behind the Learn button' in m['label'] and len(m['outs'])==1 and m['outs'][0]['l']<=mod['l']+1 and m['outs'][0]['r']>=mod['r']-1,f's20 r5, r6: step 7 from Simulate: the gone text and the outline on Simulate / Learn ({m["label"][:40]!r})')
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
    foc=await pg.evaluate("document.activeElement.id")
    check(foc=='tg-view',f's20 r20: after the menu\'s start focus returns to the View button ({foc!r})')
    await pg.evaluate("document.querySelector('#dock').style.display='none'")   # the dock gone (a layout that hides it)
    await pg.click('#tg-view'); await pg.click('#vm-tour'); await pg.wait_for_timeout(400)
    for i in range(3): await pg.click('.tb-next'); await pg.wait_for_timeout(150)
    m=await pg.evaluate(TOUR_M); cx=(m['lab']['l']+m['lab']['r'])/2 if m['lab'] else 0
    check(m['step']=='Tour · Step 4 of 8' and 'dock is hidden' in m['label'] and len(m['outs'])==0 and abs(cx-m['vp'][0]/2)<4 and m['overlap']==0,f's20 r5: dock off: step 4 says {m["label"][:40]!r}, no hole, the label centred (x {cx:.0f} of {m["vp"][0]})')
    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
    # with the loop analysis showing, steps 1, 2, 3 and 8 point back at the simulator
    await pg.evaluate("window.__an.lessonGo(window.__an.LESSONS[0].tries[0][1])"); await pg.wait_for_timeout(500)
    await pg.click('#tg-view'); await pg.click('#vm-tour'); await pg.wait_for_timeout(400)
    seen=[]
    for k in range(8):
        m=await pg.evaluate(TOUR_M); seen.append('Back to the simulator' in (m['label'] or ''))
        if k<7: await pg.click('.tb-next'); await pg.wait_for_timeout(150)
    check([seen[i] for i in (0,1,2,7)]==[True]*4 and m['overlap']==0,f's20 r7: with Analyze showing, steps 1, 2, 3 and 8 say "Back to the simulator" ({seen})')
    await ctx.close()
    # without storage: shows on every open, says so on step 8, the buttons close it without writing
    NOSTORE="Storage.prototype.setItem=function(){throw new Error('denied')}; Storage.prototype.removeItem=function(){throw new Error('denied')};"
    ctx,pg,_=await new(1440,900,init=NOSTORE); await pg.wait_for_selector('#tour-bar',timeout=3000)
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(100)
    m=await pg.evaluate(TOUR_M)
    check("can’t remember your choice" in m['note'] and m['note'].startswith('This browser') and 'can’t remember' in m['live'] and m['step']=='Tour · Step 8 of 8',f's21 r6: without storage step 8 says: {m["note"]!r}')
    check(m['bar']['h']<=56 and not m['qIn'] and m['overlap']==0,f's20 r8, r9, s21 r6: without storage the note is in the label too: bar {m["bar"]["h"]:.0f} px high at 1440, overlap {m["overlap"]} px²')
    await ctx.close()
    ctx,pg,_=await new(375,812,init=NOSTORE); await pg.wait_for_selector('#tour-bar',timeout=3000)
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(100)
    m=await pg.evaluate(TOUR_M)
    check(m['bar']['h']<=96 and m['overlap']==0 and all(b[2]>=44 and b[3]>=44 for b in m['btns']) and m['note'].startswith('This browser'),f's20 r8, r9, s21 r6: without storage at 375 px step 8: bar {m["bar"]["h"]:.0f} px high, overlap {m["overlap"]} px², buttons {[(b[2],b[3]) for b in m["btns"]]}')
    await ctx.close()
    ctx,pg,_=await new(1440,900,init=NOSTORE); await pg.wait_for_selector('#tour-bar',timeout=3000)
    for i in range(7): await pg.click('.tb-next'); await pg.wait_for_timeout(100)
    await pg.click('.tb-off'); await pg.wait_for_timeout(250)
    check(await pg.locator('#tour-bar').count()==0 and await st(pg,TOUR_KEY) is None,"s21 r6: without storage 'Don't show again' closes it and writes nothing")
    await pg.goto(page_url()); await pg.wait_for_selector('#tour-bar',timeout=3000); check(True,'s21 r6: without storage the tour shows on the next open too')
    await ctx.close()
    await bt.close()

async def groupheads(b,watch):
    area('Group headings')
    # a state stored before the completion rule changed (every experiment pressed, Check yourself passed, no picks): it loads as done (s6)
    store=json.dumps({'tried':{'intro:0':[0,1]},'check':{'intro:0':1},'seen':{'intro:0':1}})
    for w,h in [(375,812),(760,900),(1440,900)]:
        for scheme in ('light','dark'):
            ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme=scheme); pg=await ctx.new_page(); watch(pg)
            await pg.add_init_script("localStorage.setItem('nav-stack-lab.learn',%s)"%json.dumps(store))
            await pg.goto(page_url('#learn')); await pg.wait_for_timeout(800)
            r=await pg.evaluate("""() => [...document.querySelectorAll('.lgroup[data-sys]')].map(g=>{const h=g.querySelector(':scope > h3'), c=getComputedStyle(h), t=getComputedStyle(g.querySelector('.lesson .ltitle')),
              probe=document.createElement('i'); probe.style.color='var(--sys)'; g.appendChild(probe); const sys=getComputedStyle(probe).color; probe.remove();
              const p=h.querySelector('.lg-prog'), pr=p&&p.getBoundingClientRect(), hr=h.getBoundingClientRect(), n=h.nextElementSibling;
              return {id:g.dataset.sys, ratio:parseFloat(c.fontSize)/parseFloat(t.fontSize), wt:c.fontWeight, colour:c.color===sys, bar:parseFloat(c.borderLeftWidth)>=3&&c.borderLeftColor===sys,
                note:!!n&&n.classList.contains('note'), prog:p?p.textContent:null, onLine:!!pr&&pr.top>=hr.top-1&&pr.bottom<=hr.bottom+1, fit:h.scrollWidth<=h.clientWidth+1&&g.scrollWidth<=g.clientWidth+1}; })""")
            # the heading colour is a color-mix() for Foundations: resolve each to rgb() through a canvas before measuring
            await pg.evaluate("""() => { const c=document.createElement('canvas').getContext('2d'); document.querySelectorAll('.lgroup[data-sys] > h3').forEach(h=>{ c.clearRect(0,0,1,1); c.fillStyle=getComputedStyle(h).color; c.fillRect(0,0,1,1); const d=c.getImageData(0,0,1,1).data; h.style.color=`rgb(${d[0]},${d[1]},${d[2]})`; }); }""")
            cc=await pg.evaluate(CONTRAST,['.lgroup[data-sys="%s"] > h3'%g for g in ('intro','loc','per','plan','ctl','saf')])
            bad=[x['id'] for x in r if not(x['ratio']>=1.25 and x['wt']=='700' and x['colour'] and x['bar'] and x['note'] and x['onLine'] and x['fit'] and x['prog'] and re.match(r'^\d+ of \d+ done$',x['prog']))]
            check(len(r)==6 and not bad,f's19 r1: at {w} px {scheme} the 6 group headings are {r[0]["ratio"]:.2f}x a lesson title, weight 700, in the group colour with a bar, note and "n of m done" on the line, no overflow (bad: {bad})')
            check(r[0]['prog']=='1 of 12 done',f's19 r1: the Foundations count follows lessonState ({r[0]["prog"]!r} with one lesson done)')
            check(all(c[1] and c[1]>=4.5 for c in cc),f's19 r2: heading contrast at {w} px {scheme}: {[c[1] for c in cc]}')
            await pg.evaluate("window.__an.openLesson('intro:3')"); await pg.wait_for_timeout(300)
            hid=await pg.evaluate("[...document.querySelectorAll('.lgroup > h3')].every(h=>getComputedStyle(h).display==='none')")
            check(hid,f's19 r2: while a lesson is read the group headings stay hidden as before ({w} px {scheme})')
            await ctx.close()

async def completion(b,watch):
    area('Completion rule')
    LK='nav-stack-lab.learn'
    async def fresh(store=None,w=1440,h=900):
        ctx=await b.new_context(viewport={'width':w,'height':h}); pg=await ctx.new_page(); watch(pg)
        if store is not None: await pg.add_init_script("localStorage.setItem('%s',%s)"%(LK,json.dumps(json.dumps(store))))
        await pg.goto(page_url('#lesson=intro:1')); await pg.wait_for_timeout(800)
        return ctx,pg
    ST="""()=>{const A=window.__an,s=A.lessonState('intro:0');const sum=document.querySelector('details.lesson[data-l="intro:0"] summary');
      return {st:s.st,tip:sum.title,strip:[...document.querySelectorAll('.lprog .lp-step')].map(x=>[x.textContent,x.title,x.className]),txt:document.querySelector('.lprog .lp-txt').textContent,
        dot:document.querySelector('.lprog .ldot').dataset.st,LEARN:JSON.parse(localStorage.getItem('%s'))}}"""%LK
    async def run(pg,j,pick=None):
        if pick is not None: await pg.locator(f'.predict[data-pk="intro:0:{j}"] .pred-opt').nth(pick).click()
        await pg.click(f'#learnview button[data-try="intro:0:{j}"]'); await pg.wait_for_timeout(500)
    n=await (await fresh())[1].evaluate("window.__an.lessonItem('intro:0').L.tries.filter(t=>t[2]&&t[2].predict).length")
    check(n==2,f's5: Foundations lesson 2 has two experiments with a Predict ({n}); the cases below use both')
    # a pick before each run: done, the strip all ticked, the tooltip counts both
    ctx,pg=await fresh(); await run(pg,0,0); await run(pg,1,1); r=await pg.evaluate(ST)
    check(r['st']=='done' and r['dot']=='done' and r['txt']=='Lesson done' and [x[0] for x in r['strip']]==['✓ Experiment 1','✓ Experiment 2'] and r['tip']=='Done: 2 of 2 experiments run, 2 of 2 predictions made first',f's5 done needs picks before runs: both picked then run is done ({r["st"]}, {r["tip"]!r}, {[x[0] for x in r["strip"]]})')
    check(not r['LEARN'].get('done') and r['LEARN']['pre'].keys()=={'intro:0:0','intro:0:1'},f's5: a lesson done by the new rule is not marked in LEARN.done ({r["LEARN"].get("done")})')
    await ctx.close()
    # every experiment run but one without a pick first: part, named in the strip and the tooltip; a pick after the run does not mend it
    ctx,pg=await fresh(); await run(pg,0); await run(pg,1,1); r=await pg.evaluate(ST)
    miss=r['strip'][0]
    check(r['st']=='part' and r['txt']=='To complete this lesson:' and miss[0]=='○ Experiment 1: run, but no pick before it' and miss[1]=='Pick an answer first, then run. Reset the lesson to redo it.' and r['strip'][1][0]=='✓ Experiment 2' and r['tip']=='Started: 2 of 2 experiments run, 1 of 2 predictions made first; no pick before the run: experiment 1',f's5 done needs picks before runs: a run without a pick stays part and is named ({r["st"]}, {r["tip"]!r}, {miss})')
    await pg.locator('.predict[data-pk="intro:0:0"] .pred-opt').nth(0).click(); await pg.wait_for_timeout(200); r=await pg.evaluate(ST)
    check(r['st']=='part' and not r['LEARN']['pre'].get('intro:0:0'),f's5: a pick after the run does not mend it ({r["st"]})')
    # Reset of the lesson clears it, and it can then be completed
    await pg.click('.lp-reset'); await pg.wait_for_timeout(300); await pg.goto(page_url('#lesson=intro:1')); await pg.wait_for_timeout(700); r=await pg.evaluate(ST)
    L=r['LEARN']; check(not L['pre'] and not L['pred'] and not L['tried'] and not L.get('done') and r['st']=='none',f's5/s6 r16: Reset clears pre, pred, tried and done ({L})')
    await run(pg,0,0); await run(pg,1,0); r=await pg.evaluate(ST)
    check(r['st']=='done',f's5 r13: after Reset the lesson can be completed ({r["st"]})')
    await ctx.close()
    # a lesson without any Predict counts when run: the tour (intro:11) has Show me steps only
    ctx,pg=await fresh(); r=await pg.evaluate("""()=>{const A=window.__an,it=A.lessonItem('intro:11'),n=it.L.tries.length;A.LEARN.tried['intro:11']=[...Array(n).keys()];return {n,st:A.lessonState('intro:11').st,p:A.lessonState('intro:11').q}}""")
    check(r['st']=='done' and r['p']==0,f's5: a lesson with no Predict is done when every experiment is run ({r})')
    await ctx.close()
    # s6: the stored state of the old rule: every experiment pressed and the check passed is done, and stays done after a later pick
    ctx,pg=await fresh({'tried':{'intro:0':[0,1]},'check':{'intro:0':1},'seen':{'intro:0':1},'pred':{'intro:0:0':1}}); r=await pg.evaluate(ST)
    check(r['st']=='done' and r['LEARN']['done']=={'intro:0':1} and r['LEARN']['v']==2 and r['LEARN']['pre']=={'intro:0:0':True} and [x[0] for x in r['strip']]==['✓ Experiment 1','✓ Experiment 2'],f's6 legacy done: an old done lesson loads as done, v 2, its stored pick counted as first ({r["st"]}, {r["LEARN"]})')
    await pg.locator('.predict[data-pk="intro:0:1"] .pred-opt').nth(0).click(); await pg.wait_for_timeout(200); r=await pg.evaluate(ST)
    check(r['st']=='done',f's6 r15: a later pick does not unset done ({r["st"]})')
    await pg.reload(); await pg.wait_for_timeout(700); r=await pg.evaluate(ST); check(r['st']=='done',f's6: still done after a reload ({r["st"]})')
    await pg.click('.lp-reset'); await pg.wait_for_timeout(300); await pg.goto(page_url('#lesson=intro:1')); await pg.wait_for_timeout(700); r=await pg.evaluate(ST)
    check(r['st']=='none' and not r['LEARN'].get('done'),f's6 r16: Reset takes a legacy done lesson back to not started ({r["st"]}, {r["LEARN"].get("done")})')
    await ctx.close()
    # old state that never passed the check was not done and is not done now; a state of the new version is not migrated again
    ctx,pg=await fresh({'tried':{'intro:0':[0,1]},'seen':{'intro:0':1},'pred':{'intro:0:0':1}}); r=await pg.evaluate(ST)
    check(r['st']=='part' and not r['LEARN'].get('done') and r['LEARN']['pre']=={'intro:0:0':True},f's6: old state without a passed check stays started ({r["st"]})')
    await ctx.close()
    ctx,pg=await fresh({'v':2,'tried':{'intro:0':[0,1]},'check':{'intro:0':1},'seen':{'intro:0':1}}); r=await pg.evaluate(ST)
    check(r['st']=='part',f's6: state already at version 2 is not migrated ({r["st"]})')
    await ctx.close()

async def tryjump(b,watch):
    area('Try jump')
    async def new(w,h,scheme='light',hash='#lesson=intro:2',rm=False):
        ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme=scheme,has_touch=w<700,is_mobile=w<700,reduced_motion='reduce' if rm else 'no-preference'); pg=await ctx.new_page(); watch(pg)
        await pg.goto(page_url(hash)); await pg.wait_for_timeout(800); return ctx,pg
    TRY='[data-try]:visible'
    for w,h in [(375,812),(760,900),(900,700)]:
        for scheme in ('light','dark'):
            ctx,pg=await new(w,h,scheme)
            btn=pg.locator(TRY).first; await btn.scroll_into_view_if_needed()
            # r4: the press (by keyboard) does not move focus; r1: no pick made (the button is dimmed), the stage top at the viewport top
            await btn.focus(); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(1300)
            await pg.evaluate(SETTLED); top=await pg.evaluate(STAGE_TOP); foc=await pg.evaluate("document.activeElement.dataset.try||document.activeElement.tagName")
            check(0<=top<=8 and foc=='intro:1:0',f's15 r1, r4: at {w}x{h} {scheme}, a Try pressed with no pick puts the stage top at {top:.1f} px and leaves focus on the button ({foc})')
            bk=await pg.evaluate(TRYB)
            check(bk['shown'] and bk['txt']=='Back to experiment 1' and bk['pos']=='fixed',f's15 r3: the back button shows, fixed, reading {bk["txt"]!r}')
            # r3: not over Run or the status strip, inside the viewport, above the phone's bottom bar; r4: fits, has a name, shows its ring
            g=await pg.evaluate("""() => { const k=document.querySelector('#try-back').getBoundingClientRect(), o=s=>{const e=document.querySelector(s); if(!e) return false; const r=e.getBoundingClientRect(); return !(k.right<=r.left||k.left>=r.right||k.bottom<=r.top||k.top>=r.bottom);}, bb=document.querySelector('.bottombar');
                const bbr=bb&&getComputedStyle(bb).display!=='none'&&bb.getBoundingClientRect();
                document.querySelector('#try-back').focus(); const f=document.querySelector('#try-back'), cs=getComputedStyle(f);
                return {run:o('#run'), status:o('#status'), bar:bbr?k.bottom<=bbr.top:true, fit:k.left>=0&&k.right<=innerWidth&&k.top>=0&&k.bottom<=innerHeight,
                  ring:f.matches(':focus-visible')&&cs.outlineStyle!=='none'&&parseFloat(cs.outlineWidth)>=2, name:f.textContent.trim().length>0, w:Math.round(k.width)}; }""")
            check(not g['run'] and not g['status'] and g['bar'] and g['fit'] and g['ring'] and g['name'],f's15 r3, r4: at {w}x{h} {scheme} the button covers neither Run nor the status strip, sits above the bottom bar, fits ({g["w"]} px wide), has a name and a focus ring ({g})')
            cc=await pg.evaluate(CONTRAST,['#try-back'])
            check(cc[0][1] and cc[0][1]>=4.5,f's15 r4: the button text has contrast {cc[0][1]} in {scheme} at {w} px')
            if scheme=='light' and w==375:
                # r3: pressing it scrolls the Try's button into view with the why question below it and focuses the first cause
                await pg.click('#try-back'); await pg.wait_for_timeout(1300)
                r=await pg.evaluate("""(sel) => { const f=document.activeElement, b=document.querySelector('[data-try="intro:1:0"]'), w=b.closest('li').querySelector('.why');
                    return {focus:f.className, inLi:f.closest('li')===b.closest('li'), below:!!w && w.getBoundingClientRect().top>=b.getBoundingClientRect().bottom-1}; }""")
                inview=await pg.evaluate(VISBTN,'[data-try="intro:1:0"]')
                bk=await pg.evaluate(TRYB)
                check(inview and r['below'] and r['inLi'] and 'why-opt' in r['focus'] and not bk['shown'],f's15 r3: Back brings the button into view with the why question under it, focuses its first cause and hides ({r}, in view {inview})')
                # hides when the Try's button scrolls into view; another Try re-labels it; closing the lesson and leaving Learn hide it
                await pg.evaluate("document.querySelector('[data-try=\"intro:1:1\"]').click()"); await pg.wait_for_timeout(1300)
                bk=await pg.evaluate(TRYB)
                check(bk['shown'] and bk['txt']=='Back to experiment 2',f's15 r3: another Try moves the button to that Try ({bk})')
                await pg.evaluate("document.querySelector('[data-try=\"intro:1:1\"]').scrollIntoView({block:'center'})"); await pg.wait_for_timeout(400)
                check(not (await pg.evaluate(TRYB))['shown'],'s15 r3: the button hides once the Try\'s button is in view')
                await pg.evaluate("document.querySelector('[data-try=\"intro:1:1\"]').click()"); await pg.wait_for_timeout(1300)
                await pg.evaluate("window.scrollTo(0,document.body.scrollHeight)"); await pg.wait_for_timeout(300)
                await pg.evaluate("document.querySelector('#learn-back').click()"); await pg.wait_for_timeout(300)
                check(not (await pg.evaluate(TRYB))['shown'],'s15 r3: closing the lesson hides the button')
                await ctx.close()
                # leaving Learn hides it (a fresh page)
                ctx,pg=await new(w,h)
                await pg.locator(TRY).first.click(); await pg.wait_for_timeout(1300)
                shown=(await pg.evaluate(TRYB))['shown']
                await pg.evaluate("document.querySelector('#bb-learn').click()"); await pg.wait_for_timeout(300)
                check(shown and not (await pg.evaluate(TRYB))['shown'],'s15 r3: leaving Learn hides the button')
            await ctx.close()
    # r1: with a pick (the same Try after answering its Predict), a chapter's Try, and a Try that opens Analyze
    ctx,pg=await new(375,812)
    await pg.locator('.pred-opt:visible').first.click(timeout=5000); await pg.wait_for_timeout(100)
    await pg.locator(TRY).first.click(); await pg.wait_for_timeout(1300)
    await pg.evaluate(SETTLED); top=await pg.evaluate(STAGE_TOP); check(0<=top<=8,f's15 r1: a Try pressed after a pick puts the stage top at {top:.1f} px at 375'); await ctx.close()
    for w,h in [(375,812),(760,900)]:
        ctx,pg=await new(w,h,hash='#notes=ch1'); btn=pg.locator('button.try:visible').first; await btn.scroll_into_view_if_needed(); await btn.click(); await pg.wait_for_timeout(1300)
        await pg.evaluate(SETTLED); top=await pg.evaluate(STAGE_TOP); bk=await pg.evaluate(TRYB)
        check(0<=top<=8 and bk['shown'] and bk['txt']=='Back to the lesson',f's15 r1, r3: a chapter Try at {w} px puts the stage top at {top:.1f} px and offers {bk["txt"]!r}'); await ctx.close()
        ctx,pg=await new(w,h,hash='#lesson=ctl:2'); btn=pg.locator(TRY).first; await btn.scroll_into_view_if_needed(); await btn.click(); await pg.wait_for_timeout(1300)
        await pg.evaluate(SETTLED); r=await pg.evaluate("() => { const a=document.querySelector('#anview'), m=a.querySelector('.an-main').getBoundingClientRect(); return {an:!a.hidden, top:m.top}; }")
        check(r['an'] and 0<=r['top']<=8,f's15 r1: a Try that opens Analyze scrolls to its response plots at {w} px ({r})'); await ctx.close()
    # r1: instant under prefers-reduced-motion (the jump has landed 150 ms after the press)
    ctx,pg=await new(375,812,rm=True); btn=pg.locator(TRY).first; await btn.scroll_into_view_if_needed(); await btn.click(); await pg.wait_for_timeout(150)
    top=await pg.evaluate(STAGE_TOP); check(0<=top<=8,f's15 r1: with reduced motion the jump is instant (stage top {top:.1f} px after 150 ms)'); await ctx.close()
    # r2: on the desktop grid nothing scrolls and there is no button
    ctx,pg=await new(1440,900); btn=pg.locator(TRY).first; await btn.scroll_into_view_if_needed()
    before=await pg.evaluate("[scrollY, document.querySelector('#learnview').scrollTop, document.querySelector('.right')&&document.querySelector('.right').scrollTop]")
    await btn.click(); await pg.wait_for_timeout(1300)
    after=await pg.evaluate("[scrollY, document.querySelector('#learnview').scrollTop, document.querySelector('.right')&&document.querySelector('.right').scrollTop]")
    check(before==after and not (await pg.evaluate(TRYB))['shown'],f's15 r2: at 1440 the press scrolls nothing and shows no back button ({before} -> {after})'); await ctx.close()
async def raise3d(b,watch):
    for w,h in ((375,812),(760,900),(1440,900)):
        for scheme in ('light','dark'):
            ctx=await b.new_context(viewport={'width':w,'height':h},color_scheme=scheme,has_touch=w<700,is_mobile=w<700); pg=await ctx.new_page(); watch(pg)
            await fresh(pg,'#l=L5&seed=7')
            res=await pg.evaluate("([b,t]) => { document.querySelector('#mv-3d').click(); return ("+ON_RAISE+")([b,t]); }",[['#v3-wait'],[]])
            await frames(pg,4)
            await pg.evaluate("window.__v3.fix(0.75, 30)"); await pg.click('#mv-key'); await frames(pg,2)
            res+=await pg.evaluate(ON_RAISE,[[q for q in RAISE_BOX if q not in ('#v3-wait','.v3lost-box')],[q for q in RAISE_TXT if not q.startswith(('.v3lost','#v3-lost'))]])
            await pg.evaluate("window.__v3.lose()"); await pg.wait_for_timeout(400)
            res+=await pg.evaluate(ON_RAISE,[['.v3lost-box'],['.v3lost-box p','#v3-lostmsg']])
            bad=[r for r in res if not r[1] or (r[2] is not None and (not isinstance(r[2],(int,float)) or r[2]<4.5))]
            check(not bad,f"s12 r5 at {w} px, {scheme}: the key, caption, chip, wait and lost messages and the camera segment sit on --raise"
                  +f" (text {min(r[2] for r in res if isinstance(r[2],(int,float)))}:1 or more)"+(f' — FAILING {bad}' if bad else ''))
            await ctx.close()
async def main():
    t_start=time.time()
    async with async_playwright() as p:
        # WebGL for the 3D view's checks: headless Chromium draws it with SwiftShader, which newer builds ask for by name
        b=await launch(p,args=['--enable-unsafe-swiftshader'])
        ctx=await b.new_context(viewport={'width':1440,'height':900},accept_downloads=True,color_scheme='light')
        pg=await ctx.new_page(); errs=[]
        def watch(q):
            q.on('console', lambda m: errs.append(m.text) if m.type=='error' and 'favicon' not in m.text else None)
            q.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)))
        watch(pg)
        pg.set_default_timeout(8000)
        try:
            await fresh(pg)
            await pg.evaluate("window.__nav.setLevel('advanced')")
            ADV.append(pg)

            # ---- the Changed badge: a setting changed from the panel counts, its ↺ puts it back
            area('Changed')
            n0=await pg.inner_text('#chg-n')
            await tab(pg,'loc'); await pg.click('#pane [data-k="loc"] button[data-v="ekf"]'); await pg.wait_for_timeout(200)
            check(n0=='0' and await pg.inner_text('#chg-n')=='1','the badge counts the changed setting (0 → '+await pg.inner_text('#chg-n')+')')
            await pg.click('#tg-chg'); await pg.wait_for_timeout(80)
            row=await pg.locator('#chgpanel li:has([data-rst="loc"])').inner_text()
            check('EKF' in row and 'Ground truth' in row,'Changed lists it with the new and the default value: '+row.replace('\n',' '))
            await pg.click('#chgpanel [data-rst="loc"]'); await pg.wait_for_timeout(200)
            check(await pg.evaluate('window.__nav.P.loc')=='truth' and await pg.inner_text('#chg-n')=='0','its reset puts the default back and the badge to 0')
            await pg.click("#tg-chg"); await pg.wait_for_timeout(50)

            # ---- the keyboard sheet: the keys it lists do what it says
            area('Keyboard sheet')
            await blur(pg); await pg.keyboard.press('?'); await pg.wait_for_timeout(100)
            sheet=await pg.evaluate('''() => { const d=document.querySelector('#keysdlg'); return {open:!!(d&&d.open), rows:d?[...d.querySelectorAll('dt')].map(t=>[t.innerText.replace(/\\s+/g,' ').trim(), t.nextElementSibling.innerText]):[]}; }''')
            keys=dict(sheet['rows'])
            check(sheet['open'] and len(keys)>=15,f'? opens the sheet ({len(keys)} rows)')
            for k,d in [('Space','Run or pause'),('N','Step 0.5 s'),('R','Reset'),('F','Follow the robot'),('A','Simulate ⇄ Analyze'),('V G H K B','Select · Goal')]:
                check(k in keys and keys[k].startswith(d),f'the sheet lists {k}: {keys.get(k)}')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
            check(not await pg.evaluate("document.querySelector('#keysdlg').open"),'Escape closes the sheet')
            await blur(pg)
            await pg.keyboard.press(' '); await pg.wait_for_timeout(700)
            r1=await pg.evaluate("[document.querySelector('#run').textContent, window.__nav.S.t]")
            await pg.keyboard.press(' '); await pg.wait_for_timeout(100)
            t1=await pg.evaluate('window.__nav.S.t'); await pg.wait_for_timeout(300); t2=await pg.evaluate('window.__nav.S.t')
            check(r1[0]=='Pause' and r1[1]>0.2,f'Space runs (button says {r1[0]}, t {r1[1]:.2f} s)')
            check(t1==t2 and await pg.inner_text('#run')=='Run',f'Space again pauses (t stays {t2:.2f} s)')
            await pg.keyboard.press('n'); await pg.wait_for_timeout(300); t3=await pg.evaluate('window.__nav.S.t')
            check(abs(t3-t2-0.5)<0.01,f'N steps 0.5 s ({t2:.2f} → {t3:.2f} s)')
            await pg.keyboard.press('r'); await pg.wait_for_timeout(200)
            check(await pg.evaluate('window.__nav.S.t')==0 and '0.0 s' in await pg.inner_text('#status'),'R resets the run to 0.0 s')
            await pg.keyboard.press('f'); await pg.wait_for_timeout(80)
            f1=await pg.evaluate("[window.__nav.VIEW.follow, document.querySelector('#mv-follow').getAttribute('aria-pressed')]")
            await pg.keyboard.press('f'); await pg.wait_for_timeout(80)
            f2=await pg.evaluate("[window.__nav.VIEW.follow, document.querySelector('#mv-follow').getAttribute('aria-pressed')]")
            check(f1==[True,'true'] and f2==[False,'false'],f'F follows the robot and F again stops ({f1} → {f2})')
            await pg.keyboard.press('a'); await pg.wait_for_timeout(250)
            m1=await pg.evaluate("[window.__an.AN.mode]")
            await pg.keyboard.press('a'); await pg.wait_for_timeout(250)
            m2=await pg.evaluate("window.__an.AN.mode")
            check(m1[0]=='an' and m2=='sim',f'A switches to Analyze and back ({m1[0]} → {m2})')
            await pg.keyboard.press('v'); v1=await pg.evaluate("document.querySelector('#map').dataset.tool")
            await pg.keyboard.press('g'); v2=await pg.evaluate("document.querySelector('#map').dataset.tool")
            check(v1=='select' and v2=='wp',f'V picks Select and G Goal (map tool {v1} → {v2})')

            # ---- the timeline: replay a moment, the loop region, back to live
            area('Replay and loop')
            t=await pg.evaluate(START,200); await pg.wait_for_timeout(200)
            s=await pg.evaluate(TL)
            check(t>9.9 and s['state']=='live' and s['txt']==f'{t:.1f} s · live' and not s['badge'],f'after {t:.1f} s the timeline is live: "{s["txt"]}"')
            await pg.evaluate(SCRUB,0.4); await pg.wait_for_timeout(400)
            s=await pg.evaluate(TL)
            check(s['state']=='replay' and s['badge'],'scrubbing shows the REPLAY badge and the replay state')
            check(s['shown'] is not None and 3<s['shown']<5.5 and s['end']==round(t,1),f'the timeline reads the scrubbed moment: "{s["txt"]}"')
            check(s['statusT']==f"{s['shown']:.1f} s",f'the status strip shows that moment ({s["statusT"]})')
            check(f"&t={s['shown']:.1f}" in s['hash'],'the hash carries t= while replaying: '+s['hash'])
            check(abs(s['t']-t)<1e-9,'the live run is untouched underneath (S.t is still the live time)')
            a=s['shown']; await pg.keyboard.press(','); await pg.wait_for_timeout(80)
            s=await pg.evaluate(TL); check(abs(s['shown']-(a-0.1))<0.051,f', steps back 0.1 s ({a} → {s["shown"]})')
            a=s['shown']; await pg.keyboard.press('i')
            await pg.evaluate(SCRUB,0.75); await pg.wait_for_timeout(80); bpt=(await pg.evaluate(TL))['shown']
            await pg.keyboard.press('o'); await pg.wait_for_timeout(80)
            s=await pg.evaluate(TL)
            check(s['loop']==f'Loop {a:.1f}–{bpt:.1f} s',f'I and O set the loop region ({s["loop"]}, expected {a:.1f}–{bpt:.1f})')
            await pg.keyboard.press(']'); await pg.keyboard.press(']')
            check(await pg.evaluate("document.querySelector('#speed').value")=='4','] twice sets the speed to 4×')
            await pg.keyboard.press('p'); seen=[]
            for _ in range(26):
                await pg.wait_for_timeout(100); seen.append((await pg.evaluate(TL))['shown'])
            s=await pg.evaluate(TL)
            inside=all(x is not None and a-0.051<=x<=bpt+0.051 for x in seen)
            wraps=sum(1 for x,y in zip(seen,seen[1:]) if y<x-0.5)
            check(s['playing']=='true' and inside,f'P plays inside the loop (shown {min(seen)}–{max(seen)} s)')
            check(wraps>=1,f'playback wraps at the out point ({wraps} wraps in 2.6 s at 4×)')
            await pg.keyboard.press('p'); await pg.wait_for_timeout(80)
            x1=(await pg.evaluate(TL))['shown']; await pg.wait_for_timeout(250); s=await pg.evaluate(TL)
            check(s['playing']=='false' and s['shown']==x1,'P again pauses the playback')
            await pg.evaluate("document.querySelector('#tl-loop .tl-x').click()"); await pg.wait_for_timeout(80)
            check((await pg.evaluate(TL))['loop'] is None,'× clears the loop region')
            # replay Health uses neesM (s8 r23): a frame's 20 s mean, never its single sample; a frame without it gives no flag
            HN=await pg.evaluate('''() => { const N=window.__nav, f=N.REC.frames[N.REC.frames.length-1], loc0=N.P.loc; N.P.loc='ekf';
              const cons=g=>{const c=N.healthNow(g).all.loc.find(x=>x.name==='Consistency'); return c&&[c.on,c.msg];};
              const mk=(m,n)=>{const sig={...f.sig,nees:n}; if(m!==undefined) sig.neesM=m; return {...f,sig};};
              const r={has:'neesM' in f.sig, hi:cons(mk(9,1)), lo:cons(mk(3,50)), none:cons(mk(undefined,50))}; N.P.loc=loc0; return r; }''')
            check(HN['has'],'replay: a recorded frame carries sig.neesM')
            check(HN['hi'][0] and HN['hi'][1].startswith('overconfident: NEES 9.0, mean of the last ')
                  and HN['hi'][1].endswith('s (flag above 7.8; 3 is consistent)'),f'replay Health uses neesM: a mean of 9 flags ({HN["hi"]})')
            check(not HN['lo'][0],'replay Health uses neesM: a single sample of 50 with a mean of 3 does not flag')
            check(not HN['none'][0],'replay Health: a frame without neesM gives no Consistency flag, never the single sample')
            await pg.click('#scrub-live'); await pg.wait_for_timeout(400)
            s=await pg.evaluate(TL)
            check(s['state']=='live' and not s['badge'] and s['txt']==f'{t:.1f} s · live','Live returns to the live state: "'+s['txt']+'"')
            check('t=' not in s['hash'].replace('seed=',''),'the hash loses t= on Live: '+s['hash'])
            await pg.keyboard.press('['); await pg.keyboard.press('[')

            # ---- Runs: keep, the ghost after Reset, compare, export and import
            area('Runs')
            nr=int(await pg.inner_text('#runs-n'))  # runs that ended before (the keyboard's Reset)
            await pg.click('#tg-runs'); await pg.wait_for_timeout(80)
            await pg.fill('#run-name','uitest kept'); await pg.click('#run-keepnow button[type="submit"]'); await pg.wait_for_timeout(100)
            kept=await pg.locator('#runpanel ul.runs').first.inner_text()
            check('uitest kept' in kept and await pg.inner_text('#runs-n')==str(nr+1),f'Keep this run lists it under Kept and the badge counts it ({nr} → {nr+1})')
            await pg.focus('#run-name'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(50)
            check(await pg.is_hidden('#runpanel'),'Escape in the panel closes it')
            await pg.click('#resetb'); await pg.wait_for_timeout(250)
            g=await pg.evaluate("[!document.querySelector('#ghostchip').hidden, document.querySelector('#ghostchip').innerText, window.__nav.LAYERS.ghostrun, window.__nav.GHOST && window.__nav.GHOST.level]")
            check(g[0] and 'Previous run (10 s)' in g[1] and g[2] and g[3]=='L1',f'after Reset the previous run is on the map: {g[1].strip()[:40]!r}, layer on')
            await pg.evaluate(START,120); await pg.wait_for_timeout(150)
            await pg.click('#tg-runs'); await pg.wait_for_timeout(80)
            kept=await pg.locator('#runpanel li.run').all_inner_texts()
            check(any('uitest kept' in k and '10 s' in k for k in kept),'the kept run is listed with its full length after the run ended')
            await pg.click('#runpanel li.run:has-text("uitest kept") [data-cmp]'); await pg.wait_for_timeout(150)
            rows=await pg.evaluate("[...document.querySelectorAll('#run-cmp .cmptab tbody tr')].map(r=>[...r.cells].map(c=>c.textContent))")
            dist=[r for r in rows if r[0].startswith('Distance')]
            check(len(rows)==12 and dist and dist[0][1]!='—' and dist[0][2]!='—' and re.match(r'^[+-]?\d',dist[0][3] or 'x'),f'Compare fills the Δ table ({len(rows)} rows; distance {dist[0] if dist else None})')
            async with pg.expect_download() as dl: await pg.click('#runpanel li.run:has-text("uitest kept") [data-exp]')
            d=await dl.value; j=json.load(open(await d.path()))
            r=j.get('run',{})
            check(j.get('format')=='nav-stack-lab-run' and r.get('name')=='uitest kept' and r.get('level')=='L1' and len(r.get('F',[]))>=90 and len(r.get('trailT',[]))>10,
                  f'Export writes the run as JSON ({d.suggested_filename}, {len(r.get("F",[]))} frames)')
            r['name']='uitest imported'; fn=os.path.join(tempfile.mkdtemp(),'run.json'); json.dump(j,open(fn,'w'))
            await pg.set_input_files('#run-file',fn); await pg.wait_for_timeout(300)
            kept=await pg.locator('#runpanel li.run').all_inner_texts()
            check(any('uitest imported' in k for k in kept) and await pg.inner_text('#runs-n')==str(nr+2),f'Import adds the run back under Kept (badge {nr+2})')
            await pg.click('#tg-runs'); await pg.wait_for_timeout(50)

            # ---- the plot dock: a pane with a signal from the browser, and the CSV
            area('Plot dock')
            await pg.click('#pl-more'); await pg.click('#pl-add'); await pg.wait_for_timeout(150)
            check(await pg.is_visible('#sigbrowser') and await pg.locator('.ppane').count()==1,'+ Plot adds a pane and opens the signal browser')
            await pg.fill('#sb-q','speed'); await pg.wait_for_timeout(50)
            vis=await pg.evaluate("[...document.querySelectorAll('#sigbrowser .sb-row')].filter(l=>!l.hidden).map(l=>l.dataset.name)")
            check(vis and all('speed' in v for v in vis),f'the browser\'s search filters the signals ({len(vis)} match "speed")')
            await pg.check('#sigbrowser input[data-sig="va"]'); await pg.wait_for_timeout(300)
            await pg.keyboard.press('Escape')
            pane=await pg.evaluate('''() => { const p=document.querySelector('.ppane'), c=p.querySelector('canvas'), g=c.getContext('2d').getImageData(0,0,c.width,c.height).data, seen=new Set();
              for(let i=0;i<g.length;i+=4*7) seen.add(g[i]+','+g[i+1]+','+g[i+2]); return {chip:p.querySelector('.pp-chip') && p.querySelector('.pp-chip').innerText, colours:seen.size, w:c.width}; }''')
            check(pane['chip'] and pane['chip'].startswith('Speed') and re.search(r'\d',pane['chip']),f'the legend names the signal with its value: {pane["chip"]!r}')
            check(pane['w']>100 and pane['colours']>=4,f'the pane\'s canvas is drawn ({pane["colours"]} colours)')
            await pg.click('#pl-more')
            async with pg.expect_download() as dl: await pg.click('#pl-csv')
            d=await dl.value; lines=open(await d.path()).read().split('\n'); head=lines[0].split(',')
            ok=all(len(l.split(','))==len(head) for l in lines[1:]); ts=[float(l.split(',')[0]) for l in lines[1:]]
            check(head[0]=='t' and 'va [m/s]' in head and len(lines)>=50 and ok and ts==sorted(ts),f'CSV: a header of {len(head)} columns and {len(lines)-1} rows, times in order')

            # ---- the command palette
            area('Palette')
            await blur(pg); await pg.keyboard.press('Control+k'); await pg.wait_for_timeout(100)
            check(await pg.is_visible('#palette') and await pg.evaluate("document.activeElement.id")=='pal-q','Ctrl+K opens the palette with the search field focused')
            await pg.keyboard.type('particles'); await pg.wait_for_timeout(80)
            res=await pg.evaluate("[...document.querySelectorAll('#pal-list li[data-i]')].map(l=>[l.querySelector('.pal-name').textContent,l.querySelector('.pal-kind').textContent])")
            check(res and res[0]==['Particles','Setting · Localize'] and re.match(r'\d+\+? results',await pg.inner_text('#pal-hint')),f'typing a setting name finds it first: {res[:2]}')
            await pg.keyboard.press('Enter'); await pg.wait_for_timeout(250)
            tst=await pg.evaluate("document.querySelector('#toast') && !document.querySelector('#toast').hidden ? document.querySelector('#toast').textContent : ''")
            check(await pg.is_hidden('#palette') and await pg.get_attribute('#tab-loc','aria-selected')=='true' and 'Localize' in tst and 'Particle filter' in tst,
                  f'Enter opens its tab and says what reveals it: {tst[:80]!r}')
            before=(await pg.evaluate(LAYERS))['cost']
            await blur(pg); await pg.keyboard.press('/'); await pg.wait_for_timeout(80); await pg.keyboard.type('layer costmap'); await pg.wait_for_timeout(80)
            first=await pg.inner_text('#pal-list li[data-i="0"] .pal-name')
            await pg.click('#pal-list li[data-i="0"]'); await pg.wait_for_timeout(150)
            check(first=='Layer: Costmap' and (await pg.evaluate(LAYERS))['cost']==(not before),f'/ opens it too; picking "{first}" toggles the costmap layer ({before} → {not before})')
            await pg.evaluate("window.__nav.LAYERS.cost=%s" % ('true' if before else 'false'))
            await blur(pg); await pg.keyboard.press('Control+k'); await pg.wait_for_timeout(80); await pg.keyboard.type('qqxqz'); await pg.wait_for_timeout(50)
            none=await pg.locator('#pal-list .pal-none').count()
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
            check(none==1 and await pg.is_hidden('#palette'),'a query with no match says so; Escape in the field closes the palette')

            # ---- Layers: the tab's set, the popover, a layer that is unavailable here
            area('Layers')
            await fresh(pg)
            await tab(pg,'plan'); L1=await pg.evaluate(LAYERS)
            await tab(pg,'loc'); L2=await pg.evaluate(LAYERS)
            check(L1['search'] and not L1['belief'] and L2['belief'] and not L2['search'],'each pipeline tab sets its own layers (Plan: search; Localize: belief)')
            await blur(pg); await pg.keyboard.press('l'); await pg.wait_for_timeout(100)
            check(await pg.is_visible('#layerpop') and 'set by the tab' in await pg.inner_text('#layerpop .lp-head'),'L opens the Layers popover, "set by the tab"')
            st=await pg.evaluate('''() => Object.fromEntries([...document.querySelectorAll('#layerpop .lp-row')].map(r=>[r.querySelector('input').dataset.layer,[r.querySelector('input').checked,r.querySelector('.lp-st').textContent,r.querySelector('.lp-st').className]]))''')
            check(st['graph'][1]=='only with pose-graph SLAM (Localize)' and 'live' not in st['graph'][2],f'an unavailable layer says why: graph "{st["graph"][1]}"')
            check(st['ghostrun'][1]=='no previous run on this level','the previous-run layer says there is none yet')
            check(all(st[k][0]==L2[k] for k in st),'the popover\'s boxes match LAYERS')
            tr=L2['trail']; await pg.click('#layerpop input[data-layer="trail"]'); await pg.wait_for_timeout(80)
            check((await pg.evaluate(LAYERS))['trail']==(not tr) and 'your choice' in await pg.inner_text('#layerpop .lp-head'),'ticking a box changes LAYERS and the popover says "your choice"')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
            check(await pg.is_hidden('#layerpop'),'Escape closes the popover')
            await tab(pg,'plan')
            check((await pg.evaluate(LAYERS))==dict(L2,trail=not tr),'after an edit, changing tab keeps your layers')
            await blur(pg); await pg.keyboard.press('l'); await pg.wait_for_timeout(80); await pg.click('#lp-auto'); await pg.wait_for_timeout(80)
            check((await pg.evaluate(LAYERS))==L1,'"Let each tab choose" gives the tab\'s set back')
            await pg.keyboard.press('Escape')

            # ---- How it works: one panel per pipeline tab, its math as MathML
            area('How it works')
            for t in ['sen','loc','per','mis','plan','ctl','veh']:
                await tab(pg,t); await pg.click('#pane details[data-how] > summary'); await pg.wait_for_timeout(60)
                r=await pg.evaluate('''() => { const d=document.querySelector('#pane details[data-how]'), c=d.querySelector('.how-body').cloneNode(true), n=c.querySelectorAll('math').length;
                  c.querySelectorAll('math').forEach(m=>m.remove()); const txt=c.textContent; return {open:d.open, n, len:txt.length, raw:d.innerHTML.includes('TEX`'),
                  dollar:(txt.match(/\\$[^$]+\\$/)||[''])[0].slice(0,40), tex:(txt.match(/\\\\(frac|sigma|begin|mathrm|text|theta|omega)\\b/)||[''])[0]}; }''')
                check(r['open'] and r['n']>0 and r['len']>200 and not r['raw'] and not r['dollar'] and not r['tex'],
                      f"{t}: {r['n']} math elements, no TeX left ({r['dollar'] or r['tex'] or 'clean'})")

            # ---- Response to agents: every controller shows all four options, the ones it cannot use dimmed with the reason
            area('Response to agents')
            await fresh(pg,'#l=L5'); await tab(pg,'ctl')
            want={'pp':[],'mpc':['vo','stop'],'dwa':['vo','stop','st'],'custom':['vo','stop','st']}
            for ctl,dim in want.items():
                await pg.evaluate(f"() => {{ window.__nav.setParam('ctl','{ctl}',true); document.querySelector('#tab-ctl').click(); }}"); await pg.wait_for_timeout(120)
                r=await pg.evaluate("""() => { const b=[...document.querySelectorAll('#pane .seg[data-k="spd"] button')];
                  return {all:b.map(x=>x.dataset.v), dim:b.filter(x=>x.getAttribute('aria-disabled')==='true').map(x=>x.dataset.v), why:b.every(x=>x.getAttribute('aria-disabled')!=='true'||x.title.length>20)}; }""")
                check(r['all']==['none','vo','stop','st'] and r['dim']==dim and r['why'],f"{ctl}: all four options, dimmed {r['dim']} (want {dim}), each dimmed one says why")
            sp=await pg.evaluate('() => window.__nav.P.spd')
            await pg.click('#pane .seg[data-k="spd"] button[data-v="vo"]',force=True); await pg.wait_for_timeout(150)
            r=await pg.evaluate("() => ({spd:window.__nav.P.spd, toast:(document.querySelector('#toast')||{}).textContent||''})")
            check(r['spd']==sp and 'path tracker' in r['toast'],f"your code: a click on the dimmed Velocity obstacles changes nothing and says why ({r['toast'][:50]!r})")

            # ---- What's new
            area("What's new")
            await pg.click('#appver'); await pg.wait_for_timeout(200)
            w=await pg.evaluate('''() => { const p=document.querySelector('#verpop'); return {shown:!p.hidden, head:(p.querySelector('.wn-head b')||{}).textContent,
              items:p.querySelectorAll(':scope > .wn-txt li, :scope > .wn-txt p').length, label:document.querySelector('#appver').textContent}; }''')
            check(w['label'].startswith(f'v{VERSION} ') and w['shown'] and w['head']==f"What's new in v{VERSION}",f'the version label opens What\'s new for v{VERSION}: {w["head"]!r}')
            check(w['items']>=1,f'the current release has entries ({w["items"]})')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
            check(await pg.is_hidden('#verpop'),'Escape closes it')

            # ---- URL state: level, seed, a setting and the mode round-trip through the hash
            area('URL state')
            await pg.evaluate('window.__nav.switchLevel(2)'); await pg.wait_for_timeout(150)
            await pg.evaluate("window.__nav.setParam('seed',11)")
            await tab(pg,'loc'); await pg.click('#pane [data-k="loc"] button[data-v="pf"]'); await pg.wait_for_timeout(100)
            await tab(pg,'ctl'); await pg.click('#an-open'); await pg.wait_for_timeout(500)
            h=await pg.evaluate('location.hash')
            check(all(x in h[1:].split('&') for x in ['l=L3','seed=11','loc=pf','mode=an']),'the hash says the level, seed, setting and mode: '+h)
            p2=await ctx.new_page(); watch(p2); await p2.goto(page_url(h)); await p2.wait_for_timeout(900)
            r=await p2.evaluate("[window.__nav.LV.id, window.__nav.P.seed, window.__nav.P.loc, window.__an.AN.mode, document.querySelector('.layout').dataset.mode, location.hash]")
            check(r[:4]==['L3',11,'pf','an'],f'a fresh page with that hash restores them: {r[:5]}')
            check(r[5]==h,'and keeps the same hash')
            await p2.goto(page_url('#l=L1&seed=7&t=4')); await p2.wait_for_timeout(1500)
            s=await p2.evaluate(TL)
            check(s['state']=='replay' and s['shown']==4.0 and s['badge'],f'a link with t=4 shows that moment paused: "{s["txt"]}"')
            await p2.close()
            # bad link values: goals that are not numbers keep the level's goals with a warning; a prototype key is ignored
            LINKCHK='''()=>{const N=window.__nav,L=N.LEVELS[0];return {lv:N.LV.id,same:JSON.stringify(N.WPS.map(w=>[w.x,w.y]))===JSON.stringify(L.wps.map(w=>[w[0],w[1]])),
              warn:N.S.log.some(l=>/goals are not numbers/.test(l.msg)),fail:N.S.log.filter(l=>/Could not/.test(l.msg)).map(l=>l.msg),nan:/NaN/.test(document.body.innerText)};}'''
            p3=await ctx.new_page(); watch(p3); await p3.goto(page_url('#l=L1&seed=7&goals=a,b')); await p3.wait_for_timeout(900)
            r=await p3.evaluate(LINKCHK)
            check(r['lv']=='L1' and r['same'] and r['warn'] and not r['nan'] and not r['fail'],f'a link with goals=a,b warns and keeps L1\'s goals: {r}')
            await p3.close()
            p3=await ctx.new_page(); watch(p3); await p3.goto(page_url('#l=L1&seed=7&__proto__=1&constructor=2')); await p3.wait_for_timeout(900)
            r=await p3.evaluate(LINKCHK)
            check(r['lv']=='L1' and r['same'] and not r['warn'] and not r['fail'],f'a link with __proto__=1 is ignored without an error: {r}')
            await p3.close()

            # ---- dark mode: another background, and readable text
            area('Dark mode')
            await pg.click('#an-back'); await pg.wait_for_timeout(200)  # Analyze's tab row has no Localize
            SELS=['body','.brand h1','#appver','#status .kv span','#status .kv b','#tab-loc','#pane .note','#pane .lbl','#scrubt','#tg-runs']
            light=await pg.evaluate("getComputedStyle(document.body).backgroundColor")
            lc=await pg.evaluate(CONTRAST,SELS)
            dctx=await b.new_context(viewport={'width':1440,'height':900},color_scheme='dark'); dp=await dctx.new_page(); watch(dp)
            await dp.goto(page_url()); await dp.wait_for_timeout(700); await dp.evaluate("window.__nav.setLevel('advanced')"); await dp.click('#tab-loc'); await dp.wait_for_timeout(80)
            dark=await dp.evaluate("getComputedStyle(document.body).backgroundColor")
            dc=await dp.evaluate(CONTRAST,SELS)
            lum=lambda s: sum(int(x) for x in re.findall(r'\d+',s)[:3])
            check(dark!=light and lum(dark)<lum(light),f'the body background changes ({light} → {dark})')
            for (s,c) in dc: check(c is not None and c>=4.5,f'dark: {s} contrast {c}')
            for (s,c) in lc: check(c is not None and c>=4.5,f'light: {s} contrast {c}')
            await dctx.close()

            # ---- the Basic level: a fresh browser opens in Basic, which hides the log, the second channel and Runs and
            # shows three metrics; the Advanced switch is remembered across a reload
            area('Basic level')
            bctx=await b.new_context(viewport={'width':1440,'height':900}); bp=await bctx.new_page(); watch(bp)
            await bp.goto(page_url()); await bp.wait_for_timeout(700); await bp.evaluate('window.__nav.advance(40)'); await bp.wait_for_timeout(200)
            BL='''() => ({level: window.__nav.level(), data: document.querySelector('.layout').dataset.level,
              hid: ['.tele-log', '#plotsel2', '#tg-runs', '#metsel', '#pl-more', '#sensdots'].filter(q => { const e = document.querySelector(q); return !e || !e.offsetParent; }),
              rows: [...document.querySelectorAll('#metrics > div dt')].map(d => d.textContent), pressed: document.querySelector('#tg-adv').getAttribute('aria-pressed')})'''
            r=await bp.evaluate(BL)
            check(r['level']=='basic' and r['data']=='basic' and r['pressed']=='false','a fresh browser opens in Basic: '+str(r))
            check(len(r['hid'])==6,f"Basic hides the event log, Compare, Runs, Values, the dock's ⋯ and the sensor dots: {r['hid']}")
            check(r['rows']==['Distance','Collisions','Cross-track RMS'],f"Basic shows three metrics: {r['rows']}")
            await bp.click('#tg-adv'); await bp.wait_for_timeout(200)
            await bp.reload(); await bp.wait_for_timeout(800)
            r=await bp.evaluate(BL)
            # beside the settings (wide, Simulate) Telemetry shows one part at a time: on the Plot tab the log and Values are a tab away
            check(r['level']=='advanced' and r['pressed']=='true' and set(r['hid'])<=set(['.tele-log','#metsel']) and len(r['rows'])>3,f'Advanced is kept across a reload: {r}')
            tt=[]
            for t,q in (('log','.tele-log'),('met','#metsel'),('plot','#plot')):
                await bp.click(f'#tele-tabs [data-t="{t}"]'); await bp.wait_for_timeout(80)
                tt.append(await bp.evaluate(f"(e=>e.getBoundingClientRect().height>0)(document.querySelector('{q}'))"))
            tp=await bp.evaluate("[document.querySelector('#dock').parentElement.className, document.querySelector('.layout').classList.contains('tele-side')]")
            check(all(tt) and tp==['right',True],f'Telemetry sits in the right column in Simulate; its Log, Metrics and Plot tabs each show their part: {tt} {tp}')
            await bctx.close()

            # ---- layout: the tool-tab row keeps its height, the header's tools exist at mid widths, the log announces
            area('Layout')
            await fresh(pg,'#l=L5')
            # think-first s6, s7: the hint is one line of at most 15 words, "Got it" stays; Start here shows three sentences, one button, one fold
            fr=await pg.evaluate("(()=>{const h=document.querySelector('#firstrun');return [h.querySelector('.fr-line').textContent.trim(),[...h.querySelectorAll('button')].map(b=>b.id+':'+b.textContent)]})()")
            check(fr[0]=='The full simulator stays open: press Run and tap the map to play.' and len(fr[0].split())<=15 and fr[1]==['firstrun-start:Start lesson 1','firstrun-adv:Open full simulator','firstrun-x:Got it'],f's6 r1: the first-run hint is a Start lesson 1 button, one line, Open full simulator and Got it: {fr}')
            await pg.click('#tab-learn'); await pg.wait_for_timeout(300)
            await pg.evaluate("document.querySelector('#starthere').open=true")
            sh=await pg.evaluate("""(()=>{const d=document.querySelector('#starthere'),b=d.querySelector('.sh-body'),k=[...b.children].map(e=>e.tagName+(e.id?'#'+e.id:'')+(e.className?'.'+e.className:''));
              return {k, p:[...b.querySelectorAll(':scope > p')].map(p=>p.textContent), btn:document.querySelector('#path-start').textContent,
                more:d.querySelector('details.sh-more > summary').textContent, folded:!d.querySelector('details.sh-more').open,
                inFold:!!d.querySelector('.sh-more ol.path') && /minutes/.test(d.querySelector('.sh-more').textContent) && /Who this is for/.test(d.querySelector('.sh-more').textContent)}})()""")
            check(sh['p']==['Lessons are short reads with experiments you run on the robot.','Each takes a few minutes; together they visit every part of the stack once.','Press the button to begin.'] and sh['btn']=='Start with lesson 1' and sh['more']=='More about Start here' and sh['folded'] and sh['inFold'] and sh['k'][-2].startswith('BUTTON#path-start'),f'Start here: three sentences, the button, the fold: {sh}')
            await pg.click('#path-start'); await pg.wait_for_timeout(300)
            check(await pg.evaluate("document.querySelector('.layout').classList.contains('lesson-open')"),'Start with lesson 1 opens a lesson')
            await pg.click('#mode-sim'); await pg.wait_for_timeout(200)
            PANE="Math.round(document.querySelector('#pane').getBoundingClientRect().top)"
            for (w,h) in [(1440,900),(1024,768)]:
                await pg.set_viewport_size({'width':w,'height':h}); await pg.wait_for_timeout(250)
                await tab(pg,'sen'); tops={'sen':await pg.evaluate(PANE)}
                for t in ['exp','train','saf','code']:
                    await pg.click('#tab-more'); await pg.click('#tab-'+t); await pg.wait_for_timeout(100); tops[t]=await pg.evaluate(PANE)
                check(len(set(tops.values()))==1,f'{w} × {h}: picking a tool tab does not move the pane {tops}')
            for (w,h) in [(800,600),(900,700)]:
                await pg.set_viewport_size({'width':w,'height':h}); await pg.wait_for_timeout(250)
                got=[]
                for bt,panel in [('tg-chg','chgpanel'),('tg-runs','runpanel'),('tg-view','viewmenu')]:
                    await pg.click('#'+bt); await pg.wait_for_timeout(120)
                    got.append(await pg.evaluate(f"!document.getElementById('{panel}').hidden"))
                    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(80)
                ov=await pg.evaluate('[document.scrollingElement.scrollWidth,document.scrollingElement.clientWidth]')
                check(all(got) and ov[0]==ov[1],f'{w} × {h}: Changed, Runs and View each open their panel {got}, no sideways scroll {ov}')
            await pg.set_viewport_size({'width':1440,'height':900}); await pg.wait_for_timeout(200)
            await pg.evaluate('window.__nav.kidnapTo([3,3])'); await pg.wait_for_timeout(300)
            lv=await pg.evaluate("[document.querySelector('#log-live').getAttribute('role'), document.querySelector('#log-live').textContent]")
            check(lv[0]=='log' and lv[1].startswith('Robot kidnapped'),f'the log\'s live region reads the newest fault: {lv}')
            await pg.evaluate("document.querySelector('#tele-tabs [data-t=\"log\"]').click()")  # the log's tab, where Telemetry sits in the column
            await pg.fill('#log-q','kidnap'); await pg.wait_for_timeout(150); await pg.fill('#log-q',''); await pg.wait_for_timeout(150)
            check(await pg.evaluate("document.querySelector('#log-live').children.length")==1,'searching the log announces nothing more')
            # ---- Learn: a lesson's header steps back as well as on, and the ends of the list have no button for the missing side
            area('Lesson steps')
            LH='''() => ({prev: !!document.querySelector('#learn-prev'), next: !!document.querySelector('#learn-next'),
                pt: (document.querySelector('#learn-prev')||{}).textContent, hash: location.hash,
                head: document.querySelector('.learn-head').textContent.replace(/\\s+/g,' '),
                fit: document.querySelector('.learn-head').scrollWidth <= document.querySelector('.learn-head').clientWidth + 1,
                page: document.scrollingElement.scrollWidth <= document.scrollingElement.clientWidth + 1})'''
            await fresh(pg,'#lesson=saf:2')
            h=await pg.evaluate(LH)
            check(h['prev'] and h['next'] and h['pt']=='← Previous lesson','safety lesson 2 has Previous lesson and Next lesson'+f' {h}')
            await pg.click('#learn-prev'); await pg.wait_for_timeout(250)
            h=await pg.evaluate(LH)
            check('Safety · 1 of ' in h['head'],f'pressing Previous opens safety lesson 1 ({h["head"]})')
            check(h['prev'] and h['next'],'safety lesson 1 still has both buttons (it is not the first of the list)')
            await fresh(pg,'#lesson=intro:1')   # the first pass is the Foundations group, the first in the list; "The loop a robot runs" is listed second, after the tour (think-first s18)
            h=await pg.evaluate(LH)
            check(h['pt']=='← Previous in the first pass',f'a lesson on the first pass offers Previous in the first pass ({h["pt"]})')
            await pg.click('#learn-prev'); await pg.wait_for_timeout(250)
            h=await pg.evaluate(LH)
            check('Foundations · 1 of ' in h['head'],f'it opens lesson 1 of the first group ({h["head"]})')
            check(not h['prev'] and h['next'],'lesson 1 of the first group has no Previous button, and still has Next')
            for (w,hh) in [(1024,768),(390,844)]:
                await pg.set_viewport_size({'width':w,'height':hh}); await pg.wait_for_timeout(250)
                await fresh(pg,'#lesson=intro:2')
                h=await pg.evaluate(LH)
                check(h['prev'] and h['next'] and h['fit'] and h['page'],f'{w} px: the lesson header holds Previous and Next without sideways scroll {h["fit"]} {h["page"]}')
            await pg.set_viewport_size({'width':1440,'height':900}); await pg.wait_for_timeout(200)
            # ---- a replayed moving car is drawn as a car: a box len × wid at its heading, as live (recFrame keeps
            # car, th, len, wid); before, the replay had only its centre and radius and drew a disc of r 0.5 m
            area('Replay a car')
            await fresh(pg)
            poses=await pg.evaluate('''async () => { const N=window.__nav, out={}; N.loadLevel(5);
                document.querySelector('#run').click(); document.querySelector('#run').click(); await N.advance(200);
                for (let i=0;i<30;i++) { await N.advance(2); const c=N.S.peds.find(p=>p.car);
                  out[N.S.t.toFixed(1)]={x:c.x,y:c.y,th:c.th,len:c.len,wid:c.wid}; }
                return out; }''')
            await pg.focus('#map')
            for _ in range(25): await pg.keyboard.press(',')   # back about 2.5 s
            await pg.wait_for_timeout(200)
            shown=(await pg.evaluate(TL))['shown']; pose=poses.get(f'{shown:.1f}')
            check(pose is not None,f'the replayed moment {shown} s is one whose live car pose was kept')
            await pg.evaluate('''(c) => { const V=window.__nav.VIEW; V.z=8; V.cx=c.x; V.cy=c.y; }''',pose)
            await pg.keyboard.press(','); await pg.keyboard.press('.'); await pg.wait_for_timeout(200)   # redraw at the zoom
            # the map's pixels at points of the car's box outside a disc of r 0.5 (its corners, 2 cm in) and on the floor
            px=await pg.evaluate('''(c) => { const N=window.__nav, cv=document.querySelector('#map'), r=cv.getBoundingClientRect(),
                g=cv.getContext('2d'), at=(a,b) => { const x=c.x+a*Math.cos(c.th)-b*Math.sin(c.th), y=c.y+a*Math.sin(c.th)+b*Math.cos(c.th),
                [sx,sy]=N.toScreen(x,y); return Array.from(g.getImageData(Math.round(sx*cv.width/r.width),Math.round(sy*cv.height/r.height),1,1).data).slice(0,3); };
                const L=c.len/2-0.02, Wd=c.wid/2-0.02;
                return {box:[at(-L,Wd),at(-L,-Wd),at(L,Wd),at(L,-Wd)], floor:at(0,c.wid/2+0.5), state:document.querySelector('#scrub').dataset.state}; }''',pose)
            far=lambda p,q: sum(abs(a-b) for a,b in zip(p,q))>120
            check(px['state']=='replay' and all(far(p,px['floor']) for p in px['box']),
                  f'a replayed car fills its box, len × wid at its heading, not a disc (box {px["box"]}, floor {px["floor"]})')

            # ---- a replayed moment before the first goal was reached draws that goal open, in 2D and 3D: the goals
            # live on WPS, and withShownState puts the frame's done and skipped on them for the draw (C25)
            area('Replay goals')
            await fresh(pg)
            g=await pg.evaluate('''async () => { const N=window.__nav; N.loadLevel(4);
                document.querySelector('#run').click(); document.querySelector('#run').click();
                for (let n=0; n<4000 && !N.WPS[0].done; n+=20) await N.advance(20);
                await N.advance(100); const w=N.WPS[0]; return {x:w.x, y:w.y, done:w.done, t:N.S.t}; }''')
            check(g['done'],f'L5: the first goal is reached live (t {g["t"]:.1f} s)')
            await pg.evaluate(SCRUB,0.03); await pg.wait_for_timeout(200)
            early=await pg.evaluate(TL)
            # the largest colour distance from the goal disc's own fill (0.22 m in) along its ring, 0.26–0.6 m out
            RING2D='''(w) => { const N=window.__nav, V=N.VIEW; V.z=6; V.cx=w.x; V.cy=w.y;
                document.querySelector('#map').focus(); return true; }'''
            SAMPLE2D='''(w) => { const N=window.__nav, cv=document.querySelector('#map'), r=cv.getBoundingClientRect(), g=cv.getContext('2d'),
                at=(x,y) => { const [sx,sy]=N.toScreen(x,y); return g.getImageData(Math.round(sx*cv.width/r.width),Math.round(sy*cv.height/r.height),1,1).data; },
                bg=at(w.x,w.y+0.22); let d=0;
                for (let a=0; a<6.28; a+=0.5) for (let s=0.26; s<=0.6; s+=0.01) { const p=at(w.x+s*Math.cos(a),w.y+s*Math.sin(a));
                  d=Math.max(d,Math.abs(p[0]-bg[0])+Math.abs(p[1]-bg[1])+Math.abs(p[2]-bg[2])); }
                return d; }'''
            SAMPLE3D='''(w) => { const V=window.__v3; if (!V.state().gl) return null;
                V.V3.setView(new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, -w.x,-w.y,-6,1]), Math.PI/4, 0.1, 50);
                const at=(x,y) => { const q=V.project(x,y,0); return q && V.pixel(q[0],q[1]); }, bg=at(w.x,w.y+0.22); let d=0;
                for (let a=0; a<6.28; a+=0.5) for (let s=0.26; s<=0.6; s+=0.02) { const p=at(w.x+s*Math.cos(a),w.y+s*Math.sin(a));
                  if (p) d=Math.max(d,Math.abs(p[0]-bg[0])+Math.abs(p[1]-bg[1])+Math.abs(p[2]-bg[2])); }
                V.V3.defaultView(); return d; }'''
            await pg.evaluate(RING2D,g); await pg.keyboard.press(','); await pg.keyboard.press('.'); await pg.wait_for_timeout(200)
            rep2=await pg.evaluate(SAMPLE2D,g); st=(await pg.evaluate(TL))['state']
            await pg.evaluate("window.__v3.set('3d')"); rep3=await pg.evaluate(SAMPLE3D,g)
            await pg.evaluate("window.__v3.set('2d')")
            await pg.click('#scrub-live'); await pg.wait_for_timeout(300)   # Live redraws the map, the zoom kept
            live2=await pg.evaluate(SAMPLE2D,g)
            await pg.evaluate("window.__v3.set('3d')"); live3=await pg.evaluate(SAMPLE3D,g)
            await pg.evaluate("window.__v3.set('2d')")
            done_now=await pg.evaluate('window.__nav.WPS[0].done')
            check(st=='replay' and early['shown']<g['t']-5 and done_now,f"replaying {early['shown']} s, before the first goal was reached; live it stays reached")
            check(rep2>live2+60,f'2D: in replay the first goal is drawn open (its ring {rep2} from its fill), live reached (muted, {live2})')
            if rep3 is None: print('no WebGL: the 3D goal check skipped')
            else: check(rep3>live3+60,f'3D: in replay the first goal is drawn open (its ring {rep3} from its fill), live reached (muted, {live3})')

            # ---- the 3D view (docs/specs/3d-view.md s3, s4 r1, s5 r4, s6 r1): it draws exactly the shown state,
            # live and in replay, and drawing it leaves the run as it was
            area('3D view')
            await fresh(pg)
            await pg.evaluate("window.__nav.loadLevel(5)")
            await pg.evaluate(START,200)
            st=await pg.evaluate("window.__v3.set('3d')")
            check(st['mode']=='3d' and st['gl'] is not None,f'3D shows (WebGL: {st["gl"]})')
            # s3 r1, paused: the draw's snapshot is the state it drew
            await pg.evaluate('window.__v3.draw()')
            snap,shown=await pg.evaluate('[window.__v3.snapshot(), window.__v3.shown()]')
            check(same3d(snap,shown),f's3 r1: paused, the snapshot equals S (t {snap["t"]:.2f}, {len(snap["peds"])} people)')
            # s3 r1, running: read after the loop's rAF, every one of 40 frames
            runs=await pg.evaluate("""async () => { const V=window.__v3, out=[]; document.querySelector('#run').click();
                for (let i=0;i<40;i++) { await new Promise(r=>requestAnimationFrame(()=>setTimeout(r,0))); out.push([V.snapshot(), V.shown()]); }
                document.querySelector('#run').click(); return out; }""")
            bad=[i for i,(a,b) in enumerate(runs) if not same3d(a,b,True)]
            ticks=len({a['tick'] for a,_ in runs})
            check(not bad and ticks>5,f's3 r1: running, the snapshot equals S after each of 40 frames ({ticks} ticks drawn; differing at {bad[:5]})')
            # s3 r5, live: each moving car drawn as a box len × wid at its heading: its top's corners (3 cm in) are
            # the car, the floor 0.4 m past its ends is not
            await pg.evaluate('window.__v3.draw()')
            shown=await pg.evaluate('window.__v3.shown()'); car=[p for p in shown['peds'] if p.get('car')]
            px=await pg.evaluate(CAR_PX)
            check(car_ok(px,car),f's3 r5: live, the car is a box {car and car[0]["len"]} × {car and car[0]["wid"]} m at its heading (top {px and px["top"]}, floor {px and px["floor"]})')
            # s3 r1, r2 in replay: the shown frame's state, at a recorded frame's t exactly
            for u in (0.35,0.8):
                await pg.evaluate(SCRUB,u); await pg.wait_for_timeout(120)
                await pg.evaluate('window.__v3.draw()')
                snap,shown,ts=await pg.evaluate('[window.__v3.snapshot(), window.__v3.shown(), window.__v3.frames()]')
                tl=await pg.evaluate(TL)
                check(tl['state']=='replay' and same3d(snap,shown),f"s3 r1: in replay at {tl['shown']} s, the snapshot equals the replayed frame's state")
                check(snap['t'] in ts and abs(snap['t']-tl['shown'])<0.051,f"s3 r2: the replayed t {snap['t']} is a recorded frame's t exactly ({len(ts)} frames)")
            car=[p for p in shown['peds'] if p.get('car')]
            px=await pg.evaluate(CAR_PX)
            check(car_ok(px,car),f's3 r5: in replay, the car is the same box at its recorded heading {car and round(car[0]["th"],3)} (top {px and px["top"]}, floor {px and px["floor"]})')
            await pg.evaluate("window.__v3.set('2d')"); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
            # s3 r4: project to the screen and pick back to the floor; a straight-down view has +y up, +x right
            pts=await pg.evaluate("""() => { const V=window.__v3, [W,H]=window.__nav.world; V.set('3d'); V.draw();
                const out=[]; for (const [x,y] of [[W/2,H/2],[1,1],[W-1,H-1],[W*0.3,H*0.7],[W-2,1.5]]) { const q=V.project(x,y,0); out.push([x,y,q&&V.pick(q[0],q[1])]); }
                const m=new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, -W/2,-H/2,-30,1]); V.V3.setView(m, Math.PI/4, 0.1, 100);
                const a=V.project(W/2,H/2,0), b=V.project(W/2,H/2+1,0), c=V.project(W/2+1,H/2,0); V.V3.defaultView();
                return {out, up:b[1]<a[1] && Math.abs(b[0]-a[0])<0.5, right:c[0]>a[0] && Math.abs(c[1]-a[1])<0.5}; }""")
            err=max((abs(q[0]-x)+abs(q[1]-y)) if q else 9 for x,y,q in pts['out'])
            check(err<0.05,f's3 r4: five floor points projected and picked back within {err:.4f} m (≤ 0.05)')
            check(pts['up'] and pts['right'],'s3: looking straight down, +y is up and +x right on the screen, as in the 2D map (no flip)')
            # s5 r4: the caption and the key's first line; two lines at most at 360 px; gone in 2D
            NOTE='The simulation is flat (2D). Heights are drawn, not sensed: the lidar sees one flat slice at 0.40 m; the sonar and radar are flat too.'
            await pg.evaluate("window.__v3.set('2d')"); await pg.evaluate("window.__v3.set('3d')")
            cap=await pg.evaluate("""() => { const c=document.querySelector('#v3-note'), k=document.querySelector('#legend3d .lg3-note');
                return {txt:c.textContent, shown:!c.hidden && c.offsetHeight>0, key:k && k.textContent}; }""")
            check(cap['shown'] and cap['txt']==NOTE and cap['key']==NOTE,"s5 r4: the caption and the key's first line read the note")
            await pg.set_viewport_size({'width':360,'height':780}); await pg.wait_for_timeout(250)
            c3=await pg.evaluate("(() => { const c=document.querySelector('#v3-note'), cs=getComputedStyle(c), r=c.getBoundingClientRect();\n                return {n:Math.round((c.clientHeight-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom))/parseFloat(cs.lineHeight)), w:r.width, shown:r.height>0}; })()")
            check(c3['shown'] and c3['n']<=2,f's5 r4: at 360 px the caption takes {c3["n"]} lines ({c3["w"]:.0f} px wide)')
            await pg.set_viewport_size({'width':1440,'height':900}); await pg.wait_for_timeout(150)
            await pg.evaluate("window.__v3.set('2d')")
            check(await pg.evaluate("document.querySelector('#v3-note').hidden"),'s5 r4: in 2D the caption is gone')
            # s6 r1: on L3 with odometry drifting, the hits are drawn where the core placed them (from the estimate)
            await pg.evaluate("window.__nav.loadLevel(2)"); await pg.evaluate("window.__nav.LAYERS.lidar=true"); await pg.evaluate(START,800)
            h=await pg.evaluate("""() => { const V=window.__v3, N=window.__nav; V.set('3d'); V.draw(); const d=V.hits(), p=N.S.scanPts;
                return {n:p.length, m:d.length/3, same:p.every((q,i)=>Math.fround(q[0])===d[3*i] && Math.fround(q[1])===d[3*i+1]),
                  err:Math.hypot(N.S.est.x-N.S.robot.x, N.S.est.y-N.S.robot.y)}; }""")
            check(h['n']>0 and h['m']==h['n'] and h['same'],f's6 r1: the {h["m"]} hits drawn are S.scanPts exactly (pose error {h["err"]:.2f} m)')
            await pg.evaluate("window.__v3.set('2d')")
            # s4 r1: 3D drawn after every 4-tick advance leaves the run byte-identical (planner times masked)
            # s16 r7: the same in mapping mode (P.per = 'mapping'), the robot's map included, with the 3D view building it
            for lv,secs,name,per in [(2,150,'L3',None),(4,200,'L5',None),(5,120,'Parking lot',None),(4,60,'L5 mapping','mapping')]:
                out=[]
                for on in (False,True):
                    await fresh(pg)
                    out.append(await pg.evaluate(S4RUN,{'lv':lv,'secs':secs,'on':on,'per':per}))
                off,on3=out
                built=f', the map built {on3["builds"]} times' if per else ''
                check(off['state']==on3['state'] and on3['draws']>=secs*5-1 and on3['gl'] and (not per or on3['builds']>=2),
                      f'{"s16 r7" if per else "s4 r1"}: {name}, {secs} s at seed 7: byte-identical with 3D drawn {on3["draws"]} times{built} ({len(off["state"]):,} bytes compared)')
            await basicux(b,watch)
            await controls3d(b,watch)
            await lessons3d(b,watch)
            await tryjump(b,watch)
            await tour(b,watch)
            await tourlive(p,watch)
            await groupheads(b,watch)
            await completion(b,watch)
            await robotlook(b,watch)
        except Exception as e:  # a step that cannot run (an element gone, a timeout) fails its area; the areas after it do not run
            check(False,'stopped: '+(str(e).strip().split(chr(10))[0])[:160])
        area('')
        for l in SUMMARY: print(l)
        print(f'uitest: {time.time()-t_start:.0f} s')
        print('FAILS',FAILS)
        print('ERRORS',[e for e in errs][:10])
        await b.close()
    return 1 if FAILS or errs else 0
sys.exit(asyncio.run(main()))
