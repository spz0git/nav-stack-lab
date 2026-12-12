import asyncio, json, sys
from playwright.async_api import async_playwright
from _browser import launch, page_url
# Measures what the planning lessons' Try buttons show, headless: every Plan/Replan log line (planner, length,
# expansions or samples, time, cusps, waits), replan reasons, mission progress, collisions and contacts.
# With "why": true (think-first s4, the Foundations lessons' why blocks; put the seed in the cfg, tryGo keeps it) the run
# also reports, for the first plan and for every plan after it: how many of the straight legs start → goal 1 → goal 2 … cross
# a shelf (the robot's body, 0.3 m, would touch it), the A* search's closed cells that lie more than 1.5 m from the
# planned path (side aisles, as the search layer draws them) and as a share of the closed cells, each planned path's length,
# its closest approach to an obstacle (the centre's distance minus the 0.3 m body), its length inside the inflation band
# (the cost layer's tint) and the run's Wall clearance (minObs); and the mission's time and collisions at the end.
# A case: {name, lvl, set, secs, seeds:[…]} — with seeds, the level is reloaded per seed and only the first plan is reported.
RUN=r'''
async ({lvl, overrides, secs, seed, cfg, why:why_}) => {
  const N=window.__nav; if(seed!=null)N.setParam('seed',seed,false);
  if(cfg){await N.tryGo(cfg);document.querySelector('#run').click();}   // exactly what the lesson button does, then pause
  else{N.loadLevel(lvl);for(const [k,v] of Object.entries(overrides)) N.setParam(k,v,false);
    document.querySelector('#run').click(); document.querySelector('#run').click();}
  const S=N.S; let why=null;
  if(why_){
    const [W,H,GW,GH]=N.world,RES=W/GW,LV=N.LV,cell=(x,y)=>{const i=Math.floor(x/RES),j=Math.floor(y/RES);return i<0||j<0||i>=GW||j>=GH?-1:j*GW+i;};
    const clear=(x,y)=>{const k=cell(x,y);return k<0?0:LV.truthDist[k];};
    const f2=v=>+v.toFixed(2);
    const legs=[];let px=S.robot.x,py=S.robot.y;for(const w of N.WPS){let hit=false;const n=Math.ceil(Math.hypot(w.x-px,w.y-py)/0.05);for(let q=0;q<=n;q++){if(clear(px+(w.x-px)*q/n,py+(w.y-py)*q/n)<0.3){hit=true;break;}}legs.push(hit);px=w.x;py=w.y;}
    const stat=()=>{const T=S.track;if(!T)return null;let L=0,mn=Infinity,band=0;for(let i=1;i<T.pts.length;i++){const a=T.pts[i-1],b=T.pts[i],d=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.max(1,Math.ceil(d/0.1));
        for(let q=0;q<n;q++){const x=a[0]+(b[0]-a[0])*(q+0.5)/n,y=a[1]+(b[1]-a[1])*(q+0.5)/n,c=cell(x,y);mn=Math.min(mn,clear(x,y)-0.3);if(c>=0&&S.cm&&S.cm.pen[c]>0)band+=d/n;}L+=d;}
      return {len:f2(L),minClr:f2(mn),inBand:f2(band)};};
    const sideOf=()=>{let side=null;
    if(S.search&&S.search.closed&&S.track){const cl=S.search.closed,list=[];if(cl.length===GW*GH){for(let k=0;k<cl.length;k++)if(cl[k])list.push(k);}else for(const k of cl)list.push(k);
      const P=[];for(const a of S.track.pts)P.push(a);let off=0;for(const k of list){const x=((k%GW)+0.5)*RES,y=(((k/GW)|0)+0.5)*RES;let d=1e9;for(let i=1;i<P.length;i++){const a=P[i-1],b=P[i],dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy||1)));d=Math.min(d,Math.hypot(x-a[0]-t*dx,y-a[1]-t*dy));}if(d>1.5)off++;}
      side={closed:list.length,off15:off,offShare:list.length?f2(off/list.length):null};}
    return side;};
    let side=sideOf();
    why={legsBlocked:legs,legsBlockedN:legs.filter(x=>x).length,first:stat(),paths:[]};
    let last=S.track;if(last){why.first.side=side;why.paths.push(why.first);}
    const n=Math.round(secs/0.05);for(let i=0;i<n;i++){await N.advance(1);if(S.track&&S.track!==last){last=S.track;const q=stat();if(q&&(!why.paths.length||why.paths[why.paths.length-1].len!==q.len)){q.side=sideOf();why.paths.push(q);}}if(S.fsm.state==='DONE')break;}
    why.minObs=isFinite(S.safe.minObs)?f2(S.safe.minObs):null;
  }
  else if(secs>0)await N.advance(Math.round(secs/0.05));
  const plans=S.log.filter(l=>/^(Plan|Replan)/.test(l.msg)).map(l=>l.t.toFixed(1)+' '+l.msg).reverse();
  const reasons={};for(const l of S.log){const m=/^Replan \(([^)]+)\)/.exec(l.msg);if(m)reasons[m[1]]=(reasons[m[1]]||0)+1;}
  const other=S.log.filter(l=>/no path|Skipping|Cusp|Contact|yield|Reached|complete|Explor|Frontier/i.test(l.msg)).map(l=>l.t.toFixed(1)+' '+l.msg).reverse();
  return{t:+S.t.toFixed(1),state:S.fsm.state,done:N.WPS.filter(w=>w.done&&!w.skipped).length,skip:N.WPS.filter(w=>w.skipped).length,coll:S.coll,ped:S.collPed,
    minPed:isFinite(S.minPed)?+S.minPed.toFixed(2):null,dist:+S.dist.toFixed(1),plans,reasons,other,why,stats:S.planStats, tot:S.planTot, vo:S.voN||0, voStops:S.voStops||0};
}'''
async def main():
    a=sys.argv[1]; cases=json.load(open(a[1:])) if a.startswith('@') else json.loads(a)  # a JSON list, or @file holding one
    async with async_playwright() as p:
        b=await launch(p)
        pg=await b.new_page(viewport={'width':1280,'height':900})
        errs=[]
        pg.on('pageerror', lambda e: errs.append('PAGEERR '+str(e)))
        await pg.goto(page_url())
        await pg.wait_for_timeout(800)
        for c in cases:
            seeds=c.get('seeds') or [None]
            for sd in seeds:
                r=await pg.evaluate(RUN,{'lvl':c.get('lvl'),'overrides':c.get('set',{}),'secs':c.get('secs',0),'seed':sd,'cfg':c.get('cfg'),'why':bool(c.get('why'))})
                if len(seeds)>1:
                    print('==',c.get('name',''),'seed',sd,[l for l in r['plans'] if 'RRT' in l][:1])
                else:
                    print('==',c.get('name',''),c.get('cfg') or ('L%d'%(c['lvl']+1),c.get('set',{})),{k:r[k] for k in ['t','state','done','skip','coll','ped','minPed','dist','vo','voStops']},'replans',r['reasons'],'plans',r['tot'] and {k:(round(v) if k!='n' else v) for k,v in r['tot'].items()})
                    if r['why']: print('    why:',json.dumps(r['why']))
                    for l in r['plans']: print('   ',l)
                    for l in r['other'][:14]: print('      ',l)
        print('ERRORS:',errs[:5])
        await b.close()
asyncio.run(main())
