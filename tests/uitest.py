# The workspace around the simulation, at 1440 × 900 (about 30 s): the timeline's replay and loop region, Runs (keep,
# compare, export and import, the previous-run ghost), the command palette, Layers, the URL hash round trip, the
# keyboard sheet's keys, dark mode's contrast, What's new, the How-it-works panels' MathML, the plot dock and its CSV,
# a replayed moving car drawn as a car, a replayed goal as it was then (2D and 3D), the 3D view (it draws exactly the shown state, live and in replay, and leaves
# the run byte-identical), the Changed badge, Response to agents' dimmed options for each controller, and the Basic level. The checks run in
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
async def fresh(pg,h=''):
    await pg.goto(page_url(h)); await pg.wait_for_timeout(700)
async def tab(pg,t):
    await pg.click('#tab-'+t); await pg.wait_for_timeout(80)
# the 3D draw's snapshot against the shown state (exact numbers; a person's x, y; a car's th, len, wid)
def same3d(a,b):
    if not a or not b: return False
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
# tests/node/view3d.test.mjs, the planner's wall-clock " · N ms" masked
S4RUN=r"""async ({lv,secs,on}) => { const N=window.__nav, V=window.__v3; N.P.seed=7; N.loadLevel(lv);
  if (on) V.set('3d');
  document.querySelector('#run').click(); document.querySelector('#run').click();
  let draws=0; const n=Math.round(secs/0.05);
  for (let k=N.S.tick; k<n; k+=4) { await N.advance(4); if (on && V.draw()) draws++; }
  const S=N.S, json=v=>JSON.stringify(v,(k,x)=>ArrayBuffer.isView(x)?Array.from(x):x);
  const rngs=Object.keys(S).filter(k=>/^rng/.test(k)).sort().map(k=>[k,S[k]?S[k].u():null]);
  const state=json({robot:S.robot, est:S.est, t:S.t, tick:S.tick, coll:S.coll, collPed:S.collPed, dist:S.dist, errSq:S.errSq, cteSq:S.cteSq,
    log:S.log.map(l=>({...l, msg:l.msg.replace(/ · \d+ ms\b/g,' · _ ms')})), scan:S.scan, plan:S.plan, rngs});
  const gl=V.state().gl; V.set('2d'); return {state, draws, gl: on ? gl : true}; }"""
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
            check(r['level']=='advanced' and r['pressed']=='true' and not r['hid'] and len(r['rows'])>3,f'Advanced is kept across a reload: {r}')
            await bctx.close()

            # ---- layout: the tool-tab row keeps its height, the header's tools exist at mid widths, the log announces
            area('Layout')
            await fresh(pg,'#l=L5')
            fr=await pg.evaluate("[document.querySelector('#firstrun').textContent, (document.querySelector('#firstrun-min')||{}).textContent]")
            await pg.click('#tab-learn'); await pg.wait_for_timeout(300)
            sh=await pg.evaluate("(/about (\\d+) minutes/.exec(document.querySelector('#starthere').textContent)||[])[1]")
            await pg.click('#mode-sim'); await pg.wait_for_timeout(200)
            check('L7' in fr[0] and 'six' not in fr[0] and fr[1]==sh,f'the first-run hint names L7 and Start here\'s {sh} minutes ({fr[1]})')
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
            await fresh(pg,'#lesson=intro:2')   # the first pass is the Foundations group, the first in the list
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
            bad=[i for i,(a,b) in enumerate(runs) if not same3d(a,b)]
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
            for lv,secs,name in [(2,150,'L3'),(4,200,'L5'),(5,120,'Parking lot')]:
                out=[]
                for on in (False,True):
                    await fresh(pg)
                    out.append(await pg.evaluate(S4RUN,{'lv':lv,'secs':secs,'on':on}))
                off,on3=out
                check(off['state']==on3['state'] and on3['draws']>=secs*5-1 and on3['gl'],f's4 r1: {name}, {secs} s at seed 7: byte-identical with 3D drawn {on3["draws"]} times ({len(off["state"]):,} bytes compared)')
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
