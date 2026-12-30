"""Today page, tasks and goals. Run: python3 tests/test_today.py [part of a test name ...]

The clock starts at Wed 6 Jan 2027, 13:00 unless a test says otherwise. All data is made up.
"""
import os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import App, seed

TODAY, DAY = '2027-01-06', 'days/2027-01-06'


def eq(got, want, why):
    assert got == want, '%s: expected %r, got %r' % (why, want, got)


def has(text, part, why):
    assert part in text, '%s: %r is not in %r' % (why, part, text)


def hasnt(text, part, why):
    assert part not in text, '%s: %r should not be in %r' % (why, part, text)


def clean(a):
    eq(a.errors(), [], 'errors on the page')


def ids(a):
    return a.js("return [...document.querySelectorAll('.day li[id]')].map(x=>x.id.slice(3))")


def panel(a, title):
    """The text of each row in the side panel with this heading."""
    r = a.js("const p=[...document.querySelectorAll('.panel')].find(x=>x.querySelector('h2')?.textContent.startsWith(a[0]));"
             "return p?[...p.querySelectorAll('.task .link,.ms p')].map(x=>x.innerText.replace(/\\s*\\n\\s*/g,' | ').trim()):null", title)
    return r


def total(a): return a.text('.cols section h2')[0]
def edit(a, block): a.click('#bl-%s .link' % block)
def block(s, e, title='Extra', kind='project', project='alpha', **k): return dict(s=int(s * 60), e=int(e * 60), title=title, kind=kind, project=project, **k)
def task(title, due='', project='alpha', person='Me', status='todo', **k): return dict(title=title, due=due, project=project, person=person, status=status, created='2027-01-01', note='', **k)
def found(a, coll, title): return [(k, v) for k, v in a.docs().items() if k.startswith(coll + '/') and v.get('title') == title]


def bare(**extra):
    """The seed without weekly blocks, tasks or goals, with the given documents added."""
    d = seed(); d['settings/week'] = {'blocks': {}}
    for k in ('tasks/t1', 'tasks/t2', 'goals/g1'): del d[k]
    d.update(extra)
    return d


# ---------------------------------------------------------------- the day

def test_day_list_and_navigation():
    with App(docs=seed()) as a:
        eq(a.text('h1'), ['Wed 6 Jan'], 'heading')
        eq(ids(a), ['wed-l', 'wed-c'], 'Wednesday blocks in time order')
        eq(a.text('#bl-wed-c .tm'), ['14:00 | 15:30'], 'times')
        eq(total(a), '1.5 h planned, 0 h done', 'a break does not count as planned')
        eq(a.js("return !!document.getElementById('ck-wed-l')"), False, 'a break has no checkbox')
        a.click('#nd'); eq(a.text('h1'), ['Thu 7 Jan'], 'next day'); eq(ids(a), ['thu-a'], 'Thursday blocks')
        eq(a.text('#now'), ['Starts 09:00 | Alpha: build'], 'another day shows when it starts')
        eq(a.js("return !!document.getElementById('ptr')"), False, 'no now line on another day')
        eq(a.text('#bl-thu-a .sub button'), ['First'], 'open tasks of the project under its block')
        a.click('#pd'); a.click('#pd'); eq(a.text('h1'), ['Tue 5 Jan'], 'previous day'); eq(ids(a), ['tue-c', 'tue-s'], 'Tuesday blocks')
        a.click('#td'); eq(a.text('h1'), ['Wed 6 Jan'], 'Today button')
        for _ in range(4): a.click('#nd')
        eq(a.text('h1'), ['Sun 10 Jan'], 'four days on'); has(a.text('.day')[0], 'Nothing planned.', 'empty day'); eq(a.text('#now'), ['Free day'], 'empty day')
        clean(a)


def test_now_line():
    with App(docs=seed()) as a:
        n = a.text('#now')[0]
        has(n, 'Now, 13:0', 'clock'); has(n, 'Lunch', 'block in progress'); has(n, 'Until 13:30', 'its end'); has(n, 'Next at 14:00: AE1 lecture', 'next block')
        eq(a.js("return [...document.querySelectorAll('.day li.now')].map(x=>x.id)"), ['bl-wed-l'], 'block in progress is marked')
        left = a.js("return parseFloat(document.getElementById('ptr').style.left)")
        assert abs(left - 5 / 16 * 100) < .5, 'pointer should be 5 of 16 hours along, got %s%%' % left
        clean(a)
    with App(now='2027-01-05T23:20', docs=seed()) as a:
        n = a.text('#now')[0]
        has(n, 'Study: classes', 'last block of the day'); has(n, 'Until 00:00', 'it ends at midnight'); has(n, 'min left', 'minutes left')
        m = int(n.split('min left')[0].split()[-1]); assert m in (39, 40), '40 minutes to midnight, got %d' % m
        a.click('#nd'); a.click('#td')
        clean(a)
    with App(now='2027-01-06T18:00', docs=seed()) as a:
        has(a.text('#now')[0], 'Done for the day', 'after the last block'); clean(a)


def test_tick_done():
    with App(docs=seed()) as a:
        a.click('#ck-wed-c')
        eq(a.docs()[DAY]['done'], {'wed-c': True}, 'tick is saved for this day'); eq(total(a), '1.5 h planned, 1.5 h done', 'total')
        a.load(); eq(a.value('#ck-wed-c'), True, 'tick is there after a reload')
        a.click('#ck-wed-c'); eq(a.docs()[DAY]['done'], {'wed-c': False}, 'untick is saved'); eq(total(a), '1.5 h planned, 0 h done', 'total after untick')
        a.click('#pd'); a.click('#ck-tue-c'); eq(a.docs()['days/2027-01-05']['done'], {'tue-c': True}, 'tick on another day goes to that day')
        clean(a)


def test_block_for_one_day():
    with App(docs=seed()) as a:
        a.click('#ab'); a.set('#f-title', 'Deep work'); a.set('#f-s', '16:00'); a.set('#f-e', '17:30'); a.set('#f-project', 'beta'); eq(a.save(), None, 'add')
        x = a.docs()[DAY]['extra']; k = list(x)[0]
        eq({f: x[k][f] for f in ('title', 's', 'e', 'project', 'kind')}, dict(title='Deep work', s=960, e=1050, project='beta', kind='project'), 'saved block')
        eq(ids(a), ['wed-l', 'wed-c', k], 'list'); eq(total(a), '3 h planned, 0 h done', 'total')
        edit(a, k); eq(a.value('#f-scope'), None, 'a one-off block has no "Apply to"'); a.set('#f-title', 'Deeper work'); eq(a.save(), None, 'edit')
        eq(list(a.docs()[DAY]['extra']), [k], 'editing does not add a second block'); has(a.text('#bl-' + k)[0], 'Deeper work', 'new title')
        edit(a, k); a.click('#sheet button', 'Remove'); eq(ids(a), ['wed-l', 'wed-c'], 'removed'); a.undo(); eq(ids(a), ['wed-l', 'wed-c', k], 'undo of remove')
        # a weekly block, this day only
        edit(a, 'wed-c'); a.set('#f-s', '10:00'); a.set('#f-e', '11:00'); eq(a.save(), None, 'move for one day')
        eq(a.text('#bl-wed-c .tm'), ['10:00 | 11:00'], 'moved today'); eq(a.docs()['settings/week']['blocks']['wed-c']['s'], 840, 'weekly time unchanged')
        for _ in range(7): a.click('#nd')
        eq(a.text('#bl-wed-c .tm'), ['14:00 | 15:30'], 'next week keeps the weekly time')
        edit(a, 'wed-c'); a.click('#sheet button', 'Skip'); eq(ids(a), ['wed-l'], 'skipped'); a.undo(); eq(ids(a), ['wed-l', 'wed-c'], 'undo of skip')
        clean(a)


def test_block_for_every_week():
    with App(docs=seed()) as a:
        a.click('#ab'); a.set('#f-title', 'Reading'); a.set('#f-s', '17:00'); a.set('#f-e', '18:00'); a.set('#f-scope', 'week'); eq(a.save(), None, 'add')
        k = [i for i, b in a.docs()['settings/week']['blocks'].items() if b['title'] == 'Reading']; eq(len(k), 1, 'one weekly block'); k = k[0]
        eq(a.docs()['settings/week']['blocks'][k]['day'], 2, 'on Wednesday'); assert k in ids(a), 'shows today'
        edit(a, k); a.set('#f-s', '16:30'); a.set('#f-scope', 'week'); eq(a.save(), None, 'edit every week')
        eq(a.text('#bl-%s .tm' % k), ['16:30 | 18:00'], 'today'); assert 'mv' not in a.docs().get(DAY, {}), 'no one-day change is written'
        for _ in range(7): a.click('#nd')
        eq(a.text('#bl-%s .tm' % k), ['16:30 | 18:00'], 'next week')
        edit(a, k); a.click('#sheet button', 'Remove every week'); assert k not in ids(a), 'removed next week'
        a.undo(); assert k in ids(a), 'undo of remove every week'
        clean(a)


def test_every_week_edit_shows_on_a_day_with_its_own_change():
    """Change a block for one day, then change it for every week from that same day: the day must show the new time."""
    with App(docs=seed()) as a:
        edit(a, 'wed-c'); a.set('#f-s', '15:00'); a.set('#f-e', '16:00'); eq(a.save(), None, 'one day')
        edit(a, 'wed-c'); a.set('#f-s', '17:00'); a.set('#f-e', '18:00'); a.set('#f-scope', 'week'); eq(a.save(), None, 'every week')
        eq(a.docs()['settings/week']['blocks']['wed-c']['s'], 1020, 'weekly time saved')
        eq(a.text('#bl-wed-c .tm'), ['17:00 | 18:00'], 'the day on screen after saving "Every Wed"')
        clean(a)


def test_block_ending_at_midnight():
    with App(docs=seed()) as a:
        a.click('#ab'); a.set('#f-title', 'Late'); a.set('#f-s', '22:00'); a.set('#f-e', '00:00'); eq(a.save(), None, '00:00 is a valid end')
        k, b = list(a.docs()[DAY]['extra'].items())[0]; eq((b['s'], b['e']), (1320, 1440), 'saved minutes')
        eq(a.text('#bl-%s .tm' % k), ['22:00 | 00:00'], 'shown times'); eq(total(a), '3.5 h planned, 0 h done', 'two hours are counted')
        edit(a, k); eq(a.value('#f-e'), '00:00', 'form'); eq(a.save(), None, 'saved again'); eq(a.docs()[DAY]['extra'][k]['e'], 1440, 'end stays')
        edit(a, k); a.set('#f-e', '21:00'); has(a.save() or '', 'end must be after', 'end before start'); a.set('#f-e', '22:00'); has(a.save() or '', 'end must be after', 'no length'); a.close()
        eq(a.docs()[DAY]['extra'][k]['e'], 1440, 'a refused form saves nothing')
        clean(a)


def test_overlap_is_marked():
    d = bare(**{DAY: {'extra': {'x1': block(9, 10), 'x2': block(10, 11), 'x3': block(10.5, 12)}}})
    with App(docs=d) as a:
        marked = lambda: a.js("return [...document.querySelectorAll('.day li')].filter(x=>x.querySelector('.link .hot')).map(x=>x.id.slice(3))")
        eq(marked(), ['x3'], 'blocks that only touch do not overlap')
        a.click('#ab'); a.set('#f-title', 'Clash'); a.set('#f-s', '09:30'); a.set('#f-e', '10:00'); eq(a.save(), None, 'saving is allowed')
        has(a.toast(), 'overlaps with Extra', 'message after saving')
        clean(a)


def test_overlap_with_a_long_earlier_block():
    """9-13 and 11-12 overlap, also when a short block (9:30-10) sits between them in the list."""
    d = bare(**{DAY: {'extra': {'long': block(9, 13, 'Long'), 'short': block(9.5, 10, 'Short'), 'late': block(11, 12, 'Late')}}})
    with App(docs=d) as a:
        has(a.text('#bl-short')[0], 'overlaps', 'short is inside long'); has(a.text('#bl-late')[0], 'overlaps', 'late is inside long')
        clean(a)


def test_hours_it_really_took():
    with App(docs=seed()) as a:
        a.click('#pd')
        edit(a, 'tue-s'); a.set('#f-took', '1.5'); eq(a.save(), None, 'save')
        d = a.docs()['days/2027-01-05']; eq(d['took'], {'tue-s': 1.5}, 'took'); eq(d['done'], {'tue-s': True}, 'it is marked as done')
        assert 'mv' not in d, 'only the hours changed, so no move may be written: %r' % d
        eq(total(a), '4 h planned, 1.5 h done', 'done total uses the real hours')
        edit(a, 'tue-s'); eq(a.value('#f-took'), '1.5', 'form shows it'); a.set('#f-took', ''); eq(a.save(), None, 'clear'); eq(total(a), '4 h planned, 3 h done', 'back to the planned length')
        eq(a.value('#ck-tue-s'), True, 'still done'); assert 'mv' not in a.docs()['days/2027-01-05'], 'still no move'
        a.click('#ck-tue-s'); eq(total(a), '4 h planned, 0 h done', 'unticked')
        a.click('#td'); a.click('#nd'); edit(a, 'thu-a'); eq(a.value('#f-took'), None, 'not asked for a day that has not come'); a.close()
        a.click('#ab'); eq(a.value('#f-took'), None, 'not asked for a new block'); a.close()
        clean(a)


# ---------------------------------------------------------------- tasks

def test_task_add_edit_delete():
    with App(docs=seed()) as a:
        a.tab('projects'); a.click('.pj', 'Alpha'); a.click('#nt')
        a.set('#f-title', '   '); assert a.save(), 'a blank title is refused'
        a.set('#f-title', 'Write <b>docs</b> & "tests"'); a.set('#f-person', 'Ravi'); a.set('#f-due', '2027-01-07'); a.set('#f-hours', '2.5'); a.set('#f-note', 'Line'); eq(a.save(), None, 'add')
        t = found(a, 'tasks', 'Write <b>docs</b> & "tests"'); eq(len(t), 1, 'saved once'); k, v = t[0]
        eq({f: v[f] for f in ('project', 'person', 'due', 'hours', 'status', 'note', 'created', 'doneAt')}, dict(project='alpha', person='Ravi', due='2027-01-07', hours=2.5, status='todo', note='Line', created=TODAY, doneAt=''), 'fields')
        row = '[data-a=task][data-id="%s"]' % k[6:]; has(a.text(row)[0], 'Write <b>docs</b> & "tests"', 'title is shown as text'); has(a.text(row)[0], '2.5 h', 'hours')
        a.click(row); eq(a.value('#f-hours'), '2.5', 'form'); a.set('#f-hours', ''); a.set('#f-title', 'Docs'); eq(a.save(), None, 'edit')
        n = a.docs()[k]; eq((n['title'], n['hours'], n['created']), ('Docs', '', TODAY), 'hours can be emptied'); hasnt(a.text(row)[0], ' h', 'no hours shown')
        a.click(row); a.click('[data-del]'); assert k not in a.docs(), 'deleted'; eq(a.text(row), [], 'row is gone')
        a.undo(); eq(a.docs()[k], n, 'undo brings back every field')
        clean(a)


def test_task_status_and_done_date():
    with App(docs=seed()) as a:
        a.set('#st-t1', 'doing'); a.wait(); eq((a.docs()['tasks/t1']['status'], a.docs()['tasks/t1'].get('doneAt')), ('doing', ''), 'doing')
        a.set('#st-t1', 'done'); a.wait(); eq((a.docs()['tasks/t1']['status'], a.docs()['tasks/t1']['doneAt']), ('done', TODAY), 'done from the list')
        hasnt(' '.join(panel(a, 'Coming up')), 'First', 'a done task leaves the lists')
        a.tab('projects'); a.click('.pj', 'Alpha'); eq(a.text('[data-a=task]'), [], 'hidden when done'); a.click('#sd'); eq(a.value('#st-t1'), 'done', 'Show done')
        a.set('#st-t1', 'todo'); a.wait(); eq(a.docs()['tasks/t1']['doneAt'], '', 'reopening clears the done date')
        a.click('[data-a=task][data-id=t1]'); a.set('#f-status', 'done'); eq(a.save(), None, 'done in the form'); eq(a.docs()['tasks/t1']['doneAt'], TODAY, 'done date from the form')
        clean(a)
    old = seed(**{'tasks/t1': task('First', status='done', doneAt='2027-01-04')})
    with App(docs=old) as a:
        a.tab('projects'); a.click('.pj', 'Alpha'); a.click('#sd'); a.click('[data-a=task][data-id=t1]'); a.set('#f-note', 'x'); eq(a.save(), None, 'edit a done task')
        eq(a.docs()['tasks/t1']['doneAt'], '2027-01-04', 'the first done date stays'); clean(a)


def test_editing_a_leftover_task_keeps_its_project():
    """A task left over from a deleted project must not join another project just because its title was edited."""
    with App(docs=seed(**{'tasks/t9': task('Orphan', '2027-01-07', project='gone1')})) as a:
        a.click('[data-a=task][data-id=t9]'); a.set('#f-title', 'Orphan, edited'); eq(a.save(), None, 'save')
        eq(a.docs()['tasks/t9']['title'], 'Orphan, edited', 'title'); eq(a.docs()['tasks/t9']['project'], 'gone1', 'project after editing only the title')
        clean(a)


def test_split_a_big_job():
    with App(docs=seed()) as a:
        a.tab('projects'); a.click('.pj', 'Alpha'); a.click('#sp'); a.set('#f-title', 'Grader'); a.set('#f-hours', '5'); eq(a.save(), None, 'split')
        t = sorted((v['due'], v['title'], v['person'], v['status']) for k, v in a.docs().items() if k.startswith('tasks/') and v['title'].startswith('Grader'))
        eq(t, [('2027-01-07', 'Grader, sitting 1 of 3 (2 h)', 'Me', 'todo'), ('2027-01-11', 'Grader, sitting 2 of 3 (2 h)', 'Me', 'todo'), ('2027-01-14', 'Grader, sitting 3 of 3 (1 h)', 'Me', 'todo')], 'one task on each next Alpha block')
        has(a.toast(), '3 sittings, finishing Thu 14 Jan', 'message'); a.undo()
        eq([k for k, v in a.docs().items() if k.startswith('tasks/') and v['title'].startswith('Grader')], [], 'undo removes all of them')
        a.tab('today'); a.tab('projects'); a.click('#ch-all'); a.click('.pj', 'Gamma'); a.click('#sp'); a.set('#f-title', 'Paint'); has(a.save() or '', 'no blocks', 'a project without blocks'); a.close()
        clean(a)


def test_copy_plan():
    d = seed(**{'tasks/t3': task('Old', status='done', doneAt=TODAY), 'tasks/t4': task('Test rig', person='Ravi', status='blocked')})
    with App(docs=d) as a:
        a.js("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async s=>{window.__copied=s}}})")
        a.tab('projects'); a.click('.pj', 'Alpha'); a.click('#cu')
        eq(a.js('return window.__copied'), 'Alpha, Wed 6 Jan\n\nMe\n- First [To do, due Fri 8 Jan]\n\nRavi\n- Test rig [Blocked]', 'copied text'); has(a.toast(), 'Copied', 'message')
        a.click('#ch-all'); a.click('.pj', 'Gamma'); a.click('#cu'); eq(a.toast(), 'No pending tasks to copy.', 'nothing to copy')
        clean(a)


# ---------------------------------------------------------------- deadlines

DATES = {
    'tasks/late': task('Late task', '2027-01-04'), 'tasks/yday': task('Yesterday task', '2027-01-05'), 'tasks/now': task('Today task', TODAY), 'tasks/tom': task('Tomorrow task', '2027-01-07', person='Ravi'),
    'tasks/done': task('Finished task', TODAY, status='done'), 'tasks/free': task('Undated task'),
    'projects/beta': {'name': 'Beta', 'area': 'Work', 'people': [], 'outcome': '', 'order': 2, 'deadline': '2027-01-10'},
    'goals/g1': {'title': 'Alpha works', 'project': 'alpha', 'by': '2027-01-09', 'done': False, 'draft': False},
    'goals/g2': {'title': 'Draft goal', 'project': 'alpha', 'by': '2027-01-09', 'done': False, 'draft': True},
    'goals/g3': {'title': 'Reached goal', 'project': 'alpha', 'by': '2027-01-09', 'done': True, 'draft': False},
    'settings/cal': {'exams': {'e1': {'title': 'AE1 midsem', 'date': '2027-01-08', 's': 540, 'e': 720}, 'e0': {'title': 'Past exam', 'date': '2027-01-05', 's': 540, 'e': 720}, 'e2': {'title': 'Removed exam', 'date': '2027-01-08', 's': 540, 'e': 720, 'gone': True}}},
}


def test_due_and_coming_up():
    with App(docs=bare(**DATES)) as a:
        eq(panel(a, 'Due by today'), ['Late task | Alpha · Mon 4 Jan (2 days late)', 'Yesterday task | Alpha · Tue 5 Jan (1 day late)', 'Today task | Alpha · Wed 6 Jan (today)'], 'due list')
        eq(panel(a, 'Coming up'), ['Tomorrow task | Alpha · Ravi · Thu 7 Jan (tomorrow)', 'AE1 midsem | Exam, 09:00 to 12:00 · Fri 8 Jan (in 2 days)',
                                   'Alpha works | Goal, Alpha · Sat 9 Jan (in 3 days)', 'Beta | Project deadline · Sun 10 Jan (in 4 days)'], 'coming up, soonest first')
        a.click('#nd'); a.click('#nd'); eq([x.split(' |')[0] for x in panel(a, 'Due by Fri 8 Jan')], ['Late task', 'Yesterday task', 'Today task', 'Tomorrow task', 'AE1 midsem'], 'due by the day on screen')
        eq([x.split(' |')[0] for x in panel(a, 'Coming up')], ['Alpha works', 'Beta'], 'after the day on screen'); a.click('#td')
        # each row opens its own item
        a.click('.panel .link', 'AE1 midsem'); eq(a.text('#sheet h2'), ['Edit exam'], 'exam opens'); a.close()
        a.click('.panel .link', 'Alpha works'); eq(a.text('#sheet h2'), ['Edit goal'], 'goal opens'); a.close()
        a.click('.panel .link', 'Late task'); eq(a.text('#sheet h2'), ['Edit task'], 'task opens'); a.set('#f-due', '2027-01-20'); eq(a.save(), None, 'new date')
        eq(panel(a, 'Coming up')[-1], 'Late task | Alpha · Wed 20 Jan (in 14 days)', 'the list follows the new date')
        a.click('.panel .link', 'Beta'); eq(a.text('h1'), ['Beta'], 'project opens')
        a.click('#ep'); a.set('#f-deadline', TODAY); eq(a.save(), None, 'project deadline'); a.tab('today'); has(' '.join(panel(a, 'Due by today')), 'Beta | Project deadline · Wed 6 Jan (today)', 'new project deadline shows on Today')
        clean(a)


def test_coming_up_show_more():
    with App(docs=bare(**{'tasks/m%d' % i: task('Item %d' % i, '2027-01-%02d' % (10 + i)) for i in range(8)})) as a:
        eq(panel(a, 'Due by today'), [], 'nothing due'); eq(len(panel(a, 'Coming up')), 6, 'six at first'); eq(a.text('#ad'), ['Show 2 more'], 'button')
        a.click('#ad'); eq([x.split(' |')[0] for x in panel(a, 'Coming up')], ['Item %d' % i for i in range(8)], 'all in order'); eq(a.text('#ad'), ['Show fewer'], 'button')
        a.click('#ad'); eq(len(panel(a, 'Coming up')), 6, 'six again'); clean(a)


def test_deadline_strip_on_a_phone():
    with App(docs=bare(**DATES), size=(480, 900)) as a:
        show = lambda: a.js("const e=document.querySelector('.nx');return e?getComputedStyle(e).display:null")
        eq(show(), 'grid', 'visible on a narrow screen'); eq(a.text('.nx button b'), ['Late task', 'Yesterday task'], 'the two nearest'); eq(a.text('.nx button span'), ['2 days late', '1 day late'], 'when')
        a.click('.nx button'); eq(a.value('#f-title'), 'Late task', 'opens the item'); a.close()
        a.click('#nd'); eq(show(), None, 'only on today'); a.click('#td')
        a.resize(1200, 900); a.wait(); eq(show(), 'none', 'hidden on a wide screen'); clean(a)


# ---------------------------------------------------------------- warnings on tasks with hours

def warn(a): return a.js("return Object.fromEntries([...document.querySelectorAll('.panel .task')].filter(x=>x.querySelector('select')).map(x=>[x.querySelector('select').dataset.st,x.querySelector('.link .hot:last-child')?.textContent||'']))")


def test_warnings_hours_in_the_calendar():
    d = seed(**{'tasks/t1': task('First', '2027-01-08', hours=3), 'tasks/t5': task('Fits', '2027-01-12', project='beta', hours=1), 'tasks/t6': task('Theirs', '2027-01-08', person='Ravi', hours=30),
                'tasks/t7': task('No hours', '2027-01-08'), 'tasks/t8': task('Second bite', '2027-01-11', hours=2), 'tasks/t9': task('Far', '2027-03-20', hours=50)})
    with App(docs=d) as a:
        a.click('#ad'); w = warn(a)
        eq(w['t1'], '2 h of 3 h in the calendar', 'Alpha has 2 h before Friday'); eq(w['t5'], '', 'Beta has 1 h on Friday')
        eq(w['t8'], '', 'Monday gives 2 h more, which the first task did not use'); eq((w['t6'], w['t7'], w['t9']), ('', '', ''), "no warning for other people, no hours, or far away")
        a.click('#ab'); a.set('#f-title', 'More Alpha'); a.set('#f-s', '16:00'); a.set('#f-e', '17:00'); a.set('#f-project', 'alpha'); eq(a.save(), None, 'add an hour')
        eq(warn(a)['t1'], '', 'the warning goes when the time is there')
        a.click('.day .ck[aria-label="Done: More Alpha"]'); eq(warn(a)['t1'], '2 h of 3 h in the calendar', 'a finished block is not time ahead')
        clean(a)


def test_warnings_not_enough_free_time():
    # Wed 13:00 with the rest of the day taken: at most 13:15-21:00 today is free
    with App(docs=bare(**{'tasks/a': task('Too big', TODAY, hours=9), 'tasks/b': task('Later', '2027-01-08', hours=2)})) as a:
        w = warn(a); eq(w['a'], 'Not enough free time before this', '9 h do not fit in the rest of today'); eq(w['b'], '0 h of 2 h in the calendar', 'there is room later'); clean(a)
    off = {'off': {'o1': {'name': 'Trip', 'from': '2027-01-07', 'to': '2027-01-08', 'what': 'all'}}}
    with App(docs=bare(**{'tasks/b': task('Away', '2027-01-08', hours=10), 'settings/cal': off})) as a:
        eq(warn(a)['b'], 'Not enough free time before this', 'days off are not free time'); clean(a)


# ---------------------------------------------------------------- not ticked off

def test_missed_which_blocks():
    d = seed(**{'settings/main': {'semStart': '2027-01-04', 'track': '2027-01-01'},
                'days/2026-12-30': {'extra': {'q1': block(9, 10, 'Before tracking')}}, 'days/2027-01-01': {'extra': {'q2': block(9, 10, 'New year')}},
                'days/2027-01-04': {'extra': {'q3': block(12, 12.25, 'Tiny'), 'q4': block(12.5, 13, 'Half hour'), 'q5': block(16, 17, 'Team sync', 'meeting'), 'q6': block(17, 18, 'Snack', 'break')}},
                'days/2027-01-05': {'extra': {'q7': block(9, 10, 'Ticked')}, 'done': {'q7': True}},
                DAY: {'extra': {'q8': block(9, 10, 'This morning'), 'q9': block(17, 18, 'Tonight')}},
                'settings/cal': {'exams': {'e': {'title': 'Quiz', 'date': '2027-01-05', 's': 720, 'e': 780}}}})
    with App(docs=d) as a:
        a.click('#am')
        eq([x.split(' |')[0] for x in panel(a, 'Not ticked off')], ['New year', 'Beta', 'Alpha', 'Half hour', 'Study: classes', 'This morning'], 'oldest first, without classes, meetings, exams, breaks, short, done and later blocks')
        eq(panel(a, 'Not ticked off')[2], 'Alpha | Mon 4 Jan, 09:00 to 11:00', 'day and time'); a.click('#am'); eq(len(panel(a, 'Not ticked off')), 4, 'four at first')
        a.click('#pd'); eq(panel(a, 'Not ticked off'), None, 'only on today'); clean(a)
    with App(now='2027-01-13T08:00', docs=seed()) as a:
        eq([x.split(' | ')[1][:9] for x in panel(a, 'Not ticked off')], ['Thu 7 Jan', 'Fri 8 Jan', 'Mon 11 Ja', 'Tue 12 Ja'], 'only the last 7 days'); clean(a)


def test_missed_done_and_let_go():
    with App(docs=seed()) as a:
        names = lambda: [x.split(' |')[0] for x in panel(a, 'Not ticked off') or []]
        a.click('[data-a=mdone][data-id=mon-a]'); eq(a.docs()['days/2027-01-04']['done'], {'mon-a': True}, 'Done'); eq(names(), ['Study: classes'], 'left the list')
        a.undo(); eq(names(), ['Alpha', 'Study: classes'], 'undo of Done')
        a.click('[data-a=mlet][data-id=mon-a]'); eq(names(), ['Study: classes'], 'Let it go'); eq(a.docs()['days/2027-01-04'].get('done', {}).get('mon-a', False), False, 'letting go is not done')
        a.undo(); eq(names(), ['Alpha', 'Study: classes'], 'undo of Let it go')
        a.click('[data-a=mdone][data-id=mon-a]'); a.click('[data-a=mdone][data-id=tue-s]'); eq(panel(a, 'Not ticked off'), None, 'no panel when the list is empty'); clean(a)


def test_missed_move():
    with App(docs=seed(**{'days/2027-01-05': {'extra': {'one': block(12, 13, 'One-off', project='beta')}}})) as a:
        a.click('[data-a=mmove][data-id=mon-a]'); d = a.docs(); eq(d['days/2027-01-04']['skip'], {'mon-a': True}, 'weekly block leaves its old day')
        new = list(d[DAY]['extra'].values()); eq([(b['title'], b['s'], b['e'], b['kind'], b['project']) for b in new], [('Alpha', 930, 1050, 'project', 'alpha')], 'first free 2 h: after the lecture')
        eq(a.toast(), 'Alpha moved to Wed 6 Jan, 15:30 to 17:30.', 'message'); eq(d['settings/week']['blocks']['mon-a'].get('gone'), None, 'the weekly block stays')
        a.undo(); eq(ids(a), ['wed-l', 'wed-c'], 'undo clears the new block'); has(' '.join(panel(a, 'Not ticked off')), 'Alpha', 'undo puts it back in the list')
        a.click('[data-a=mmove][data-id=one]'); eq(a.docs()['days/2027-01-05']['extra']['one']['gone'], True, 'one-off block leaves its old day'); has(a.toast(), 'One-off moved to Wed 6 Jan, 15:30 to 16:30', 'message')
        a.undo(); eq(a.docs()['days/2027-01-05']['extra']['one']['gone'], False, 'undo'); has(' '.join(panel(a, 'Not ticked off')), 'One-off', 'back in the list')
        for i in ('mon-a', 'one', 'tue-s'): a.click('[data-a=mmove][data-id=%s]' % i)
        eq(panel(a, 'Not ticked off'), None, 'all moved')
        for day in range(3):
            t = a.js("return [...document.querySelectorAll('.day li .link .hot')].length"); eq(t, 0, 'no overlaps %d days on' % day); a.click('#nd')
        clean(a)


def test_missed_move_skips_days_off():
    off = {'off': {'o1': {'name': 'Trip', 'from': TODAY, 'to': '2027-01-07', 'what': 'all'}, 'o2': {'name': 'Fest', 'from': '2027-01-08', 'to': '2027-01-08', 'what': 'class'}}}
    with App(docs=seed(**{'settings/cal': off})) as a:
        a.click('[data-a=mmove][data-id=mon-a]'); eq(a.toast(), 'Alpha moved to Fri 8 Jan, 09:00 to 11:00.', 'full days off are skipped, a day without classes is not'); clean(a)
    off['off']['o1']['to'] = '2027-01-31'
    with App(docs=seed(**{'settings/cal': off})) as a:
        a.click('[data-a=mmove][data-id=mon-a]'); eq(a.toast(), 'No free slot of 2 h in the next two weeks.', 'nowhere to go'); assert 'days/2027-01-04' not in a.docs(), 'nothing is changed'; clean(a)


# ---------------------------------------------------------------- goals

def test_goals():
    d = seed(**{'goals/g2': {'title': 'Maybe', 'project': 'beta', 'by': '2027-01-20', 'done': False, 'draft': True}, 'goals/g3': {'title': 'Old goal', 'project': 'beta', 'by': '2027-01-02', 'done': False, 'draft': False}})
    with App(docs=d) as a:
        a.tab('goals'); titles = lambda: a.text('.goal .link')
        eq(titles(), ['Old goal', 'Maybe', 'Alpha works'], 'by date'); has(a.text('.goal')[0], 'Date passed', 'late goal'); has(a.text('.goal')[1], 'Draft', 'draft is marked')
        a.click('#ng'); a.set('#f-title', 'Finish thesis'); a.set('#f-project', 'study'); a.set('#f-by', '2027-01-15'); eq(a.save(), None, 'add')
        g = found(a, 'goals', 'Finish thesis'); eq(len(g), 1, 'saved once'); eq({k: g[0][1][k] for k in ('project', 'by', 'done', 'draft')}, dict(project='study', by='2027-01-15', done=False, draft=False), 'fields')
        eq(titles(), ['Old goal', 'Finish thesis', 'Maybe', 'Alpha works'], 'in place'); has(a.text('.goal')[1], 'Studies, by Fri 15 Jan', 'details')
        a.click('.goal .link', 'Maybe'); a.set('#f-title', 'Surely'); eq(a.save(), None, 'edit a draft'); eq((a.docs()['goals/g2']['title'], a.docs()['goals/g2']['draft']), ('Surely', False), 'saving makes it yours')
        a.tab('today'); has(' '.join(panel(a, 'Coming up')), 'Surely', 'now it is a deadline'); a.tab('goals')
        a.click('#g-g3'); eq(a.docs()['goals/g3']['done'], True, 'reached'); eq(titles()[-1], 'Old goal', 'reached goals go last'); a.click('#g-g3'); eq(a.docs()['goals/g3']['done'], False, 'not reached after all')
        before = a.docs()['goals/g3']; a.click('.goal .link', 'Old goal'); a.click('[data-del]'); assert 'goals/g3' not in a.docs(), 'deleted'; a.undo(); eq(a.docs()['goals/g3'], before, 'undo')
        clean(a)


def test_weekly_priorities():
    with App(docs=seed(**{'weeks/2026-12-28': {'moved': 'Frame done', 'stuck': 'Parts'}})) as a:
        eq(a.text('aside .panel')[0].split(' | ')[1], 'Not chosen yet.', 'empty at first')
        a.tab('goals'); has(a.js("return document.querySelector('details').textContent"), 'Moved: Frame done', 'last week')
        a.set('#w-p1', 'Ship Alpha'); a.set('#w-p2', 'Read "two" papers'); a.set('#w-moved', 'Alpha build'); a.set('#w-stuck', 'Beta'); a.wait(1.1)
        w = a.docs()['weeks/2027-01-04']; eq(w, dict(p1='Ship Alpha', p2='Read "two" papers', moved='Alpha build', stuck='Beta'), 'saved under this Monday')
        a.tab('today'); has(a.text('aside .panel')[0], 'Ship Alpha | Read "two" papers', 'shown on Today')
        a.load('goals'); eq(a.value('#w-p2'), 'Read "two" papers', 'after a reload')
        a.set('#w-p1', ''); a.tab('today'); a.wait(1); eq(a.docs()['weeks/2027-01-04']['p1'], '', 'saved when you leave the page at once'); hasnt(a.text('aside .panel')[0], 'Ship Alpha', 'cleared on Today')
        clean(a)


def main(names):
    tests = [(n, f) for n, f in globals().items() if n.startswith('test_') and callable(f) and (not names or any(x in n for x in names))]

    def run(t):
        s = time.time()
        try: t[1](); return t[0], '', time.time() - s
        except AssertionError as e: return t[0], str(e) or traceback.format_exc(limit=-1), time.time() - s
        except Exception: return t[0], traceback.format_exc(limit=-3), time.time() - s
    bad, start = 0, time.time()
    with ThreadPoolExecutor(3) as pool:
        for n, e, s in pool.map(run, tests):
            bad += bool(e); print('%s %s (%.0f s)%s' % ('FAIL' if e else 'PASS', n, s, '\n     ' + e.strip().replace('\n', '\n     ') if e else ''), flush=True)
    print('%d passed, %d failed, %.0f s' % (len(tests) - bad, bad, time.time() - start))
    return bad


def test_removing_a_weekly_block_keeps_the_past():
    d = seed(**{'days/2027-01-04': {'done': {'mon-a': True}}})
    with App(docs=d) as a:
        a.tab('week'); a.click('#nw'); a.click('.wk .hd'); a.click('.day .link', 'Alpha'); a.click('#sheet [data-i]', 'Remove every week')
        assert 'Alpha' not in a.text('.day')[0], 'gone on Mon 11 Jan'
        a.tab('week'); assert 'Alpha | 0 h done of 2 h' in a.text('.sr'), a.text('.sr')
        a.click('#tw'); assert 'Alpha | 2 h done of 4 h' in a.text('.sr'), 'the ticked hours of this week must stay: %s' % a.text('.sr')
        assert not a.errors(), a.errors()


def test_split_twice_uses_other_blocks():
    with App(docs=seed()) as a:
        a.tab('projects'); a.click('.pj[data-id=alpha]')
        for n in ('One', 'Two'): a.click('#sp'); a.set('#f-title', n); a.set('#f-hours', '2'); assert a.save() is None
        due = [t['due'] for t in a.docs().values() if ', sitting' in t.get('title', '')]
        assert len(due) == 2 and len(set(due)) == 2, 'two jobs share one block: %s' % due


def test_goal_text_is_saved_when_the_page_closes():
    with App(docs=seed()) as a:
        a.tab('goals'); a.js("const e=document.querySelector('#w-moved');e.value='Quick note';e.dispatchEvent(new Event('input',{bubbles:true}));dispatchEvent(new Event('pagehide'))")
        assert a.docs().get('weeks/2027-01-04', {}).get('moved') == 'Quick note', 'typed text was lost'


def test_quarter_hours_really_took():
    with App(docs=seed()) as a:
        a.click('#pd'); a.click('#pd'); a.click('.day .link', 'Alpha'); a.set('#f-took', '0.75'); assert a.save() is None, '0.75 h is refused'
        assert a.docs()['days/2027-01-04']['took']['mon-a'] == .75


def test_tab_dot_and_count():
    look = "const l=document.querySelector('link[rel=icon]'),s=new Set();for(let i=0;i<24;i++){s.add(l.href);await new Promise(r=>setTimeout(r,100))}return [document.title,s.size,[...s][0]]"
    with App(docs=seed()) as a:
        t = a.js(look); assert t[:2] == ['Planner', 1], 'nothing is due on 6 Jan, so no count and no blinking: %s' % t[:2]
        a.tab('projects'); a.click('.pj[data-id=alpha]')
        for n, due in (('Late', '2027-01-05'), ('Now', '2027-01-06')): a.click('#nt'); a.set('#f-title', n); a.set('#f-due', due); assert a.save() is None
        t = a.js(look); assert t[:2] == ['(2) Planner', 2], 'count and blinking between two icons: %s' % t[:2]
        for i in (0, 1): a.js("const e=[...document.querySelectorAll('.task')].find(x=>/Late|Now/.test(x.textContent)&&!x.classList.contains('done')).querySelector('select');e.value='done';e.dispatchEvent(new Event('change',{bubbles:true}))"); a.wait()
        t = a.js(look); assert t[:2] == ['Planner', 1], 'all done, so the dot stops: %s' % t[:2]
        assert not a.errors(), a.errors()


if __name__ == '__main__':
    sys.exit(1 if main(sys.argv[1:]) else 0)
