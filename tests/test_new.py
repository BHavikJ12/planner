"""Timer, weekly review, backup reminder, search, checklists, Google Calendar. Run: python3 tests/test_new.py [part of a test name ...]"""
import os, sys, re, time, traceback
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import App, seed

DAY = 'days/2027-01-06'
OLD = {'settings/main': {'semStart': '2026-12-01', 'track': '2026-12-20'}}
MAP = {'settings/gcal': {'map': [{'k': 'area:Work', 'email': 'w@x.org'}, {'k': 'area:Home', 'email': 'h@x.org'}, {'k': 'own', 'email': 'h@x.org'}]}}


def eq(got, want, why): assert got == want, '%s: expected %r, got %r' % (why, want, got)
def clean(a): eq(a.errors(), [], 'errors on the page')
def later(a, minutes): a.js("const D=window.Date,n=D.now,x=a[0]*6e4;D.now=()=>n.call(D)+x", minutes)


# ---- timer
def test_timer_pause_resume_done_undo():
    with App(now='2027-01-06T14:10', docs=seed()) as a:
        a.click('#ts'); t = a.docs()['settings/timer']; eq((t['id'], t['d']), ('wed-c', '2027-01-06'), 'timer saved')
        assert 'AE1 lecture' in a.text('#tm')[0], a.text('#tm')
        eq(a.js("return !!document.getElementById('ts')"), False, 'no second start button')
        later(a, 30); a.click('#tm [data-t=pause]')
        assert abs(a.docs()[DAY]['time']['wed-c'] - 30) < .5, a.docs()[DAY]
        eq(a.js("return document.getElementById('tm').hidden"), True, 'bar hidden after pause')
        assert '0.5 h done' in a.text('.cols section h2')[0], a.text('.cols section h2')
        a.load(); a.click('#ts'); later(a, 30); a.click('#tm [data-t=done]')
        d = a.docs()[DAY]; assert d['done']['wed-c'] is True and abs(d['took']['wed-c'] - 1) < .03, d
        a.undo(); d = a.docs()[DAY]; eq(d['done']['wed-c'], False, 'undo unticks'); eq(a.docs()['settings/timer']['id'], 'wed-c', 'undo restarts the timer')
        clean(a)


def test_timer_survives_reload_and_switches():
    x = {DAY: {'extra': {'x1': {'s': 960, 'e': 1020, 'title': 'Other', 'kind': 'project', 'project': 'alpha'}}}}
    with App(now='2027-01-06T14:10', docs=seed(**x), sync=True) as a:
        a.set('#em', 'a@b.c'); a.set('#pw', 'secret'); a.click('#login .b.k'); a.wait()
        a.click('#ts'); a.load(); a.wait(); assert 'AE1' in a.text('#tm')[0], 'timer lost by a reload'
        later(a, 12); a.click('.day .link[data-id=x1]'); a.click('#sheet button', 'Start timer')
        eq(a.docs()['settings/timer']['id'], 'x1', 'second timer runs'); assert abs(a.docs()[DAY]['time']['wed-c'] - 12) < .5, 'first one is not saved'
        clean(a)


def test_forgotten_timer_can_be_corrected():
    with App(now='2027-01-06T14:10', docs=seed()) as a:
        a.click('#ts'); later(a, 400); a.click('#tm [data-t=done]')
        assert 'How long' in a.text('#sheet h2')[0]; a.set('#f-h', '1.25'); eq(a.save(), None, 'saves')
        d = a.docs()[DAY]; eq((d['took']['wed-c'], d['time']['wed-c']), (1.25, 75), 'corrected'); clean(a)


# ---- review and reminder
def test_review():
    with App(now='2027-01-10T18:00', docs=seed(**OLD)) as a:
        a.click('[data-a=review]'); eq(a.text('h1'), ['Weekly review'], 'opens')
        eq(len(a.text('.ms')), 4, 'missed work of this week, without classes')
        assert 'First' in a.text('#view')[0], 'late task shown'
        a.click('#la'); eq(len(a.text('.ms')), 0, 'all let go'); a.undo(); eq(len(a.text('.ms')), 4, 'undo')
        a.click('[data-a=mdone]'); eq(len(a.text('.ms')), 3, 'one done')
        a.set('#w-moved', 'A lot'); a.set('#n-p1', 'Ship'); a.wait(1)
        eq(a.docs()['weeks/2027-01-04']['moved'], 'A lot', 'this week'); eq(a.docs()['weeks/2027-01-11']['p1'], 'Ship', 'next week')
        a.click('#rp'); a.close(); a.tab('review'); a.click('#rd'); eq(a.text('[data-a=review]'), [], 'banner gone after finishing')
        assert a.docs()['weeks/2027-01-04']['reviewed'] == '2027-01-10'; clean(a)


def test_review_days():
    def at(now, want, wk):
        with App(now=now, docs=seed(**OLD)) as a:
            eq(len(a.text('.nt [data-a=review]')), want, 'banner ' + now); a.tab('review'); assert wk in a.text('#view')[0], (now, a.text('#view')[0][:80]); clean(a)
    at('2027-01-08T12:00', 0, 'Mon 28 Dec'); at('2027-01-09T12:00', 1, 'Mon 4 Jan'); at('2027-01-11T12:00', 1, 'Mon 4 Jan'); at('2027-01-12T12:00', 0, 'Mon 4 Jan')


def test_backup_reminder():
    m = lambda **k: {'settings/main': dict(OLD['settings/main'], **k)}
    def shown(k):
        with App(docs=seed(**m(**k))) as a: return len(a.text('.nt [data-a=backup]'))
    eq(shown({}), 1, 'never made'); eq(shown({'backup': '2026-12-23'}), 1, '14 days ago'); eq(shown({'backup': '2026-12-24'}), 0, '13 days ago')
    with App(docs=seed(**m())) as a:
        a.click('[data-a=later]'); eq(a.text('.nt'), [], 'later hides it'); eq(a.docs()['settings/main']['later'], '2027-01-08', 'for two days')
    with App(now='2027-01-06T14:10', docs=seed(**m())) as a:
        a.click('#ts')
        a.js("URL.createObjectURL=b=>{window.__b=b;return'blob:x'};HTMLAnchorElement.prototype.click=()=>{}"); a.click('[data-a=backup]')
        eq(a.docs()['settings/main']['backup'], '2027-01-06', 'date kept'); eq(a.text('.nt'), [], 'reminder gone')
        assert 'settings/timer' not in a.js('return JSON.parse(await __b.text())')['docs'], 'a running timer is in the backup'; clean(a)


# ---- search and checklists
def test_search():
    x = {'tasks/t3': {'title': 'Report', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '', 'note': '<b>bolt</b>', 'steps': [{'t': 'Order motors', 'd': False}]},
         'tables/tb': {'title': 'Parts', 'project': 'alpha', 'cols': [{'k': 'c0', 'n': 'Item'}, {'k': 'c1', 'n': 'Use'}], 'rows': {'r0': {'o': 0, 'st': 'todo', 'c': {'c0': 'Gearbox', 'c1': 'Drive'}}}}}
    with App(docs=seed(**x)) as a:
        a.js("document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'/',bubbles:true}))"); a.wait()
        eq(a.js("return location.hash+document.activeElement.id"), '#searchq', '/ opens search')
        def q(s): a.set('#q', s); return a.text('#hits .pj')
        assert 'Report' in q('MOTORS')[0]; assert '<b>bolt</b>' in q('bolt')[0]; assert len(q('ravi')) >= 2
        assert 'Nothing found' in (q('zzz') and '' or a.text('#hits')[0]); eq(q('alpha report')[0].split(' | ')[0], 'Report', 'all words, any field')
        q('gearbox'); a.click('#hits .pj'); a.wait(); eq(a.js("return document.getElementById('sheet').open"), True, 'row form opens'); a.close()
        a.tab('search'); eq(a.value('#q'), 'gearbox', 'search is kept'); q('thu'); q('alpha: build'); a.click('#hits .pj'); eq(a.text('h1'), ['Thu 7 Jan'], 'goes to the day')
        a.tab('search'); q('parts'); a.click('#hits [data-a=table]'); a.wait(); assert 'Gearbox' in a.text('#view')[0]; clean(a)


def test_checklist():
    with App(docs=seed()) as a:
        a.click('aside [data-a=task]', 'First'); a.click('[data-as]'); a.set('[data-i2="0"]', 'One')
        a.js("document.querySelector('[data-i2=\"0\"]').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}))"); a.set('[data-i2="1"]', 'Two <i>'); a.click('[data-as]')
        a.click('[data-i1="0"]'); eq(a.save(), None, 'saves')
        eq(a.docs()['tasks/t1']['steps'], [{'t': 'One', 'd': True}, {'t': 'Two <i>', 'd': False}], 'empty step dropped')
        assert '1 of 2 steps' in a.text('aside')[0], a.text('aside')
        a.click('aside [data-a=task]', 'First'); eq(a.value('[data-i2="1"]'), 'Two <i>', 'text kept'); a.click('[data-i3="0"]'); a.click('[data-i3="0"]'); a.save()
        eq(a.docs()['tasks/t1']['steps'], [], 'all removed'); assert 'steps' not in a.text('aside')[0]; clean(a)


# ---- holidays and academic dates
CAL = {'settings/main': {'semStart': '2027-01-04', 'semEnd': '2027-01-15', 'track': '2027-01-04'}, 'settings/cal': {
    'off': {'h': {'name': 'Kite day', 'from': '2027-01-13', 'to': '2027-01-13', 'what': 'class'}, 'r': {'name': 'Harvest', 'from': '2027-01-11', 'to': '2027-01-11', 'what': 'none'}},
    'dates': {'x': {'name': 'Endsems', 'from': '2027-01-18', 'to': '2027-01-23', 'kind': 'exam'}, 'd': {'name': 'Drop a course', 'from': '2027-01-06', 'to': '2027-01-12', 'kind': 'date'}}}}


def test_holidays_and_dates():
    kinds = "return [...document.querySelectorAll('.wk .c')].map(c=>['class','study','project'].filter(k=>c.querySelector('.'+k)).join())"
    with App(docs=seed(**CAL)) as a:
        eq(a.text('.ev'), ['Drop a course | until Tue 12 Jan', 'Harvest | Restricted holiday · Mon 11 Jan, in 5 days', 'Kite day | Holiday · Wed 13 Jan, in 7 days'], 'today: what is on, then the next two')
        a.tab('week'); eq(a.text('.ev'), ['Drop a course | Wed 6 Jan to Tue 12 Jan', 'Endsems | Exams · from Mon 18 Jan'], 'week 1')
        a.click('#nw'); eq(len(a.text('.ev')), 4, 'week 2'); eq([h.split(' | ')[2:] for h in a.text('.hd')][:3], [['RH'], [], ['Off']], 'day headings')
        eq(a.js(kinds)[:4], ['class,project', 'class,study', '', 'project'], 'a restricted holiday keeps classes, a holiday stops them')
        a.click('#nw'); eq(a.js(kinds)[:4], ['project', 'study', '', 'project'], 'exams after the last lecture: study goes on, no classes'); eq(a.text('.hd')[0].split(' | ')[2], 'Exam', 'heading')
        a.click('#nw'); eq(a.js(kinds)[:4], ['project', '', '', 'project'], 'after the exams'); a.click('#tw')
        a.click('.ev', 'Drop'); a.set('#f-name', 'Drop it'); a.set('#f-to', '2027-01-05'); assert 'after the first day' in a.save(); a.set('#f-to', ''); eq(a.save(), None, 'saves')
        d = a.docs()['settings/cal']['dates']['d']; eq((d['name'], d['to']), ('Drop it', '2027-01-06'), 'edited')
        a.click('.ev', 'Drop it'); a.click('#sheet button', 'Remove'); eq(len(a.text('.ev')), 1, 'removed'); a.undo(); eq(len(a.text('.ev')), 2, 'undo')
        a.click('#sm'); a.click('#sheet [data-ed=date]:not([data-id])'); a.set('#f-name', 'Results'); a.set('#f-from', '2027-01-07'); a.save(); a.close(); assert any('Results' in x for x in a.text('.ev'))
        a.tab('search'); a.set('#q', 'kite'); a.click('#hits .pj'); assert 'days off' in a.text('#sheet h2')[0]; clean(a)


def test_date_file_adds_and_keeps():
    with App(docs=seed(**{'settings/cal': {'exams': {'e': {'title': 'Quiz', 'date': '2027-01-08', 's': 600, 'e': 660}}}})) as a:
        f = {'format': 'planner-additions', 'docs': {'settings/cal': CAL['settings/cal'], 'settings/main': {'semEnd': '2027-01-15'}}}
        for _ in range(2): a.restore(f)
        c = a.docs()['settings/cal']; eq((len(c['off']), len(c['dates']), c['exams']['e']['title']), (2, 2, 'Quiz'), 'added once, exam kept')
        eq(a.docs()['settings/main']['track'], '2027-01-04', 'other settings kept')
        a.restore({'format': 'planner-additions', 'docs': {'settings/cal': {'dates': {'z': {'name': 5}}}}}); assert 'z' not in a.docs()['settings/cal']['dates'], 'broken date accepted'; clean(a)


# ---- Google Calendar
FAKE = r"""
window.GOOGLE_CLIENT_ID='cid';const G=window.G={me:'w@x.org',cals:{},n:0,calls:[],flaky:2,scope:'openid email https://www.googleapis.com/auth/calendar.app.created'};
window.google={accounts:{oauth2:{initTokenClient:o=>(G.opt=o,{requestAccessToken(){setTimeout(()=>o.callback({access_token:'tok',scope:G.scope}),5)}})}}};
const res=(s,j)=>new Response(j===undefined?null:JSON.stringify(j),{status:s});
window.fetch=async(u,o={})=>{u=new URL(u);const m=o.method,b=o.body&&JSON.parse(o.body);G.calls.push(m+' '+u.pathname);if(o.headers.Authorization!=='Bearer tok')return res(401,{});
if(u.pathname.endsWith('userinfo'))return res(200,{email:G.me});
if(m==='POST'&&G.flaky-->0)return res(403,{error:{message:'slow',errors:[{reason:'rateLimitExceeded'}]}});
const p=u.pathname.split('/calendars')[1].split('/').filter(Boolean).map(decodeURIComponent);
if(!p.length){const id='c'+(++G.n)+'@g';G.cals[id]={sum:b.summary,ev:{}};return res(200,{id})}
const c=G.cals[p[0]];if(!c)return res(404,{error:{message:'Not Found'}});
if(m==='GET'){const l=Object.values(c.ev).filter(e=>e.status!=='cancelled'),k=+u.searchParams.get('pageToken')||0;return res(200,{items:l.slice(k,k+20),...(l.length>k+20?{nextPageToken:String(k+20)}:{})})}
if(m==='POST'){if(!/^[a-v0-9]{5,1024}$/.test(b.id))return res(400,{error:{message:'bad id'}});if(c.ev[b.id])return res(409,{error:{message:'dup'}});c.ev[b.id]=b;return res(200,b)}
if(m==='PUT'){c.ev[p[2]]=b;return res(200,b)}if(m==='DELETE'){c.ev[p[2]].status='cancelled';return res(204)}};
"""


def sync(a, mail):
    if not a.js("return document.getElementById('sheet').open"): a.tab('week'); a.click('#gc')
    a.wait(.2); a.click('[data-sync="%s"]' % mail)
    for _ in range(60):
        s = a.js("return [...document.querySelectorAll('[data-s]')].find(x=>x.dataset.s===a[0]).textContent", mail)
        if not re.match('Waiting|Syncing', s): return s
        a.wait(.2)
    raise AssertionError('sync does not finish: ' + s)


def test_choose_accounts():
    with App(docs=seed()) as a:
        a.tab('week'); a.click('#gc'); a.click('[data-map]')
        labels = a.text('#sheet label'); assert any('Work' in x for x in labels) and any('meetings' in x for x in labels), labels
        a.set('#f-g0', 'W@x.org'); a.set('#f-g1', 'h@x.org'); eq(a.save(), 'still open', 'goes back to the list'); a.wait()
        eq([m['email'] for m in a.docs()['settings/gcal']['map']], ['w@x.org', 'h@x.org'], 'saved')
        eq(a.text('[data-sync]'), [], 'no sync button without a client ID'); eq(len(a.text('[data-ics]')), 2, 'files'); clean(a)


def test_each_meeting_has_its_own_account():
    b = {i: dict(day=3, s=s, e=s + 30, kind='meeting', title=n, meet=n, project='') for i, s, n in (('m1', 960, 'Team one'), ('m2', 1020, 'Team two'))}
    x = seed(**{'settings/gcal': {'map': [{'k': 'meet:Team one', 'email': 'w@x.org'}, {'k': 'meet:Team two', 'email': 'h@x.org'}]}})
    x['settings/week']['blocks'].update(b); x[DAY] = {'extra': {'x9': dict(s=1200, e=1230, kind='meeting', title='One-off')}}
    with App(docs=x) as a:
        a.js(FAKE); sync(a, 'w@x.org'); eq(a.js("return [...new Set(Object.values(G.cals['c1@g'].ev).map(e=>e.summary))]"), ['Team one'], 'first account')
        a.js("G.me='h@x.org'"); sync(a, 'h@x.org'); eq(a.js("return [...new Set(Object.values(G.cals['c2@g'].ev).map(e=>e.summary))]"), ['Team two'], 'second account')
        assert 'Not sent to Google: Work, Home' in a.text('#sheet')[0] and 'Other meetings' in a.text('#sheet')[0], a.text('#sheet'); clean(a)


def test_phone_message_does_not_cover_the_timer():
    with App(now='2027-01-06T14:10', docs=seed(), size=(500, 900)) as a:
        a.click('#ts'); a.click('#ck-wed-c'); a.click('#ck-wed-c')
        a.click('.day .link[data-id="wed-l"]'); a.click('#sheet button', 'Skip ')
        eq(a.js("const t=document.getElementById('toast').getBoundingClientRect(),m=document.getElementById('tm').getBoundingClientRect();return [t.height>0,t.bottom<=m.top,m.bottom<=document.querySelector('nav').getBoundingClientRect().top+1]"), [True, True, True], 'message above timer above menu'); clean(a)


def test_research_is_separate_from_classes():
    x = seed(**{'settings/gcal': {'map': [{'k': 'own', 'email': 'w@x.org'}, {'k': 'res', 'email': 'h@x.org'}]}, 'settings/cal': {'exams': {'e1': {'title': 'Midsem', 'date': '2027-01-14', 's': 600, 'e': 720}}}})
    x['settings/week']['blocks']['r'] = dict(day=2, s=1260, e=1320, kind='business', title='Reading', project='business')
    x['tasks/t8'] = {'title': 'Paper', 'project': 'business', 'person': 'Me', 'status': 'todo', 'due': '2027-01-09', 'note': ''}
    with App(docs=x) as a:
        a.js(FAKE); sync(a, 'w@x.org'); eq(a.js("return [...new Set(Object.values(G.cals['c1@g'].ev).map(e=>e.summary))].sort()"), ['AE1 lecture', 'CS2 lecture', 'Midsem', 'Study: classes'], 'classes, study, exams')
        a.js("G.me='h@x.org'"); sync(a, 'h@x.org'); eq(a.js("return [...new Set(Object.values(G.cals['c2@g'].ev).map(e=>e.summary))].sort()"), ['Due: Paper', 'Reading'], 'research'); clean(a)


def test_sync_splits_updates_and_removes():
    with App(docs=seed(**MAP)) as a:
        a.js(FAKE); s = sync(a, 'w@x.org'); assert re.match(r'Synced: \d+ added, 0 changed, 0 removed', s), s
        ev = a.js("return Object.values(G.cals['c1@g'].ev)"); t = {e['summary'] for e in ev}
        eq(t, {'Alpha', 'Alpha: build', 'Beta', 'Due: First', 'Due: Alpha works'}, 'only work events, not a task of someone else')
        e = next(e for e in ev if e['summary'] == 'Alpha: build'); eq(e['start']['dateTime'], '2027-01-07T09:00:00', 'start')
        e = next(e for e in ev if e['summary'] == 'Due: First'); eq((e['start'], e['end']), ({'date': '2027-01-08'}, {'date': '2027-01-09'}), 'deadline is a whole day')
        assert re.match('Synced: 0 added, 0 changed, 0 removed', sync(a, 'w@x.org')), 'second sync changes something'
        a.js("G.me='h@x.org'"); sync(a, 'h@x.org'); ev = a.js("return Object.values(G.cals['c2@g'].ev)")
        eq({e['summary'] for e in ev}, {'AE1 lecture', 'CS2 lecture', 'Study: classes'}, 'own classes and study, no lunch')
        e = next(e for e in ev if e['summary'] == 'Study: classes'); assert e['end']['dateTime'].endswith('T00:00:00') and e['end']['dateTime'][:10] > e['start']['dateTime'][:10], e
        # change, finish, bring back
        a.close(); a.js("G.me='w@x.org'"); a.tab('today'); a.click('aside [data-a=task]', 'First'); a.set('#f-due', '2027-01-12'); a.save()
        assert '0 added, 1 changed, 0 removed' in sync(a, 'w@x.org')
        a.close(); a.tab('projects'); a.tab('today'); a.click('aside [data-a=task]', 'First'); a.set('#f-status', 'done'); a.save(); assert '0 added, 0 changed, 1 removed' in sync(a, 'w@x.org')
        a.close(); a.tab('today'); a.click('#toast button') if a.toast() else None
        clean(a)


def test_sync_brings_back_a_removed_event_and_calendar():
    with App(docs=seed(**MAP)) as a:
        a.js(FAKE); sync(a, 'w@x.org'); a.js("Object.values(G.cals['c1@g'].ev)[0].status='cancelled'")
        assert '1 added, 0 changed' in sync(a, 'w@x.org'), 'event deleted in Google is not restored'
        a.js("G.cals={}"); s = sync(a, 'w@x.org'); assert re.match(r'Synced: [1-9]\d* added', s), s
        eq(a.js('return Object.keys(G.cals)'), ['c2@g'], 'new calendar'); clean(a)


def test_sync_problems_are_explained():
    with App(docs=seed(**MAP)) as a:
        a.js(FAKE); a.js("G.me='h@x.org'"); s = sync(a, 'w@x.org'); assert 'You chose h@x.org' in s, s; eq(a.js('return G.n'), 0, 'nothing made in the wrong account')
        a.js("G.scope='openid email'"); assert 'not ticked' in sync(a, 'w@x.org')
        a.js("G.opt=null;google.accounts.oauth2.initTokenClient=o=>({requestAccessToken(){o.error_callback({type:'popup_closed'})}})"); assert 'closed' in sync(a, 'w@x.org'); clean(a)


def test_calendar_file():
    x = dict(MAP, **{'tasks/t3': {'title': 'Long; title, with \\ signs ' + 'é' * 60, 'project': 'gamma', 'person': 'Me', 'status': 'todo', 'due': '2027-01-09', 'note': ''}})
    with App(docs=seed(**x)) as a:
        a.js("URL.createObjectURL=b=>{window.__b=b;return'blob:x'};HTMLAnchorElement.prototype.click=function(){window.__n=this.download}")
        a.tab('week'); a.click('#gc'); a.click('[data-ics="h@x.org"]'); t = a.js('return await __b.text()'); eq(a.js('return __n'), 'planner-h_x.org.ics', 'name')
        assert t.startswith('BEGIN:VCALENDAR\r\n') and t.endswith('END:VCALENDAR\r\n') and '\n' not in t.replace('\r\n', '')
        assert max(len(l.encode()) for l in t.split('\r\n')) <= 75, 'a line is too long'
        u = t.replace('\r\n ', ''); assert 'SUMMARY:Due: Long\\; title\\, with \\\\ signs ' + 'é' * 60 in u, 'escaping'
        eq(u.count('BEGIN:VEVENT'), u.count('END:VEVENT'), 'balanced'); ids = re.findall('UID:(.*)', u); eq(len(ids), len(set(ids)), 'unique ids')
        want = a.js("return new Date(2027,0,6,14,0).toISOString().replace(/[-:]|\\.\\d+/g,'')"); assert 'DTSTART:' + want in u, 'class time'; clean(a)


if __name__ == '__main__':
    pick = sys.argv[1:]
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and (not pick or any(p in n for p in pick))]
    def run(t):
        try: t[1](); r = None
        except Exception as e: r = (str(e) + '\n  ' if isinstance(e, AssertionError) else '') + traceback.format_exc()
        print('%s %s%s' % ('FAIL' if r else 'PASS', t[0], '\n  ' + r if r else ''), flush=True); return not r
    with ThreadPoolExecutor(3) as ex: done = list(ex.map(run, tests))
    print('%d passed, %d failed' % (sum(done), len(done) - sum(done))); sys.exit(not all(done))
