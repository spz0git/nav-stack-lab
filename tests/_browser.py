# Shared by every test: where the built page is and how to launch the browser, so the scripts run from any directory
# and on any machine with Playwright installed.
#   NAV_LAB_CHROMIUM=/path/to/chrome   use that binary instead of Playwright's own Chromium (`playwright install chromium`)
#   NAV_LAB_PAGE=/path/to/page.html    test another build than ../dist/nav-stack-lab.html
#   NAV_LAB_SHOTS=/path/to/dir         screenshots for a failure report: each page at its first page error and when the
#                                      test closes it (CI uploads the folder when a run fails; run_all.py keeps only
#                                      the failing tests' shots)
import os, sys, threading, functools, http.server
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
PAGE=os.path.abspath(os.environ.get('NAV_LAB_PAGE') or os.path.join(ROOT,'dist','nav-stack-lab.html'))
# The page is served over http from 127.0.0.1 (a port the system picks; the folder it is in only), not opened as a file:
# URL. Chromium does not keep one localStorage for file: pages: in one context a load or a reload has come up with
# another, empty store, so the reload forgot what the page had stored (the level, the first-run hint, the 3D view) in
# about half the reloads of a loaded machine and in the nightly of 2026-12-15. An http origin has one store, as the
# published page's https origin does. The page itself still makes no request: the server sends it and nothing else.
class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
_SERVER=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(_Quiet,directory=os.path.dirname(PAGE)))
_SERVER.daemon_threads=True
threading.Thread(target=_SERVER.serve_forever,daemon=True).start()
PAGE_URL=f'http://127.0.0.1:{_SERVER.server_address[1]}/{os.path.basename(PAGE)}'
def page_url(hash=''):
    """The page's URL on the local server, with an optional '#…' fragment."""
    return PAGE_URL+hash
# The tour on open (think-first s20): every page the scripts open starts with its choice stored as seen, so it does not start;
# launch(p, tour=True) leaves the storage as it is, empty, for the one test of the tour.
TOUR_SEEN="try{if(localStorage.getItem('nav-stack-lab.tour')===null)localStorage.setItem('nav-stack-lab.tour','off')}catch(e){}"
async def launch(p,tour=False,**kw):
    """p.chromium.launch(...) with the NAV_LAB_CHROMIUM override; kw is passed through (headless, args, …). The pages it opens
    have the tour marked seen unless tour=True."""
    exe=os.environ.get('NAV_LAB_CHROMIUM')
    if exe: kw['executable_path']=exe
    b=await p.chromium.launch(**kw)
    if not tour: _tour_seen(b)
    if os.environ.get('NAV_LAB_SHOTS'): _shoot_pages(b,os.environ['NAV_LAB_SHOTS'])
    return b
def _shoot_pages(b,out):
    """Wraps b so that every page it opens is photographed into out at its first page error and before it closes."""
    os.makedirs(out,exist_ok=True)
    name=os.path.splitext(os.path.basename(sys.argv[0]))[0] or 'test'; n=[0]; pages=[]
    async def shot(pg,why):
        n[0]+=1
        try: await pg.screenshot(path=os.path.join(out,f'{name}-{n[0]:02d}-{why}.png'))
        except Exception: pass  # a crashed or closing page: no picture, never a second failure
    def track(pg):
        pages.append(pg); seen=[False]; close=pg.close
        async def on_error(e):
            if not seen[0]: seen[0]=True; await shot(pg,'pageerror')
        async def close_with_shot(*a,**k):
            if not pg.is_closed(): await shot(pg,'end')
            return await close(*a,**k)
        pg.on('pageerror',on_error); pg.close=close_with_shot
    new_page,new_context,close=b.new_page,b.new_context,b.close
    async def new_page_(*a,**k):
        pg=await new_page(*a,**k); track(pg); return pg
    async def new_context_(*a,**k):
        c=await new_context(*a,**k); c.on('page',track); return c
    async def close_(*a,**k):
        for pg in pages:
            if not pg.is_closed(): await shot(pg,'end')
        return await close(*a,**k)
    b.new_page,b.new_context,b.close=new_page_,new_context_,close_
def _tour_seen(b):
    """Wraps b so that every page and context it opens runs TOUR_SEEN before the page's own scripts."""
    new_page,new_context=b.new_page,b.new_context
    async def new_page_(*a,**k):
        pg=await new_page(*a,**k); await pg.add_init_script(TOUR_SEEN); return pg
    async def new_context_(*a,**k):
        c=await new_context(*a,**k); await c.add_init_script(TOUR_SEEN); return c
    b.new_page,b.new_context=new_page_,new_context_
