// Where the planner keeps its data: this browser, or your own Firebase project when config.js has one.
{
  const KEY = 'planner-data-v1', subs = [];
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
  const merge = (a, b) => {
    const o = { ...a };
    for (const k in b) o[k] = b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) ? merge(o[k] || {}, b[k]) : b[k];
    return o;
  };
  const snap = c => {
    const all = read(), docs = Object.keys(all).filter(p => p.startsWith(c + '/')).map(p => ({ id: p.slice(c.length + 1), data: () => all[p] }));
    return { docs, size: docs.length, metadata: { fromCache: false } };
  };
  const tell = c => subs.filter(s => !c || s[0] === c).forEach(([n, f]) => f(snap(n)));
  const change = async (path, fn) => { const all = read(); fn(all); localStorage.setItem(KEY, JSON.stringify(all)); tell(path.split('/')[0]); };
  const local = {
    doc: p => ({ set: d => change(p, a => { a[p] = d; }), update: d => change(p, a => { a[p] = merge(a[p] || {}, d); }), delete: () => change(p, a => { delete a[p]; }) }),
    collection: c => ({ onSnapshot(f) { subs.push([c, f]); setTimeout(() => f(snap(c))); } }),
  };
  addEventListener('storage', e => { if (e.key === KEY) tell(); });

  const load = src => new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.append(s); });

  window.openStore = async (view, onProblem) => {
    if (!window.FIREBASE_CONFIG) return local;
    await load('firebase.js');
    const fb = window.firebaseStore(window.FIREBASE_CONFIG, onProblem);
    if (!await fb.user()) await new Promise(done => {
      view.innerHTML = '<h1>Planner</h1><form id="login" class="stackv" style="max-width:380px"><label>Email<input id="em" type="email" autocomplete="username" required></label><label>Password<input id="pw" type="password" autocomplete="current-password" required></label><p id="lerr" class="hot" role="alert"></p><div><button class="b k">Sign in</button></div></form>';
      const $ = i => document.getElementById(i);
      $('login').onsubmit = async e => {
        e.preventDefault(); $('lerr').textContent = '';
        try { await fb.signIn($('em').value, $('pw').value); view.innerHTML = '<p class="dim">Loading your planner…</p>'; done(); }
        catch (x) { $('lerr').textContent = /network/.test(x.code) ? 'No connection. Try again when you are online.' : /credential|password|user|email/.test(x.code) ? 'That email or password is not right.' : 'Sign-in failed (' + x.code + ').'; }
      };
    });
    return fb;
  };
}
