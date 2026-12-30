"""Drives the real page in headless Firefox. Needs python3, firefox and geckodriver, nothing else.

    with App(now='2027-01-06T13:00', docs=seed()) as a:
        a.tab('projects'); a.click('#np'); a.set('#f-name', 'X'); a.save()
        assert a.docs()['projects/...']

Every App has its own server, browser profile and frozen-start clock. Nothing touches real data or the network.
sync=True swaps in a fake Firebase (sign in with a@b.c / secret), which keeps data in window.__cloud.
"""
import base64, functools, http.server, json, os, socket, subprocess, tempfile, threading, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = 'planner-data-v1'
FAKE = r"""
window.firebaseStore=(cfg,bad)=>{const K='fake-cloud',U='fake-user',rd=()=>JSON.parse(localStorage[K]||'{}'),subs=[];
const mg=(a,b)=>{const o={...a};for(const k in b)o[k]=b[k]&&typeof b[k]==='object'&&!Array.isArray(b[k])?mg(o[k]||{},b[k]):b[k];return o};
const snap=c=>{const a=rd(),docs=Object.keys(a).filter(p=>p.startsWith(c+'/')).map(p=>({id:p.slice(c.length+1),data:()=>a[p]}));return{docs,size:docs.length,metadata:{fromCache:false}}};
const tell=()=>subs.forEach(([c,f])=>setTimeout(()=>f(snap(c)),15));
const ch=fn=>{const a=rd();fn(a);localStorage[K]=JSON.stringify(a);tell();return Promise.resolve()};
addEventListener('storage',e=>e.key===K&&tell());
return{user:async()=>localStorage[U]?{uid:'u'}:null,signIn:async(e,p)=>{if(e!=='a@b.c'||p!=='secret')throw{code:'auth/invalid-credential'};localStorage[U]=1},signOut:async()=>{delete localStorage[U]},
doc:p=>({set:d=>ch(a=>{a[p]=mg(a[p]||{},d)}),update:d=>ch(a=>{a[p]=mg(a[p]||{},d)}),delete:()=>ch(a=>{delete a[p]})}),
collection:c=>({onSnapshot(f){subs.push([c,f]);setTimeout(()=>f(snap(c)),30)}})}};
"""


def seed(**extra):
    """A small made-up plan. Week of Mon 4 Jan 2027. Pass e.g. **{'tasks/t9': {...}} to add documents."""
    b = lambda day, s, e, kind, title, project='', **k: dict(day=day, s=int(s * 60), e=int(e * 60), kind=kind, title=title, project=project, **k)
    d = {
        'settings/main': {'semStart': '2027-01-04', 'track': '2027-01-04'},
        'settings/week': {'blocks': {
            'mon-c': b(0, 14, 15.5, 'class', 'AE1 lecture', course='AE1'), 'wed-c': b(2, 14, 15.5, 'class', 'AE1 lecture', course='AE1'),
            'tue-c': b(1, 10, 11, 'class', 'CS2 lecture', course='CS2'), 'tue-s': b(1, 21, 24, 'study', 'Study: classes', 'study'),
            'mon-a': b(0, 9, 11, 'project', 'Alpha', 'alpha'), 'thu-a': b(3, 9, 11, 'project', 'Alpha: build', 'alpha'),
            'fri-b': b(4, 16, 17, 'project', 'Beta', 'beta'), 'wed-l': b(2, 12.5, 13.5, 'break', 'Lunch')}},
        'projects/alpha': {'name': 'Alpha', 'area': 'Work', 'people': ['Me', 'Ravi'], 'outcome': 'Ship it', 'order': 1},
        'projects/beta': {'name': 'Beta', 'area': 'Work', 'people': [], 'outcome': '', 'order': 2},
        'projects/gamma': {'name': 'Gamma', 'area': 'Home', 'people': [], 'outcome': '', 'order': 3},
        'tasks/t1': {'title': 'First', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '2027-01-08', 'created': '2027-01-01', 'note': ''},
        'tasks/t2': {'title': 'Second', 'project': 'beta', 'person': 'Ravi', 'status': 'blocked', 'due': '', 'created': '2027-01-01', 'note': ''},
        'goals/g1': {'title': 'Alpha works', 'project': 'alpha', 'by': '2027-01-31', 'done': False, 'draft': False},
    }
    d.update(extra)
    return d


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class App:
    def __init__(self, now='2027-01-06T13:00', docs=None, sync=False, size=(1200, 1000)):
        self.now, self.start_docs, self.sync, self.size = now, docs, sync, size

    def __enter__(self):
        app = self

        class H(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a): pass

            def do_GET(self):
                p = self.path.split('?')[0]
                body = None
                if p in ('/', '/index.html'):
                    shim = "<script>{const R=Date,off=new R(%s)-new R();window.Date=class extends R{constructor(...a){a.length?super(...a):super(R.now()+off)}static now(){return R.now()+off}};window.__err=[];addEventListener('error',e=>__err.push(e.message));addEventListener('unhandledrejection',e=>__err.push('rejection: '+(e.reason?.message||e.reason)))}</script>" % json.dumps(app.now)
                    html = open(os.path.join(ROOT, 'index.html'), encoding='utf8').read()
                    body = html.replace('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&display=swap">', '').replace('<script src="config.js">', shim + '<script src="config.js">'), 'text/html; charset=utf-8'
                elif p == '/config.js':
                    body = 'window.FIREBASE_CONFIG=%s;' % ('{}' if app.sync else 'null'), 'text/javascript'
                elif p == '/firebase.js':
                    body = FAKE, 'text/javascript'
                elif p == '/sw.js':
                    return self.send_error(404)
                if body is None:
                    return super().do_GET()
                raw = body[0].encode()
                self.send_response(200); self.send_header('Content-Type', body[1]); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)

        self.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = 'http://127.0.0.1:%d/' % self.srv.server_port
        port = free_port()
        self.drv = subprocess.Popen(['geckodriver', '--port', str(port), '--marionette-port', str(free_port()), '--websocket-port', str(free_port())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.base = 'http://127.0.0.1:%d' % port
        try:
            for _ in range(60):
                try: urllib.request.urlopen(self.base + '/status', timeout=2); break
                except OSError: time.sleep(.1)
            self.sess = ''
            s = self.wd('POST', '/session', {'capabilities': {'alwaysMatch': {'moz:firefoxOptions': {'args': ['-headless'], 'prefs': {'dom.w3c_touch_events.enabled': 1}}}}})
            self.sess = '/session/' + s['sessionId']
            self.resize(*self.size)
            self.load()
            if self.start_docs is not None:
                self.js('localStorage[a[0]]=JSON.stringify(a[1])', 'fake-cloud' if self.sync else KEY, self.start_docs)
                self.load()
        except BaseException:
            self.__exit__(); raise
        return self

    def __exit__(self, *a):
        try:
            if getattr(self, 'sess', ''): self.wd('DELETE', '')
        except Exception: pass
        self.drv.terminate(); self.drv.wait(10); self.srv.shutdown()

    def wd(self, method, path, body=None):
        q = urllib.request.Request(self.base + self.sess + path, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        try: return json.load(urllib.request.urlopen(q, timeout=60))['value']
        except urllib.error.HTTPError as e: raise AssertionError(e.read().decode()[:500])

    # page
    def js(self, code, *args):
        """Runs an async function body. Arguments are in the array `a`. `$`-free: use document/view/sheet."""
        r = self.wd('POST', '/execute/async', {'script': 'const a=[...arguments],cb=a.pop();(async()=>{' + code + '})().then(v=>cb({v}),e=>cb({e:String(e&&e.stack||e)}))', 'args': list(args)})
        if 'e' in r: raise AssertionError('page error: ' + r['e'])
        return r.get('v')

    def wait(self, s=.25): time.sleep(s)
    def load(self, tab=''): self.wd('POST', '/url', {'url': 'about:blank'}); self.wd('POST', '/url', {'url': self.url + ('#' + tab if tab else '')}); self.wait(.5)
    def resize(self, w, h): self.wd('POST', '/window/rect', {'width': w, 'height': h})
    def tab(self, name): self.js("location.hash=a[0]", name); self.wait()

    def click(self, sel, text=None):
        """Clicks the first element that matches the selector (and contains the text)."""
        ok = self.js("const e=[...document.querySelectorAll(a[0])].find(x=>a[1]==null||x.textContent.includes(a[1]));if(!e)return false;if(e.disabled)return 'disabled';e.click();return true", sel, text)
        if ok is not True: raise AssertionError('cannot click %s %r: %s' % (sel, text, ok))
        self.wait()

    def set(self, sel, val):
        """Sets a field the way typing does (input, then change)."""
        ok = self.js("const e=document.querySelector(a[0]);if(!e)return false;e.focus();if(e.type==='checkbox')e.checked=a[1];else e.value=a[1];if(e.tagName==='SELECT'&&e.value!==String(a[1]))return 'no such option';e.dispatchEvent(new Event('input',{bubbles:true}));if(e.isConnected)e.dispatchEvent(new Event('change',{bubbles:true}));return true", sel, val)
        if ok is not True: raise AssertionError('cannot set %s: %s' % (sel, ok))
        self.wait(.12)

    def save(self):
        """Presses the main button of the open form. Returns None if it closed, or the error text."""
        self.click('#sheet form .b.k'); self.wait(.15)
        return self.js("const d=document.getElementById('sheet');if(!d.open)return null;const e=document.getElementById('ferr');return e&&!e.hidden&&e.textContent||[...d.querySelectorAll(':invalid')].map(x=>'invalid '+(x.name||x.id)).join()||'still open'")

    def close(self): self.js("document.getElementById('sheet').close()"); self.wait(.1)
    def undo(self): self.click('#toast button')
    def text(self, sel): return self.js("return [...document.querySelectorAll(a[0])].map(x=>x.innerText.replace(/\\s*\\n\\s*/g,' | ').trim())", sel)
    def value(self, sel): return self.js("const e=document.querySelector(a[0]);return e?(e.type==='checkbox'?e.checked:e.value):null", sel)
    def toast(self): return self.js("const t=document.getElementById('toast');return t.hidden?'':t.querySelector('span').textContent")
    def docs(self): return self.js("return JSON.parse(localStorage[a[0]]||'{}')", 'fake-cloud' if self.sync else KEY)
    def errors(self): return self.js('return window.__err')
    def shot(self, path): open(path, 'wb').write(base64.b64decode(self.wd('GET', '/screenshot')))

    def restore(self, obj):
        """Feeds a file to Restore backup. obj is a dict or raw text."""
        self.js("const d=new DataTransfer();d.items.add(new File([a[0]],'x.json'));const f=document.getElementById('rf');f.files=d.files;f.dispatchEvent(new Event('change'))", obj if isinstance(obj, str) else json.dumps(obj)); self.wait(.8)
