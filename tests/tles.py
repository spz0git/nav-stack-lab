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
            if(G.id==='intro'){tries++;if(!w)bad.push('no why '+i+':'+j);else{whys++;if(w.opts.length!==3||!(w.a>=0&&w.a<3)||new Set(w.opts.map(o=>o.t)).size!==3)bad.push('why shape '+i+':'+j);}}
            else if(w)other++;}));
          return {tries,whys,other,bad};}""")
        print('WHYS',wy); errs+=['WHYS '+x for x in wy['bad']]
        if wy['tries']!=23 or wy['whys']!=23: errs.append(f"WHYS count {wy['whys']} of {wy['tries']}, want 23 of 23")
        # the self-check: exact is right, within 5 % is close enough with the exact value shown, beyond is not; a count
        # (Tolerance 0) stays exact
        async def check(h,v):
            await pg.evaluate(f"location.hash='{h}'"); await pg.wait_for_timeout(300)
            g,k=h[7:].split(':'); d=pg.locator(f'#learnview .selfcheck[data-ck="{g}:{int(k)-1}"]'); await d.locator('input').fill(v); await d.locator('.sc-go').click()
            r=d.locator('.sc-res'); return (await r.get_attribute('class')).split()[-1], (await r.inner_text())[:40]
        # let the page settle first: the last control lesson's analysis and its debounced write of the setup link to the
        # hash (urlstate.js) can land after the lesson link below and switch the page back to Analyze
        for _ in range(200):
            if not await pg.evaluate('window.__an.AN.busy'): break
            await pg.wait_for_timeout(100)
        await pg.wait_for_timeout(600)
        sc={v:await check('lesson=saf:2',v) for v in ['27.6','28','26.5','30']}
        sc['count 595']=await check('lesson=loc:8','595')
        print('SELFCHECK',sc)
        want={'27.6':('ok','Right.'),'28':('ok','Close enough'),'26.5':('ok','Close enough'),'30':('no',''),'count 595':('no','')}
        errs+=[f'SELFCHECK {v}: {sc[v]}' for v,(k,t) in want.items() if sc[v][0]!=k or not sc[v][1].startswith(t)]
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
        print('ERR',errs[:5])
        await b.close()
asyncio.run(main())
