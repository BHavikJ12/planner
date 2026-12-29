"""Projects page, areas, tables and the row/task link. Run: python3 tests/test_projects.py [part of a test name]"""
import copy, json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import App, seed

PAST, TODAY, SOON = '2027-01-05', '2027-01-06', '2027-01-08'  # Tue, Wed, Fri


class App(App):
    # the local store answers at once, so shorter pauses are enough here
    def wait(self, s=.25): time.sleep(s if s >= .5 else s * .4)


def eq(got, want, why):
    if got != want and isinstance(got, dict) and isinstance(want, dict):  # show only what differs
        ks = [k for k in {**got, **want} if got.get(k) != want.get(k) or (k in got) != (k in want)]
        got, want = {k: got.get(k, '(missing)') for k in ks}, {k: want.get(k, '(missing)') for k in ks}
    assert got == want, '%s\n    got:  %r\n    want: %r' % (why, got, want)


def ok(a):
    eq(a.errors(), [], 'the page threw errors')


def ids(d, coll): return {k for k in d if k.startswith(coll + '/')}


def same(d):
    """Documents without the empty marks an undo leaves (gone: false, until: '', a skip that is off)."""
    if isinstance(d, dict): return {k: same(v) for k, v in d.items() if not (k in ('gone', 'off') and v is False or k == 'until' and v == '' or k == 'skip' and not any(v.values()))}
    return d


def new(before, after, coll):
    n = ids(after, coll) - ids(before, coll)
    assert len(n) == 1, 'expected one new document in %s, got %s' % (coll, sorted(n))
    n = n.pop()
    return n, after[n]


def block(title, project, s=600, e=660, **k): return dict(title=title, project=project, s=s, e=e, kind='project', **k)


def table(names=('Part', 'Job'), rows=(('P1', 'Cut'), ('P2', 'Weld')), project='alpha', title='Parts'):
    return {'title': title, 'project': project, 'created': '2027-01-02', 'cols': [{'k': 'c%d' % i, 'n': n} for i, n in enumerate(names)],
            'rows': {'r%d' % i: {'o': i, 'st': 'todo', 'c': {'c%d' % j: v for j, v in enumerate(r)}} for i, r in enumerate(rows)}}


def link(**k): return {'title': 'P1: Cut', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': '2027-01-09', 'created': '2027-01-02', 'note': '', 'table': 'tb', 'row': 'r0', **k}


def full():
    """Alpha owns one of everything, also in the past and as a moved block."""
    return seed(**{
        'tables/tb': table(), 'tasks/lk': link(), 'checkins/c1': {'date': '2027-01-04', 'text': 'Went well', 'project': 'alpha'},
        'checkins/c2': {'date': '2027-01-04', 'text': 'Beta note', 'project': 'beta'},
        'tasks/fin': {'title': 'Old work', 'project': 'alpha', 'person': 'Me', 'status': 'done', 'doneAt': PAST, 'due': '', 'created': '2027-01-01', 'note': 'keep', 'hours': 2},
        'days/' + PAST: {'extra': {'x1': block('Alpha', 'alpha'), 'x2': block('Beta', 'beta', 700, 760)}, 'done': {'x1': True}, 'took': {'x1': 2}},
        'days/' + SOON: {'extra': {'x3': block('Alpha', 'alpha'), 'x4': block('Beta', 'beta', 700, 760), 'x5': block('Alpha', 'alpha', 800, 860, gone=True)}},
        'days/2027-01-07': {'mv': {'thu-a': block('Alpha: build', 'alpha', 840, 960)}}})


def project(a, pid):
    a.tab('projects')
    if a.js("return !!document.querySelector('#bt')"): a.click('#bt')
    if a.js("return !!document.querySelector('#ch-all')"): a.click('#ch-all')
    a.click('.pl [data-a=goproj][data-id="%s"]' % pid)
def edit(a, pid): project(a, pid); a.click('#ep')
def open_table(a, tid='tb', pid='alpha'): project(a, pid); a.click('[data-a=table][data-id="%s"]' % tid)
def ask_delete(a, pid): edit(a, pid); a.click('#sheet [data-del]')
def sheet_open(a): return a.js("return document.getElementById('sheet').open")
def grid(a): return a.js("return [...document.querySelectorAll('.tw tbody tr:not(.gr)')].map(r=>[...r.querySelectorAll('td:not([data-l=Status])')].map(c=>c.textContent))")


def paste(a, data, title=''):
    """Adds a table on the open project page. Returns the new document, or the error text."""
    b = a.docs(); a.click('#ntb'); a.set('#f-title', title); a.set('#f-data', data); e = a.save()
    if e: eq(ids(a.docs(), 'tables'), ids(b, 'tables'), 'a refused table must not be saved'); a.close(); return e
    t = new(b, a.docs(), 'tables')[1]
    a.click('#bt')
    return t


def shape(t): return [c['n'] for c in t['cols']], [[r['c'].get(c['k'], '') for c in t['cols']] for r in sorted(t['rows'].values(), key=lambda r: r['o'])]


# ---------- areas and projects

def test_areas_group_projects():
    d = seed(**{'projects/loose': {'name': 'Loose', 'area': '', 'people': [], 'outcome': '', 'order': 0}})
    with App(docs=d) as a:
        a.tab('projects')
        eq(a.text('#view h2')[:3], ['Work', 'Home', 'Not in an area yet'], 'areas in order, projects without one last')
        eq(a.js("return [...document.querySelectorAll('section')].slice(0,3).map(s=>[...s.querySelectorAll('.pj b')].map(b=>b.textContent))"), [['Alpha', 'Beta'], ['Gamma'], ['Loose']], 'projects under their area')
        a.click('[data-id=alpha]')
        eq(a.text('.chips button'), ['All projects', 'Alpha', 'Beta'], 'chips show only the same area')
        a.click('#nt')
        groups = "return [...document.querySelectorAll(a[0]+' optgroup')].map(g=>[g.label,[...g.children].map(o=>o.textContent)])"
        want = [['Work', ['Alpha', 'Beta']], ['Home', ['Gamma']], ['Not in an area yet', ['Loose']]]
        eq(a.js(groups, '#f-project'), want, 'task form: project menu grouped by area'); eq(a.value('#f-project'), 'alpha', 'the open project is preselected'); a.close()
        a.tab('goals'); a.click('#ng'); eq(a.js(groups, '#f-project'), want, 'goal form menu'); eq(a.js("return [...document.querySelectorAll('#f-project > option')].map(o=>o.value)"), ['study', 'business'], 'plain options stay outside the groups'); a.close()
        a.tab('week'); a.click('#pp'); eq(a.js(groups, '#p-pr'), want, 'plan form menu'); a.close()
        ask_delete(a, 'gamma'); eq(sheet_open(a), False, 'nothing attached, so it deletes at once'); a.undo()
        ask_delete(a, 'alpha')
        eq(a.js(groups, '#f-to'), [['Work', ['Move to Beta']], ['Home', ['Move to Gamma']], ['Not in an area yet', ['Move to Loose']]], 'delete form: grouped, without the project itself')
        ok(a)


def test_add_project_from_area_and_new_area():
    with App(docs=seed()) as a:
        a.tab('projects'); b = a.docs(); a.click('[data-a=newproj][data-p=Home]')
        eq(a.value('#f-area'), 'Home', 'area is filled in')
        a.set('#f-name', '   '); assert a.save(), 'a blank name must be refused'
        a.set('#f-name', 'Garden'); eq(a.save(), None, 'saves')
        k, p = new(b, a.docs(), 'projects'); eq((p['name'], p['area']), ('Garden', 'Home'), 'saved in the area'); eq(a.text('h1'), ['Garden'], 'opens the new project')
        a.click('#ch-all'); b = a.docs(); a.click('#np'); eq(a.value('#f-area'), '', 'no area by default'); a.set('#f-name', 'Kite <v2> & "co"'); a.set('#f-area', 'Fun & <games>'); eq(a.save(), None, 'saves')
        new(b, a.docs(), 'projects'); eq(a.text('h1'), ['Kite <v2> & "co"'], 'special characters are shown as typed')
        a.click('#ch-all'); assert 'Fun & <games>' in a.text('#view h2'), 'the new area has a heading'
        eq(a.js("return [...document.querySelectorAll('section')].filter(s=>s.querySelector('h2').textContent==='Home').map(s=>[...s.querySelectorAll('.pj b')].map(b=>b.textContent))"), [['Gamma', 'Garden']], 'listed in its area')
        ok(a)


def test_empty_planner_projects_page():
    with App(docs={'settings/main': {'track': TODAY}, 'settings/week': {'blocks': {}}}) as a:
        a.tab('projects'); assert 'No projects yet.' in a.text('#view')[0], 'says that there are none'
        a.click('#np'); a.set('#f-name', 'Solo'); eq(a.save(), None, 'first project saves'); a.click('#ch-all'); eq(a.text('#view h2'), ['All projects'], 'one group without an area'); ok(a)


def test_edit_every_field():
    with App(docs=seed()) as a:
        edit(a, 'beta')
        for f, v in dict(name='Beta', area='Home', outcome='Two lines\nof text', deadline='2027-01-20', hours='4.5', people=' Asha, ,Ravi ,').items(): a.set('#f-' + f, v)
        eq(a.save(), None, 'saves')
        eq(a.docs()['projects/beta'], {'name': 'Beta', 'area': 'Home', 'outcome': 'Two lines\nof text', 'deadline': '2027-01-20', 'hours': 4.5, 'people': ['Asha', 'Ravi'], 'order': 2}, 'every field is saved and order is kept')
        t = a.text('#view')[0]
        for s in ('Deadline Wed 20 Jan (in 14 days)', '1 h of 4.5 h'): assert s in t, s + ' missing on the project page'
        eq(a.text('.grid h2'), ['Asha', 'Ravi'], 'a panel for each person')
        a.click('#ch-all'); assert 'Deadline Wed 20 Jan' in a.text('[data-id=beta]')[0], 'deadline in the list'
        a.tab('today'); assert 'Beta' in ' '.join(a.text('[data-a=goproj]')), 'project deadline shown on Today'
        edit(a, 'beta'); eq([a.value('#f-' + x) for x in ('hours', 'people', 'deadline')], ['4.5', 'Asha, Ravi', '2027-01-20'], 'the form shows what was saved')
        for f in ('deadline', 'hours', 'people', 'outcome', 'area'): a.set('#f-' + f, '')
        eq(a.save(), None, 'saves'); p = a.docs()['projects/beta']; eq((p['deadline'], p['hours'], p['people'], p['area']), ('', '', [], ''), 'fields can be emptied')
        assert 'Deadline' not in a.text('#view')[0], 'no deadline line any more'; ok(a)


def test_project_page_people_and_done():
    d = seed(**{'tasks/t3': {'title': 'Nobody task', 'project': 'alpha', 'person': '', 'status': 'todo', 'due': '', 'created': '', 'hours': 3},
                'tasks/t4': {'title': 'Late one', 'project': 'alpha', 'person': 'Zed', 'status': 'done', 'doneAt': PAST, 'due': '2027-01-01', 'created': ''}})
    with App(docs=d) as a:
        project(a, 'alpha'); eq(a.text('.grid h2'), ['Me', 'Ravi', 'Nobody yet'], 'people of the project, then people with open tasks')
        assert 'Pending tasks need 3 h in total.' in a.text('#view')[0], 'hours are added up'
        assert 'Late one' not in a.text('#view')[0], 'done tasks are hidden'
        a.click('#sd'); eq(a.text('#sd'), ['Hide 1 done'], 'button text'); a.click('#sd')
        a.click('[data-a=newtask][data-p=Ravi]'); eq(a.value('#f-person'), 'Ravi', 'person filled in'); a.set('#f-title', 'New for Ravi'); b = a.docs(); eq(a.save(), None, 'saves')
        t = new(b, a.docs(), 'tasks')[1]; eq((t['person'], t['project'], t['status']), ('Ravi', 'alpha', 'todo'), 'task saved'); ok(a)


def test_checkins():
    with App(docs=seed()) as a:
        project(a, 'alpha'); b = a.docs(); a.click('#nc'); eq(a.value('#f-date'), TODAY, 'today by default'); a.set('#f-text', 'Done: <x>\nStuck: y'); eq(a.save(), None, 'saves')
        k, c = new(b, a.docs(), 'checkins'); eq(c, {'date': TODAY, 'text': 'Done: <x>\nStuck: y', 'project': 'alpha'}, 'note saved')
        a.click('#nc'); a.set('#f-date', '2027-01-02'); a.set('#f-text', 'Older'); eq(a.save(), None, 'saves')
        eq(a.text('[data-a=ck]'), ['Wed 6 Jan', 'Sat 2 Jan'], 'newest first')
        a.click('[data-a=ck]'); a.set('#f-text', 'Changed'); eq(a.save(), None, 'saves'); eq(a.docs()[k], {'date': TODAY, 'text': 'Changed', 'project': 'alpha'}, 'edit keeps the project')
        b = a.docs(); a.click('[data-a=ck]'); a.click('#sheet [data-del]'); assert k not in a.docs(), 'deleted'; a.undo(); eq(a.docs(), b, 'undo restores the note')
        a.click('#ch-all'); assert 'Last check-in Wed 6 Jan' in a.text('[data-id=alpha]')[0], 'shown in the list'; ok(a)


def test_blocked_or_overdue():
    d = seed(**{'tasks/t3': {'title': 'Late', 'project': 'alpha', 'person': 'Me', 'status': 'doing', 'due': PAST, 'created': ''},
                'tasks/t4': {'title': 'Due now', 'project': 'alpha', 'person': 'Me', 'status': 'todo', 'due': TODAY, 'created': ''},
                'tasks/t5': {'title': 'Late but done', 'project': 'alpha', 'person': 'Me', 'status': 'done', 'due': PAST, 'created': ''}})
    with App(docs=d) as a:
        a.tab('projects'); eq([x.split(' | ')[0] for x in a.text('.task .link')], ['Late', 'Second'], 'only open tasks that are late or blocked')
        assert '1 blocked' in a.text('[data-id=beta]')[0], 'blocked count in the list'
        a.set('#st-t3', 'done'); a.wait(); eq(a.docs()['tasks/t3']['doneAt'], TODAY, 'finish date saved'); a.set('#st-t2', 'doing'); a.wait()
        assert 'Blocked or overdue' not in a.text('#view h2'), 'the panel goes away when it is empty'; ok(a)


# ---------- renaming

def test_rename_updates_block_titles():
    d = full()
    d['settings/week']['blocks'].update({'w1': {**block('Meet Alpha team', 'alpha', 1000, 1060), 'day': 5}, 'w2': {**block('Alpha helper', 'beta', 1100, 1160), 'day': 5}, 'w3': {**block('alpha: lower case', 'alpha', 1170, 1200), 'day': 5}})
    d['projects/ab'] = {'name': 'Alpha B', 'area': 'Work', 'people': [], 'outcome': '', 'order': 4}
    d['settings/week']['blocks']['w4'] = {**block('Alpha B: test', 'ab', 900, 960), 'day': 5}
    with App(docs=d) as a:
        b = a.docs(); edit(a, 'alpha'); a.set('#f-name', 'Omega'); eq(a.save(), None, 'saves')
        w = copy.deepcopy(b)
        w['projects/alpha'].update(name='Omega', deadline='', hours='')
        for k, t in {'mon-a': 'Omega', 'thu-a': 'Omega: build', 'w3': 'Omega: lower case'}.items(): w['settings/week']['blocks'][k]['title'] = t
        w['days/' + PAST]['extra']['x1']['title'] = w['days/' + SOON]['extra']['x3']['title'] = 'Omega'
        w['days/2027-01-07']['mv']['thu-a']['title'] = 'Omega: build'
        g = a.docs(); eq({k: g[k] for k in g if g[k] != w.get(k)}, {}, 'only titles of its own blocks that start with the name change'); eq(set(g), set(w), 'no document added or lost')
        a.click('#ch-all'); b = a.docs(); edit(a, 'ab'); a.set('#f-name', 'Alpha'); eq(a.save(), None, 'saves'); g = a.docs()
        eq(g['settings/week']['blocks']['w4']['title'], 'Alpha: test', 'the longer name is replaced whole'); g['settings/week']['blocks']['w4']['title'] = 'Alpha B: test'; eq(g['settings/week'], b['settings/week'], 'nothing else changed'); ok(a)


def test_rename_leaves_longer_words_alone():
    d = seed(**{'projects/art': {'name': 'Art', 'area': 'Home', 'people': [], 'outcome': '', 'order': 4}})
    d['settings/week']['blocks'].update({'a1': {**block('Article draft', 'art'), 'day': 5}, 'a2': {**block('Art', 'art', 700, 760), 'day': 5}, 'a3': {**block('Art: sketch', 'art', 800, 860), 'day': 5}})
    with App(docs=d) as a:
        edit(a, 'art'); a.set('#f-name', 'Music'); eq(a.save(), None, 'saves'); w = a.docs()['settings/week']['blocks']
        eq([w[k]['title'] for k in ('a1', 'a2', 'a3')], ['Article draft', 'Music', 'Music: sketch'], 'a block called "Article draft" is not named after the project "Art"'); ok(a)


# ---------- deleting projects

def test_delete_simple():
    with App(docs=seed()) as a:
        b = a.docs(); ask_delete(a, 'gamma'); eq(sheet_open(a), False, 'no questions when nothing is attached'); g = a.docs()
        assert 'projects/gamma' not in g, 'deleted'; eq({k: v for k, v in b.items() if k != 'projects/gamma'}, g, 'nothing else touched'); eq(a.text('h1'), ['Projects'], 'back on the list')
        a.undo(); eq(a.docs(), b, 'undo restores everything'); assert 'Gamma' in a.text('.pj b'), 'shown again'; ok(a)


def test_delete_forces_a_choice():
    with App(docs=full()) as a:
        b = a.docs(); ask_delete(a, 'alpha')
        eq(a.text('#sheet p.dim'), ['This includes 3 tasks, 1 goal, 2 weekly blocks, 1 calendar block, 1 table, 1 check-in note.'], 'says what is attached; past and removed blocks are not counted')
        eq(a.save(), 'Choose what should happen to them first.', 'must choose'); eq(a.docs(), b, 'nothing deleted yet'); a.close(); eq(a.docs(), b, 'closing changes nothing'); ok(a)


def _delete_all(sync):
    with App(docs=full(), sync=sync) as a:
        if sync:
            a.set('#em', 'a@b.c'); a.set('#pw', 'secret'); a.click('#login button'); a.wait(.6)
        b = a.docs(); ask_delete(a, 'alpha'); a.set('#f-to', ''); eq(a.save(), None, 'saves'); a.wait(); g = a.docs()
        eq(set(b) - set(g), {'projects/alpha', 'tasks/t1', 'tasks/lk', 'tasks/fin', 'goals/g1', 'tables/tb', 'checkins/c1'}, 'exactly its own documents are deleted')
        eq(set(g) - set(b), set(), 'no document added')
        for k in ('projects/beta', 'projects/gamma', 'tasks/t2', 'checkins/c2', 'settings/main'): eq(g[k], b[k], k + ' must not change')
        eq({k for k, v in g['settings/week']['blocks'].items() if v.get('until')}, {'mon-a', 'thu-a'}, 'only its weekly blocks end')
        eq(g['days/' + PAST], b['days/' + PAST], 'past calendar blocks stay as history')
        eq([g['days/' + SOON]['extra'][k].get('gone', False) for k in ('x3', 'x4', 'x5')], [True, False, True], 'its future blocks are removed, the others stay')
        eq(a.text('h1'), ['Projects'], 'back on the list'); assert 'Left over from deleted projects' not in a.text('#view h2'), 'nothing is left over'
        a.undo(); a.wait(); eq(same(a.docs()), same(b), 'undo restores every document'); a.load('projects'); eq(same(a.docs()), same(b), 'also after a reload')
        assert 'Alpha' in a.text('.pj b'), 'shown again'; ok(a)


def test_delete_everything_and_undo(): _delete_all(False)
def test_delete_everything_and_undo_synced(): _delete_all(True)


def test_delete_move_and_undo():
    with App(docs=full()) as a:
        b = a.docs(); ask_delete(a, 'alpha'); a.set('#f-to', 'gamma'); eq(a.save(), None, 'saves'); g = a.docs()
        w = json.loads(json.dumps(b).replace('"project": "alpha"', '"project": "gamma"')); del w['projects/alpha']; w['days/' + SOON]['extra']['x5']['project'] = 'alpha'
        eq({k: g.get(k) for k in w if g.get(k) != w[k]}, {}, 'everything moves to the other project and nothing else changes'); eq(set(g), set(w), 'only the project is deleted')
        assert 'Alpha deleted, the rest moved to Gamma.' in a.toast(), 'message: ' + a.toast()
        a.undo(); eq(same(a.docs()), same(b), 'undo restores every document'); ok(a)


def test_delete_keeps_day_given_to_another_project():
    d = seed(**{'days/2027-01-07': {'mv': {'thu-a': block('Beta', 'beta', 540, 660)}}})
    with App(docs=d) as a:
        shown = lambda: (a.tab('week'), a.js("return [...document.querySelectorAll('.wk .c')][3].innerText"))[1]
        assert 'Beta' in shown(), 'before: Thursday 7 January was changed to Beta for that day only'
        ask_delete(a, 'alpha'); a.set('#f-to', ''); eq(a.save(), None, 'saves')
        assert 'Beta' in shown(), 'deleting Alpha removed a calendar block that belongs to Beta'; ok(a)


def test_delete_removes_day_taken_from_another_project():
    d = seed(**{'days/' + SOON: {'mv': {'fri-b': block('Alpha', 'alpha', 960, 1020)}}})
    with App(docs=d) as a:
        ask_delete(a, 'alpha'); a.set('#f-to', ''); eq(a.save(), None, 'saves'); a.tab('week')
        assert 'Alpha' not in a.js("return [...document.querySelectorAll('.wk .c')].slice(2).map(x=>x.innerText).join()"), 'an upcoming "Alpha" block is still in the calendar after "Delete them too"'
        a.undo(); eq(same(a.docs()), same(d), 'undo restores every document'); ok(a)


def test_delete_project_with_only_a_changed_day():
    d = seed(**{'days/' + SOON: {'mv': {'fri-b': block('Gamma', 'gamma', 960, 1020)}}})
    with App(docs=d) as a:
        ask_delete(a, 'gamma')
        if sheet_open(a): a.set('#f-to', ''); eq(a.save(), None, 'saves')
        assert 'Left over from deleted projects' not in a.text('#view h2'), 'nothing is left over'
        a.tab('week'); assert 'Gamma' not in a.js("return [...document.querySelectorAll('.wk .c')].map(x=>x.innerText).join()"), 'an upcoming block still points to the deleted project'; ok(a)


def test_delete_dialog_shows_name_as_typed():
    d = seed(); d['projects/alpha']['name'] = 'Kit <v2>'
    with App(docs=d) as a:
        ask_delete(a, 'alpha'); eq(a.text('#sheet h2'), ['Delete Kit <v2>'], 'the name in the delete form'); ok(a)


def _orphans():
    d = full(); del d['projects/alpha']
    d['tasks/z'] = {'title': 'Zeta task', 'project': 'zeta', 'person': 'Me', 'status': 'todo', 'due': '', 'created': ''}
    d['goals/s'] = {'title': 'Study goal', 'project': 'study', 'by': '', 'done': False}; d['goals/n'] = {'title': 'No project', 'project': '', 'by': '', 'done': False}
    return d


def test_leftovers_move_delete_undo():
    with App(docs=_orphans()) as a:
        a.tab('projects'); b = a.docs()
        eq(sorted(a.js("return [...document.querySelectorAll('[data-a=clean]')].map(x=>x.dataset.id)")), ['alpha', 'zeta'], 'one line for each deleted project; study and empty are fine')
        a.click('[data-a=clean][data-id=alpha]'); eq(a.save(), 'Choose what should happen to them first.', 'must choose')
        a.set('#f-to', 'beta'); eq(a.save(), None, 'saves'); g = a.docs(); eq([g[k]['project'] for k in ('tasks/t1', 'tasks/lk', 'goals/g1', 'tables/tb', 'checkins/c1')], ['beta'] * 5, 'moved'); eq(set(g), set(b), 'nothing deleted')
        a.undo(); eq(same(a.docs()), same(b), 'undo of the move')
        a.click('[data-a=clean][data-id=alpha]'); a.set('#f-to', ''); eq(a.save(), None, 'saves'); g = a.docs()
        eq(set(b) - set(g), {'tasks/t1', 'tasks/lk', 'tasks/fin', 'goals/g1', 'tables/tb', 'checkins/c1'}, 'only what was left of that project is deleted'); eq(g['days/' + PAST], b['days/' + PAST], 'history stays')
        eq(a.js("return [...document.querySelectorAll('[data-a=clean]')].map(x=>x.dataset.id)"), ['zeta'], 'that line is gone')
        a.undo(); eq(same(a.docs()), same(b), 'undo of the deletion'); assert 'projects/alpha' not in a.docs(), 'the project itself is not invented'; ok(a)


# ---------- tables

def test_paste_json():
    with App(docs=seed()) as a:
        project(a, 'alpha')
        t = paste(a, json.dumps({'title': 'Build plan', 'rows': [{'id': 1, 'due_date': 'Mon', 'isReady': True}, {'id': 2, 'due_date': None, 'extra': {'a': 1}}]}))
        eq(t['title'], 'Build plan', 'title from the data'); eq(t['project'], 'alpha', 'belongs to the open project')
        eq(shape(t), (['ID', 'Due date', 'Is ready', 'Extra'], [['1', 'Mon', 'true', ''], ['2', '', '', '{"a":1}']]), 'object with rows')
        t = paste(a, '```json\n[{"Name":"A","Qty":0},{"Name":"B","Qty":2}]\n```', 'Mine'); eq((t['title'],) + shape(t), ('Mine', ['Name', 'Qty'], [['A', '0'], ['B', '2']]), 'plain list in a code fence')
        t = paste(a, '[["a","b"],["c","d","e"]]'); eq((t['title'],) + shape(t), ('Table', ['a', 'b', 'Column 3'], [['c', 'd', 'e']]), 'list of lists')
        t = paste(a, '{"columns":["part_no",{"key":"q","name":"How many"}],"rows":[["P1",3],{"part_no":"P2","q":4}]}'); eq(shape(t), (['Part no', 'How many'], [['P1', '3'], ['P2', '4']]), 'explicit columns'); ok(a)


def test_paste_text():
    with App(docs=seed()) as a:
        project(a, 'alpha')
        t = paste(a, 'Part\tNote\tQty\r\nP1\t"Line one\nLine ""two"", ok"\t3\r\nP2\t\t\r\n\r\nP3\t5" pipe\t1\r\n'); eq(shape(t), (['Part', 'Note', 'Qty'], [['P1', 'Line one\nLine "two", ok', '3'], ['P2', '', ''], ['P3', '5" pipe', '1']]), 'Excel cells with a quoted newline')
        t = paste(a, 'Name,Note\n"Doe, Jo","said ""hi"""\nSam,x,extra'); eq(shape(t), (['Name', 'Note', 'Column 3'], [['Doe, Jo', 'said "hi"', ''], ['Sam', 'x', 'extra']]), 'CSV, with a longer row')
        t = paste(a, '| Part | Job |\n|:---|---:|\n| P1 | a \\| b |\n| P2 | <i>x</i> |\n'); eq(shape(t), (['Part', 'Job'], [['P1', 'a | b'], ['P2', '<i>x</i>']]), 'Markdown')
        t = paste(a, 'Part, Job, Who'); eq(shape(t), (['Part', 'Job', 'Who'], []), 'only names gives an empty table'); ok(a)


def test_paste_empty_corner_cell():
    with App(docs=seed()) as a:
        project(a, 'alpha'); t = paste(a, '\tMon\tTue\nCut\t1\t2\nWeld\t3\t4')
        eq(shape(t), (['Column 1', 'Mon', 'Tue'], [['Cut', '1', '2'], ['Weld', '3', '4']]), 'an empty first cell in the header must not shift the column names'); ok(a)


def test_paste_bad_input_and_limits():
    with App(docs=seed()) as a:
        project(a, 'alpha')
        for data, want in {'{"rows":[': 'mistake in it', '{"a":1}': 'needs a "rows" list', '[1,2]': 'needs a "rows" list', '[]': 'No columns', 'A,B\n"x,1': 'never closed', '   ': 'No columns'}.items():
            e = paste(a, data); assert isinstance(e, str) and (want in e or 'invalid' in e and not data.strip()), '%r should say %r, got %r' % (data, want, e)
        big = 'That is too big. The limit is 30 columns and 500 rows.'
        eq(paste(a, ','.join('c%d' % i for i in range(31))), big, '31 columns'); eq(paste(a, 'A\n' + '\n'.join('x%d' % i for i in range(501))), big, '501 rows')
        eq(len(paste(a, ','.join('c%d' % i for i in range(30)))['cols']), 30, '30 columns fit'); eq(len(paste(a, 'A\n' + '\n'.join('x%d' % i for i in range(500)))['rows']), 500, '500 rows fit'); ok(a)


def test_grouping_and_rows():
    d = seed(**{'tables/tb': table(('Stage', 'Job', 'Note'), (('One', 'Cut', 'n'), ('Two', 'Weld', ''), ('One', 'File', ''), ('', 'Loose', '')))})
    with App(docs=d) as a:
        open_table(a); eq(a.text('.gr th'), ['One 0 of 2 done', 'Two 0 of 1 done', 'Other 0 of 1 done'], 'grouped by the first column'); eq(a.text('thead th'), ['Job', 'Note', 'Status'], 'the first column is not repeated')
        eq([r[0] for r in grid(a)], ['Cut', 'File', 'Weld', 'Loose'], 'rows under their group')
        a.set('#rs-r0', 'done'); a.wait(); assert '1 of 2 done' in a.text('.gr th')[0], 'group count'; eq(a.docs()['tables/tb']['rows']['r0'], {'o': 0, 'st': 'done', 'c': {'c0': 'One', 'c1': 'Cut', 'c2': 'n'}}, 'status saved, cells kept')
        a.click('#nr'); a.set('#f-c0', 'Two'); a.set('#f-c1', 'Paint\nblue'); a.set('#f-st', 'doing'); b = a.docs()['tables/tb']['rows']; eq(a.save(), None, 'saves')
        rows = a.docs()['tables/tb']['rows']; k = (set(rows) - set(b)).pop(); eq(rows[k], {'o': 4, 'st': 'doing', 'c': {'c0': 'Two', 'c1': 'Paint\nblue', 'c2': ''}}, 'new row goes last'); eq({x: rows[x] for x in b}, b, 'other rows unchanged')
        a.click('[data-a=row][data-id=r2]'); a.set('#f-c1', 'Sand'); eq(a.save(), None, 'saves'); eq(a.docs()['tables/tb']['rows']['r2'], {'o': 2, 'st': 'todo', 'c': {'c0': 'One', 'c1': 'Sand', 'c2': ''}}, 'row edited')
        b = a.docs(); a.click('[data-a=row][data-id=r1]'); a.click('#sheet [data-i]', 'Delete row'); assert 'Weld' not in str(grid(a)), 'row is gone'; eq(a.text('.row .num'), ['1 of 4 done'], 'count follows')
        a.undo(); eq(same(a.docs()), same(b), 'undo restores the row'); assert 'Weld' in str(grid(a)), 'row is back'
        a.click('#nr'); [a.set('#f-c%d' % i, '') for i in range(3)]; eq(a.save(), 'The row is empty.', 'an empty row is refused'); a.close()
        a.click('#bt'); assert '1 of 5 done' in a.text('[data-a=table]')[0], 'count on the project page'; ok(a)


def _cols(a, names):
    a.click('#et'); a.set('#f-cols', '\n'.join(names)); eq(a.save(), None, 'saves')
    return shape(a.docs()['tables/tb'])


def test_edit_columns():
    d = seed(**{'tables/tb': table(('A', 'B', 'C'), (('a1', 'b1', 'c1'), ('a2', 'b2', 'c2')))})
    with App(docs=d) as a:
        open_table(a); b = a.docs(); a.click('#et'); eq(a.value('#f-cols'), 'A\nB\nC', 'one name on each line'); a.close()
        for names, rows, why in [(['A', 'New', 'C'], ['a1', 'b1', 'c1'], 'rename in the middle'), (['X', 'B', 'C'], ['a1', 'b1', 'c1'], 'rename the first'), (['A', 'B', 'Z'], ['a1', 'b1', 'c1'], 'rename the last'),
                                 (['A', 'B', 'C', 'D'], ['a1', 'b1', 'c1', ''], 'add at the end'), (['D', 'A', 'B', 'C'], ['', 'a1', 'b1', 'c1'], 'add at the start'), (['A', 'D', 'B', 'C'], ['a1', '', 'b1', 'c1'], 'add in the middle'),
                                 (['A', 'C'], ['a1', 'c1'], 'remove'), (['C', 'A', 'B'], ['c1', 'a1', 'b1'], 'reorder'), (['P', 'Q', 'R'], ['a1', 'b1', 'c1'], 'rename all')]:
            got = _cols(a, names); eq((got[0], got[1][0]), (names, rows), why); a.undo(); eq(a.docs(), b, 'undo of: ' + why)
        _cols(a, ['A', 'C']); got = _cols(a, ['A', 'C', 'B']); eq(got[1][0], ['a1', 'c1', ''], 'a column added after a removal starts empty')
        a.click('#et'); a.set('#f-title', 'Renamed'); a.set('#f-project', 'beta'); eq(a.save(), None, 'saves'); eq([a.docs()['tables/tb'][k] for k in ('title', 'project')], ['Renamed', 'beta'], 'title and project')
        a.click('#et'); a.set('#f-cols', '\n'.join('n%d' % i for i in range(31))); eq(a.save(), 'The limit is 30 columns.', 'column limit'); ok(a)


def test_edit_title_keeps_columns_with_same_name():
    with App(docs=seed(**{'tables/tb': table(('Job', 'Note', 'Note'), (('Cut', 'first', 'second'),))})) as a:
        open_table(a); a.click('#et'); a.set('#f-title', 'New title'); eq(a.save(), None, 'saves')
        eq(shape(a.docs()['tables/tb'])[1], [['Cut', 'first', 'second']], 'changing only the title must not remove a column'); ok(a)


def test_edit_title_keeps_column_name_with_newline():
    with App(docs=seed()) as a:
        project(a, 'alpha'); a.click('#ntb'); a.set('#f-data', 'Job\t"Due\ndate"\tWho\nCut\tMon\tMe'); eq(a.save(), None, 'saves')
        k = ids(a.docs(), 'tables').pop(); a.click('#et'); a.set('#f-title', 'New title'); eq(a.save(), None, 'saves'); t = a.docs()[k]
        eq((len(t['cols']), shape(t)[1]), (3, [['Cut', 'Mon', 'Me']]), 'changing only the title must not split or add columns'); ok(a)


def test_delete_table_and_undo():
    with App(docs=full()) as a:
        open_table(a); b = a.docs(); a.click('#et'); a.click('#sheet [data-del]'); g = a.docs(); eq(set(b) - set(g), {'tables/tb'}, 'only the table is deleted'); eq(a.text('h1'), ['Alpha'], 'back on the project')
        a.set('#st-lk', 'doing'); a.wait(); eq(a.docs()['tasks/lk']['status'], 'doing', 'its task still works'); assert 'tables/tb' not in a.docs(), 'the table must not come back by itself'
        a.set('#st-lk', 'todo'); a.wait(); a.undo(); g = a.docs(); g['tasks/lk'].pop('doneAt', 0); eq(g, b, 'undo restores the table'); ok(a)


def test_tables_without_project():
    with App(docs=seed(**{'tables/tb': table(project='gone1'), 'tables/t2': {**table(title='Free')}})) as a:
        a.js("const d=JSON.parse(localStorage[a[0]]);delete d['tables/t2'].project;localStorage[a[0]]=JSON.stringify(d)", 'planner-data-v1'); a.load('projects')
        assert 'Tables without a project' in a.text('#view h2'), 'panel'; a.click('[data-a=table][data-id=t2]'); eq(a.text('#view p.dim')[0], 'No project', 'label'); a.click('#bt'); eq(a.text('h1'), ['Projects'], 'back to the list')
        a.click('[data-a=table][data-id=tb]'); a.click('[data-a=rowtask]'); assert sheet_open(a), 'a task can be made'; a.close()
        a.click('#et'); a.set('#f-title', 'Still free'); eq(a.save(), None, 'saves'); a.click('#et'); a.set('#f-project', 'beta'); eq(a.save(), None, 'saves'); eq(a.docs()['tables/tb']['project'], 'beta', 'put in a project')
        a.click('#bt'); eq(a.text('h1'), ['Beta'], 'back to its project'); ok(a)


# ---------- row to task

def _st(a, tid='lk', rid='r0'): d = a.docs(); return d['tasks/' + tid]['status'], d['tables/tb']['rows'][rid]['st']


def test_row_to_task_prefill_and_no_duplicate():
    d = seed(**{'tables/tb': table(('Stage', 'No', 'Job', 'Note'), (('One', 'P1', 'Cut\nit', 'soon'), ('One', 'Long name', 'Weld', ''), ('Two', '', '', '')))})
    d['tables/tb']['rows']['r0']['st'] = 'doing'
    with App(docs=d) as a:
        open_table(a); b = a.docs(); a.click('[data-a=rowtask][data-id=r0]')
        eq([a.value('#f-' + k) for k in ('title', 'note', 'status', 'project')], ['P1: Cut it', 'Note: soon', 'doing', 'alpha'], 'short code joined with the next column, the rest in Details'); a.close(); eq(a.docs(), b, 'closing the form adds nothing')
        a.click('[data-a=rowtask][data-id=r1]'); eq([a.value('#f-title'), a.value('#f-note')], ['Long name', 'Job: Weld'], 'a long first cell is the title'); a.close()
        a.click('[data-a=rowtask][data-id=r2]'); eq(a.value('#f-title'), '', 'row with only a group'); a.close()
        a.click('[data-a=rowtask][data-id=r0]'); a.set('#f-due', '2027-01-15'); eq(a.save(), None, 'saves'); k, t = new(b, a.docs(), 'tasks'); eq((t['table'], t['row'], t['status'], t['due']), ('tb', 'r0', 'doing', '2027-01-15'), 'linked to the row')
        eq(a.text('[data-a=rowtask][data-id=r0]'), ['Task, due Fri 15 Jan'], 'due date on the row')
        n = len(ids(a.docs(), 'tasks')); a.click('[data-a=rowtask][data-id=r0]'); eq((a.text('#sheet h2'), a.value('#f-due')), (['Edit task'], '2027-01-15'), 'opens the same task'); a.set('#f-due', ''); eq(a.save(), None, 'saves')
        eq(len(ids(a.docs(), 'tasks')), n, 'no second task'); t = a.docs()[k]; eq((t['table'], t['row']), ('tb', 'r0'), 'link kept after an edit'); eq(a.text('[data-a=rowtask][data-id=r0]'), ['Task, no date'], 'no date')
        a.click('[data-a=rowtask][data-id=r1]'); a.set('#f-status', 'blocked'); eq(a.save(), None, 'saves'); eq(a.docs()['tables/tb']['rows']['r1']['st'], 'blocked', 'status chosen while adding goes to the row'); ok(a)


def test_status_sync_everywhere():
    d = seed(**{'tables/tb': table(), 'tasks/lk': link(due=TODAY)})
    with App(docs=d) as a:
        open_table(a); a.set('#rs-r0', 'done'); a.wait(); eq(_st(a), ('done', 'done'), 'row menu'); eq(a.docs()['tasks/lk']['doneAt'], TODAY, 'finish date')
        a.set('#rs-r0', 'todo'); a.wait(); eq(_st(a), ('todo', 'todo'), 'row menu back'); eq(a.docs()['tasks/lk']['doneAt'], '', 'finish date cleared')
        a.click('[data-a=row][data-id=r0]'); a.set('#f-st', 'blocked'); eq(a.save(), None, 'saves'); eq(_st(a), ('blocked', 'blocked'), 'row form')
        a.click('[data-a=rowtask][data-id=r0]'); a.set('#f-status', 'doing'); eq(a.save(), None, 'saves'); eq(_st(a), ('doing', 'doing'), 'task form'); eq(a.value('#rs-r0'), 'doing', 'shown on the row')
        a.click('#bt'); a.set('#st-lk', 'blocked'); a.wait(); eq(_st(a), ('blocked', 'blocked'), 'task menu on the project page')
        a.click('#ch-all'); a.set('#st-lk', 'todo'); a.wait(); eq(_st(a), ('todo', 'todo'), 'task menu in Blocked or overdue')
        a.tab('today'); a.set('#st-lk', 'done'); a.wait(); eq(_st(a), ('done', 'done'), 'task menu on Today')
        eq(a.docs()['tables/tb']['rows']['r1'], d['tables/tb']['rows']['r1'], 'the other row never changed'); ok(a)


def test_refused_row_edit_changes_nothing():
    with App(docs=seed(**{'tables/tb': table(), 'tasks/lk': link()})) as a:
        open_table(a); b = a.docs(); a.click('[data-a=row][data-id=r0]'); a.set('#f-c0', ''); a.set('#f-c1', ''); a.set('#f-st', 'done'); eq(a.save(), 'The row is empty.', 'refused'); a.close()
        eq(a.docs(), b, 'the row was refused, so its task must not be marked as done'); ok(a)


def test_deleted_task_row_or_table():
    with App(docs=seed(**{'tables/tb': table(), 'tasks/lk': link()})) as a:
        open_table(a); b = a.docs(); a.click('[data-a=rowtask][data-id=r0]'); a.click('#sheet [data-del]'); eq(a.text('[data-a=rowtask][data-id=r0]'), ['Add as task'], 'the row can become a task again')
        a.set('#rs-r0', 'doing'); a.wait(); assert 'tasks/lk' not in a.docs(), 'a row change must not bring the task back'; a.set('#rs-r0', 'todo'); a.wait(); a.undo(); eq(a.docs(), b, 'undo restores the task'); assert 'Task, due' in a.text('[data-a=rowtask][data-id=r0]')[0], 'link is back'
        a.click('[data-a=row][data-id=r0]'); a.click('#sheet [data-i]', 'Delete row'); r = a.docs()['tables/tb']; a.click('#bt'); a.set('#st-lk', 'done'); a.wait(); g = a.docs(); eq(g['tasks/lk']['status'], 'done', 'the task works without its row'); eq(g['tables/tb'], r, 'the deleted row is left alone')
        a.click('#sd'); a.click('[data-a=task][data-id=lk]'); a.set('#f-status', 'todo'); eq(a.save(), None, 'task form without its row'); eq(a.docs()['tables/tb'], r, 'still left alone')
        a.click('[data-a=table]'); a.click('#et'); a.click('#sheet [data-del]'); a.click('[data-a=task][data-id=lk]'); a.set('#f-status', 'doing'); eq(a.save(), None, 'task form without its table'); assert not ids(a.docs(), 'tables'), 'the table stays deleted'
        a.tab('today'); a.set('#st-lk', 'done'); a.wait(); assert not ids(a.docs(), 'tables'), 'the table stays deleted'; ok(a)


if __name__ == '__main__':
    want = sys.argv[1] if len(sys.argv) > 1 else ''
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith('test_') and want in n]

    def run(t):
        s = time.time()
        try: t[1](); e = ''
        except Exception as x: e = str(x) if isinstance(x, AssertionError) and str(x) else traceback.format_exc()
        print('%s %s (%.1f s)%s' % ('FAIL' if e else 'PASS', t[0], time.time() - s, '\n    ' + e if e else ''), flush=True)
        return not e

    with ThreadPoolExecutor(3) as ex: res = list(ex.map(run, tests))
    print('%d passed, %d failed' % (sum(res), len(res) - sum(res)))
    sys.exit(not all(res))
