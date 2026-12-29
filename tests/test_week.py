"""Week page, courses, meetings, semester, planning a project, Plan my week and the weekly summary.

Run: python3 tests/test_week.py [name filter]. All names are made up.
"""
import atexit, concurrent.futures, contextlib, datetime as dt, os, random, re, sys, threading, time, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import App, KEY, seed

NOW = '2027-01-06T13:00'  # a Wednesday; the week is Mon 4 to Sun 10 Jan
DN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


# ---------- an independent reading of the saved data ----------
def day_add(d, n): return (dt.date.fromisoformat(d) + dt.timedelta(n)).isoformat()
def dow(d): return dt.date.fromisoformat(d).weekday()
def week(m): return [day_add(m, i) for i in range(7)]


def off_all(docs, d):
    return any(not o.get('gone') and o['what'] == 'all' and o['from'] <= d <= o['to'] for o in docs.get('settings/cal', {}).get('off', {}).values())


def blocks(docs, d):
    """What the calendar must show on a date."""
    day, main, cal, out = docs.get('days/' + d, {}), docs.get('settings/main', {}), docs.get('settings/cal', {}), []
    offs = [o for o in cal.get('off', {}).values() if not o.get('gone') and o['from'] <= d <= o['to']]
    term = d >= (main.get('semStart') or '0') and (not main.get('semEnd') or d <= main['semEnd'])
    for i, b in docs.get('settings/week', {}).get('blocks', {}).items():
        if b.get('gone') or b['day'] != dow(d) or day.get('skip', {}).get(i) or b.get('until') and d > b['until'] and not day.get('done', {}).get(i): continue
        if b['kind'] in ('class', 'study') and not term: continue
        if any(o['what'] == 'all' for o in offs) or offs and b['kind'] == 'class': continue
        out.append({'id': i, **b, **day.get('mv', {}).get(i, {})})
    out += [{'id': i, **b, 'extra': 1} for i, b in day.get('extra', {}).items() if not b.get('gone')]
    out += [{'id': 'exam-' + i, 'kind': 'exam', 'project': '', **x} for i, x in cal.get('exams', {}).items() if not x.get('gone') and x['date'] == d]
    for b in out: b['done'] = bool(day.get('done', {}).get(b['id']))
    return sorted(out, key=lambda b: (b['s'], b['e']))


def mins(l): return sum(b['e'] - b['s'] for b in l)
def visible(docs, m): return [(d, b['id'], b['s'], b['e'], b['title'], b.get('project', ''), b['done']) for d in week(m) for b in blocks(docs, d)]
def of(docs, m, p): return [dict(b, d=d) for d in week(m) for b in blocks(docs, d) if b.get('project') == p and b['kind'] not in ('break', 'buffer')]
def autos(docs, m): return [dict(b, d=d) for d in week(m) for b in blocks(docs, d) if b.get('auto')]


def free(docs, d, frm, to, now=NOW, skip=lambda b: False):
    """Free gaps of a date inside a window, never before now."""
    if off_all(docs, d) or d < now[:10]: return []
    s, out = frm, []
    if d == now[:10]: s = max(s, int(now[11:13]) * 60 + int(now[14:16]) + 1)
    for b in blocks(docs, d):
        if skip(b): continue
        if b['s'] > s: out.append((s, min(b['s'], to)))
        s = max(s, b['e'])
    out.append((s, to))
    return [g for g in out if g[1] > g[0]]


# ---------- small helpers ----------
def ok(a): assert a.errors() == [], 'errors on the page: %s' % a.errors()
def eq(got, want, why): assert got == want, '%s: got %r, expected %r' % (why, got, want)
def blk(day, s, e, title='Fixed', kind='project', project='', **k): return dict(day=day, s=int(s * 60), e=int(e * 60), title=title, kind=kind, project=project, **k)
def x(s, e, title='Fixed', project='', **k): return dict(s=int(s * 60), e=int(e * 60), title=title, kind='project', project=project, **k)
def task(project, hours, due='', title='Job', **k): return dict(title=title, project=project, person='Me', status='todo', due=due, hours=hours, created='2027-01-01', note='', **k)


def bare(projects=('alpha', 'beta'), week_blocks=None, **extra):
    """An empty calendar with projects."""
    d = {'settings/main': {'semStart': '2027-01-04', 'track': '2027-01-04'}, 'settings/week': {'blocks': week_blocks or {}}}
    for i, p in enumerate(projects): d['projects/' + p] = {'name': p.title(), 'area': 'Work', 'people': [], 'outcome': '', 'order': i + 1}
    d.update(extra)
    return d


pages, mine = [], threading.local()


@contextlib.contextmanager
def page(now, docs):
    """A freshly loaded planner. Each thread keeps one browser, because starting one takes seconds."""
    if not hasattr(mine, 'app'): mine.app = App(now).__enter__(); pages.append(mine.app)
    a = mine.app; a.now = now; a.js('localStorage.clear();localStorage[a[0]]=JSON.stringify(a[1])', KEY, docs); a.load()
    yield a


@atexit.register
def close_pages():
    while pages: pages.pop().__exit__()


def reset(a, docs):
    """Swap the data without restarting the browser."""
    a.js('localStorage[a[0]]=JSON.stringify(a[1])', KEY, docs); a.load('week')


def col(a, i): return a.js("return [...document.querySelectorAll('.wk .c')[a[0]].children].map(b=>b.getAttribute('aria-label'))", i)


def pick_days(a, days):
    """Ticks exactly these days (0 = Monday) in an open form."""
    for k, on, off in a.js("return [...document.querySelectorAll('#sheet [data-day]')].map(e=>[+e.dataset.day,e.checked,e.disabled])"):
        if not off and on != (k in days): a.set('#sheet [data-day="%d"]' % k, k in days)


def open_auto(a, hours=None, wk=None, days=None, frm=None, to=None, only=False):
    a.click('#pa')
    if wk: a.set('#a-wk', wk)
    if days is not None: pick_days(a, days)
    if frm: a.set('#sheet [name=from]', frm)
    if to: a.set('#sheet [name=to]', to)
    if only:
        for p in a.js("return [...document.querySelectorAll('#sheet [data-p]')].filter(e=>e.value).map(e=>e.dataset.p)"):
            if p not in (hours or {}): a.set('[data-p="%s"]' % p, '')
    for p, h in (hours or {}).items(): a.set('[data-p="%s"]' % p, str(h))


def warns(a): return a.text('#a-out .hot')


# ---------- week grid ----------
def test_grid_and_navigation():
    with page(NOW, seed()) as a:
        a.tab('week')
        eq(a.text('h1'), ['4 Jan to 10 Jan'], 'title of this week')
        eq(col(a, 0), ['Mon 09:00 Alpha', 'Mon 14:00 AE1 lecture'], 'Monday column')
        eq(col(a, 2), ['Wed 12:30 Lunch', 'Wed 14:00 AE1 lecture'], 'Wednesday column')
        eq(a.text('.wk .hd.on'), ['Wed | 6'], 'today is marked')
        a.click('#nw'); eq(a.text('h1'), ['11 Jan to 17 Jan'], 'next week'); eq(a.text('.wk .hd.on'), [], 'today is not in next week')
        a.click('#nw'); eq(a.text('h1'), ['18 Jan to 24 Jan'], 'two weeks ahead')
        a.click('#tw'); eq(a.text('h1'), ['4 Jan to 10 Jan'], 'This week')
        a.click('#pw'); eq(a.text('h1'), ['28 Dec to 3 Jan'], 'previous week')
        eq(col(a, 0), ['Mon 09:00 Alpha'], 'no class before the semester starts')
        eq(col(a, 1), [], 'no class or study before the semester starts')
        ok(a)


def test_tap_a_day():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('.wk .hd', 'Fri')
        eq(a.text('h1'), ['Fri 8 Jan'], 'tapping Friday opens it')
        a.tab('week'); a.click('#nw'); a.click('.wk .c button[aria-label="Mon 14:00 AE1 lecture"]')
        eq(a.text('h1'), ['Mon 11 Jan'], 'tapping a block of next week opens its day')
        a.tab('week'); a.click('#tw'); a.click('.wk .hd.on')
        eq(a.text('h1'), ['Wed 6 Jan'], 'tapping today opens today')
        ok(a)


# ---------- courses and meetings ----------
def test_course_add_edit():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#cr')
        eq(a.text('.crs b'), ['AE1', 'CS2'], 'courses in the list')
        a.click('[data-nw]'); a.set('#c-nm', 'MA3'); pick_days(a, [1, 4])
        eq((a.value('[data-s=x]'), a.value('[data-e=x]')), ('09:00', '10:30'), 'first times')
        a.set('[data-s=x]', '11:30'); eq(a.value('[data-e=x]'), '13:00', 'the end follows the start')
        eq(a.save(), None, 'saving a course')
        eq((col(a, 1)[1], col(a, 4)[0]), ('Tue 11:30 MA3', 'Fri 11:30 MA3'), 'course in the grid')
        # rename, drop Friday, add Saturday with its own time
        a.click('#cr'); a.click('[data-ed="MA3"]'); a.set('#c-nm', 'MA4'); pick_days(a, [1, 5]); a.set('#s-mode', 'own')
        a.set('[data-s="5"]', '08:00'); a.set('[data-e="5"]', '09:15'); eq(a.save(), None, 'saving an edited course')
        a.click('#cr'); eq([t for t in a.text('.crs > div:first-child') if t.startswith('MA')], ['MA4 | Tue 11:30 to 13:00, Sat 08:00 to 09:15'], 'edited course'); a.close()
        eq((col(a, 4), col(a, 5)), (['Fri 16:00 Beta'], ['Sat 08:00 MA4']), 'grid after the edit')
        # back to one time
        a.click('#cr'); a.click('[data-ed="MA4"]'); eq(a.value('#s-mode'), 'own', 'different times are remembered')
        a.set('#s-mode', 'same'); a.set('[data-s=x]', '08:00'); a.set('[data-e=x]', '09:00'); eq(a.save(), None, 'same time')
        eq((col(a, 1)[0], col(a, 5)), ('Tue 08:00 MA4', ['Sat 08:00 MA4']), 'one time for both days')
        # renaming keeps the rest of a longer title
        a.click('#cr'); a.click('[data-ed="AE1"]'); a.set('#c-nm', 'AE9'); eq(a.save(), None, 'rename')
        eq((col(a, 0)[1], col(a, 2)[1]), ('Mon 14:00 AE9 lecture', 'Wed 14:00 AE9 lecture'), 'renamed blocks')
        ok(a)


def test_course_refusals_remove_put_back():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#cr'); a.click('[data-nw]'); a.set('#c-nm', 'ae1'); pick_days(a, [5])
        assert 'already have a course' in (a.save() or ''), 'a second AE1 must be refused'
        a.set('#c-nm', 'ZZ1'); pick_days(a, []); eq(a.save(), 'Choose at least one day.', 'no day')
        pick_days(a, [5]); a.set('[data-e=x]', '09:00'); eq(a.save(), 'The end must be after the start.', 'end = start')
        a.set('[data-e=x]', ''); eq(a.save(), 'Fill in every time.', 'empty time')
        a.set('[data-e=x]', '10:00'); a.set('#c-nm', '   '); eq(a.save(), 'Write the course name.', 'blank name')
        a.close(); before = a.docs()['settings/week']
        a.click('#cr'); a.click('[data-rm="AE1"]'); eq(a.text('[data-bk]'), ['Put back'], 'AE1 is under Removed'); a.close()
        eq((col(a, 0), col(a, 2)), (['Mon 09:00 Alpha', 'Mon 14:00 AE1 lecture'], ['Wed 12:30 Lunch']), 'removed from today on, past days stay')
        a.click('#nw'); eq((col(a, 0), col(a, 2)), (['Mon 09:00 Alpha'], ['Wed 12:30 Lunch']), 'removed from next week'); a.click('#tw')
        a.click('#cr'); a.click('[data-nw]'); a.set('#c-nm', 'AE1'); pick_days(a, [5])
        assert 'Removed' in (a.save() or ''), 'a removed name must point to Removed'
        a.close(); a.click('#cr'); a.click('[data-ed="CS2"]'); a.set('#c-nm', 'AE1')
        assert 'already have' in (a.save() or ''), 'renaming to a used name must be refused'
        a.close(); a.click('#cr'); a.click('[data-bk="AE1"]'); a.close()
        eq((col(a, 0)[1], col(a, 2)[1]), ('Mon 14:00 AE1 lecture', 'Wed 14:00 AE1 lecture'), 'put back')
        for i, b in before['blocks'].items(): eq({k: v for k, v in a.docs()['settings/week']['blocks'][i].items() if k not in ('gone', 'until', 'off')}, b, 'block ' + i)
        ok(a)


def test_course_overlap_warning():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#cr'); a.click('[data-nw]'); pick_days(a, [0]); a.set('[data-s=x]', '11:00'); a.set('[data-e=x]', '14:00')
        eq(a.text('#s-note'), [''], 'touching blocks do not overlap')
        a.set('[data-e=x]', '14:30'); eq(a.text('#s-note'), ['Overlaps with AE1 lecture on Mon.'], 'overlap')
        a.close(); a.click('#cr'); a.click('[data-ed="AE1"]'); eq(a.text('#s-note'), [''], 'a course does not overlap itself')
        ok(a)


def test_start_time_retyped():
    """Emptying the start (Backspace in a time field) and typing a new one keeps the length."""
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#cr'); a.click('[data-nw]'); pick_days(a, [5])
        a.set('[data-s=x]', ''); a.set('[data-s=x]', '10:00')
        eq(a.value('[data-e=x]'), '11:30', 'end of a 1.5 h course after the start was cleared and typed again')
        ok(a)


def test_meeting_weekly():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#mt'); eq(a.text('#sheet .dim'), ['No meetings yet.'], 'empty list')
        a.click('[data-nw]'); a.set('#c-nm', 'Team sync'); pick_days(a, range(6)); a.set('[data-s=x]', '08:00'); a.set('[data-e=x]', '08:30')
        eq(a.save(), None, 'saving a meeting')
        for i in range(6): eq(col(a, i)[0], DN[i] + ' 08:00 Team sync', 'meeting on ' + DN[i])
        eq(col(a, 6), [], 'no meeting on Sunday')
        a.click('#nw'); eq(col(a, 5), ['Sat 08:00 Team sync'], 'next week too'); a.click('#tw')
        a.click('#cr'); eq(a.text('.crs b'), ['AE1', 'CS2'], 'a meeting is not a course'); a.close()
        a.click('#mt'); a.click('[data-nw]'); a.set('#c-nm', 'team SYNC'); pick_days(a, [6]); assert 'already have a meeting' in (a.save() or ''), 'duplicate meeting'
        a.close(); a.click('#mt'); a.click('[data-ed="Team sync"]'); assert a.value('#c-wh') is None, 'an edit applies to every week'
        a.set('#c-nm', 'Stand-up'); pick_days(a, [0]); eq(a.save(), None, 'edit'); eq((col(a, 0)[0], col(a, 5)), ('Mon 08:00 Stand-up', []), 'edited meeting')
        a.click('#mt'); a.click('[data-rm="Stand-up"]'); a.close(); a.click('#nw'); eq(col(a, 0)[0], 'Mon 09:00 Alpha', 'removed'); a.click('#tw')
        a.click('#mt'); a.click('[data-bk="Stand-up"]'); a.close(); eq(col(a, 0)[0], 'Mon 08:00 Stand-up', 'put back')
        eq(col(a, 5), [], 'days dropped in an edit stay dropped after Put back')
        ok(a)


def test_meeting_one_week():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#mt'); a.click('[data-nw]'); a.set('#c-nm', 'Visit'); a.set('#c-wh', '2027-01-04')
        eq(a.js("return [...document.querySelectorAll('[data-day]')].map(e=>e.disabled)"), [True, True] + [False] * 5, 'days before today are disabled')
        a.set('#c-wh', '2027-01-11'); pick_days(a, [0]); a.set('[data-s=x]', '10:00'); a.set('[data-e=x]', '11:30')
        eq(a.text('#s-note'), ['Overlaps with Alpha on Mon.'], 'overlap in that week')
        eq(a.save(), None, 'saving'); eq(a.text('h1'), ['11 Jan to 17 Jan'], 'the week of the meeting is shown')
        assert 'Mon 10:00 Visit' in col(a, 0), 'the meeting is in its week'
        a.undo(); assert 'Mon 10:00 Visit' not in col(a, 0), 'undo removes it'
        a.click('#mt'); a.click('[data-nw]'); a.set('#c-nm', 'Visit'); a.set('#c-wh', '2027-01-11'); pick_days(a, [0]); a.save()
        a.click('#nw'); eq(col(a, 0), ['Mon 09:00 Alpha', 'Mon 14:00 AE1 lecture'], 'not in the week after')
        ok(a)


# ---------- semester ----------
def test_semester_dates():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#sm'); a.click('[data-ed=sem]'); a.set('#f-semStart', '2027-01-05'); a.set('#f-semEnd', '2027-01-04')
        eq(a.save(), 'The last day must be after the first day.', 'end before start')
        a.set('#f-semEnd', '2027-01-12'); eq(a.save(), None, 'saving dates')
        eq(col(a, 0), ['Mon 09:00 Alpha'], 'no class the day before the start')
        eq(col(a, 1), ['Tue 10:00 CS2 lecture', 'Tue 21:00 Study: classes'], 'class and study on the first day')
        a.click('#nw'); eq(col(a, 1), ['Tue 10:00 CS2 lecture', 'Tue 21:00 Study: classes'], 'class and study on the last day')
        eq((col(a, 2), col(a, 3)), (['Wed 12:30 Lunch'], ['Thu 09:00 Alpha: build']), 'only other blocks after the last day')
        a.click('#sm'); a.click('[data-ed=sem]'); a.set('#f-semEnd', ''); eq(a.save(), None, 'clearing the end')
        assert 'Wed 14:00 AE1 lecture' in col(a, 2), 'without an end the classes go on'
        ok(a)


def test_exams():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#sm'); a.click('[data-ed=exam]'); a.set('#f-title', 'AE1 midsem'); a.set('#f-date', '2027-01-08'); a.set('#f-s', '12:00'); a.set('#f-e', '11:00')
        eq(a.save(), 'The end must be after the start.', 'invalid exam times')
        a.set('#f-e', '14:00'); eq(a.save(), None, 'saving an exam'); eq(col(a, 4)[0], 'Fri 12:00 AE1 midsem', 'exam in the grid')
        a.tab('today'); assert any('AE1 midsem' in t and 'in 2 days' in t for t in a.text('aside .task')), 'exam under Coming up'
        a.click('aside [data-a=exam]', 'AE1 midsem'); a.set('#f-date', '2027-01-06'); a.set('#f-s', '16:00'); a.set('#f-e', '18:00'); eq(a.save(), None, 'moving it')
        assert any('AE1 midsem' in t for t in a.text('.day li')), 'exam in the list of today'
        a.click('.day [data-a=block]', 'AE1 midsem'); eq(a.value('#f-s'), '16:00', 'the block opens the exam')
        a.click('#sheet [data-i="0"]'); assert not any('midsem' in t for t in a.text('.day li, aside .task')), 'removed exam is gone'
        a.undo(); assert any('midsem' in t for t in a.text('.day li')), 'undo brings it back'
        ok(a)


def test_days_off():
    with page(NOW, seed(**{'days/2027-01-11': {'extra': {'m1': x(17, 18, 'Extra talk')}}})) as a:
        a.tab('week'); a.click('#sm'); a.click('[data-ed=off]'); a.set('#f-name', 'Kite day'); a.set('#f-from', '2027-01-11'); a.set('#f-to', '2027-01-10')
        eq(a.save(), 'The last day must be after the first day.', 'invalid range')
        a.set('#f-to', '2027-01-13'); eq(a.save(), None, 'only classes off'); a.click('#nw')
        eq((col(a, 0), col(a, 1), col(a, 2)), (['Mon 09:00 Alpha', 'Mon 17:00 Extra talk'], ['Tue 21:00 Study: classes'], ['Wed 12:30 Lunch']), 'only classes stop')
        eq([t.endswith('Off') for t in a.text('.wk .hd')], [True] * 3 + [False] * 4, 'days marked Off')
        a.click('#sm'); a.click('[data-ed=off][data-id]'); a.set('#f-what', 'all'); eq(a.save(), None, 'everything off')
        eq((col(a, 0), col(a, 1), col(a, 2)), (['Mon 17:00 Extra talk'], [], []), 'the weekly calendar stops, added blocks stay')
        eq(col(a, 3), ['Thu 09:00 Alpha: build'], 'the day after is normal')
        a.click('#sm'); a.click('[data-ed=off][data-id]'); a.set('#f-to', ''); eq(a.save(), None, 'one day'); eq(col(a, 1)[0], 'Tue 10:00 CS2 lecture', 'Tuesday is back')
        a.click('#sm'); a.click('[data-ed=off][data-id]'); a.click('#sheet [data-i="0"]'); eq(col(a, 0)[0], 'Mon 09:00 Alpha', 'removed day off')
        a.undo(); eq(col(a, 0), ['Mon 17:00 Extra talk'], 'undo brings the day off back')
        ok(a)


# ---------- plan a project ----------
def test_plan_project_hours_and_week():
    docs = seed(); docs['projects/alpha']['hours'] = 7
    with page(NOW, docs) as a:
        a.tab('week'); eq([t for t in a.text('.pj') if t.startswith('Alpha')], ['Alpha | 4 h of 7 h'], 'hours of Alpha')
        a.click('.pj[data-id=alpha]'); eq(a.value('#p-hr'), '3', 'hours still missing are filled in')
        eq(a.js("return [...document.querySelectorAll('[data-day]')].map(e=>e.disabled)"), [True, True] + [False] * 5, 'past days are disabled')
        eq(a.save(), 'Choose at least one day.', 'no day')
        pick_days(a, [4]); eq((a.value('[data-s=x]'), a.value('[data-e=x]')), ('18:00', '21:00'), '3 h on one day')
        pick_days(a, [4, 5]); eq(a.value('[data-e=x]'), '19:30', '3 h over two days')
        a.set('#p-hr', '4'); eq(a.value('[data-e=x]'), '20:00', '4 h over two days'); eq(a.text('#s-note'), ['4 h chosen of 4 h'], 'note')
        a.set('[data-s=x]', '16:30'); eq(a.value('[data-e=x]'), '18:30', 'end follows the start')
        assert 'Overlaps with Beta on Fri.' in a.text('#s-note')[0], 'overlap note'
        a.set('[data-e=x]', '17:30'); assert '2 h still to place' in a.text('#s-note')[0], 'missing hours are shown'
        before = visible(a.docs(), '2027-01-04'); eq(a.save(), None, 'saving')
        eq([(b['d'], b['s'], b['e']) for b in of(a.docs(), '2027-01-04', 'alpha')][-2:], [('2027-01-08', 990, 1050), ('2027-01-09', 990, 1050)], 'saved blocks')
        eq([t for t in a.text('.pj') if t.startswith('Alpha')], ['Alpha | 6 h of 7 h'], 'x of y updates')
        a.click('#nw'); eq([t for t in a.text('.pj') if t.startswith('Alpha')], ['Alpha | 4 h of 7 h'], 'next week is not changed'); a.click('#tw')
        a.undo(); eq(visible(a.docs(), '2027-01-04'), before, 'undo')
        ok(a)


def test_plan_project_every_week_and_find():
    with page(NOW, seed()) as a:
        a.tab('week'); a.click('#pp'); a.set('#p-pr', 'gamma'); a.set('#p-wh', 'every')
        eq(a.js("return [...document.querySelectorAll('[data-day]')].some(e=>e.disabled)"), False, 'every day can be used every week')
        pick_days(a, [0, 5]); a.set('#p-hr', '2'); a.set('[data-s=x]', '14:30'); assert 'AE1 lecture on Mon' in a.text('#s-note')[0], 'overlap with the weekly calendar'
        eq(a.save(), None, 'saving'); a.click('#nw'); assert 'Sat 14:30 Gamma' in col(a, 5), 'also next week'
        a.undo(); assert 'Sat 14:30 Gamma' not in col(a, 5), 'undo'
        a.click('#tw'); a.click('#pp'); a.set('#p-pr', 'gamma'); a.click('#s-find'); eq(a.text('#ferr'), ['Enter the hours first.'], 'find without hours')
        a.set('#p-hr', '5'); a.click('#s-find'); note = a.text('#s-note')[0]
        assert 'Overlaps' not in note and note.startswith('5 h chosen of 5 h'), 'free times must cover 5 h and not overlap: ' + note
        docs = a.docs(); eq(a.save(), None, 'saving free times'); new = of(a.docs(), '2027-01-04', 'gamma'); eq(mins(new), 300, 'minutes')
        for b in new: assert any(s <= b['s'] and b['e'] <= e for s, e in free(docs, b['d'], 540, 1260)), 'not a free time: %s' % b
        ok(a)


def test_plan_project_hours_follow_the_week():
    docs = bare(week_blocks={}); docs['projects/alpha']['hours'] = 4; docs['days/2027-01-05'] = {'extra': {'m1': x(9, 11, 'Alpha', 'alpha')}}
    with page(NOW, docs) as a:
        a.tab('week'); a.click('.pj[data-id=alpha]'); eq(a.value('#p-hr'), '2', 'this week')
        a.set('#p-wh', '2027-01-11'); eq(a.value('#p-hr'), '4', 'nothing is planned next week, so all 4 h are missing there')
        ok(a)


# ---------- plan my week ----------
def test_auto_basic_and_undo():
    docs = seed(**{'days/2027-01-07': {'extra': {'mine': x(15, 16, 'Mine', 'gamma')}}})
    with page(NOW, docs) as a:
        a.tab('week'); before = a.docs(); open_auto(a, {'alpha': 8, 'beta': 3, 'gamma': 2}); eq(warns(a), [], 'there is room')
        a.close(); eq(a.docs(), before, 'nothing is saved before Add to calendar')
        open_auto(a, {'alpha': 8, 'beta': 3, 'gamma': 2}); eq(a.save(), None, 'saving'); docs2 = a.docs()
        for p, h in (('alpha', 8), ('beta', 3), ('gamma', 2)): eq(mins(of(docs2, '2027-01-04', p)), h * 60, 'minutes of ' + p)
        check_blocks(before, docs2, '2027-01-04', {0, 1, 2, 3, 4, 5}, 540, 1260, NOW)
        a.undo(); eq(visible(a.docs(), '2027-01-04'), visible(before, '2027-01-04'), 'undo restores the week')
        ok(a)


def test_auto_rerun_keeps_yours():
    A = dict(auto=True)
    docs = bare(**{'days/2027-01-05': {'extra': {'past': x(9, 10, 'Alpha', 'alpha', **A)}},
                   'days/2027-01-06': {'extra': {'running': x(12.5, 13.5, 'Alpha', 'alpha', **A), 'done': x(20, 21, 'Alpha', 'alpha', **A)}, 'done': {'done': True}},
                   'days/2027-01-07': {'extra': {'old': x(9, 11, 'Alpha', 'alpha', **A), 'edit': x(12, 13, 'Alpha', 'alpha', **A), 'man': x(14, 15, 'Alpha', 'alpha')}},
                   'days/2027-01-14': {'extra': {'later': x(9, 10, 'Alpha', 'alpha', **A)}}})
    with page(NOW, docs) as a:
        a.click('#nd'); a.click('.day [data-id=edit]'); a.set('#f-title', 'Alpha, edited'); eq(a.save(), None, 'editing an automatic block')
        a.tab('week'); before = a.docs(); open_auto(a, {'alpha': 8}); assert 'replaces the earlier automatic plan' in a.text('#a-out')[0], 'says that it replaces'
        eq(a.save(), None, 'saving'); ids = {b['id'] for b in of(a.docs(), '2027-01-04', 'alpha')}
        assert {'past', 'running', 'done', 'edit', 'man'} <= ids and 'old' not in ids, 'wrong blocks kept: %s' % ids
        eq(mins(of(a.docs(), '2027-01-04', 'alpha')), 480, 'total'); eq([b['id'] for b in of(a.docs(), '2027-01-11', 'alpha')], ['later'], 'another week is not touched')
        a.undo(); eq(visible(a.docs(), '2027-01-04'), visible(before, '2027-01-04'), 'undo restores the replaced block')
        open_auto(a, {}, only=True); eq(a.save(), None, 'empty hours remove the automatic blocks'); assert 'old' not in {b['id'] for b in of(a.docs(), '2027-01-04', 'alpha')}, 'old automatic block'
        open_auto(a, {}, only=True); eq(a.save(), 'There is nothing to add yet.', 'nothing to do')
        ok(a)


def test_auto_due_dates():
    docs = bare(**{'tasks/a': task('alpha', 3, '2027-01-07', 'Soon'), 'tasks/b': task('alpha', 4, '2027-01-09', 'Later'), 'tasks/c': task('beta', 2, '2027-01-08', 'Middle'),
                   'tasks/d': task('beta', 5, '2027-01-08', 'Ravi job', ) | {'person': 'Ravi'}, 'tasks/e': task('beta', 5, '2027-01-08', 'Finished') | {'status': 'done'}})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, frm='14:00', to='17:00'); eq((a.value('[data-p=alpha]'), a.value('[data-p=beta]')), ('7', '2'), 'hours come from my open tasks')
        eq(warns(a), [], 'all of it fits'); eq(a.save(), None, 'saving'); got = {}
        for b in autos(a.docs(), '2027-01-04'): got.setdefault(b['title'], []).append(b)
        eq({k: mins(v) for k, v in got.items()}, {'Alpha: Soon': 180, 'Alpha: Later': 240, 'Beta: Middle': 120}, 'time per task')
        for t, due in (('Alpha: Soon', '07'), ('Alpha: Later', '09'), ('Beta: Middle', '08')): assert max(b['d'] for b in got[t]) <= '2027-01-' + due, t + ' is after its due date'
        ok(a)


def test_auto_warnings():
    docs = bare(**{'tasks/a': task('alpha', 5, '2027-01-07', 'Big')})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, frm='14:00', to='16:00', days=[2, 3, 4])
        eq(warns(a), ['Big is due Thu 7 Jan, but 1 h of it does not fit before then.'], '4 h are free before the due date'); a.close()
        open_auto(a, {'alpha': 3}); eq(warns(a), ['Big is due Thu 7 Jan, but 2 h of it is not covered. Give Alpha more hours.'], 'fewer hours than the task needs'); a.close()
        open_auto(a, {'alpha': 5, 'beta': 10}, days=[4], frm='09:00', to='12:00')
        lack = [float(n) for n in re.findall(r'([\d.]+) h of (?:Alpha|Beta)', ' '.join(warns(a)))]; eq(sum(lack), 12, '15 h asked, 3 h free, so 12 h have no room'); a.close()
        open_auto(a, {'alpha': 1}, days=[]); assert any('No room for 1 h of Alpha' in w for w in warns(a)), 'no day chosen'
        ok(a)


def test_auto_day_off():
    off = lambda what: {'settings/cal': {'off': {'o': {'name': 'Kite day', 'from': '2027-01-07', 'to': '2027-01-08', 'what': what}}}}
    with page(NOW, bare(**off('all'))) as a:
        a.tab('week'); open_auto(a, {'alpha': 12}, frm='09:00', to='18:00'); eq(a.save(), None, 'saving')
        eq({b['d'] for b in autos(a.docs(), '2027-01-04')}, {'2027-01-06', '2027-01-09'}, 'days used around a day off'); eq(mins(autos(a.docs(), '2027-01-04')), 720, 'minutes')
        reset(a, bare(**off('class'))); open_auto(a, {'alpha': 12}, days=[3, 4], frm='09:00', to='18:00'); eq(a.save(), None, 'saving'); eq({b['d'] for b in autos(a.docs(), '2027-01-04')}, {'2027-01-07', '2027-01-08'}, 'a day without classes can be used')
        ok(a)


def test_auto_keep_hours():
    with page(NOW, bare()) as a:
        a.tab('week'); open_auto(a, {'alpha': 5}); eq(a.save(), None, 'saving'); assert not a.docs()['projects/alpha'].get('hours'), 'hours are not kept unless asked'
        open_auto(a, {'alpha': 5, 'beta': 1.5}); a.set('#sheet [name=keep]', True); eq(a.save(), None, 'saving')
        eq((a.docs()['projects/alpha']['hours'], a.docs()['projects/beta']['hours'], a.docs()['projects/alpha']['name']), (5, 1.5, 'Alpha'), 'weekly hours')
        eq(a.text('.pj .num'), ['5 h of 5 h', '1.5 h of 1.5 h'], 'x of y'); a.click('#nw'); eq(a.text('.pj .num'), ['0 h of 5 h', '0 h of 1.5 h'], 'next week')
        a.click('#pa'); eq((a.value('[data-p=alpha]'), a.value('[data-p=beta]')), ('5', '1.5'), 'filled in next time')
        ok(a)


def test_auto_undo_also_restores_kept_hours():
    docs = bare(); docs['projects/alpha']['hours'] = 2
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, {'alpha': 6}); a.set('#sheet [name=keep]', True); eq(a.save(), None, 'saving'); a.undo()
        eq(a.docs()['projects/alpha'].get('hours'), 2, 'weekly hours after Undo'); ok(a)


def test_auto_future_week_loose_task():
    """An undated 3 h task planned this week is not planned again next week."""
    with page(NOW, bare(**{'tasks/a': task('alpha', 3)})) as a:
        a.tab('week'); open_auto(a); eq(a.value('[data-p=alpha]'), '3', 'this week'); eq(a.save(), None, 'saving')
        open_auto(a, wk='2027-01-11'); eq(a.value('[data-p=alpha]'), '', 'next week, when this week covers it'); ok(a)


def test_auto_future_week_dated_task():
    """A task due next week that already has its time this week is not planned again."""
    docs = bare(**{'tasks/a': task('alpha', 4, '2027-01-13', 'Report'), 'days/2027-01-08': {'extra': {'m1': x(9, 13, 'Alpha', 'alpha')}}})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, wk='2027-01-11'); a.save(); n = mins(of(a.docs(), '2027-01-04', 'alpha')) + mins(of(a.docs(), '2027-01-11', 'alpha'))
        eq(n, 240, 'minutes in the calendar for one 4 h task'); ok(a)


def test_auto_future_week_other_task_does_not_count():
    """Time planned this week for a task due this week must not count for a task due next week."""
    docs = bare(**{'tasks/a': task('alpha', 3, '2027-01-08', 'Early'), 'tasks/b': task('alpha', 3, '2027-01-12', 'Late'), 'days/2027-01-07': {'extra': {'m1': x(9, 12, 'Alpha: Early', 'alpha')}},
                   'tasks/c': task('beta', 3, '2027-01-12', 'Other')})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, wk='2027-01-11', frm='09:00', to='12:00'); eq((a.value('[data-p=alpha]'), a.value('[data-p=beta]')), ('3', '3'), 'hours next week')
        eq(a.save(), None, 'saving'); late = [b for b in of(a.docs(), '2027-01-11', 'alpha') if b['d'] <= '2027-01-12']
        eq(mins(late), 180, 'minutes for Late on or before its due date (Mon and Tue have 6 free hours for 6 h of work)'); ok(a)


def test_auto_prefilled_hours_can_be_saved():
    """45 minutes planned this week leave 2.25 h of a 3 h task; the form must accept its own number."""
    docs = bare(**{'tasks/a': task('alpha', 3), 'days/2027-01-08': {'extra': {'m1': x(9, 9.75, 'Alpha', 'alpha')}}})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a, wk='2027-01-11'); v = a.value('[data-p=alpha]'); eq(a.save(), None, 'saving the prefilled %s h' % v); ok(a)


def test_auto_done_work_counts_for_the_task():
    docs = bare(**{'tasks/a': task('alpha', 6, '2027-01-08', 'Report'), 'days/2027-01-05': {'extra': {'p': x(9, 11, 'Alpha: Report', 'alpha', auto=True)}, 'done': {'p': True}}})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a); eq(a.value('[data-p=alpha]'), '6', 'hours')
        eq(warns(a), [], '2 h are done and 4 h are being planned, so the 6 h task is covered'); ok(a)


def test_auto_overdue_task_does_not_hide_other_time():
    """2 h overdue and 2 h due tomorrow, with 2 h tomorrow and 2 h on Saturday in the calendar: all covered."""
    docs = bare(**{'tasks/a': task('alpha', 2, '2027-01-05', 'Overdue'), 'tasks/b': task('alpha', 2, '2027-01-07', 'Tomorrow'),
                   'days/2027-01-07': {'extra': {'m1': x(9, 11, 'Alpha', 'alpha')}}, 'days/2027-01-09': {'extra': {'m2': x(9, 11, 'Alpha', 'alpha')}}})
    with page(NOW, docs) as a:
        a.tab('week'); open_auto(a); eq(a.value('[data-p=alpha]'), '4', 'hours'); eq(warns(a), [], 'warnings when everything is covered'); ok(a)


def check_blocks(before, after, m, days, frm, to, now):
    """Rules for every new automatic block. Returns the new blocks."""
    had = {(d, b['id']) for d in week(m) for b in blocks(before, d)}
    new = [b for b in autos(after, m) if (b['d'], b['id']) not in had]
    for b in new:
        assert dow(b['d']) in days, 'day was not chosen: %s' % b
        assert frm <= b['s'] < b['e'] <= to, 'outside the times: %s' % b
        assert '%sT%02d:%02d' % (b['d'], b['s'] // 60, b['s'] % 60) > now, 'in the past: %s' % b
        assert not off_all(before, b['d']), 'on a day off: %s' % b
        for o in blocks(after, b['d']): assert o['id'] == b['id'] or o['e'] <= b['s'] or b['e'] <= o['s'], 'overlap: %s and %s' % (b, o)
    return new


def scenario(r, now):
    """Random calendar, tasks and form values."""
    m = day_add(now[:10], -dow(now[:10])); wk = r.choice([m, m, day_add(m, 7)]); names = ['alpha', 'beta', 'gamma']; docs = bare(names)
    for i in range(r.randint(0, 10)):
        s = r.randrange(480, 1320, 15); docs['settings/week']['blocks']['w%d' % i] = dict(day=r.randrange(7), s=s, e=min(1440, s + r.choice([15, 25, 50, 60, 90, 180])), kind=r.choice(['class', 'study', 'break', 'project', 'meeting', 'buffer']), title='W%d' % i, project=r.choice(['', *names]))
    for i in range(r.randint(0, 9)):
        d, s = day_add(m, r.randrange(14)), r.randrange(480, 1320, 15); day = docs.setdefault('days/' + d, {'extra': {}, 'done': {}})
        day['extra']['e%d' % i] = dict(s=s, e=min(1440, s + r.choice([20, 45, 60, 120])), kind='project', title='E%d' % i, project=r.choice(names), auto=r.random() < .6)
        if r.random() < .25: day['done']['e%d' % i] = True
    for i in range(r.randint(0, 5)): docs['tasks/t%d' % i] = task(r.choice(names), r.choice([.5, 1, 1.5, 3, 5, 8]), r.choice(['', *[day_add(m, n) for n in range(-2, 14)]]), 'T%d' % i)
    if r.random() < .4: docs['settings/cal'] = {'off': {'o': {'name': 'Off', 'from': day_add(wk, r.randrange(7)), 'to': day_add(wk, 6), 'what': r.choice(['all', 'class'])}}, 'exams': {'x': {'title': 'Exam', 'date': day_add(wk, r.randrange(7)), 's': 600, 'e': 780}}}
    frm = r.choice([480, 540, 615, 840]); to = frm + r.choice([60, 180, 420, 600])
    return docs, wk, set(r.sample(range(7), r.randint(1, 7))), frm, to, {p: r.choice([0, .5, 1, 2.5, 4, 9, 20]) for p in names}


DRIVE = r"""const [key,docs,wk,days,from,to,hours]=a,w=ms=>new Promise(r=>setTimeout(r,ms)),dl=document.getElementById('sheet'),out={};
const fire=e=>e.dispatchEvent(new Event('input',{bubbles:true})),rd=()=>JSON.parse(localStorage[key]);
const run=async()=>{document.getElementById('pa').click();const f=dl.querySelector('form'),el=f.elements;el.wk.value=wk;fire(el.wk);el.from.value=from;fire(el.from);el.to.value=to;fire(el.to);
for(let k=0;k<7;k++){const c=f.querySelector('[data-day="'+k+'"]');if(!c.disabled&&c.checked!==days.includes(k)){c.checked=!c.checked;fire(c)}}
for(const p in hours){const i=f.querySelector('[data-p="'+p+'"]');i.value=hours[p]||'';fire(i)}
const hot=[...document.querySelectorAll('#a-out .hot')].map(x=>x.textContent);f.querySelector('.b.k').click();await w(25);const saved=!dl.open;if(dl.open)dl.close();await w(5);return{hot,saved,docs:rd()}};
localStorage[key]=JSON.stringify(docs);dispatchEvent(new StorageEvent('storage',{key}));await w(10);
out.first=await run();if(out.first.saved){document.querySelector('#toast button').click();await w(20);out.undone=rd();out.second=await run();out.third=await run()}return out;"""


def verify(now, sc, out):
    docs, wk, days, frm, to, hours = sc; res = out['first']; after = res['docs']
    is_old = lambda b, d: bool(b.get('auto')) and not b['done'] and '%sT%02d:%02d' % (d, b['s'] // 60, b['s'] % 60) > now
    kept = {p: mins([b for b in of(docs, wk, p) if not is_old(b, b['d'])]) for p in hours}
    if not res['saved']:
        assert not any(is_old(b, d) for d in week(wk) for b in blocks(docs, d)), 'did not replace the old plan'
        eq(visible(after, wk), visible(docs, wk), 'nothing was saved, so nothing may change')
    keep = [v for d in week(wk) for v in [(d, b['id'], b['s'], b['e'], b['title']) for b in blocks(docs, d) if not is_old(b, d)]]
    now_there = [(d, b['id'], b['s'], b['e'], b['title']) for d in week(wk) for b in blocks(after, d)]
    assert set(keep) <= set(now_there), 'lost: %s' % (set(keep) - set(now_there))
    new = check_blocks(docs, after, wk, days, frm, to, now); eq(len(now_there), len(keep) + len(new), 'number of blocks (old automatic ones must go)')
    gap = lambda upto, least: [(d, g) for d in week(wk) if d <= upto and dow(d) in days for g in free(after, d, (frm if d > now[:10] else max(frm, (int(now[11:13]) * 60 + int(now[14:16])) // 15 * 15 + 15)), to, now) if g[1] - g[0] >= least]
    tasks = {t['title']: t for k, t in docs.items() if k.startswith('tasks/')}; hot = ' '.join(res['hot'])
    for p, h in hours.items():
        want, got = max(0, round(h * 60) - kept[p]), mins([b for b in new if b['project'] == p]); lack = re.search(r'([\d.]+) h of %s\b' % p.title(), hot.split('No room for')[1]) if 'No room for' in hot else None
        assert got <= want, '%s got %d min, only %d were asked for' % (p, got, want)
        eq(bool(lack), got < want, 'warning "No room" for %s (%d of %d min)' % (p, got, want))
        if got < want:
            assert abs(float(lack[1]) * 60 - (want - got)) < 1, 'wrong number in the warning'
            assert not gap('9', min(30, want - got)), '%s lacks %d min but there is room: %s' % (p, want - got, gap('9', min(30, want - got)))
    for b in new:
        if ': ' not in b['title']: continue
        t = tasks[b['title'].split(': ')[1]]; assert t['due'] < now[:10] or b['d'] <= t['due'], 'after its due date: %s' % b
    for name, need in re.findall(r'(T\d) is due [^,]+, but ([\d.]+) h of it does not fit', hot):
        t = tasks[name]; upto = day_add(wk, 6) if t['due'] < now[:10] else t['due']; assert not gap(upto, min(30, float(need) * 60)), '%s "does not fit", but there is room: %s' % (name, gap(upto, 15))
        for b in new:
            if ': ' in b['title'] and b['d'] <= upto: assert tasks[b['title'].split(': ')[1]]['due'] <= t['due'], '%s does not fit, but a task due later took its place: %s' % (name, b)
    if res['saved']:
        for m in {wk, day_add(wk, -7), day_add(wk, 7)}: eq(visible(out['undone'], m), visible(docs, m), 'undo')
        strip = lambda d: sorted((b['d'], b['s'], b['e'], b['title']) for b in autos(d, wk)); eq(strip(out['second']['docs']), strip(after), 'same plan after undo')
        if out['second']['saved']: eq(strip(out['third']['docs']), strip(after), 'running it again gives the same plan')


def fuzz(seed_no, now, n):
    r = random.Random(seed_no); bad = []
    with page(now, bare(('alpha', 'beta', 'gamma'))) as a:
        a.tab('week')
        for i in range(n):
            sc = scenario(r, now); docs, wk, days, frm, to, hours = sc; t = lambda v: '%02d:%02d' % (v // 60 % 24, v % 60)
            out = a.js(DRIVE, KEY, docs, wk, sorted(days), t(frm), t(to), hours)
            try: verify(now, sc, out)
            except AssertionError as e: bad.append('scenario %d of seed %d: %s' % (i, seed_no, e))
        ok(a)
    assert not bad, '%d of %d scenarios failed\n    ' % (len(bad), n) + '\n    '.join(bad[:6])


def test_auto_random_midweek(): fuzz(1, NOW, 60)
def test_auto_random_monday_morning(): fuzz(2, '2027-01-04T07:10', 60)
def test_auto_random_friday_evening(): fuzz(3, '2027-01-08T18:40', 60)


# ---------- weekly summary ----------
def test_summary():
    docs = seed(**{'settings/main': {'semStart': '2027-01-04', 'track': '2026-12-22'}, 'days/2027-01-04': {'done': {'mon-a': True, 'mon-c': True}, 'took': {'mon-a': 3}},
                   'days/2027-01-05': {'done': {'tue-s': True}}, 'days/2026-12-28': {'done': {'mon-a': True}},
                   'tasks/d1': task('alpha', '', '', 'Old one') | {'status': 'done', 'doneAt': '2027-01-05'}, 'tasks/d2': task('gamma', '', '', 'Small') | {'status': 'done', 'doneAt': '2027-01-10'},
                   'tasks/d3': task('alpha', '', '', 'Before') | {'status': 'done', 'doneAt': '2027-01-03'}})
    with page(NOW, docs) as a:
        a.tab('week')
        eq(a.text('.sr'), ['Alpha | 3 h done of 4 h, 1 task finished', 'Studies | 3 h done of 3 h', 'Beta | 0 h done of 1 h', 'Gamma | 0 h done of 0 h, 1 task finished',
                           'Mon 28 Dec to Sun 3 Jan | 2 h done of 5 h, 1 task finished', 'Mon 21 Dec to Sun 27 Dec | 0 h done of 5 h'], 'summary')
        eq(a.text('section.panel h2')[0], '7.5 h done of 12 h planned', 'total with classes, without lunch')
        a.js("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async s=>{window.__copied=s}}})"); a.click('#cs')
        eq(a.js('return window.__copied').split('\n')[:3], ['Week of Mon 4 Jan', '- Alpha: 3 h done of 4 h, 1 task finished', '- Studies: 3 h done of 3 h'], 'copied text'); eq(a.toast(), 'Summary copied.', 'message')
        # real hours typed on Today, then unticked
        a.tab('today'); a.click('#pd'); a.click('#pd'); a.click('.day [data-id=mon-a]'); eq(a.value('#f-took'), '3', 'hours it took'); a.set('#f-took', '1.5'); eq(a.save(), None, 'saving')
        a.tab('week'); assert a.text('.sr')[0].startswith('Alpha | 1.5 h done of 4 h'), 'edited hours: ' + a.text('.sr')[0]
        a.tab('today'); a.js("document.getElementById('ck-mon-a').click()"); a.wait(); a.tab('week'); assert a.text('.sr')[0].startswith('Alpha | 0 h done of 4 h'), 'unticked: ' + a.text('.sr')[0]
        a.click('#pw'); assert a.text('.sr')[0].startswith('Alpha | 2 h done of 4 h, 1 task'), 'summary of an earlier week: ' + a.text('.sr')[0]
        ok(a)


if __name__ == '__main__':
    todo = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and all(w in n for w in sys.argv[1:])]

    def run(item):
        t = time.time()
        try: item[1](); return item[0], None, time.time() - t
        except Exception as e: return item[0], (str(e) or 'no message') if isinstance(e, AssertionError) else traceback.format_exc(), time.time() - t

    failed = 0; start = time.time()
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for name, err, took in pool.map(run, todo):
            failed += bool(err); print('%s %s (%.1f s)%s' % ('FAIL' if err else 'PASS', name, took, '\n    ' + err if err else ''), flush=True)
    print('%d passed, %d failed in %.0f s' % (len(todo) - failed, failed, time.time() - start))
    sys.exit(bool(failed))
