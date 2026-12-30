"""Phone and laptop interface: day view, dragging, quick add, Ctrl+K, month, colours, exams, end of day. Run: python3 tests/test_ui.py [part of a test name ...]"""
import json, os, sys, traceback
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import App, seed

DAY = 'days/2027-01-06'
PHONE, WIDE = (500, 900), (1440, 1000)


def eq(got, want, why): assert got == want, '%s: expected %r, got %r' % (why, want, got)
def clean(a): eq(a.errors(), [], 'errors on the page')
def key(a, k, **o): a.js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',Object.assign({key:a[0],bubbles:true,cancelable:true},a[1])))", k, o); a.wait(.2)
def box(a, sel): return a.js("const r=document.querySelector(a[0]).getBoundingClientRect();return [r.left,r.top,r.width,r.height]", sel)


def drag(a, x, y, x2, y2):
    m = lambda x, y: {'type': 'pointerMove', 'duration': 30, 'x': int(x), 'y': int(y)}
    a.wd('POST', '/actions', {'actions': [{'type': 'pointer', 'id': 'm', 'parameters': {'pointerType': 'mouse'}, 'actions': [m(x, y), {'type': 'pointerDown', 'button': 0}, m(x + 8, y + 8), m(x2, y2), {'type': 'pointerUp', 'button': 0}]}]}); a.wait(.3)


def col(a, day, minute):
    x, y, w, h = box(a, '.wk .c[data-d="%s"]' % day); return x + w / 2, y + (minute - 480) / 960 * h


def grab(a, block, day, minute, edge=False):
    a.js("document.querySelector('.wk').scrollIntoView({block:'start'})"); a.wait(.1)
    x, y, w, h = box(a, '.wk [data-b="%s"]' % block); tx, ty = col(a, day, minute)
    drag(a, x + w / 2, y + (h - 3 if edge else 4), tx, ty + (0 if edge else 4))


# ---- laptop
def test_drag_same_day_undo_and_every_week():
    with App(docs=seed(), size=WIDE) as a:
        a.tab('week'); grab(a, 'thu-a', '2027-01-07', 600); eq(a.docs()['days/2027-01-07']['mv']['thu-a'], {'s': 600, 'e': 720}, 'moved for one day')
        eq(a.js('return location.hash'), '#week', 'a drag is not a click'); assert '10:00 to 12:00' in a.toast(), a.toast()
        a.undo(); eq(a.docs()['days/2027-01-07']['mv']['thu-a']['s'], 540, 'undo')
        grab(a, 'thu-a', '2027-01-07', 660); a.click('#toast button', 'Every week')
        b = a.docs()['settings/week']['blocks']['thu-a']; eq((b['s'], b['e']), (660, 780), 'every week'); eq(a.docs()['days/2027-01-07']['mv']['thu-a']['s'], 660, 'this week too')
        a.undo(); eq(a.docs()['settings/week']['blocks']['thu-a']['s'], 540, 'undo every week'); eq(a.docs()['days/2027-01-07']['mv']['thu-a']['s'], 540, 'and this week'); clean(a)


def test_drag_to_another_day_and_resize():
    with App(docs=seed(), size=WIDE) as a:
        a.tab('week'); grab(a, 'thu-a', '2027-01-08', 780); d = a.docs(); eq(d['days/2027-01-07']['skip']['thu-a'], True, 'gone on Thursday')
        x = list(d['days/2027-01-08']['extra'].values())[0]; eq((x['title'], x['s'], x['e'], x['project']), ('Alpha: build', 780, 900, 'alpha'), 'on Friday')
        a.undo(); eq(a.js("return [!!document.querySelector('.c[data-d=\"2027-01-07\"] [data-b=thu-a]'),document.querySelectorAll('.c[data-d=\"2027-01-08\"] button').length]"), [True, 1], 'undo')
        grab(a, 'thu-a', '2027-01-08', 780); a.click('#toast button', 'Every week'); w = a.docs()['settings/week']['blocks']
        n = [b for k, b in w.items() if k not in seed()['settings/week']['blocks']]; eq((n[0]['day'], n[0]['s'], w['thu-a']['until']), (4, 780, '2027-01-05'), 'every Friday, and the old one ends')
        grab(a, 'fri-b', '2027-01-08', 1080, edge=True); eq(a.docs()['days/2027-01-08']['mv']['fri-b'], {'s': 960, 'e': 1080}, 'longer'); clean(a)


def test_drag_task_onto_calendar():
    with App(docs=seed(**{'tasks/t1': {'title': 'First', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '2027-01-08', 'note': '', 'hours': 1.5}}), size=WIDE) as a:
        a.tab('week'); eq(a.text('.tt b'), ['First'], 'only my tasks'); a.js("document.querySelector('.wk').scrollIntoView({block:'start'})")
        x, y, w, h = box(a, '.tt'); drag(a, x + 20, y + 10, *col(a, '2027-01-07', 840 + 15))
        x = list(a.docs()['days/2027-01-07']['extra'].values())[0]; eq((x['title'], x['task'], x['e'] - x['s'], x['project']), ('First', 't1', 90, 'alpha'), 'planned'); eq(a.text('.tt b'), [], 'left the list')
        a.undo(); eq(a.text('.tt b'), ['First'], 'undo'); a.click('.tt'); eq(a.text('#sheet h2'), ['Edit task'], 'a click opens it'); clean(a)


def test_projects_side_by_side():
    with App(docs=seed(), size=WIDE) as a:
        a.tab('projects'); a.click('.pj', 'Alpha'); assert box(a, '.pside')[0] + box(a, '.pside')[2] <= box(a, '.pmain')[0], 'not beside each other'
        eq(a.text('.pn'), ['Alpha | 1', 'Beta | 1', 'Gamma'], 'projects and open tasks'); a.click('.pn', 'Gamma'); eq(a.text('h1'), ['Gamma'], 'opens'); eq(a.text('.pn[aria-current]'), ['Gamma'], 'marked'); clean(a)


def test_find_or_do():
    with App(docs=seed(), size=WIDE) as a:
        key(a, 'k', ctrlKey=True); assert len(a.text('[role=option]')) > 12; a.set('#pk', 'month'); key(a, 'Enter') if False else a.js("document.querySelector('.pal').requestSubmit()"); a.wait(.4); eq(a.text('h1'), ['January 2027'], 'command runs')
        key(a, 'k', ctrlKey=True); a.set('#pk', 'gamma'); a.js("document.querySelector('.pal').requestSubmit()"); a.wait(.4); eq(a.text('h1'), ['Gamma'], 'finds a project')
        key(a, 'k', ctrlKey=True); a.set('#pk', 'alpha'); key(a, 'ArrowDown'); eq(a.js("return [...document.querySelectorAll('[role=option]')].findIndex(x=>x.ariaSelected==='true')"), 1, 'arrow keys'); key(a, 'ArrowUp'); key(a, 'ArrowUp')
        a.js("document.querySelector('.pal').requestSubmit()"); a.wait(.4); eq(a.value('#qk-t'), 'alpha', 'last choice adds a task'); a.close()
        key(a, 'k', ctrlKey=True); a.set('#pk', 'first'); a.click('[role=option]', 'First'); a.wait(.3); eq(a.value('#f-title'), 'First', 'opens a task, and its form stays open'); clean(a)


# ---- quick add
def test_quick_add():
    with App(docs=seed(**{'projects/uni': {'name': 'Übung 2', 'area': 'Work', 'people': [], 'order': 9}})) as a:
        def line(s):
            key(a, 'n'); a.set('#qk-t', s); a.click('#sheet .b.k', 'Add task'); new = {k: v for k, v in a.docs().items() if k.startswith('tasks/') and k not in seen}; seen.update(new); return list(new.values())[0]
        seen = {k: 1 for k in a.docs()}
        want = [('Report tomorrow #beta 2h', 'Report', '2027-01-07', 'beta', 2), ('Call by Friday', 'Call', '2027-01-08', 'alpha', ''), ('Submit form 12 jan #gam', 'Submit form', '2027-01-12', 'gamma', ''),
                ('Pay fees 3/1', 'Pay fees', '2028-01-03', 'alpha', ''), ('Test in 2 weeks', 'Test', '2027-01-20', 'alpha', ''), ('Quiz next monday', 'Quiz', '2027-01-11', 'alpha', ''), ('Standup wed', 'Standup', '2027-01-13', 'alpha', ''),
                ('Fix sun sensor', 'Fix sun sensor', '', 'alpha', ''), ('Make monthly report', 'Make monthly report', '', 'alpha', ''), ('Check 31 feb thing', 'Check 31 feb thing', '', 'alpha', ''), ('Read chapter 5 #übung', 'Read chapter 5', '', 'uni', ''), ('Buy 10 bolts, today', 'Buy 10 bolts', '2027-01-06', 'alpha', '')]
        for s, title, due, proj, h in want:
            t = line(s); eq((t['title'], t['due'], t['project'], t['hours']), (title, due, proj, h), s)
        assert 'Added to Alpha, due Wed 6 Jan' in a.toast(), a.toast(); n = len(a.docs()); a.undo(); eq(len(a.docs()), n - 1, 'undo')
        key(a, 'n'); a.set('#qk-t', 'Plan today show'); a.set('#qk-d', '2027-01-09'); a.click('#sheet .b.k'); assert any(v.get('title') == 'Plan today show' and v['due'] == '2027-01-09' for v in a.docs().values()), 'a date set by hand wins'
        key(a, 'n'); a.set('#qk-t', 'x #nothing'); assert 'No project matches #nothing' in a.text('#qk-h')[0]; a.set('#qk-t', ' tomorrow '); a.click('#sheet .b.k'); assert 'Write what' in a.text('#ferr')[0]
        a.set('#qk-t', 'Big one friday'); a.click('#sheet button', 'More details'); eq((a.value('#f-title'), a.value('#f-due')), ('Big one', '2027-01-08'), 'carried to the full form'); a.close()
        for b, h in (('Block', 'Add block'), ('Exam', 'Add exam'), ('Days off', 'Add days off'), ('Goal', 'Add goal')): a.click('#fab'); a.click('#sheet fieldset button', b); eq(a.text('#sheet h2'), [h], b); a.close()
        clean(a)


def test_open_from_app_icon():
    with App(docs=seed()) as a:
        m = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'manifest.webmanifest'))); eq(m['shortcuts'][0]['url'], './?do=add', 'shortcut')
        a.wd('POST', '/url', {'url': a.url + '?do=add'}); a.wait(.8); eq(a.js("return [!!document.getElementById('qk-t'),location.search]"), [True, ''], 'quick add opens once'); clean(a)


def test_task_form_is_short():
    with App(docs=seed(**{'tasks/t1': {'title': 'First', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '2027-01-08', 'note': 'n'}})) as a:
        vis = "return [...document.querySelectorAll('#sheet input,#sheet select,#sheet textarea')].filter(x=>x.type!=='hidden'&&x.checkVisibility()).map(x=>x.name)"
        a.click('aside [data-a=task]', 'First'); assert 'note' in a.js(vis) and 'status' in a.js(vis), 'open when something is filled in'; a.close()
        a.tab('projects'); a.click('.pj', 'Alpha'); a.click('#nt'); eq(a.js(vis), ['title', 'project', 'due'], 'only three fields'); a.set('#f-title', 'X'); a.set('#f-hours', '0.1'); a.js("document.querySelector('#sheet form').requestSubmit()"); eq(a.js("return document.querySelector('#sheet details').open"), True, 'opens to show a wrong value'); clean(a)


# ---- phone
def test_phone_shows_one_day():
    with App(docs=seed(), size=PHONE) as a:
        a.tab('week'); vis = lambda: a.js("return [...document.querySelectorAll('.wk .c')].filter(x=>x.offsetWidth).map(x=>x.dataset.d)")
        eq(vis(), ['2027-01-06'], 'today'); assert '14:00 to 15:30' in a.text('.wk .c.sel')[0]
        a.click('.hd', 'Fri'); eq(vis(), ['2027-01-08'], 'tap a day'); eq(a.js('return location.hash'), '#week', 'stays in Week')
        def swipe(dx, dy=0): a.js("const e=document.querySelector('.wk .c.sel'),t=(x,y)=>new Touch({identifier:1,target:e,clientX:x,clientY:y});e.dispatchEvent(new TouchEvent('touchstart',{bubbles:true,touches:[t(250,300)]}));e.dispatchEvent(new TouchEvent('touchend',{bubbles:true,changedTouches:[t(250+a[0],300+a[1])]}))", dx, dy); a.wait(.1)
        if a.js("return typeof Touch!=='undefined'"):
            swipe(-120); eq(vis(), ['2027-01-09'], 'swipe left'); swipe(-60, 200); eq(vis(), ['2027-01-09'], 'scrolling is not a swipe'); swipe(-120); swipe(-120); eq(vis(), ['2027-01-11'], 'next week'); swipe(120); eq(vis(), ['2027-01-10'], 'and back')
        else: raise AssertionError('no touch events in this browser, so swiping was not tested')
        a.click('#od'); eq(a.text('h1'), ['Sun 10 Jan'], 'open the day'); a.tab('week')
        eq(box(a, '#cr')[2], 0, 'folded'); a.click('#mr'); assert box(a, '#cr')[2] > 0, 'More shows it'; clean(a)


def test_phone_hides_nothing_under_the_button():
    with App(docs=seed(), size=PHONE) as a:
        for p in ('today', 'week', 'projects', 'goals'):
            a.tab(p); a.js('scrollTo(0,1e6)'); a.wait(.1); f = box(a, '#fab'); b = box(a, '#rs' if p == 'today' else '#view > :last-child'); assert b[1] + b[3] <= f[1] + 1 or b[0] + b[2] <= f[0], (p, b, f)
        assert f[2] >= 44 and f[1] + f[3] <= box(a, 'nav')[1], 'above the menu'; clean(a)


# ---- both
def test_backup_buttons_only_on_today():
    for size in (PHONE, (1200, 1000)):
        with App(docs=seed(), sync=True, size=size) as a:
            a.set('#em', 'a@b.c'); a.set('#pw', 'secret'); a.click('#login .b.k'); a.wait()
            seen = lambda: [box(a, x)[2] > 0 for x in ('#bk', '#rs', '#so')]
            eq(seen(), [True] * 3, 'Today')
            for p in ('week', 'projects', 'goals', 'search', 'review', 'wrap'): a.js('location.hash=a[0]', p); a.wait(.2); eq(seen(), [False] * 3, p)
            a.js("location.hash='week'"); a.wd('POST', '/refresh', {}); a.wait(.8); eq(a.js('return location.hash'), '#week', 'still on Week'); eq(seen(), [False] * 3, 'after a reload on another page')
            a.js("location.hash='today'"); a.wait(.2); eq(seen(), [True] * 3, 'back on Today'); clean(a)


def test_month():
    x = {'settings/cal': {'off': {'h': {'name': 'Kite day', 'from': '2027-01-14', 'to': '2027-01-14', 'what': 'class'}}, 'dates': {'x': {'name': 'Midsems', 'from': '2027-02-20', 'to': '2027-02-28', 'kind': 'exam'}}, 'exams': {'e': {'title': 'Quiz', 'date': '2027-01-20', 's': 600, 'e': 660}}}}
    with App(docs=seed(**x)) as a:
        a.tab('week'); a.click('#vm'); n = lambda: a.js("return [...document.querySelectorAll('.mc')].length"); eq(n(), 35, 'five weeks')
        lab = a.js("return [...document.querySelectorAll('.mc')].map(x=>x.ariaLabel)"); assert 'Thu 14 Jan, Kite day' in lab and 'Wed 20 Jan, Quiz' in lab and 'Fri 8 Jan, First' in lab, lab
        a.click('#nw'); eq((a.text('h1'), n()), (['February 2027'], 28), 'February'); eq(a.js("return document.querySelectorAll('.mc.ex').length"), 9, 'exam days'); a.click('#nw'); eq(a.text('h1'), ['March 2027'], 'March')
        for _ in range(3): a.click('#pw')
        eq(a.text('h1'), ['December 2026'], 'back over new year'); a.click('#tw'); a.click('.mc[aria-label^="Thu 14 Jan"]'); eq(a.text('h1'), ['Thu 14 Jan'], 'opens a day'); a.tab('week'); a.click('#vw'); eq(a.text('h1'), ['4 Jan to 10 Jan'], 'week'); clean(a)


def test_area_colours():
    x = seed(); x['settings/week']['blocks']['g'] = dict(day=2, s=1020, e=1080, kind='project', title='Gamma', project='gamma')
    with App(docs=x) as a:
        a.tab('week'); c = lambda s: a.js("return getComputedStyle(document.querySelector(a[0])).backgroundColor", s)
        assert c('[data-b=thu-a]') == c('[data-b=fri-b]') != c('[data-b=g]'), 'same area same colour'; bars = a.text('.bar'); assert any(b.startswith('Work') for b in bars) and any(b.startswith('Home') for b in bars), bars
        a.tab('today'); eq(c('#bl-g i'), a.js("const e=document.createElement('i');e.className='project a1';document.body.append(e);return getComputedStyle(e).backgroundColor"), 'same colour on Today'); clean(a)


def test_empty_day():
    x = seed(); x['settings/week'] = {'blocks': {'l': dict(day=2, s=720, e=780, kind='break', title='Lunch')}}
    with App(docs=x) as a: assert 'Nothing planned' in a.text('#now')[0]; a.click('#pe'); eq(a.js("return document.getElementById('sheet').open"), True, 'plan form'); clean(a)


def test_exam_countdown():
    x = {'settings/cal': {'exams': {'e': {'title': 'AE1 midsem', 'date': '2027-01-16', 's': 600, 'e': 720}}}, 'days/2027-01-05': {'done': {'s1': True, 'tue-c': True}, 'extra': {'s1': dict(s=960, e=1080, kind='study', title='Study: AE1', project='study')}}}
    with App(docs=seed(**x)) as a:
        p = [t for t in a.text('.panel') if t.startswith('Exams')][0]; assert 'in 10 days' in p and '2 h studied for AE1' in p, p
        a.click('[data-a=studyx]'); eq(a.value('#f-title'), 'Study: AE1 midsem', 'plan study'); a.save(); assert any(b['kind'] == 'study' and b['title'] == 'Study: AE1 midsem' for b in a.docs()[DAY]['extra'].values()); clean(a)


def test_wrap_up():
    t = lambda n, due: {'title': n, 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': due, 'note': ''}
    x = {DAY: {'extra': {'x1': dict(s=960, e=1020, kind='project', title='Solder', project='alpha')}}, 'tasks/a': t('A', '2027-01-06'), 'tasks/b': t('B', '2027-01-04')}
    with App(now='2027-01-06T19:50', docs=seed(**x)) as a: eq(a.text('[data-a=wrap]'), [], 'not before 20:00')
    with App(now='2027-01-06T20:05', docs=seed(**x)) as a:
        a.click('[data-a=wrap]'); eq(a.text('h1'), ['Wrap up the day'], 'opens'); assert 'Solder' in a.text('.ms')[0]
        a.click('[data-a=tmr][data-id=a]'); eq(a.docs()['tasks/a']['due'], '2027-01-07', 'tomorrow'); a.undo(); a.click('#at'); d = a.docs(); eq((d['tasks/a']['due'], d['tasks/b']['due']), ('2027-01-07',) * 2, 'all'); a.undo(); eq(a.docs()['tasks/b']['due'], '2027-01-04', 'undo')
        a.click('[data-a=mdone]'); eq(a.text('.ms'), [], 'ticked'); a.click('#wd'); eq((a.text('h1'), a.text('[data-a=wrap]')), (['Wed 6 Jan'], []), 'finished'); clean(a)


if __name__ == '__main__':
    pick = sys.argv[1:]
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and (not pick or any(p in n for p in pick))]
    def run(t):
        try: t[1](); r = None
        except Exception as e: r = (str(e) + '\n  ' if isinstance(e, AssertionError) else '') + traceback.format_exc()
        print('%s %s%s' % ('FAIL' if r else 'PASS', t[0], '\n  ' + r if r else ''), flush=True); return not r
    with ThreadPoolExecutor(3) as ex: done = list(ex.map(run, tests))
    print('%d passed, %d failed' % (sum(done), len(done) - sum(done))); sys.exit(not all(done))
