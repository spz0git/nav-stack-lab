import asyncio,os,json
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
        # ux-edu-review r38 (C15): before its run an experiment with a Predict has "What you will see" hidden (not shown, no height), and
        # one without a Predict keeps it as it was (C16: intro:11, the tour, has none)
        sh=await fp.evaluate("[...document.querySelectorAll('#learnview .predict')].filter(d=>!d.nextElementSibling.hidden||d.nextElementSibling.getBoundingClientRect().height>0).length")
        chk('r38: see hidden before any run',sh==0,sh)
        await fp.evaluate("window.__li=document.querySelector('#learnview button[data-try=\"intro:0:0\"]').closest('li')")
        await fp.click(T0); await fp.wait_for_timeout(500)            # pressed before any pick: it still runs (s1 r3)
        st=await fp.evaluate("window.__nav.S.fsm.state"); lv=await fp.evaluate("window.__nav.LV.name")
        chk('press before pick runs',st!='IDLE',st); f=await facts(T0); chk('press marks tried',f['tried'] ,f)
        P0='.predict[data-pk="intro:0:0"]'
        async def pstate(P):
            return await fp.evaluate("""P=>{const d=document.querySelector(P),o=[...d.querySelectorAll('.pred-opt')];return {res:d.querySelector('.pred-res').textContent,marks:o.map(x=>x.classList.contains('ok')?'ok':x.classList.contains('no')?'no':'').join(','),see:d.nextElementSibling.open&&!d.nextElementSibling.hidden,seeHidden:d.nextElementSibling.hidden,pressed:o.map(x=>x.getAttribute('aria-pressed')).join(),nudge:d.querySelector('button[data-try]').classList.contains('nudge')}}""",P)
        ps=await pstate(P0); chk('RUN no pick: verdict',ps['res'].startswith('You ran this without a pick. The measurement says: ') and ps['see'] and not ps['seeHidden'] and ps['marks'].replace(',','')=='' and not ps['nudge'],ps)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('run without pick: no pre',not sv.get('pre'),sv)
        chk('why appears after the press',await fp.locator('#learnview .why[data-wk="intro:0:0"] .why-opt').count()==3)
        chk('why of the other Try absent',await fp.locator('#learnview .why[data-wk="intro:0:1"]').count()==0)
        chk('why result empty',(await fp.locator('.why[data-wk="intro:0:0"] .why-res').inner_text()).strip()=='')
        # the pick (right answer is option 1): label back at once, same card (s2 r1)
        await fp.locator('.predict[data-pk="intro:0:0"] .pred-opt').nth(1).click()
        ps=await pstate(P0); chk('pick after run: verdict at once',ps['res'].startswith('You predicted right: ') and ps['res'].endswith('This pick came after the run and does not count towards the lesson.') and ps['marks']==',ok,' and ps['see'],ps)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('pick after run does not set pre',sv['pred'].get('intro:0:0')==1 and not sv.get('pre'),sv)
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
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('reset: stored',not sv['why'] and not sv['pred'] and not sv['pre'] and not sv.get('done') and not sv['tried'].get('intro:0'),sv)
        # Reset all progress: pick again, then clear everything from the list
        await fp.click(T0); await fp.wait_for_timeout(300); await fp.locator('.predict[data-pk="intro:0:0"] .pred-opt').nth(0).click(); await fp.locator('.why[data-wk="intro:0:0"] .why-opt').nth(2).click()
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('picked again',sv['why'].get('intro:0:0')==2 and sv['pred'].get('intro:0:0')==0,sv)
        await fp.evaluate("document.querySelector('#learn-back').click()"); await fp.wait_for_timeout(200)
        await fp.click('#learn-reset'); await fp.click('#learn-reset'); await fp.wait_for_timeout(300)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('reset all: stored',not sv['why'] and not sv['pred'] and not sv['pre'] and not sv.get('done') and not sv['tried'],sv)
        await opn(); f=await facts(T0); chk('reset all: nudge back',f['nudge'],f)
        # s2/s3: a pick BEFORE the run (the right answer of intro:0:1 is not option 0): nothing marked, "What you will see" closed,
        # the picked line, the button undimmed; changeable, the last stored with pre; the same after a reload; the run gives the verdict
        P1='.predict[data-pk="intro:0:1"]'
        a1=await fp.evaluate("window.__an.LESSON_GROUPS()[0].items[0].tries[1][2].predict.a"); w1=(a1+1)%3
        await fp.locator(P1+' .pred-opt').nth(a1).click(); await fp.locator(P1+' .pred-opt').nth(w1).click()
        ps=await pstate(P1); f=await facts(T1)
        chk('pre-run pick: no ok/no, see closed',ps['marks'].replace(',','')=='' and not ps['see'] and ps['seeHidden'] and ps['res'].startswith('Picked: "') and 'Press Run experiment 2' in ps['res'] and not f['nudge'] and f['op']=='1',(ps,f))
        chk('pre-run pick changeable',ps['pressed'].split(',')[w1]=='true' and ps['pressed'].count('true')==1,ps)
        sv=await fp.evaluate("JSON.parse(localStorage.getItem('nav-stack-lab.learn'))"); chk('pre-run pick stored with pre',sv['pred'].get('intro:0:1')==w1 and sv['pre'].get('intro:0:1')==True and not sv['tried'].get('intro:0'),sv)
        await opn(); ps=await pstate(P1); chk('reload: picked state (see still hidden)',ps['res'].startswith('Picked: "') and not ps['see'] and ps['seeHidden'] and ps['marks'].replace(',','')=='' and ps['pressed'].split(',')[w1]=='true',ps)
        await fp.click(T1); await fp.wait_for_timeout(500); ps=await pstate(P1)
        chk('RUN verdict after a pre-run pick',ps['res'].startswith('You predicted "') and 'The measurement says: ' in ps['res'] and 'does not count' not in ps['res'] and ps['see'] and not ps['seeHidden'] and ps['marks'].split(',')[a1]=='ok' and ps['marks'].split(',')[w1]=='no',ps)
        await opn(); ps=await pstate(P1); chk('reload: verdict kept',ps['res'].startswith('You predicted "') and ps['see'] and ps['marks'].split(',')[a1]=='ok',ps)
        # no pick before the run, reload: still "ran without a pick"
        await fp.evaluate("document.querySelector('#learn-back').click()"); await fp.wait_for_timeout(200)
        await fp.click('#learn-reset'); await fp.click('#learn-reset'); await fp.wait_for_timeout(300); await opn()
        await fp.click(T1); await fp.wait_for_timeout(500); await opn(); ps=await pstate(P1)
        chk('reload: ran without a pick',ps['res'].startswith('You ran this without a pick.') and ps['see'],ps)
        print('PREDICT FIRST + WHY',flow or 'ok'); bad+=[('flow',flow)] if flow else []
        # The Look (think-first s22 r15-r26, r29): a ring and a label when a Try's run starts, with a line and "Show again"
        # in its card; never before the press, no dimming, no focus, no scroll, no click caught; its exits; every Look Try
        # with its Predict picked and again without; the areas' boxes; the dock folded.
        lk=[]
        LOOKS=[('intro:0:0','trail'),('intro:1:0','belief'),('intro:2:1','beam'),('intro:3:0','Position error'),('intro:4:1','Replan'),
               ('intro:5:1','cost'),('intro:6:0','search'),('intro:7:1','Cross-track'),('intro:8:0','Steering'),('intro:9:1','status')]
        AREAS={'map':['.mapwrap'],'transport':['#timeline .controls'],'status':['#status','#health'],'plots':['#dock'],'tabs':['#tabs'],'layers':['#mv-layers','#mv-key'],
               'log':['.tele-log'],'metrics':['.tele-met'],'health':['#health'],'settings':['#tabs','#panes']}
        def lchk(name,ok,info=''):
            if not ok: lk.append(f'{name} {info}')
        LSTATE="""()=>{const R=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}},ov=document.querySelector('.look-ov'),lb=document.querySelector('.look-label'),
          lv=document.querySelector('#look-live'),a=document.activeElement;
          return {rings:document.querySelectorAll('.look-ov').length,labels:document.querySelectorAll('.look-label').length,
            boxes:ov?[...ov.querySelectorAll('rect.sm-out2')].map(e=>({x:+e.getAttribute('x'),y:+e.getAttribute('y'),w:+e.getAttribute('width'),h:+e.getAttribute('height')})):[],
            label:lb&&lb.style.display!=='none'?R(lb):null,text:lb&&lb.textContent,labelHidden:lb?lb.getAttribute('aria-hidden'):null,ovHidden:ov?ov.getAttribute('aria-hidden'):null,
            dim:document.querySelectorAll('.look-ov .sm-dim,.showme-ov,.showme-label').length,live:lv?lv.textContent:null,liveRole:lv?[lv.getAttribute('role'),lv.getAttribute('aria-live'),lv.className]:null,
            pe:[ov&&getComputedStyle(ov).pointerEvents,lb&&getComputedStyle(lb).pointerEvents],focus:a.dataset&&a.dataset.try||a.dataset&&a.dataset.look||a.tagName,sy:scrollY,
            ls:document.querySelector('#learnview').scrollTop}}"""
        # the boxes of the other areas, for the label's clearance (the Learn column and the mode switch are not "other areas")
        OTHER="""(own)=>{const A=%s,out=[];const R=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}};
          const on=(own&&A[own]||[]).map(s=>document.querySelector(s)).filter(e=>e&&e.getBoundingClientRect().width>0);
          for(const [k,l] of Object.entries(A)){if(k===own)continue;for(const s of l){const e=document.querySelector(s);if(!e||e.getBoundingClientRect().width<=0)continue;
            if(on.some(o=>e.contains(o)||o.contains(e)))continue;out.push([k+' '+s,R(e)])}}
          for(const s of ['.mapwrap','#timeline .controls','#plot']){const e=document.querySelector(s);if(e&&e.getBoundingClientRect().width>0)out.push([s,R(e)])}
          return out}""" % json.dumps(AREAS)
        def hit(a,b,g=0): return a['x']<b['x']+b['w']+g and a['x']+a['w']+g>b['x'] and a['y']<b['y']+b['h']+g and a['y']+a['h']+g>b['y']
        lctx=await b.new_context(viewport={'width':1440,'height':900}); lp=await lctx.new_page()
        lp.on('pageerror', lambda e: lk.append('PAGEERROR '+str(e)))
        async def lopen(n,hash_=None):
            await lp.goto(page_url(hash_ or f'#lesson=intro:{n}')); await lp.wait_for_timeout(700)
        async def press(key,pick):
            if pick is not None: await lp.locator(f'.predict[data-pk="{key}"] .pred-opt').nth(pick).click()
            await lp.click(f'#learnview button[data-try="{key}"]')
        async def ring(ms=1000):
            try: await lp.wait_for_selector('.look-ov',timeout=ms,state='attached'); return True
            except Exception: return False
        # before anything: a lesson open, a pick made: no ring, no line, no live text
        await lopen(1); key='intro:0:0'
        st=await lp.evaluate(LSTATE); lchk('lesson open: no look',st['rings']==0 and st['labels']==0 and not st['live'],st)
        await lp.locator(f'.predict[data-pk="{key}"] .pred-opt').nth(1).click(); await lp.wait_for_timeout(300)
        st=await lp.evaluate(LSTATE); lchk('pick: no look',st['rings']==0 and st['labels']==0,st)
        lchk('pick: no look line',await lp.locator('.look-line').count()==0)
        s0=await lp.evaluate("[scrollY,document.querySelector('#learnview').scrollTop,JSON.stringify(window.__nav.P)]")
        t0=await lp.evaluate("performance.now()"); await lp.click(f'#learnview button[data-try="{key}"]')
        lchk('press: ring within 1 s',await ring(),'none'); t1=await lp.evaluate("performance.now()"); lchk('ring time',t1-t0<1500,t1-t0)
        st=await lp.evaluate(LSTATE); lbl='Watch the map from the moment the run starts.'
        lchk('ring shape',st['rings']==1 and st['labels']==1 and len(st['boxes'])==1 and st['dim']==0,st)
        lchk('ring text',st['text']==lbl and st['labelHidden']=='true' and st['ovHidden']=='true',st)
        lchk('live',st['live']=='Look: '+lbl and st['liveRole']==['status','polite','sr-only'],st)
        lchk('pointer-events',st['pe']==['none','none'],st['pe'])
        lchk('focus stays on Run',st['focus']==key,st['focus'])
        # a click through the ring reaches the map; nothing scrolled, nothing set
        bx=st['boxes'][0]; top=await lp.evaluate("([x,y])=>{const e=document.elementFromPoint(x,y);return [e.id,!!e.closest('.look-ov,.look-label'),!!e.closest('.mapwrap')]}",[bx['x']+bx['w']/2,bx['y']+bx['h']/2])
        lchk('click through',top[1]==False and top[2]==True,top)
        await lp.wait_for_timeout(600); st2=await lp.evaluate(LSTATE)
        lchk('no scroll',st2['sy']==s0[0] and st2['ls']==s0[1],(s0,st2['sy'],st2['ls']))
        # the label: in the viewport, off the ring, off the map, Run/Step/Reset, the plot and every other area's box
        lb=st2['label']; lchk('label placed',lb is not None and lb['w']<=261 and lb['x']>=0 and lb['y']>=0 and lb['x']+lb['w']<=1440 and lb['y']+lb['h']<=900,lb)
        if lb:
            for nm,r in await lp.evaluate(OTHER,'map'):
                lchk('label clear of '+nm,not hit(lb,r),(lb,r))
            lchk('label off the ring',not any(hit(lb,x) for x in st2['boxes']),(lb,st2['boxes']))
        # the card's line: real text under the Run button, with the link
        ln=await lp.evaluate("""k=>{const b=document.querySelector(`#learnview button[data-try="${k}"]`),li=b.closest('li'),l=li.querySelector('.look-line'),a=l&&l.querySelector('button.linklike');
          return l?{text:l.textContent,below:l.getBoundingClientRect().top>=b.getBoundingClientRect().bottom-1,hidden:!!l.closest('[aria-hidden=true]'),type:a&&a.type,aria:a&&a.getAttribute('aria-label'),cls:a&&a.className,btn:a&&a.textContent}:null}""",key)
        lchk('card line',ln and ln['text'].startswith('Look: '+lbl) and ln['below'] and not ln['hidden'] and ln['type']=='button' and ln['cls']=='linklike' and ln['btn']=='Show again' and ln['aria']=='Show again: '+lbl,ln)
        lchk('only this Try has a line',await lp.locator('.look-line').count()==1)
        # Escape clears it and leaves focus; Show again brings it back, keeps focus on itself, sets nothing
        await lp.keyboard.press('Escape'); await lp.wait_for_timeout(100); st=await lp.evaluate(LSTATE)
        lchk('Escape clears',st['rings']==0 and st['labels']==0 and not st['live'] and st['focus']==key,st)
        lchk('line stays after Escape',await lp.locator('.look-line').count()==1)
        P0=await lp.evaluate("JSON.stringify(window.__nav.P)")
        await lp.click('.look-line button.linklike'); await lp.wait_for_timeout(400); st=await lp.evaluate(LSTATE)
        lchk('Show again redraws',st['rings']==1 and st['labels']==1 and st['live']=='Look: '+lbl,st)
        lchk('Show again keeps focus on itself',st['focus']=='intro:0:0' and await lp.evaluate("document.activeElement.className")=='linklike',st['focus'])
        lchk('Show again sets nothing',await lp.evaluate("JSON.stringify(window.__nav.P)")==P0)
        # 12 s: gone within 13 s (a real clock)
        t0=await lp.evaluate("performance.now()")
        for _ in range(40):
            await lp.wait_for_timeout(400)
            if await lp.locator('.look-ov').count()==0: break
        dt=(await lp.evaluate("performance.now()")-t0)/1000; st=await lp.evaluate(LSTATE)
        lchk('gone after 12 s',st['rings']==0 and st['labels']==0 and not st['live'] and 11<=dt+0.45<=13,(dt,st))
        # the exits: Reset, another Try's press, a mode switch, the lesson closing (each from a Show again)
        for name,act in [('Reset',lambda: lp.click('#resetb')),('another Try',lambda: lp.click('#learnview button[data-try="intro:0:1"]')),
                         ('mode switch',lambda: lp.click('#mode-sim')),('lesson closing',lambda: lp.click('#learn-back'))]:
            await lopen(1); await press(key,None); lchk(name+': the Look is up',await ring()); await lp.wait_for_timeout(300)
            await act(); await lp.wait_for_timeout(300); st=await lp.evaluate(LSTATE)
            lchk(name+' closes it',st['rings']==0 and st['labels']==0 and not st['live'],st)
            if name=='another Try': lchk('another Try: no line for a Try without a Look',await lp.locator('.look-line[data-lk="intro:0:1"]').count()==0)
        # a new Run: the press again replaces it (one ring)
        await lopen(1); await press(key,None); await ring(); await lp.wait_for_timeout(300); await lp.click(f'#learnview button[data-try="{key}"]'); await lp.wait_for_timeout(1000); st=await lp.evaluate(LSTATE)
        lchk('a second press shows one Look',st['rings']==1 and st['labels']==1,st)
        # a press with no pick shows the Look when the run starts (and never before), as a Try without one pressed first
        await lopen(2); key2='intro:1:0'; st=await lp.evaluate(LSTATE); lchk('no pick: nothing before',st['rings']==0)
        await press(key2,None); lchk('no pick: ring at the press',await ring()); await lp.keyboard.press('Escape')
        # a Show me and a Look are never open together; no Look while the tour bar is open
        await lopen(1); await press(key,0); await ring()
        await lp.evaluate("document.querySelector('#learnview button[data-try=\"intro:11:0\"]').click()"); await lp.wait_for_timeout(1200)
        st=await lp.evaluate("[document.querySelectorAll('.look-ov').length,document.querySelectorAll('.showme-ov').length]"); lchk('Show me replaces the Look',st==[0,1],st)
        await lopen(1); await lp.evaluate("document.body.insertAdjacentHTML('beforeend','<div id=\"tour-bar\" style=\"position:fixed;left:0;bottom:0;width:100px;height:30px\">tour</div>')")
        await press(key,0); await lp.wait_for_timeout(1200); lchk('no Look while the tour is open',await lp.locator('.look-ov').count()==0); await lp.evaluate("document.querySelector('#tour-bar').remove()")
        # every Look Try, its Predict picked and not: ring within 1 s, the area shown, label clear, the named thing there, Show again, Escape
        NAMED={'trail':"!!window.__nav.LAYERS.trail",'belief':"!!window.__nav.LAYERS.belief&&!!window.__nav.LAYERS.trail",'beam':"!!window.__nav.LAYERS.beam&&!!window.__nav.LAYERS.belief",
          'Position error':"(document.querySelector('#plotsel [aria-pressed=true]')||{}).textContent==='Position error'",'Cross-track':"(document.querySelector('#plotsel [aria-pressed=true]')||{}).textContent==='Cross-track'",
          'Steering':"(document.querySelector('#plotsel [aria-pressed=true]')||{}).textContent==='Steering'",'cost':"!!window.__nav.LAYERS.cost",'search':"!!window.__nav.LAYERS.search",
          'Replan':"[...document.querySelectorAll('#log li')].some(l=>/Replan/.test(l.textContent))",'status':"/collisions/i.test(document.querySelector('#status').textContent)"}
        lookdata=await lp.evaluate("window.__an.LESSON_GROUPS().find(g=>g.id==='intro').items.map((L,i)=>L.tries.map((t,j)=>t[2]&&t[2].look?[i+':'+j,t[2].look]:null).filter(Boolean)).flat()")
        lchk('ten Looks',len(lookdata)==10,len(lookdata)); looksum=[]
        for pick in (1,None):
            for key,named in LOOKS:
                i,j=key.split(':')[1:]; look=dict(lookdata)[f'{i}:{j}']; await lopen(int(i)+1)
                if pick is not None: await lp.locator(f'.predict[data-pk="{key}"] .pred-opt').nth(0).click()
                await press(key,None); ok=await ring(); lchk(f'{key} ring',ok,'none')
                if not ok: continue
                await lp.wait_for_timeout(250)
                await lp.evaluate("async()=>{await window.__nav.advance(100)}"); await lp.wait_for_timeout(400)
                st=await lp.evaluate(LSTATE); lb=st['label']
                lchk(f'{key} text',st['text']==look['label'],st['text'])
                lchk(f'{key} shown',len(st['boxes'])>=1 and all(x['w']>0 and x['h']>0 for x in st['boxes']),st['boxes'])
                rects=[await lp.evaluate("s=>{const e=document.querySelector(s);if(!e)return null;const r=e.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}}",s) for s in AREAS[look['area']]] if look['area'] in AREAS else []
                lchk(f'{key} area {look["area"]} in the page',look['area']=='status' or any(r and r['w']>0 for r in rects) or look['area'] not in AREAS,rects)
                if lb is None: looksum.append((key,'no label'))
                else:
                    for nm,r in await lp.evaluate(OTHER,look['area']): lchk(f'{key} label clear of {nm}',not hit(lb,r),(lb,r))
                    lchk(f'{key} label off the ring',not any(hit(lb,x) for x in st['boxes']),(lb,st['boxes']))
                lchk(f'{key} named: {named}',await lp.evaluate(NAMED[named]) is True,named)
                await lp.keyboard.press('Escape'); await lp.wait_for_timeout(100); lchk(f'{key} Escape',await lp.locator('.look-ov').count()==0)
                await lp.click(f'#learnview .look-line[data-lk="{key}"] button.linklike'); await lp.wait_for_timeout(300); lchk(f'{key} Show again',await lp.locator('.look-ov').count()==1)
                await lp.keyboard.press('Escape')
        if looksum: print('Looks without a floating label (the line says it):',looksum)
        # the dock folded: the log's Look has no ring, and the line carries the area's own words (r21)
        await lopen(5); await lp.evaluate("document.querySelector('#tg-dock').click()"); await lp.wait_for_timeout(300)
        await press('intro:4:1',None); await lp.wait_for_timeout(1500)
        ln=await lp.evaluate("document.querySelector('.look-line[data-lk=\"intro:4:1\"]')&&document.querySelector('.look-line[data-lk=\"intro:4:1\"]').textContent")
        lchk('dock folded: no ring',await lp.locator('.look-ov').count()==0)
        lchk('dock folded: the gone text',ln and 'The event log is in the telemetry dock, which is hidden.' in ln and 'Show again' in ln,ln)
        await lp.evaluate("document.querySelector('#tg-dock').click()")
        # the real fold hides nothing: the dock keeps its toolbar strip while #plot is 0x0; the plots Look draws no ring and says how to open it
        await lopen(4); await lp.evaluate("document.querySelector('#tg-dock').click()"); await lp.wait_for_timeout(300)
        fd=await lp.evaluate("(()=>{const d=document.querySelector('#dock').getBoundingClientRect(),p=document.querySelector('#plot').getBoundingClientRect();return [d.height>0,p.width*p.height]})()")
        lchk('dock fold is a strip, plot 0x0',fd[0] and fd[1]==0,fd)
        await press('intro:3:0',None); await lp.wait_for_timeout(1500)
        ln=await lp.evaluate("(document.querySelector('.look-line[data-lk=\"intro:3:0\"]')||{}).textContent")
        lchk('plots, dock folded: no ring',await lp.locator('.look-ov').count()==0)
        lchk('plots, dock folded: where text',ln and 'Telemetry dock' in ln and 'Show again' in ln,ln)
        await lp.evaluate("document.querySelector('#tg-dock').click()")
        # the new areas, on a Try whose Look is swapped in for the test: health (a ring), metrics (a ring), settings (hidden in Learn: the line says so)
        for area,ring_ in [('health',True),('metrics',True),('settings',False)]:
            await lopen(1); await lp.evaluate("([a])=>{const L=window.__an.LESSON_GROUPS().find(g=>g.id==='intro').items[0];L.tries[0][2].look={area:a,label:'Watch the test part.'}}",[area])
            await lp.evaluate("window.__an.openLesson('intro:0')"); await press('intro:0:0',None); await lp.wait_for_timeout(1300)
            n=await lp.locator('.look-ov').count(); ln=await lp.evaluate("(document.querySelector('.look-line')||{}).textContent")
            lchk(f'area {area}',(n==1)==ring_,(n,ln))
            if not ring_: lchk(f'area {area}: its gone text in the line','The settings are on the Simulate side' in (ln or ''),ln)
        # the plots entry's `where` text when the ring is not drawn would show on the stacked layout (smoke.py); here the dock is folded
        await lctx.close()
        # reduced motion: the ring does not animate; otherwise two pulses; the label reads at 4.5:1 and 13 px or more, light and dark
        for scheme in ('light','dark'):
            for rm in ('no-preference','reduce'):
                c=await b.new_context(viewport={'width':1440,'height':900},color_scheme=scheme,reduced_motion=rm); q=await c.new_page(); await q.goto(page_url('#lesson=intro:1')); await q.wait_for_timeout(700)
                await q.click('#learnview button[data-try="intro:0:0"]'); await q.wait_for_selector('.look-ov',timeout=1500,state='attached'); await q.wait_for_timeout(200)
                r=await q.evaluate("""()=>{const cs=getComputedStyle(document.querySelector('.look-ov .sm-out2')),lb=document.querySelector('.look-label'),l=getComputedStyle(lb);
                  const px=c=>{const m=c.match(/[\\d.]+/g).map(Number);return m.length>3&&m[3]===0?null:m.slice(0,3)},lum=c=>{const v=c.map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)});return .2126*v[0]+.7152*v[1]+.0722*v[2]};
                  const f=px(l.color),g=px(l.backgroundColor),a=Math.max(lum(f),lum(g)),z=Math.min(lum(f),lum(g));
                  return {anim:cs.animationName,iter:cs.animationIterationCount,ratio:(a+.05)/(z+.05),fs:parseFloat(l.fontSize),w:lb.getBoundingClientRect().width}}""")
                want_anim=(r['anim']=='none') if rm=='reduce' else (r['anim']!='none' and float(r['iter'])<=2)
                lchk(f'{scheme}/{rm} ring motion',want_anim,r); lchk(f'{scheme}/{rm} label',r['ratio']>=4.5 and r['fs']>=13 and r['w']<=261,r)
                await c.close()
        print('LOOKS',lk or 'ok'); bad+=[('look',lk)] if lk else []
        print('ERRORS',bad); await b.close()
asyncio.run(main())
