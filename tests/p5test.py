import asyncio,os
from playwright.async_api import async_playwright
from _browser import launch, page_url
FSM={'IDLE','PLAN','DRIVE','NO_PATH','LOST','DONE'}   # the mission's states (core/mission.js)
# The view after each Try (spec 3d-view s13 r2, r4): a Try with "view" shows it (and its "cam"); one without keeps the
# view, except that a layer it turns on that 3D does not draw brings the 2D map back; so each Try without a view starts
# from 3D (Chase) when WebGL is there. The layers 3D draws are
# V3_LAYERS3D in src/ui/v3-draw.js; the previous run and the experiment runs are the user's (tryOn2D, ui/panes.js).
ON3D=['lidar','sonar','radar','trail','agents']
TRY=r'''async ([g,i,j,on3]) => {const N=window.__nav,V=window.__v3,cfg=window.__an.LESSON_GROUPS().find(x=>x.id===g).items[i].tries[j][1];
  if(!cfg.view) V.set('3d','chase'); // each Try without a view starts from 3D, the view it must keep or leave
  const was={...N.LAYERS},v0=V.state(); await N.tryGo(cfg); const v1=V.state();
  const on2=Object.keys(N.LAYERS).filter(k=>N.LAYERS[k]&&(!was[k]||(cfg.layers&&cfg.layers[k]===true))&&!on3.includes(k)&&k!=='ghostrun'&&k!=='sweep');
  return {lv:cfg.level??null,view:cfg.view||null,cam:cfg.cam||null,v0,v1,on2};}'''
def view_errors(r,noGL):
    # what is wrong with the view after a Try (r from TRY), or []; without WebGL 2D is right, and said once
    v0,v1=r['v0'],r['v1']
    if r['view']:
        if v1['gl'] is None:
            if not noGL: noGL.append(1); print('no WebGL: a Try with "view": "3d" stays on 2D, which is accepted')
            return [] if v1['mode']=='2d' else [f"VIEW {v1['mode']} without WebGL"]
        e=[] if v1['mode']==r['view'] else [f"VIEW {v1['mode']} not {r['view']}"]
        return e+([] if not r['cam'] or v1['cam']==r['cam'] else [f"CAM {v1['cam']} not {r['cam']}"])
    want='2d' if v0['mode']=='3d' and r['on2'] else v0['mode']
    e=[] if v1['mode']==want else [f"VIEW {v1['mode']} not {want} (no view in the Try; 2D-only layers turned on: {r['on2']})"]
    return e+([] if v1['cam']==v0['cam'] else [f"CAM {v1['cam']} changed from {v0['cam']} by a Try without cam"])
async def main():
    async with async_playwright() as p:
        b=await launch(p,args=['--enable-unsafe-swiftshader']) # WebGL on SwiftShader, for the Tries that open 3D
        pg=await b.new_page(viewport={'width':1440,'height':900}); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append('C:'+m.text) if m.type=='error' and 'ERR_' not in m.text else None)
        await pg.goto(page_url()); await pg.wait_for_timeout(600)
        await pg.click('#tab-learn'); await pg.wait_for_timeout(200)
        # every sim lesson try button exists and runs without error (short), on the level it names, in a known state
        n=await pg.evaluate("document.querySelectorAll('button[data-try]').length"); print('try buttons',n)
        ids=await pg.evaluate("[...document.querySelectorAll('button[data-try]')].map(b=>b.dataset.try).filter(x=>!x.startsWith('ctl:'))")
        bad=[]; noGL=[]; n3=0; hidn=[]
        for t in ids:
            g,i,j=t.split(':')
            await pg.evaluate("window.__nav.setLevel('basic')")  # think-first s11 r1: every Try is pressed from Basic
            r=await pg.evaluate(TRY,[g,int(i),int(j),ON3D]); lv=r['lv']
            errs.extend(f'{e} after {t}' for e in view_errors(r,noGL)); n3+=r['v1']['mode']=='3d'
            await pg.wait_for_timeout(250)
            await pg.evaluate("async()=>{await window.__nav.advance(40)}")
            # the level as a cfg names it: a built-in's index, a generator spec (levelOf keeps the spec as genSpec), or a
            # level in the format, by its name
            st=await pg.evaluate("(()=>{const N=window.__nav,L=N.LV;return [N.LEVELS.includes(L)?N.LEVELS.indexOf(L):L.genSpec||L.id, N.S.fsm.state, L.name]})()")
            if isinstance(lv,dict) and lv.get('format'):
                if st[2]!=lv.get('name'): errs.append(f"LEVEL {st[2]!r} not {lv.get('name')!r}")
            elif lv is not None and st[0]!=lv: errs.append(f'LEVEL {st[0]} not {lv}')
            if st[1] not in FSM: errs.append(f'FSM {st[1]}')
            # think-first s11 r1: a Try that selects an estimator Basic hides leaves the page in Basic with that button pressed
            hid=await pg.evaluate("(async()=>{const N=window.__nav; if(N.level()!=='basic'||!['slam','pgslam','custom'].includes(N.P.loc)) return null; document.querySelector('#tab-loc').click(); await new Promise(r=>setTimeout(r,60)); const b=document.querySelector('#pane .seg[data-k=\"loc\"] [aria-pressed=\"true\"]'); return [N.P.loc, b&&b.dataset.v, N.level()]})()")
            if hid is not None:
                hidn.append(t)
                if hid[0]!=hid[1] or hid[2]!='basic': errs.append(f'HIDDEN ESTIMATOR {hid}')
            if errs: bad.append((t,errs[:])); errs.clear()
            await pg.keyboard.press('Space'); await pg.click('#tab-learn'); await pg.wait_for_timeout(50)
        print('Tries that select a hidden estimator, shown pressed in Basic:',hidn)
        print('lesson tries run:',len(ids),'· in 3D after the Try:',n3,'errors:',bad)
        # level tries
        for lvl in range(await pg.evaluate("window.__nav.LEVELS.length")):
            await pg.evaluate(f"window.__nav.loadLevel({lvl})"); await pg.wait_for_timeout(100)
            nb=await pg.evaluate("window.__nav.LV.tries.reduce((a,t)=>a+t.b.length,0)")
            for i in range(await pg.evaluate("window.__nav.LV.tries.length")):
                for j in range(await pg.evaluate(f"window.__nav.LV.tries[{i}].b.length")):
                    await pg.evaluate(f"window.__nav.tryGo(window.__nav.LV.tries[{i}].b[{j}][1])"); await pg.wait_for_timeout(150)
                    await pg.evaluate("async()=>{await window.__nav.advance(40)}")
                    if (f:=await pg.evaluate("window.__nav.S.fsm.state")) not in FSM: errs.append(f'FSM {f}')
                    if errs: bad.append((lvl,i,j,errs[:])); errs.clear()
                    await pg.keyboard.press('Space')
            print('L%d tries'%(lvl+1),nb)
        # The nudged run button and the why question (think-first s1 r3, s2, s5): a fresh browser, lesson intro:0
        flow=[]
        ctx=await b.new_context(viewport={'width':1440,'height':900}); fp=await ctx.new_page()
        fp.on('pageerror', lambda e: flow.append('PAGEERROR '+str(e)))
        T0='#learnview button[data-try="intro:0:0"]'; T1='#learnview button[data-try="intro:0:1"]'
        async def opn():
            await fp.goto(page_url('#lesson=intro:1')); await fp.wait_for_timeout(700)
        def chk(name,ok,info=''):
            if not ok: flow.append(f'{name} {info}')
        async def facts(sel):
            return await fp.evaluate("""s=>{const b=document.querySelector(s);return {t:b.textContent.trim(),nudge:b.classList.contains('nudge'),op:getComputedStyle(b).opacity,dis:b.disabled,tried:b.classList.contains('tried')}}""",sel)
        await opn()
        f=await facts(T0); chk('nudge at start',f['nudge'] and f['t']=='Run experiment 1' and f['op']=='0.55' and not f['dis'],f)
        chk('why absent before the press',await fp.locator('#learnview .why').count()==0)
        await fp.evaluate("window.__li=document.querySelector('#learnview button[data-try=\"intro:0:0\"]').closest('li')")
        await fp.click(T0); await fp.wait_for_timeout(500)            # pressed before any pick: it still runs (s1 r3)
        st=await fp.evaluate("window.__nav.S.fsm.state"); lv=await fp.evaluate("window.__nav.LV.name")
        chk('press before pick runs',st!='IDLE',st); f=await facts(T0); chk('press marks tried',f['tried'] and f['nudge'],f)
        chk('why appears after the press',await fp.locator('#learnview .why[data-wk="intro:0:0"] .why-opt').count()==3)
        chk('why of the other Try absent',await fp.locator('#learnview .why[data-wk="intro:0:1"]').count()==0)
        chk('why result empty',(await fp.locator('.why[data-wk="intro:0:0"] .why-res').inner_text()).strip()=='')
        # the pick (right answer is option 1): label back at once, same card (s2 r1)
        await fp.locator('.predict[data-pk="intro:0:0"] .pred-opt').nth(1).click()
        f=await facts(T0); chk('label after pick',not f['nudge'] and f['t']=='Run experiment 1' and f['op']=='1',f)
        chk('no re-render',await fp.evaluate("window.__li.isConnected"))
        chk('other Try still nudged',(await facts(T1))['nudge'])
        # a wrong why pick: marks, gives its reason and the cause; the others stay pressable (s5 r2, r4)
        W='.why[data-wk="intro:0:0"]'
        await fp.locator(W+' .why-opt').nth(1).click()
        r=await fp.locator(W+' .why-res').inner_text(); cl=await fp.evaluate("[...document.querySelectorAll('.why[data-wk=\"intro:0:0\"] .why-opt')].map(b=>b.className.replace('why-opt','').trim()+(b.disabled?'!':''))")
        chk('wrong why',r.startswith('Not quite. ') and 'The cause is: The path turns sharply' in r and cl==['ok','no',''],(r,cl))
        await fp.locator(W+' .why-opt').nth(2).click()
        cl=await fp.evaluate("[...document.querySelectorAll('.why[data-wk=\"intro:0:0\"] .why-opt')].map(b=>b.className.replace('why-opt','').trim())")
        chk('other cause pressable',cl==['ok','','no'],cl)
        await fp.locator(W+' .why-opt').nth(0).click()
        r=await fp.locator(W+' .why-res').inner_text(); chk('right why',r.startswith('Right: ') and 'near zero' in r,r)
        # a reload keeps the pick, the why pick and the tried mark (s2 r2, s5 r3)
        await opn()
        f=await facts(T0); chk('reload: label',not f['nudge'] and f['op']=='1' and f['tried'],f)
        chk('reload: other Try nudged',(await facts(T1))['nudge'])
        chk('reload: why kept',await fp.locator(W+' .why-opt[aria-pressed="true"]').count()==1 and (await fp.locator(W+' .why-res').inner_text()).startswith('Right: '))
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('stored',sv['why'].get('intro:0:0')==0 and sv['pred'].get('intro:0:0')==1,sv)
        # the lesson's Reset brings the nudge back and clears the why (s2 r3, s5 r3)
        await fp.click('.lp-reset'); await fp.wait_for_timeout(300); await opn()
        f=await facts(T0); chk('reset: nudge back',f['nudge'] and f['t']=='Run experiment 1' and not f['tried'],f)
        chk('reset: why gone',await fp.locator('#learnview .why').count()==0)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('reset: stored',not sv['why'] and not sv['pred'],sv)
        # Reset all progress: pick again, then clear everything from the list
        await fp.click(T0); await fp.wait_for_timeout(300); await fp.locator('.predict[data-pk="intro:0:0"] .pred-opt').nth(0).click(); await fp.locator('.why[data-wk="intro:0:0"] .why-opt').nth(2).click()
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('picked again',sv['why'].get('intro:0:0')==2 and sv['pred'].get('intro:0:0')==0,sv)
        await fp.evaluate("document.querySelector('#learn-back').click()"); await fp.wait_for_timeout(200)
        await fp.click('#learn-reset'); await fp.click('#learn-reset'); await fp.wait_for_timeout(300)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('reset all: stored',not sv['why'] and not sv['pred'],sv)
        await opn(); f=await facts(T0); chk('reset all: nudge back',f['nudge'],f)
        print('PREDICT FIRST + WHY',flow or 'ok'); bad+=[('flow',flow)] if flow else []
        print('ERRORS',bad); await b.close()
asyncio.run(main())
