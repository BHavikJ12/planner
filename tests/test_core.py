"""Storage, sync, backup, security, layout and consistency. Run: python3 tests/test_core.py [name part]"""
import json, os, re, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness
from harness import KEY, ROOT, seed

PAGES = ['today', 'week', 'projects', 'goals', 'search', 'review', 'wrap']
EVIL = '"><img src=x onerror=window.__x=1>\'${1+1}</textarea></option></script><script>window.__x=1</script>&lt;'


class App(harness.App):
    def wait(self, s=.25): time.sleep(s if s >= .5 else s * .4)   # the short waits are generous; the page answers in about 20 ms


def read(name): return open(os.path.join(ROOT, name), encoding='utf8').read()


def rich(**extra):
    """A plan that uses every collection and nearly every feature."""
    d = seed()
    d['projects/alpha'].update(deadline='2027-01-20', hours=6)
    d['settings/week']['blocks'].update({
        'mt-1': dict(day=1, s=960, e=1020, kind='meeting', title='Team sync', meet='Team sync', project=''),
        'mon-z': dict(day=0, s=1000, e=1060, kind='own', title='Car', project=''),
        'old-1': dict(day=4, s=600, e=660, kind='class', title='OLD9', course='OLD9', project='', gone='course')})
    d.update({
        'settings/cal': {'exams': {'e1': dict(title='CS2 midsem', date='2027-01-07', s=600, e=720, gone=False)},
                         'off': {'o1': {'name': 'Kite day', 'from': '2027-01-14', 'to': '2027-01-14', 'what': 'all', 'gone': False}},
                         'dates': {'d1': {'name': 'Fees', 'from': '2027-01-05', 'to': '2027-01-08', 'kind': 'date', 'gone': False}, 'd2': {'name': 'Midsems', 'from': '2027-02-20', 'to': '2027-02-28', 'kind': 'exam', 'gone': False}}},
        'days/2027-01-06': {'done': {'wed-l': False}, 'extra': {'x1': dict(title='Extra bit', s=1080, e=1140, kind='project', project='alpha', auto=False)}},
        'days/2027-01-05': {'took': {'tue-s': 2}, 'done': {'tue-s': True}},
        'weeks/2027-01-04': {'p1': 'One', 'moved': 'Things'}, 'weeks/2026-12-28': {'moved': 'Older', 'stuck': 'Glue'},
        'checkins/c1': {'project': 'alpha', 'date': '2027-01-05', 'text': 'Talked'},
        'tables/tb1': {'title': 'Plan', 'project': 'alpha', 'created': '2027-01-01', 'cols': [{'k': 'c0', 'n': 'Part'}, {'k': 'c1', 'n': 'Job'}],
                       'rows': {'r0': {'o': 0, 'st': 'todo', 'c': {'c0': 'Base', 'c1': 'Cut'}}, 'r1': {'o': 1, 'st': 'done', 'c': {'c0': 'Base', 'c1': 'Glue'}}, 'r2': {'o': 2, 'st': 'todo', 'c': {'c0': 'Top', 'c1': 'Paint'}}}},
        'tasks/t3': {'title': 'Late', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '2027-01-05', 'created': '2027-01-01', 'note': 'n', 'hours': 2, 'table': 'tb1', 'row': 'r0'},
        'tasks/t9': {'title': 'Lost', 'project': 'deleted1', 'person': 'Me', 'status': 'todo', 'due': '', 'created': '2027-01-01', 'note': ''}})
    d.update(extra)
    return d


def clean_end(a):
    e = a.errors()
    assert not e, 'errors on the page: %s' % e


def toast_is(a, part):
    t = a.toast()
    assert part in t, 'expected a toast with %r, got %r' % (part, t)


def saved(a):
    r = a.save()
    assert r is None, 'the form did not save: %s' % r


# ---- every sheet, as (page, clicks to open it). None as page means: stay.
def all_projects(a):
    a.tab('projects')
    a.js("document.getElementById('bt')?.click();document.getElementById('ch-all')?.click()"); a.wait(.1)


def open_project(a, pid='alpha'):
    all_projects(a)
    a.click('#view .pj[data-id="%s"]' % pid)


SHEETS = [
    ('add block', lambda a: (a.tab('today'), a.click('#ab'))),
    ('edit weekly block', lambda a: (a.tab('today'), a.click('.day .link[data-id="wed-c"]'))),
    ('edit extra block', lambda a: (a.tab('today'), a.click('.day .link[data-id="x1"]'))),
    ('task', lambda a: (a.tab('today'), a.click('aside [data-a=task]'))),
    ('goal', lambda a: (a.tab('goals'), a.click('.goal .link'))),
    ('add goal', lambda a: (a.tab('goals'), a.click('#ng'))),
    ('auto plan', lambda a: (a.tab('week'), a.click('#pa'))),
    ('plan a project', lambda a: (a.tab('week'), a.click('#pp'), a.click('#s-days [data-day="5"]'), a.set('#s-mode', 'own'))),
    ('courses', lambda a: (a.tab('week'), a.click('#cr'))),
    ('edit course', lambda a: (a.tab('week'), a.click('#cr'), a.click('#sheet [data-ed]'))),
    ('meetings', lambda a: (a.tab('week'), a.click('#mt'))),
    ('add meeting', lambda a: (a.tab('week'), a.click('#mt'), a.click('#sheet [data-nw]'), a.click('#s-days [data-day="2"]'))),
    ('quick add', lambda a: (a.tab('today'), a.click('#fab'), a.set('#qk-t', 'Alpha' if a.js("return !document.querySelector('.panel')?.textContent.includes('<img')") else EVIL))),
    ('find or do', lambda a: (a.tab('today'), a.js("dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true}))"), a.wait(.1), a.set('#pk', 'a'))),
    ('google calendar', lambda a: (a.tab('week'), a.click('#gc'))),
    ('accounts', lambda a: (a.tab('week'), a.click('#gc'), a.click('[data-map]'))),
    ('semester', lambda a: (a.tab('week'), a.click('#sm'))),
    ('semester dates', lambda a: (a.tab('week'), a.click('#sm'), a.click('#sheet [data-ed=sem]'))),
    ('exam', lambda a: (a.tab('week'), a.click('#sm'), a.click('#sheet [data-ed=exam]'))),
    ('day off', lambda a: (a.tab('week'), a.click('#sm'), a.click('#sheet [data-ed=off]'))),
    ('academic date', lambda a: (a.tab('week'), a.click('.ev[data-a=date]'))),
    ('add date', lambda a: (a.tab('week'), a.click('#sm'), a.click('#sheet [data-ed=date]:not([data-id])'))),
    ('add project', lambda a: (all_projects(a), a.click('#np'))),
    ('left over', lambda a: (all_projects(a), a.click('[data-a=clean]'))),
    ('edit project', lambda a: (open_project(a), a.click('#ep'))),
    ('delete project', lambda a: (open_project(a), a.click('#ep'), a.click('#sheet [data-del]'))),
    ('add task', lambda a: (open_project(a), a.click('#nt'))),
    ('split job', lambda a: (open_project(a), a.click('#sp'))),
    ('add table', lambda a: (open_project(a), a.click('#ntb'))),
    ('check-in', lambda a: (open_project(a), a.click('[data-a=ck]'))),
    ('edit table', lambda a: (open_project(a), a.click('[data-a=table]'), a.click('#et'))),
    ('edit row', lambda a: (open_project(a), a.click('[data-a=table]'), a.click('[data-a=row]'))),
    ('add row', lambda a: (open_project(a), a.click('[data-a=table]'), a.click('#nr'))),
    ('row as task', lambda a: (open_project(a), a.click('[data-a=table]'), a.click('[data-a=rowtask]', 'Add as task'))),
]


def visit(a, check):
    """Calls check(name) on every page, a project page, a table page and in every sheet."""
    for p in PAGES:
        all_projects(a) if p == 'projects' else a.tab(p)
        if p == 'search': a.set('#q', 'a')
        check(p)
    a.tab('week'); a.click('#vm'); check('month'); a.click('#vw')
    open_project(a); check('project page')
    a.click('[data-a=table]'); check('table page')
    for name, go in SHEETS:
        go(a)
        assert a.js("return document.getElementById('sheet').open"), name + ' did not open'
        check('sheet: ' + name)
        a.close()


# ---- sign in and sync
def test_sign_in_wrong_right_sign_out():
    with App(docs=rich(), sync=True) as a:
        assert a.value('#em') == '', 'the sign-in form is not shown'
        assert not a.js("return document.querySelector('footer').offsetHeight"), 'backup buttons are shown before sign-in'
        assert 'Alpha' not in a.text('#view')[0], 'data is shown before sign-in'
        a.set('#em', 'a@b.c'); a.set('#pw', 'nope'); a.click('#login .b.k')
        assert a.text('#lerr') == ['That email or password is not right.'], a.text('#lerr')
        assert a.value('#em') == 'a@b.c', 'the email was cleared after a wrong password'
        a.set('#pw', 'secret'); a.click('#login .b.k'); a.wait()
        assert a.text('h1') == ['Wed 6 Jan'], a.text('h1')
        a.load(); a.wait()
        assert a.text('h1') == ['Wed 6 Jan'], 'signed out by a reload'
        clean_end(a)
        a.click('#so'); a.wait(.6)
        assert a.value('#em') == '', 'no sign-in form after Sign out'
        assert 'projects/alpha' in a.docs(), 'signing out removed data'


def test_sign_in_form_survives_nav_click():
    with App(docs=rich(), sync=True) as a:
        a.set('#em', 'a@b.c'); a.click('nav a[href="#week"]')
        assert a.value('#em') is not None, 'tapping Week on the sign-in page removed the sign-in form, page says %r' % a.text('#view')
        assert a.value('#em') == 'a@b.c', 'tapping Week cleared the typed email'


def signin(a):
    a.set('#em', 'a@b.c'); a.set('#pw', 'secret'); a.click('#login .b.k'); a.wait()


def everything(a):
    """One representative action of each feature. Ids are made predictable so two runs can be compared."""
    a.js("let n=0;Math.random=()=>(++n+.5)/1679616;Date.now=()=>1800000000000")
    snaps = {}
    def mark(k): a.wait(.1); snaps[k] = a.docs()
    a.tab('today')
    a.click('#ck-wed-c'); a.click('#ck-x1'); a.click('#ck-x1'); mark('tick')
    a.click('.day .link[data-id="wed-c"]'); a.set('#f-title', 'Moved class'); a.set('#f-s', '15:30'); a.set('#f-e', '16:30'); a.set('#f-took', '0.5'); saved(a); mark('move block for a day')
    a.click('.day .link[data-id="wed-l"]'); a.set('#f-title', 'Long lunch'); a.set('#f-scope', 'week'); saved(a); mark('edit block every week')
    a.click('.day .link[data-id="wed-l"]'); a.click('#sheet button', 'Skip '); mark('skip'); a.undo(); mark('undo skip')
    a.click('#ab'); a.set('#f-title', 'New one'); a.set('#f-s', '19:30'); a.set('#f-e', '20:00'); saved(a); mark('add block')
    a.click('.day .link', 'New one'); a.click('#sheet button', 'Remove'); a.undo(); mark('remove and undo block')
    a.click('[data-a=mmove]'); mark('move missed'); a.undo(); mark('undo move missed')
    a.click('[data-a=mdone]'); a.click('[data-a=mlet]'); mark('missed done and let go')
    a.set('aside select[data-st=t3]', 'doing'); mark('task and row status')
    # tasks and projects
    open_project(a); a.click('#nt'); a.set('#f-title', 'Fresh'); a.set('#f-due', '2027-01-09'); a.set('#f-hours', '2'); saved(a); mark('add task')
    a.click('[data-a=task]', 'Fresh'); a.set('#f-note', 'hello'); saved(a); mark('edit task')
    a.click('[data-a=task]', 'Fresh'); a.click('#sheet [data-del]'); mark('delete task'); a.undo(); mark('undo delete task')
    a.click('#sp'); a.set('#f-title', 'Big'); a.set('#f-hours', '2'); saved(a); mark('split'); a.undo(); mark('undo split')
    a.click('#nc'); a.set('#f-text', 'Spoke'); saved(a); mark('check-in')
    a.click('#ep'); a.set('#f-name', 'Alfa'); a.set('#f-people', 'Me, Asha'); a.set('#f-hours', ''); saved(a); mark('rename project')
    # tables
    a.click('#ntb'); a.set('#f-title', 'Parts'); a.set('#f-data', 'A,B\n1,2\n3,4'); saved(a); mark('add table')
    a.click('#et'); a.set('#f-cols', 'B'); saved(a); mark('drop column'); a.undo(); mark('undo drop column')
    a.click('[data-a=row]'); a.set('#f-c1', '9'); a.set('#f-st', 'done'); saved(a); mark('edit row')
    a.click('#nr'); a.set('#f-c0', 'z'); saved(a); mark('add row')
    a.click('[data-a=row]'); a.click('#sheet [data-i="0"]'); mark('delete row')
    a.click('[data-a=rowtask]'); saved(a); mark('row to task')
    a.set('[data-rs]', 'done'); mark('row status')
    a.click('#et'); a.click('#sheet [data-del]'); a.undo(); mark('delete and undo table')
    # week
    a.tab('week')
    a.click('#cr'); a.click('#sheet [data-rm=AE1]'); mark('remove course'); a.click('#sheet [data-bk=AE1]'); mark('put course back')
    a.click('#sheet [data-ed=AE1]'); a.set('#c-nm', 'AE9'); a.click('#s-days [data-day="0"]'); a.click('#s-days [data-day="4"]'); saved(a); mark('edit course')
    a.click('#mt'); a.click('#sheet [data-nw]'); a.set('#c-nm', 'Standup')
    for d in range(6): a.click('#s-days [data-day="%d"]' % d)
    saved(a); mark('meeting Monday to Saturday')
    a.click('#mt'); a.click('#sheet [data-nw]'); a.set('#c-nm', 'Once'); a.set('#c-wh', '2027-01-11'); a.click('#s-days [data-day="1"]'); saved(a); a.undo(); mark('one-off meeting and undo')
    a.click('#sm'); a.click('#sheet [data-ed=exam]', 'Add exam'); a.set('#f-title', 'AE1 quiz'); a.set('#f-date', '2027-01-12'); saved(a); mark('exam')
    a.click('#sm'); a.click('#sheet [data-ed=off]', 'Edit'); a.set('#f-what', 'class'); saved(a); mark('day off')
    a.click('#sm'); a.click('#sheet [data-ed=sem]'); a.set('#f-semEnd', '2027-04-30'); saved(a); mark('semester')
    a.click('#tw'); a.click('#pp'); a.set('#p-pr', 'beta'); a.click('#s-days [data-day="5"]'); saved(a); mark('plan project')
    a.click('#pp'); a.set('#p-pr', 'gamma'); a.set('#p-wh', 'every'); a.click('#s-days [data-day="5"]'); saved(a); a.undo(); mark('plan every week and undo')
    a.click('#pa'); a.set('[data-p=beta]', '5'); a.js("document.querySelector('#sheet [name=keep]').checked=true"); saved(a); mark('auto plan')
    a.click('#pa'); a.set('[data-p=beta]', '3'); saved(a); mark('auto plan again'); a.undo(); mark('undo auto plan')
    # goals
    a.tab('goals'); a.click('#g-g1'); a.click('#ng'); a.set('#f-title', 'New goal'); saved(a); a.set('#w-p2', 'Two'); a.set('#w-stuck', 'Tape'); a.wait(1.2); mark('goals and week notes')
    # deleting a project with everything in it
    open_project(a); a.click('#ep'); a.click('#sheet [data-del]'); a.set('#f-to', 'beta'); saved(a); mark('delete and move'); a.undo(); mark('undo delete and move')
    open_project(a); a.click('#ep'); a.click('#sheet [data-del]'); a.set('#f-to', ''); saved(a); mark('delete all'); a.undo(); mark('undo delete all')
    return snaps


RAND = re.compile(r'[a-z]?myj[0-9a-z]{5,14}')  # how ids made in the week of the tests start


def canon(o):
    """New items get random ids, so they are compared as a sorted list of their contents."""
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            head, _, key = k.rpartition('/')
            if RAND.fullmatch(key): out.setdefault((head + '/' if head else '') + '#new', []).append(json.dumps(canon(v), sort_keys=True))
            else: out[k] = canon(v)
        return {k: sorted(v) if k.endswith('#new') else v for k, v in out.items()}
    return '#new' if isinstance(o, str) and RAND.fullmatch(o) else o


def diff(x, y, path=''):
    if isinstance(x, dict) and isinstance(y, dict):
        return [r for k in sorted({*x, *y}) for r in (diff(x[k], y[k], path + '>' + k) if k in x and k in y else ['%s only in %s' % (path + '>' + k, 'local' if k in x else 'sync')])]
    return [] if x == y else ['%s: local %r, sync %r' % (path, x, y)]


def test_same_actions_give_same_data_locally_and_synced():
    def go(sync):
        with App(docs=rich(), sync=sync) as a:
            if sync: signin(a)
            s = everything(a); clean_end(a); return s
    with ThreadPoolExecutor(2) as ex: loc, syn = ex.map(go, [False, True])
    pairs = {k: diff(canon(loc[k]), canon(syn[k])) for k in loc}
    bad = ['%s: %s' % (k, '; '.join(d[:4])) for k, d in pairs.items() if d]
    assert not bad, 'local and synced data differ after:\n  ' + '\n  '.join(bad[:6])
    # the shared result is also the right one
    d = syn['move block for a day']['days/2027-01-06']
    assert d['mv']['wed-c']['s'] == 930 and d['took']['wed-c'] == .5 and d['done']['wed-c'] is True and d['extra']['x1']['title'] == 'Extra bit', d
    assert syn['task and row status']['tables/tb1']['rows']['r0'] == {'o': 0, 'st': 'doing', 'c': {'c0': 'Base', 'c1': 'Cut'}}, 'linked row is not updated in place'
    assert syn['undo delete task']['tasks'  '/' + next(k for k in syn['delete task'] | syn['edit task'] if k not in syn['delete task'])[6:]]['note'] == 'hello', 'undo lost the note'
    assert syn['rename project']['settings/week']['blocks']['thu-a']['title'] == 'Alfa: build', 'blocks keep the old project name'
    m = [b for b in syn['meeting Monday to Saturday']['settings/week']['blocks'].values() if b.get('meet') == 'Standup']
    assert sorted(b['day'] for b in m) == [0, 1, 2, 3, 4, 5], m
    assert 'projects/alpha' not in syn['delete all'] and not [k for k, v in syn['delete all'].items() if v.get('project') == 'alpha'], 'things of the deleted project are left'
    for k in ('undo delete and move', 'undo delete all'):
        b, c = syn['goals and week notes'], syn[k]
        lost = [p for p in b if p not in c or b[p].get('project') != c[p].get('project')]
        assert not lost, k + ' did not bring back %s' % lost


# ---- two tabs
class Two:
    def __init__(self, a):
        self.a, self.one = a, a.wd('GET', '/window')
        self.two = a.wd('POST', '/window/new', {'type': 'tab'})['handle']
        self.to(2); a.load()
    def to(self, n): self.a.wd('POST', '/window', {'handle': self.one if n == 1 else self.two}); self.a.wait(.3)


def two_tabs(sync):
    with App(docs=rich(), sync=sync) as a:
        if sync: signin(a)
        w = Two(a)
        a.tab('goals'); w.to(1); a.tab('goals')
        # a change shows in the other tab
        a.click('#ng'); a.set('#f-title', 'From one'); saved(a)
        w.to(2); a.wait(.4); assert 'From one' in a.text('#view')[0], 'the second tab does not show a new goal'
        # a focused text field keeps its text while the other tab changes things
        a.js("const e=document.getElementById('w-stuck');e.focus();e.value='half a sen'")   # typed, not yet saved
        w.to(1); a.click('#g-g1')
        w.to(2); a.wait(.4)
        assert a.value('#w-stuck') == 'half a sen', 'typing was lost: %r' % a.value('#w-stuck')
        a.js("const e=document.getElementById('w-stuck');e.value+='tence';e.dispatchEvent(new Event('input',{bubbles:true}));e.blur()"); a.wait(2.2)
        assert a.docs()['weeks/2027-01-04']['stuck'] == 'half a sentence', a.docs()['weeks/2027-01-04']
        assert a.value('#w-stuck') == 'half a sentence' and a.value('#g-g1') is True, 'the second tab did not catch up after the field was left'
        # an open form keeps its text, and saving keeps what the other tab did elsewhere
        a.click('.goal .link', 'From one'); a.js("document.getElementById('f-title').value='Typed in two'")
        w.to(1); a.set('#w-p3', 'Third'); a.wait(1); a.tab('today'); a.click('#ck-wed-c')
        w.to(2); a.wait(.4)
        assert a.value('#f-title') == 'Typed in two', 'an open form lost its text'
        saved(a); d = a.docs()
        assert 'Typed in two' in [v.get('title') for v in d.values()], 'the form did not save'
        assert d['weeks/2027-01-04']['p3'] == 'Third' and d['weeks/2027-01-04']['p1'] == 'One' and d['days/2027-01-06']['done']['wed-c'], 'one tab wiped what the other saved'
        # both tabs change different parts of the same day
        a.tab('today'); assert a.value('#ck-wed-c') is True, 'tick from the other tab is not shown'
        a.click('#ck-x1'); w.to(1); a.wait(.4); assert a.value('#ck-x1') is True and a.value('#ck-wed-c') is True, 'ticks do not combine'
        # deleted under an open list sheet
        a.tab('week'); a.click('#cr'); w.to(2); a.tab('week'); a.click('#cr'); a.click('#sheet [data-rm=CS2]')
        w.to(1); a.wait(.4); assert any('Put back' in t for t in a.text('#sheet')) and a.js("return !!document.querySelector('#sheet [data-bk=CS2]')"), 'open course list is not updated'
        clean_end(a); w.to(2); clean_end(a)


def test_two_tabs_local(): two_tabs(False)
def test_two_tabs_synced(): two_tabs(True)


def test_week_note_is_kept_when_page_closes_soon_after_typing():
    with App(docs=rich()) as a:
        a.tab('goals'); a.set('#w-moved', 'Written just now'); a.load('goals')
        assert a.value('#w-moved') == 'Written just now', 'a note typed and left right before a reload is lost: %r' % a.value('#w-moved')
        clean_end(a)


# ---- first start and old plans
def test_first_start_without_data():
    for sync in (False, True):
        with App(sync=sync) as a:
            if sync: signin(a)
            for p in PAGES:
                a.tab(p); assert 'Bring in your plan' in a.text('#view')[0] and len(a.text('h1')) == 1, (p, a.text('#view'))
            a.tab('week')
            for b in ('#pp', '#pa'): a.click(b); toast_is(a, 'Add a project first.')
            for b in ('#cr', '#mt', '#sm'): a.click(b); a.close()
            a.tab('projects'); a.click('#np'); a.set('#f-name', 'Solo'); saved(a); a.wait(.2)
            assert a.text('h1') == ['Solo'], a.text('h1')
            a.click('#nt'); a.set('#f-title', 'Go'); saved(a); assert 'Go' in a.text('#view')[0], 'task is not shown'
            a.tab('today'); a.click('#ab'); a.set('#f-title', 'Sit'); saved(a); assert 'Sit' in a.text('.day')[0], 'block is not shown'
            clean_end(a)


OLD = {
    'settings/main': {'semStart': '2027-01-04', 'drop': 'CS2'},
    'settings/week': {'blocks': {'a': {'day': 2, 's': 840, 'e': 930, 'kind': 'class', 'title': 'AE1', 'freed': {'kind': 'study', 'title': 'Study instead'}},
                                 'b': {'day': 2, 's': 1000, 'e': 1060, 'kind': 'own', 'title': 'Car'}}},
    'projects/p': {'name': 'Plain'}, 'tasks/t': {'title': 'Bare', 'project': 'p', 'status': 'todo'}, 'goals/g': {'title': 'G', 'done': False},
    'days/2027-01-06': {'done': {'a': True}},
}


def test_old_plan_loads_and_track_is_written_once():
    for sync in (False, True):
        with App(docs=OLD, sync=sync) as a:
            if sync: signin(a)
            a.wait(.3)
            assert a.docs()['settings/main'] == {'semStart': '2027-01-04', 'drop': 'CS2', 'track': '2027-01-06'}, a.docs()['settings/main']
            for p in PAGES: a.tab(p); assert len(a.text('h1')) == 1, p
            a.tab('today'); assert 'AE1' in a.text('.day')[0] and 'Car' in a.text('.day')[0], a.text('.day')
            a.tab('projects'); a.click('.pj'); a.click('[data-a=task]'); saved(a); a.click('#ep'); saved(a)
            a.tab('week'); [(a.click(b), a.close()) for b in ('#cr', '#mt', '#sm', '#pa', '#pp')]
            a.now = '2027-01-08T10:00'; a.load(); a.wait(.3)
            assert a.docs()['settings/main']['track'] == '2027-01-06', 'track was written again on a later day'
            clean_end(a)


# ---- backup
def backup(a):
    a.js("window.__b=null;URL.createObjectURL=b=>{window.__b=b;return'blob:x'};HTMLAnchorElement.prototype.click=function(){window.__n=this.download}")
    a.click('#bk')
    return json.loads(a.js('return await window.__b.text()')), a.js('return window.__n')


def test_backup_round_trip():
    want = rich(**{'projects/uni': {'name': 'Çafé 漢字 "q"', 'people': []}})
    with App(docs=want) as a:
        b, name = backup(a); clean_end(a)
    assert name == 'planner-backup-2027-01-06.json' and b['format'] == 'planner-backup', (name, b['format'])
    assert b['docs'] == want, 'backup differs: %s' % diff(want, b['docs'])
    assert {p.split('/')[0] for p in want} == {'settings', 'projects', 'tasks', 'goals', 'days', 'weeks', 'checkins', 'tables'}, 'test data misses a collection'
    for sync in (False, True):
        with App(sync=sync) as a:
            if sync: signin(a)
            a.restore(b); toast_is(a, 'Restored %d items.' % len(want))
            assert a.docs() == want, 'restore (sync=%s) differs: %s' % (sync, diff(want, a.docs())[:5])
            a.tab('today'); assert 'Extra bit' in a.text('.day')[0], 'restored plan is not shown'
            clean_end(a)


def restore_over(sync):
    old = rich()
    with App(docs=old, sync=sync) as a:
        if sync: signin(a)
        a.tab('today'); a.click('.day .link[data-id="wed-c"]'); a.click('#sheet button', 'Remove every week')
        a.click('#ck-x1'); open_project(a); a.click('[data-a=table]'); a.click('[data-a=row]'); a.click('#sheet [data-i="0"]')
        assert a.docs()['settings/week']['blocks']['wed-c']['until'] and a.docs()['tables/tb1']['rows']['r0']['gone']
        a.restore({'format': 'planner-backup', 'docs': old}); a.tab('today')
        shown = a.text('.day')[0]
        assert 'AE1 lecture' in shown, 'a class removed after the backup does not come back when the backup is restored'
        d = diff(old, a.docs()); assert not d, 'documents in the backup are not back to their saved state: %s' % d[:5]
        clean_end(a)


def test_restore_backup_undoes_later_changes_local(): restore_over(False)
def test_restore_backup_undoes_later_changes_synced(): restore_over(True)


def test_additions_do_not_wipe():
    add = {'format': 'planner-additions', 'docs': {'projects/alpha': {'outcome': 'New aim'}, 'settings/week': {'blocks': {'n1': dict(day=2, s=1200, e=1260, kind='meeting', title='Added')}},
           'tables/tb1': {'rows': {'r0': {'st': 'done'}}}, 'tasks/n': {'title': 'Extra task', 'project': 'beta', 'status': 'todo'}, 'secrets/x': {'a': 1}, 'tasks/a/b': {'a': 1}}}
    for sync in (False, True):
        with App(docs=rich(), sync=sync) as a:
            if sync: signin(a)
            a.restore(add); toast_is(a, 'Added or updated 4 items.')
            want = rich(); want['projects/alpha']['outcome'] = 'New aim'; want['settings/week']['blocks']['n1'] = add['docs']['settings/week']['blocks']['n1']
            want['tables/tb1']['rows']['r0']['st'] = 'done'; want['tasks/n'] = add['docs']['tasks/n']
            assert a.docs() == want, 'sync=%s: %s' % (sync, diff(want, a.docs()))
            clean_end(a)


def test_other_files_are_refused():
    with App(docs=rich()) as a:
        for bad in ['', 'hello', '{', 'null', '[]', '5', '"x"', '{}', {'docs': {'tasks/z': {'title': 'z'}}}, {'format': 'planner-backup'}, {'format': 'planner-backup', 'docs': None}, {'format': 'planner-backup', 'docs': []},
                    {'format': 'planner-backup2', 'docs': {'tasks/z': {'title': 'z'}}}, {'format': 'planner-backup', 'docs': {'users/z': {'a': 1}, 'tasks/': {'a': 1}, 'tasks/../x': {'a': 1}, 'tasks/<b>': {'a': 1}, 'tasks/s': 'text', 'tasks/n': None}}]:
            a.js("document.getElementById('toast').hidden=true"); a.restore(bad)
            toast_is(a, 'not a planner backup'); assert a.docs() == rich(), 'data was changed by %r' % (bad,)
        clean_end(a)


def test_broken_documents_in_a_backup_do_not_break_the_planner():
    bad = []
    with App(docs=rich()) as a:
        for path, doc in [('tasks/z', {}), ('tasks/z', []), ('tasks/z', {'title': 5, 'project': 'alpha'}), ('tables/z', {}), ('checkins/z', {'project': 'alpha'}), ('settings/cal', {'exams': {'q': {}}}), ('projects/z', {}), ('goals/z', {})]:
            a.js("localStorage[a[0]]=JSON.stringify(a[1])", KEY, rich()); a.load()
            a.restore({'format': 'planner-backup', 'docs': {path: doc}}); a.load(); a.wait(.1)
            for go in (*PAGES, 'project'):
                if go == 'project': a.js("[...document.querySelectorAll('.pj')].find(x=>x.dataset.id==='alpha')?.click()"); a.wait(.1)
                else: a.tab(go)
                if a.errors(): bad.append('%s %s: %s' % (path, json.dumps(doc), a.errors()[0])); break
                if go == 'goals': a.tab('projects')
    assert not bad, 'the file is accepted, and after a reload a page no longer opens:\n  ' + '\n  '.join(bad)


def test_failed_restore_is_not_reported_as_done():
    with App(docs=rich()) as a:
        a.js("Storage.prototype.setItem=()=>{throw new DOMException('full','QuotaExceededError')}")
        a.restore({'format': 'planner-backup', 'docs': {'tasks/z': {'title': 'Zed', 'project': 'alpha', 'status': 'todo'}}})
        assert 'tasks/z' not in a.docs(), 'test mistake: it was saved'
        assert 'Restored' not in a.toast(), 'nothing could be saved (storage full), but the message is %r' % a.toast()


# ---- hostile text
def evil_plan():
    d = rich(**{'settings/gcal': {'map': [{'k': 'own', 'email': 'a@b.c'}]}})
    keep = {'project', 'status', 'due', 'created', 'by', 'deadline', 'date', 'from', 'to', 'kind', 'what', 'k', 'st', 'semStart', 'semEnd', 'track', 'table', 'row', 'gone'}
    def w(v, key='', tag=''):
        if isinstance(v, dict): return {k: w(x, k, tag + '.' + k) for k, x in v.items()}
        if isinstance(v, list): return [w(x, key, tag + str(i)) for i, x in enumerate(v)]
        return v + EVIL if isinstance(v, str) and v and key not in keep else v
    return {p: w(v) for p, v in d.items()}


def safe(a, where):
    r = a.js("return [window.__x,document.querySelectorAll('#view img,#sheet img,#toast img,#view script,#sheet script,#toast script,[onerror]').length]")
    assert r == [None, 0], 'text runs as HTML in %s: script ran=%s, injected elements=%s' % (where, r[0], r[1])


def test_hostile_text_pages_and_sheets():
    bad = []
    with App(docs=evil_plan()) as a:
        def check(n):
            a.wait(.05)
            try: safe(a, n)
            except AssertionError as e: bad.append(str(e)); a.js("delete window.__x")
            if n == 'sheet: delete project': return
            t = a.js("const l=[...document.querySelectorAll('#view,#sheet')].map(x=>x.innerText+[...x.querySelectorAll('input,textarea,option')].map(i=>i.value+i.textContent).join('\\n'));return l[a[0]?1:0]", n.startswith('sheet'))
            if n not in ('sheet: semester dates', 'sheet: add block', 'sheet: add meeting', 'sheet: add table', 'sheet: add date'): assert '<img src=x onerror=' in t, 'the text is not shown literally in ' + n
        visit(a, check)
        shown = {'today': ['One' + EVIL, 'First' + EVIL, 'CS2 midsem' + EVIL, 'Extra bit' + EVIL, 'Alpha works' + EVIL], 'goals': ['Older' + EVIL]}
        for p, l in shown.items():
            a.tab(p); t = a.js("return document.getElementById('view').textContent")
            for s in l: assert s in t, '%r is not shown literally on %s' % (s, p)
        open_project(a); t = a.js("return document.getElementById('view').textContent")
        for s in ['Alpha', 'Work', 'Ravi', 'Ship it', 'Talked', 'Plan']: assert s + EVIL in t, s + ' is not literal on the project page'
        assert a.value('#st-t1') == 'todo'
        clean_end(a)
    assert not bad, '\n  '.join(bad)


def test_hostile_text_typed_into_forms_and_toasts():
    with App(docs=rich()) as a:
        a.tab('projects'); a.click('#np')
        for f in ('name', 'area', 'outcome', 'people'): a.set('#f-' + f, EVIL.replace('\n', ' '))
        saved(a); safe(a, 'new project'); assert a.text('h1') == [EVIL], a.text('h1')
        assert EVIL in [v.get('name') for v in a.docs().values()], 'the name was changed when saved'
        a.click('#nt'); [a.set('#f-' + f, EVIL) for f in ('title', 'person', 'note')]; saved(a); safe(a, 'new task')
        a.click('#ntb'); a.set('#f-title', EVIL); a.set('#f-data', json.dumps([{EVIL: EVIL, 'b': EVIL}, {EVIL: EVIL, 'b': 'x'}, {EVIL: 'y', 'b': 'x'}])); saved(a); safe(a, 'new table'); toast_is(a, 'Added a table')
        a.click('[data-a=rowtask]'); safe(a, 'row task'); a.close()
        a.tab('week')
        a.click('#pp'); a.js("const s=document.getElementById('p-pr');s.selectedIndex=[...s.options].findIndex(o=>o.text.includes('onerror'))"); a.click('#s-days [data-day="5"]'); a.set('#s-rows [data-s]', '14:00'); saved(a)
        toast_is(a, EVIL); safe(a, 'plan toast')
        for b, day in (('#cr', 3), ('#mt', 4)):
            a.click(b); a.click('#sheet [data-nw]'); a.js("document.getElementById('c-nm').removeAttribute('maxlength')"); a.set('#c-nm', EVIL); a.click('#s-days [data-day="%d"]' % day); saved(a)
            toast_is(a, EVIL); safe(a, b + ' toast'); a.click(b)
            sel = "[...document.querySelectorAll('#sheet [data-%s]')].find(x=>x.dataset.%s.includes('onerror')).click()"
            a.js(sel % ('rm', 'rm')); a.wait(); a.js(sel % ('bk', 'bk')); a.wait(); a.js(sel % ('ed', 'ed')); a.wait(); safe(a, b + ' list')
            a.js("document.querySelector('#s-days [data-day=\"1\"]').click()"); a.set('#s-rows [data-s]', '10:00'); safe(a, 'clash note'); a.close()
        for k, f in (('exam', {'title': EVIL, 'date': '2027-01-06', 's': '20:00', 'e': '21:00'}), ('off', {'name': EVIL, 'from': '2027-01-06'})):
            a.click('#sm'); a.click('#sheet [data-ed=%s]' % k, 'Add'); [a.set('#f-' + n, v) for n, v in f.items()]; saved(a); toast_is(a, EVIL); safe(a, k); a.click('#sm'); safe(a, 'semester'); a.close()
        a.tab('today'); assert EVIL in a.js("return document.getElementById('view').textContent"), 'not shown on Today'; safe(a, 'today')
        a.click('#ab'); a.set('#f-title', EVIL); a.set('#f-s', '20:00'); a.set('#f-e', '20:30'); saved(a); toast_is(a, 'overlaps'); safe(a, 'overlap toast')
        clean_end(a)


def test_hostile_values_in_a_backup_file():
    """Every string and number in a file becomes HTML, dates and times included."""
    def w(v): return {k: w(x) for k, x in v.items()} if isinstance(v, dict) else [w(x) for x in v] if isinstance(v, list) else v if isinstance(v, bool) else EVIL
    d = {p: w(v) for p, v in rich().items() if not p.startswith('days/')}
    for p, v in rich().items():   # keep the links and days, so that things stay visible
        for k in ('project', 'table', 'row'):
            if k in v: d[p][k] = v[k]
    for k, b in d['settings/week']['blocks'].items(): b['day'] = 2
    d['settings/main'] = {'semStart': '2027-01-04', 'track': '2027-01-04'}
    with App(docs={}) as a:
        a.restore({'format': 'planner-backup', 'docs': d}); toast_is(a, 'Restored')
        for p in PAGES:
            a.tab(p)
            if p == 'search': a.set('#q', EVIL)
            a.wait(.1); safe(a, p)
        open_project(a); safe(a, 'project page'); a.click('[data-a=table]'); safe(a, 'table page')


# ---- layout and accessibility
LONG = ' with a rather long name that goes on and on'
WORD = 'https://example.org/averyveryverylongaddress/without/any/spaces/in-it-at-all/0123456789'


def long_plan(unbroken):
    def add(s): return s + (' ' + WORD if unbroken else LONG)
    d = rich()
    for p, v in d.items():
        for k in ('name', 'title', 'area', 'outcome', 'text', 'p1', 'moved'):
            if v.get(k): v[k] = add(v[k])
    d['projects/alpha']['people'] = ['Me', add('Ravi')]; d['tasks/t2']['person'] = add('Ravi')
    for b in d['settings/week']['blocks'].values():
        b['title'] = add(b['title'])
        for k in ('course', 'meet'):
            if k in b: b[k] = add(b[k])
    for x in d['settings/cal']['exams'].values(): x['title'] = add(x['title'])
    for x in d['settings/cal']['off'].values(): x['name'] = add(x['name'])
    d['days/2027-01-06']['extra']['x1']['title'] = add('Extra bit')
    for r in d['tables/tb1']['rows'].values(): r['c'] = {k: add(v) for k, v in r['c'].items()}
    for c in d['tables/tb1']['cols']: c['n'] = add(c['n'])
    return d


# Everything that sticks out of the screen, including text cut off by the page edge. Scroll boxes and clipped calendar blocks are fine inside.
OVER = r"""
const W=document.documentElement.clientWidth,out=[],root=document.getElementById('sheet').open?document.getElementById('sheet'):document.body,box=root===document.body?[0,W]:(r=>[r.left,r.right])(root.getBoundingClientRect());
const inner=e=>{for(;e&&e!==root&&e!==document.body;e=e.parentElement)if(getComputedStyle(e).overflowX!=='visible')return true;return false};
const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
while(w.nextNode()){const n=w.currentNode,p=n.parentElement;if(!n.data.trim()||inner(p)||p.closest('script,style,option,datalist,[hidden]'))continue;const r=document.createRange();r.selectNodeContents(n);for(const q of r.getClientRects())if(q.width&&(q.right>box[1]+1||q.left<box[0]-1)){out.push(p.tagName+(p.className?'.'+p.className:'')+' "'+n.data.trim().slice(0,30)+'" ends at '+Math.round(q.right)+' of '+Math.round(box[1]));break}}
for(const e of root.querySelectorAll('button,input,select,textarea,h1,h2,table,.panel')){if(inner(e.parentElement))continue;const q=e.getBoundingClientRect();if(q.width&&q.height&&(q.right>box[1]+1||q.left<box[0]-1))out.push(e.tagName+'#'+e.id+'.'+e.className+' ends at '+Math.round(q.right)+' of '+Math.round(box[1]))}
if(document.documentElement.scrollWidth>W+1)out.push('page is '+document.documentElement.scrollWidth+' wide');
return [...new Set(out)].slice(0,3)"""


def frame(a, w, h):
    """Firefox windows cannot be narrower than about 450 px, so phones are shown in a frame."""
    a.wd('POST', '/url', {'url': a.url + 'icon-192.png'})
    a.js("document.body.innerHTML='<iframe style=\"border:0;position:fixed;left:0;top:0;width:'+a[0]+'px;height:'+a[1]+'px\" src=\"/\"></iframe>'", w, h)
    a.wait(.6); a.wd('POST', '/frame', {'id': 0})
    assert a.js('return innerWidth') == w, a.js('return innerWidth')


REACH = """const d=document.getElementById('sheet');d.querySelectorAll('details').forEach(x=>x.open=true);const r0=d.getBoundingClientRect();if(r0.top<-1||r0.bottom>innerHeight+1)return 'the dialog is taller than the screen';
const l=[...d.querySelectorAll('.b')].filter(b=>b.offsetHeight);for(const b of l){b.scrollIntoView({block:'center'});const r=b.getBoundingClientRect(),e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);if(!(e&&(b===e||b.contains(e))))return 'cannot reach the button '+b.textContent}
const s=d.scrollTop;return ''"""


def layout(unbroken, width):
    bad = []
    with App(docs=long_plan(unbroken), size=(1200, 900)) as a:
        if width < 1000: frame(a, width, 640)
        def check(n):
            o = a.js(OVER)
            if o: bad.append(n + ': ' + '; '.join(o))
            if n.startswith('sheet'):
                r = a.js(REACH)
                if r: bad.append(n + ': ' + r)
        visit(a, check); clean_end(a)
    assert not bad, '%d places at %d px:\n  %s' % (len(bad), width, '\n  '.join(bad))


def test_layout_long_names_390(): layout(False, 390)
def test_layout_long_names_450(): layout(False, 450)
def test_layout_long_names_1200(): layout(False, 1200)
def test_layout_unbroken_text_390(): layout(True, 390)
def test_layout_unbroken_text_1200(): layout(True, 1200)


NAMELESS = r"""const nm=e=>{const by=e.getAttribute('aria-labelledby');if(by)return document.getElementById(by)?.textContent||'';if(e.getAttribute('aria-label')?.trim())return e.getAttribute('aria-label');
if(e.tagName==='BUTTON'||e.tagName==='A')return e.textContent;return [...e.labels||[]].map(l=>{const c=l.cloneNode(true);c.querySelectorAll('input,select,textarea,datalist').forEach(x=>x.remove());return c.textContent}).join('')};
const ids=[...document.querySelectorAll('[id]')].map(e=>e.id),dup=ids.filter((x,i)=>ids.indexOf(x)!==i);
return [...document.querySelectorAll('button,input,select,textarea,a')].filter(e=>e.type!=='hidden'&&!e.closest('[hidden]')&&!nm(e).trim()).map(e=>e.outerHTML.slice(0,90)).concat(dup.map(d=>'id used twice: '+d))"""


def test_controls_have_names_and_ids_are_unique():
    bad = []
    with App(docs=rich()) as a:
        visit(a, lambda n: bad.extend(n + ': ' + x for x in a.js(NAMELESS))); clean_end(a)
    with App(sync=True) as a: bad.extend('sign-in: ' + x for x in a.js(NAMELESS))
    assert not bad, '\n  '.join(bad[:10])


# ---- source checks
def test_actions_and_sheets_match():
    h = read('index.html')
    used = set(re.findall(r'data-a="(\w+)"', h)) | set(re.findall(r"a:'(\w+)',id:", h)) | set(re.findall(r"dlRow\('(\w+)'", h)) | set(re.findall(r"put\((?:[^,()]|\([^)]*\))+,'(\w+)',", h[h.index('function find(q)'):h.index('function hitsHtml')]))
    block = h[h.index("const{a,id,n,d,p}=b.dataset;"):h.index('})[a]?.();')]
    have = set(re.findall(r'(?:^|[{,\s])(\w+)\(\)\{', block))
    assert len(used) > 25, 'test mistake: %s' % used
    assert used == have, 'used without a handler: %s, handlers never used: %s' % (used - have, have - used)
    forms = h[h.index('const F={'):h.index('function openSheet(')]
    names = set(re.findall(r'^ (\w+)\(a?\)\{', forms, re.M))
    opened = set(re.findall(r"openSheet\('(\w+)'", h)) | {x for x in re.findall(r'data-ed="(\w+)"', h)} | set(re.findall(r"li\('(\w+)'", h))
    assert opened == names, 'opened but not in F: %s, in F but never opened: %s' % (opened - names, names - opened)


def test_offline_files_exist():
    sw = read('sw.js'); files = re.findall(r"'([^']*)'", re.search(r'FILES = \[(.*?)\]', sw).group(1))
    assert len(files) > 5, files
    for f in files: assert os.path.exists(os.path.join(ROOT, f)), 'sw.js lists %s, which does not exist, so offline use would not install' % f
    h = read('index.html')
    local = {x for x in re.findall(r'(?:src|href)="([\w./-]+\.\w+)(?:\?v=\d+)?"', h)} | set(re.findall(r"load\('([\w.]+)'\)", read('store.js'))) | {i['src'] for i in json.loads(read('manifest.webmanifest'))['icons']}
    assert 'ignoreSearch: true' in read('sw.js'), 'offline copies must be found with or without ?v='
    local = {n.split('?')[0] for n in local}
    assert local <= set(files), 'needed by the page but not kept offline: %s' % (local - set(files))


def test_data_is_private_per_user():
    r = re.sub(r'//.*', '', read('firestore.rules'))
    assert re.findall(r'match\s+(/\S+)', r) == ['/databases/{database}/documents', '/users/{uid}/{document=**}'], 'unexpected paths in the rules'
    allow = re.findall(r'allow\s+(.*?);', r, re.S)
    assert allow == ['read, write: if request.auth != null && request.auth.uid == uid'], allow
    fb = read('firebase.js'); w = fb[fb.rindex('window.firebaseStore='):][:900]
    assert re.search(r'=>"users/"\+\w+\.currentUser\.uid\+"/"\+', w), 'the store does not keep data under the own user'
    ig = read('.gitignore').split(); assert 'planner-data.json' in ig and 'planner-backup-*.json' in ig, 'private files are not ignored by git'


if __name__ == '__main__':
    pick = sys.argv[1] if len(sys.argv) > 1 else ''
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and callable(f) and pick in n]

    def run(t):
        t0 = time.time()
        try: t[1](); r = None
        except Exception as e: r = str(e) if isinstance(e, AssertionError) and str(e) else traceback.format_exc()
        print('%s %s (%.0fs)%s' % ('FAIL' if r else 'PASS', t[0], time.time() - t0, '\n  ' + r if r else ''), flush=True)
        return not r
    # the comparison test opens two browsers, so it runs first beside a single other one
    first = [t for t in tests if t[0].startswith('test_same_actions')]
    rest = [t for t in tests if t not in first]
    done = []
    if first:
        with ThreadPoolExecutor(1) as one, ThreadPoolExecutor(1) as two:
            f = one.submit(run, first[0]); n = 0
            while not f.done() and rest: done.append(two.submit(run, rest.pop()).result())
            done.append(f.result())
    with ThreadPoolExecutor(3) as ex: done += ex.map(run, rest)
    print('%d passed, %d failed' % (sum(done), len(done) - sum(done)))
    sys.exit(not all(done))
