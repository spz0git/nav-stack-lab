import asyncio,os
from playwright.async_api import async_playwright
from _browser import launch, page_url
async def main():
    async with async_playwright() as p:
        b=await launch(p)
        pg=await b.new_page(viewport={'width':1440,'height':900}); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(page_url()); await pg.wait_for_timeout(500)
        n=await pg.evaluate("window.__an.LESSONS.length")
        for i in range(n):
            tries=await pg.evaluate(f"window.__an.LESSONS[{i}].tries.length")
            title=await pg.evaluate(f"window.__an.LESSONS[{i}].t")
            print(f'--- {i+1} {title}')
            for j in range(tries):
                r=await pg.evaluate(f"""async()=>{{const A=window.__an,N=window.__nav;const t0=performance.now();A.lessonGo(A.LESSONS[{i}].tries[{j}][1]);
                  for(let k=0;k<200&&A.AN.busy;k++)await new Promise(r=>setTimeout(r,50));
                  const R=A.AN.res,F=R.F||{{}};const ms=A.AN.meas.step;const sm=ms?A.stepMetrics(ms.data,ms.kind):null;
                  return {{lbl:A.LESSONS[{i}].tries[{j}][0],ctl:N.P.ctl,model:N.P.model,kind:R.M.kind,stable:R.stable,unstZ:R.unstableZ,Ncw:F.Ncw,PM:F.pm&&+F.pm.toFixed(1),GM:F.gm&&+F.gm.toFixed(1),wc:F.wc&&+F.wc.toFixed(2),DM:F.dm&&+F.dm.toFixed(3),Ms:F.ms&&+F.ms.toFixed(2),
                    zeta:R.zeta&&+R.zeta.toFixed(2),OS:R.smOff&&+R.smOff.overshoot.toFixed(1),essBias:R.smBias&&+R.smBias.final.toFixed(4),
                    meas:sm?JSON.stringify(Object.fromEntries(Object.entries(sm).map(([k,v])=>[k,v==null?null:+v.toFixed(3)]))):null,sat:ms&&ms.sat,nfreq:A.AN.meas.freq&&A.AN.meas.freq.length,msg:A.AN.msg.slice(0,60),ms:Math.round(performance.now()-t0)}}}}""")
                print('   ',r)
        # glossary: every lesson lists its terms, every id exists, and marking leaves the text unchanged
        g=await pg.evaluate("""()=>{const A=window.__an,tx=h=>{const d=document.createElement('div');d.innerHTML=h;return d.textContent;},bad=[];let n=0,m=0;
          for(const G of A.LESSON_GROUPS())for(const L of G.items){const raw=(A.LESSON_TERMS[L.t]||'').split(' ').filter(Boolean);
            if(!raw.length)bad.push('no terms: '+L.t);raw.filter(id=>!A.GLOSS[id]).forEach(id=>bad.push('unknown '+id+': '+L.t));
            const h=A.glossMark(L.b,A.lessonTerms(L));if(tx(h)!==tx(L.b))bad.push('text changed: '+L.t);n+=raw.length;m+=(h.match(/class="term"/g)||[]).length;}
          return {lessons:A.LESSON_GROUPS().reduce((a,G)=>a+G.items.length,0),listed:n,marked:m,bad};}""")
        print('GLOSSARY',g); errs+=['GLOSSARY '+x for x in g['bad']]
        # why blocks (think-first s3 r1): each of the 23 Foundations Tries carries exactly one why block, three causes and
        # one answer; the other groups' Tries are left as they are (s3 r5)
        wy=await pg.evaluate("""()=>{const A=window.__an,bad=[];let tries=0,whys=0,other=0;
          for(const G of A.LESSON_GROUPS())G.items.forEach((L,i)=>L.tries.forEach((t,j)=>{const w=(t[2]||{}).why;
            if(G.id==='intro'&&!L.first){tries++;if(!w)bad.push('no why '+i+':'+j);else{whys++;if(w.opts.length!==3||!(w.a>=0&&w.a<3)||new Set(w.opts.map(o=>o.t)).size!==3)bad.push('why shape '+i+':'+j);}}
            else if(w)other++;}));
          return {tries,whys,other,bad};}""")
        print('WHYS',wy); errs+=['WHYS '+x for x in wy['bad']]
        if wy['tries']!=23 or wy['whys']!=23: errs.append(f"WHYS count {wy['whys']} of {wy['tries']}, want 23 of 23")
        # let the page settle first: the last control lesson's analysis and its debounced write of the setup link to the
        # hash (urlstate.js) can land after the lesson link below and switch the page back to Analyze
        for _ in range(200):
            if not await pg.evaluate('window.__an.AN.busy'): break
            await pg.wait_for_timeout(100)
        await pg.wait_for_timeout(600)
        # leave the page on a simulator lesson (the reload below keeps the hash, and a control lesson's Analyze view would switch the level)
        await pg.evaluate("location.hash='lesson=loc:8'"); await pg.wait_for_timeout(300)
        # ux-edu-review s4 r10, r11: no lesson has a Check yourself (no data, no .selfcheck, no number input, no strip step), and
        # lessonMinutes counts no check text
        nc=await pg.evaluate("""()=>{const A=window.__an,bad=[];let n=0;
          for(const G of A.LESSON_GROUPS())for(const L of G.items){n++;if(L.check)bad.push('data '+L.t);}
          if(document.querySelector('#learnview .selfcheck, #learnview input[inputmode="decimal"]'))bad.push('dom');
          if(/Check yourself/.test(document.getElementById('learnview').textContent))bad.push('text');
          const L=A.LESSON_GROUPS()[0].items[1],m0=A.lessonMinutes({...L}),m1=A.lessonMinutes({...L,check:{q:'word '.repeat(3400),how:'word '.repeat(3400)}});
          if(m0!==m1)bad.push('minutes count check text '+m0+' '+m1);
          return {n,bad};}""")
        print('NOCHECK',nc['n'],'lessons',nc['bad'][:3]); errs+=['NOCHECK '+x for x in nc['bad']]
        if nc['n']!=66: errs.append(f"NOCHECK lessons {nc['n']}")
        # "Run experiment <n>" (think-first s1 r1-r6): a Try with a Predict has its button directly below the answers,
        # dimmed, until its pick; the card head has no button. One without a Predict keeps its button in the head (or the
        # tries row) with its own label at full strength. Not disabled, named "Run experiment <n>, pick an answer first".
        await pg.reload(); await pg.wait_for_timeout(600)
        nd=await pg.evaluate("""()=>{const A=window.__an,tx=h=>{const d=document.createElement('div');d.innerHTML=h;return d.textContent.replace(/\\s+/g,' ').trim();},bad=[];let withP=0,without=0,nudged=0,whys=0;
          for(const G of A.LESSON_GROUPS())G.items.forEach((L,i)=>L.tries.forEach((t,j)=>{
            const b=document.querySelector(`#learnview button[data-try="${G.id}:${i}:${j}"]`),x=t[2]||{};
            if(!b){bad.push('no button '+G.id+':'+i+':'+j);return;}
            const cs=getComputedStyle(b),lbl=tx(t[0]);
            if(x.why){whys++;if(x.why.opts.length!==3||!(x.why.a>=0&&x.why.a<3))bad.push('why shape '+G.id+':'+i+':'+j);}
            if(x.predict){withP++;
              if(b.textContent!=='Run experiment '+(j+1))bad.push('text '+b.dataset.try+': '+b.textContent);
              if(!b.classList.contains('nudge'))bad.push('no nudge '+b.dataset.try);else nudged++;
              if(cs.opacity!=='0.55')bad.push('opacity '+b.dataset.try+' '+cs.opacity);
              if(b.disabled||b.hasAttribute('aria-disabled'))bad.push('disabled '+b.dataset.try);
              if(b.getAttribute('aria-label')!=='Run experiment '+(j+1)+', pick an answer first')bad.push('name '+b.dataset.try+': '+b.getAttribute('aria-label'));
              if(b.title!=='Pick an answer above first, or press to just run it')bad.push('title '+b.dataset.try);
              const po=b.closest('li').querySelector('.predict .pred-opts');
              if(!po||po.nextElementSibling!==b)bad.push('position '+b.dataset.try);
              if(b.closest('.exp-head')||b.closest('li').querySelector('.exp-head button'))bad.push('head button '+b.dataset.try);
            }else{without++;
              if(b.classList.contains('nudge')||cs.opacity!=='1'||b.textContent.trim()!==lbl||b.hasAttribute('aria-label'))bad.push('plain '+b.dataset.try);
              if(b.closest('li')&&!b.closest('.exp-head'))bad.push('plain not in head '+b.dataset.try);}
          }));
          return {withP,without,nudged,whys,bad};}""")
        print('NUDGE',nd); errs+=['NUDGE '+x for x in nd['bad']]
        if nd['withP']!=nd['nudged'] or nd['withP']+nd['without']<200: errs.append('NUDGE count')
        # the why block is absent until its Try is pressed (s5 r1); the focus ring of a nudged button is the page's own
        w0=await pg.evaluate("document.querySelectorAll('#learnview .why').length")
        if w0: errs.append(f'WHY before any press: {w0}')
        # s5: the page opens on any stored why value; a bad one is dropped (null, a string, a pick outside 0-2, a non-array tried)
        bads=['{"why":null,"tried":{"intro:0":[0]}}','{"why":{"intro:0:0":99},"tried":{"intro:0":[0]}}','{"why":{"intro:0:0":-1},"tried":{"intro:0":[0]}}',
              '{"why":"x"}','{"why":[1,2]}','{"why":{"intro:0:0":"1"},"tried":{"intro:0":[0]}}','{"why":{"intro:0:0":null},"tried":{"intro:0":[0]}}','{"tried":{"intro:0":5}}','{}']
        for v in bads:
            pc=await b.new_page(viewport={'width':1440,'height':900}); pe=[]
            pc.on('pageerror', lambda e: pe.append(str(e)))
            await pc.add_init_script("localStorage.setItem('nav-stack-lab.learn',%s)"%__import__('json').dumps(v))
            await pc.goto(page_url()); await pc.wait_for_timeout(500)
            ok=await pc.evaluate("typeof window.__an==='object'&&!!window.__an")
            if pe or not ok: errs.append(f'CORRUPT why {v}: {pe[:1]} an={ok}')
            else:
                try:
                    await pc.evaluate("()=>{const A=window.__an;A.lessonGo(A.LESSONS[0].tries[0][1])}")
                except Exception as e: errs.append(f'CORRUPT why {v}: lessonGo {e}')
            await pc.close()

        # think-first s18 r2: the new first lesson shifts nothing. Ids are file positions: the 11 older Foundations lessons keep
        # intro:0-10 and #lesson=intro:1-11, the tour is intro:11 (#lesson=intro:12) and is listed first.
        OLD=['The loop a robot runs','Where am I? Odometry drifts','A fix from outside: beacons and the Kalman filter',"The robot's uncertainty is a number too",'Seeing the world: lidar makes a map',
             'Keep your distance: the costmap','Finding a way: A* on a grid','Following the line: pure pursuit and the lookahead','Why controllers wobble: delay','People in the way','What the robot sees: one slice, and what hides behind it']
        norm="s=>s.replace(/[’]/g,\"'\")"
        ids=await pg.evaluate("window.__an.LESSON_GROUPS()[0].items.map(L=>L.t)")
        ids=[x.replace('’',"'") for x in ids]
        if ids[:11]!=OLD or ids[11]!='Find your way around' or len(ids)!=12: errs.append(f'IDS intro order {ids}')
        for n in range(1,13):
            await pg.evaluate(f"location.hash='#lesson=intro:{n}'"); await pg.wait_for_timeout(250)
            t=await pg.evaluate("document.querySelector('#learnview details.lesson[open] .ltitle')?.firstChild?.textContent||''")
            if t.replace('’',"'")!=(OLD+['Find your way around'])[n-1]: errs.append(f'HASH #lesson=intro:{n} opened {t!r}')
        await pg.evaluate("location.hash='#learn'"); await pg.wait_for_timeout(300)
        await pg.evaluate("window.__an.setUIMode('learn')"); await pg.wait_for_timeout(300)
        lst=await pg.evaluate("[...document.querySelectorAll('.lgroup[data-sys=\"intro\"] details.lesson')].map(d=>[d.dataset.l,d.querySelector('.lnum').textContent])")
        if [x[0] for x in lst]!=['intro:11']+[f'intro:{i}' for i in range(11)] or [x[1] for x in lst]!=[str(i) for i in range(1,13)]: errs.append(f'LIST order {lst}')
        print('ORDER',lst[:3])
        # a stored state from the previous build (11 Foundations lessons, ids by position): intro:3 done with its picks, intro:5 started
        old={"seen":{"intro:3":1,"intro:5":1},"tried":{"intro:3":[0,1]},"check":{"intro:3":1},"pred":{"intro:3:0":1},"why":{"intro:3:0":2},"start":False}
        pc=await b.new_page(viewport={'width':1440,'height':900}); pe=[]; pc.on('pageerror',lambda e:pe.append(str(e)))
        await pc.add_init_script("localStorage.setItem('nav-stack-lab.learn',%s)"%__import__('json').dumps(__import__('json').dumps(old)))
        await pc.goto(page_url('#lesson=intro:4')); await pc.wait_for_timeout(900)
        r=await pc.evaluate("""()=>{const A=window.__an; const st=[...document.querySelectorAll('.lgroup[data-sys="intro"] details.lesson')].map(d=>[d.querySelector('.ltitle').firstChild.textContent.replace(/\\u2019/g,"'"),d.querySelector('.ldot').dataset.st]);
          const o=document.querySelector('details.lesson[open]'); return {st, open:o&&o.querySelector('.ltitle').firstChild.textContent.replace(/\\u2019/g,"'"), pred:[...o.querySelectorAll('.pred-opt')].map(b=>b.getAttribute('aria-pressed')).join(),
            why:[...o.querySelectorAll('.why-opt')].map(b=>b.getAttribute('aria-pressed')).join(), legacy:A.LEARN.done['intro:3']===1&&A.LEARN.v===2&&A.LEARN.pre['intro:3:0']===true&&!A.LEARN.pre['intro:3:1'],tip:o.querySelector('summary').title}}""")
        want={t:'none' for t in OLD+['Find your way around']}; want[OLD[3]]='done'; want[OLD[5]]='part'
        got={t:s_ for t,s_ in r['st']}
        if got!=want: errs.append(f'STORED states {got}')
        if r['open']!=OLD[3] or r['pred'].split(',')[:3]!=['false','true','false'] or r['why'].split(',')[:3]!=['false','false','true'] or not r['legacy']: errs.append(f'STORED open lesson {r}')
        if pe: errs.append(f'STORED errors {pe[:1]}')
        print('STORED',r['open'],'pred',r['pred'],'why',r['why'],'legacy done',r['legacy'],r['tip']); await pc.close()
        # the lessons' own cross-links: each lsref whose text is a lesson's title points at that lesson (nothing moved)
        ls=await pg.evaluate("""()=>{const A=window.__an,all={};for(const G of A.LESSON_GROUPS())G.items.forEach((L,i)=>{all[L.t.replace(/<[^>]+>/g,'')]=G.id+':'+(i+1)});
          const bad=[];let n=0;for(const G of A.LESSON_GROUPS())for(const L of G.items){const d=document.createElement('div');d.innerHTML=L.b;
            d.querySelectorAll('a.lsref').forEach(a=>{n++;const m=/#lesson=(\\w+:\\d+)/.exec(a.getAttribute('href'));const t=a.textContent.trim();if(all[t]&&all[t]!==m[1])bad.push(t+' '+m[1]+' vs '+all[t]);if(!m||!all[t]&&!Object.values(all).includes(m[1]))bad.push('dead '+a.getAttribute('href'));});}
          return {n,bad};}""")
        print('LSREF',ls['n'],'links'); errs+=['LSREF '+x for x in ls['bad']]
        # s18 r3, r6: the tour's steps and their areas, the labels it names, its length, the first pass and Start here
        tr=await pg.evaluate("""()=>{const A=window.__an,L=A.LESSON_GROUPS()[0].items[11];return {tour9:L.tries[8]&&L.tries[8][1].tour===true&&Object.keys(L.tries[8][1]).length===1,first:!!L.first,tries:L.tries.map(t=>[t[0],t[1].show,!!t[1].sim,!!(t[2]&&(t[2].predict||t[2].why)),!!(t[2]&&t[2].about)]),check:!!L.check,q:(L.q||[]).length,level:L.level,
          min:document.querySelector('details.lesson[data-l="intro:11"] .lmin').textContent,path:[...document.querySelectorAll('ol.path li a')].map(a=>a.textContent).slice(0,3)}}""")
        areas=[t[1] for t in tr['tries']]
        # the eight Show me Tries, then the ninth, "Take the tour" (cfg {"tour": true}; think-first s21 r4)
        if areas!=['map','transport','status','plots','tabs','modes','learn','layers',None] or [t[2] for t in tr['tries']]!=[False]*7+[True,False] or any(t[3] or not t[4] for t in tr['tries']) or tr['tries'][8][0]!='Take the tour' or not tr['tour9']: errs.append(f'TOUR steps {tr["tries"]}')
        if not tr['first'] or tr['check'] or tr['q']<2 or tr['level']!=1: errs.append(f'TOUR shape {tr}')
        # s18 r3: each Show me step's text (its About, which the label repeats) is one to three sentences
        ab=await pg.evaluate("window.__an.LESSON_GROUPS()[0].items[11].tries.map(t=>(t[2].about||'').replace(/<[^>]+>/g,'').split(/(?<=[A-Za-z0-9\\u201d\\u2019)])[.!?](?:\\s|$)/).filter(x=>x.trim()).length)")
        if not all(1<=n<=3 for n in ab): errs.append(f'TOUR sentences per step {ab}')
        mins=int(tr['min'].split()[0])
        if not 3<=mins<=4: errs.append(f'TOUR minutes {tr["min"]}')
        print('TOUR',tr['tries'][0],tr['min'],tr['path'])
        # every label the lesson names exists in the page (Basic): by visible text, aria-label or title
        lab=await pg.evaluate("""()=>{const L=window.__an.LESSON_GROUPS()[0].items[11],d=document.createElement('div');d.innerHTML=L.tries.map(t=>t[2].about).join(' ')+L.b;
          const names=[...new Set([...d.querySelectorAll('i')].map(i=>i.textContent.trim()))];
          const have=new Set();document.querySelectorAll('button,select,summary,a,h2,h3').forEach(e=>{[e.textContent,e.getAttribute('aria-label'),e.title].forEach(v=>{if(v)have.add(v.replace(/\\s+/g,' ').trim().replace(/^\\d+/,'').replace(/\\u2019/g,"'"))})});
          const live=document.body.textContent.replace(/\\s+/g,' ');
          const miss=names.filter(n=>{const k=n.replace(/\\u2019/g,"'");return !([...have].some(h=>h===k||h.startsWith(k+' ')||h.startsWith(k+':')||h.endsWith(' '+k)||h.includes(k))||live.includes(k))});
          return {names,miss,lvl:window.__nav.level()}}""")
        print('LABELS',len(lab['names']),'named, missing',lab['miss'],'level',lab['lvl'])
        errs+=['LABEL missing '+x for x in lab['miss']]
        if lab['lvl']!='basic': errs.append('LABELS not checked in Basic')
        pc=await b.new_page(viewport={'width':1440,'height':900}); await pc.goto(page_url('#learn')); await pc.wait_for_timeout(700)
        sh=await pc.evaluate("document.querySelector('#starthere').textContent.replace(/\\s+/g,' ')"); await pc.close()
        if 'Each takes a few minutes' not in sh or 'Twelve lessons: a short tour of the screen, then eleven' not in sh or 'Start with lesson 1' not in sh: errs.append('START HERE text')
        # Looks (think-first s22 r28): a known area, a label of the right shape that names no result, a plots Look names the plot's
        # channel, at least eight lessons with one, no label shared within a lesson, a Look never in cfg or beside "show"
        lk=await pg.evaluate("""()=>{const out=[];window.__an.LESSON_GROUPS().forEach(G=>G.items.forEach((L,i)=>L.tries.forEach((t,j)=>{const x=t[2]||{};
          if(x.look)out.push({g:G.id,i,j,title:L.t,look:x.look,plot:t[1].plot,show:t[1].show,cfgLook:'look' in t[1],hasX:Object.keys(x).length>1})})));return out}""")
        AREAS={'map','transport','status','plots','tabs','modes','learn','layers','log','metrics','health','settings'}
        BAN=set('rise rises grow grows fall falls drop drops flat zero stay stays never always wider narrower larger smaller more fewer faster slower'.split())
        CH={'pos':'Position error','cte':'Cross-track','turn':'Steering','st':'ST graph'}
        import re
        seen={}; lessons=set()
        for x in lk:
            at=f"{x['g']}:{x['i']+1} Try {x['j']+1}"; lb=x['look']['label']; lessons.add((x['g'],x['i']))
            if x['look']['area'] not in AREAS: errs.append(f'LOOK area {at} {x["look"]["area"]}')
            if x['cfgLook'] or x['show'] is not None or not x['hasX']: errs.append(f'LOOK shape {at}')
            if not lb.startswith('Watch') or len(lb)>100 or len(lb.split())>14 or re.search(r'[\d<>$\\\n]',lb): errs.append(f'LOOK label form {at}: {lb}')
            bad_=[w for w in re.findall(r'[a-z]+',lb.lower()) if w in BAN]
            if bad_: errs.append(f'LOOK label words {at}: {bad_}')
            if x['look']['area']=='plots' and (x['plot'] not in CH or CH[x['plot']] not in lb): errs.append(f'LOOK plot {at}: plot {x["plot"]!r}, label {lb!r}')
            if seen.setdefault((x['g'],x['i'],lb),at)!=at: errs.append(f'LOOK label shared in one lesson {at}')
            if x['g']=='intro' and x['i'] in (10,11): errs.append(f'LOOK on lesson 11 or the tour {at}')
        if len(lessons)<8: errs.append(f'LOOK in {len(lessons)} lessons, want 8 or more')
        print('LOOKS',len(lk),'in',len(lessons),'lessons:',[f"{x['g']}:{x['i']+1}.{x['j']+1} {x['look']['area']}" for x in lk])
        # s2 r1-r4 on every Predict (the lesson bodies are all in the DOM): a pick before the run marks nothing, leaves "What you
        # will see" closed, says "Picked:", undims the button, can be changed (the last is stored, LEARN.pre set)
        pk=await pg.evaluate("""()=>{const bad=[];let n=0;
          document.querySelectorAll('#learnview .predict').forEach(div=>{n++;const pk=div.dataset.pk,o=[...div.querySelectorAll('.pred-opt')],see=div.nextElementSibling,b=div.querySelector('button[data-try]');
            if(!see||see.tagName!=='DETAILS'||see.open||!see.hidden||see.getBoundingClientRect().height>0)bad.push('see shown before '+pk);
            o[o.length-1].click();o[0].click();
            const k=pk.split(':'),pr=window.__an.LESSON_GROUPS().find(g=>g.id===k[0]).items[+k[1]].tries[+k[2]][2].predict;
            if(o.some(x=>x.classList.contains('ok')||x.classList.contains('no')))bad.push('mark before run '+pk);
            if(o.map(x=>x.getAttribute('aria-pressed')).join()!==o.map((_,i)=>String(i===0)).join())bad.push('pressed '+pk);
            if(see.open||!see.hidden)bad.push('see shown by a pick '+pk);
            if(!div.querySelector('.pred-res').textContent.startsWith('Picked: "'))bad.push('picked line '+pk+': '+div.querySelector('.pred-res').textContent.slice(0,30));
            if(b.classList.contains('nudge')||b.hasAttribute('aria-label')||b.hasAttribute('title'))bad.push('nudge kept '+pk);
            if(window.__an.LEARN.pred[pk]!==0||window.__an.LEARN.pre[pk]!==true)bad.push('stored '+pk);});
          return {n,bad};}""")
        print('PICK no mark',pk['n'],'predicts',pk['bad'][:3]); errs+=['PICK '+x for x in pk['bad']]
        if pk['n']<200: errs.append(f"PICK count {pk['n']}")
        # s3 r5-r7: pressing Run puts the verdict on the stored pick and opens "What you will see"; no pick: "ran without a pick"
        rv=await pg.evaluate("""async()=>{const bad=[];const A=window.__an;
          for(const G of A.LESSON_GROUPS()){const i=G.items.findIndex(L=>L.tries.some(t=>t[2]&&t[2].predict));if(i<0)continue;const j=G.items[i].tries.findIndex(t=>t[2]&&t[2].predict),pk=`${G.id}:${i}:${j}`,pr=G.items[i].tries[j][2].predict;
            let div=document.querySelector(`.predict[data-pk="${pk}"]`);const b=div.querySelector('button[data-try]');
            const right=pr.a, wrong=(pr.a+1)%pr.opts.length;
            div.querySelectorAll('.pred-opt')[wrong].click();
            b.click();await new Promise(r=>setTimeout(r,400));
            div=document.querySelector(`.predict[data-pk="${pk}"]`); // opening the lesson re-renders it
            const o=[...div.querySelectorAll('.pred-opt')],t=div.querySelector('.pred-res').textContent;
            if(!o[right].classList.contains('ok')||!o[wrong].classList.contains('no'))bad.push('marks '+pk);
            if(!t.startsWith('You predicted "')||!t.includes('The measurement says:')||t.includes('does not count'))bad.push('verdict '+pk+': '+t.slice(0,60));
            if(!div.nextElementSibling.open||div.nextElementSibling.hidden)bad.push('see closed or hidden after run '+pk);
            div.querySelectorAll('.pred-opt')[right].click();
            if(!div.querySelector('.pred-res').textContent.startsWith('You predicted right: ')||div.querySelector('.pred-res').textContent.includes('does not count')||!A.LEARN.pre[pk])bad.push('re-pick after run, first pick was before it '+pk+': '+div.querySelector('.pred-res').textContent.slice(-60));
          }
          return {bad};}""")
        print('RUN verdict',rv['bad'][:3]); errs+=['RUN '+x for x in rv['bad']]
        print('ERR',errs[:5])
        await b.close()
asyncio.run(main())
