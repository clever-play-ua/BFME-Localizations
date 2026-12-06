"""Easy CSF Editor 0.5 tests: the real program runs with an invisible window and a test script (t_*.js) drives it.
Settings and unsaved work go to tests/work/data, never to the user's %APPDATA%.

usage: python run.py <big.csf> [main] [hot] [bytes] [str] [big]
  <big.csf>  any real .csf to test on; t_main.js expects BFME2/RotWK-like lotr.csf with 29 486 labels
             (OBJECT:GondorImrahil = «Принц Імрагіль»), e.g. the AoR Ukrainian lotr.csf
  the program: ../target/release/easy_csf_editor.exe, or CSF_EXE=<path>"""
import os, sys, json, shutil, subprocess, time
import csfread
H = os.path.dirname(os.path.abspath(__file__))
EXE = os.environ.get('CSF_EXE') or os.path.join(H, '..', 'target', 'release', 'easy_csf_editor.exe')
SRC = sys.argv[1] if len(sys.argv) > 1 else ''
W = os.path.join(H, 'work'); DATA = os.path.join(W, 'data')
FILE = os.path.join(W, 't.csf'); SAVEAS = os.path.join(W, 't_saveas.csf'); BAD = os.path.join(W, 'bad.csf')
fails = 0
def check(c, m):
    global fails
    print(('OK   ' if c else 'FAIL ') + m); fails += 0 if c else 1

def wm_close(pid):
    import ctypes, ctypes.wintypes as Wt
    u = ctypes.windll.user32
    found = []
    @ctypes.WINFUNCTYPE(Wt.BOOL, Wt.HWND, Wt.LPARAM)
    def cb(h, _):
        q = Wt.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(q))
        if q.value == pid:
            b = ctypes.create_unicode_buffer(300); u.GetWindowTextW(h, b, 300)
            if 'Easy CSF Editor' in b.value: found.append(h)
        return True
    u.EnumWindows(cb, 0)
    for h in found: u.PostMessageW(h, 0x10, 0, 0)

def run(script, args=(), timeout=90, cfg=None, kill_after=None, close=False):
    global fails
    rep = os.path.join(W, 'report.txt')
    if os.path.exists(rep): os.remove(rep)
    js = 'const CFG = ' + json.dumps(cfg or {'file': FILE, 'saveas': SAVEAS, 'bad': BAD}) + ';\n' + open(os.path.join(H, script), encoding='utf-8').read()
    sp = os.path.join(W, 'script.js'); open(sp, 'w', encoding='utf-8').write(js)
    env = dict(os.environ, CSF_HIDDEN='1', CSF_DATA_DIR=DATA, CSF_TEST_SCRIPT=sp, CSF_TEST_REPORT=rep)
    p = subprocess.Popen([EXE, *args], env=env)
    t0 = time.time()
    closed = False
    while time.time() - t0 < (kill_after or timeout):
        if p.poll() is not None: break
        if close and not closed and os.path.exists(rep):
            time.sleep(0.3); wm_close(p.pid); closed = True   # the ✕ button
        time.sleep(0.2)
    if kill_after:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True)
        print(f'   [{script}] process killed (like a power cut)')
        if os.path.exists(rep):
            r = open(rep, encoding='utf-8').read()
            print(f'--- {script}\n' + r)
            fails += r.count('FAIL ')
        return None
    if p.poll() is None:
        subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True)
        print(f'FAIL [{script}] timeout'); return None
    r = open(rep, encoding='utf-8').read() if os.path.exists(rep) else 'FAIL no report'
    print(f'--- {script}\n' + r)
    fails += r.count('\nFAIL') + r.startswith('FAIL')
    return r

def clear_session():
    for f in ('session.json', 'recovery.csf'):
        if os.path.exists(os.path.join(DATA, f)): os.remove(os.path.join(DATA, f))


def big_tests():
    """.big archives: built ones (several files, RefPack, gaps, nothing to edit) and a copy of a real game archive"""
    import bigtool
    repo = os.path.abspath(os.path.join(H, '..', '..', '..'))
    sys.path.insert(0, os.path.join(repo, '000_TOOLKIT', 'BFME-loc-toolkit', 'python'))
    from pyBIG import refpack
    s1251 = open(os.path.join(repo, '002_BFME_2', '005_BFME2_UKRAINIAN', 'prototype', 'lang', 'ukrainianpatch105', 'lotr.str'), 'rb').read()
    small = ''.join(f'TEST:L{i}\n"Text {i} of the small file"\nEND\n\n' for i in range(200))
    small_rp = refpack.compress(small.encode('utf-8'))
    pic = bytes((i * 37) % 256 for i in range(1000))
    csf_src = open(SRC, 'rb').read()
    MULTI, EMPTY, ONE, OUT = (os.path.join(W, n) for n in ('multi.big', 'empty.big', 'one.big', 'out.csf'))
    entries = [('art\\pic.tga', pic), ('data\\small.str', small_rp), ('lang\\english\\lotr.csf', csf_src),
               ('data\\lotr.str', s1251), ('misc\\readme.txt', b'hello')]
    bigtool.build(MULTI, entries, gaps={0, 2})
    bigtool.build(EMPTY, [('art\\pic.tga', pic), ('misc\\readme.txt', b'hello')])
    bigtool.build(ONE, [('art\\pic.tga', pic), ('data\\only.str', small.encode('utf-8'))])
    multi0, empty0, one0 = (open(p, 'rb').read() for p in (MULTI, EMPTY, ONE))
    csf_n = len(csfread.read(SRC))
    clear_session()
    run('t_big.js', [MULTI], cfg={'multi': MULTI, 'empty': EMPTY, 'one': ONE, 'out': OUT, 'csf_n': csf_n})
    check(open(MULTI + '.bak', 'rb').read() == multi0, '.bak = the archive as it was before the first save')
    ok, got = bigtool.read(MULTI)
    d = dict(got)
    check(ok, 'archive header: size field = file size')
    check([n for n, _ in got] == [n for n, _ in entries], 'file order in the archive kept')
    check(all(d[n] == b for n, b in entries if n in ('art\\pic.tga', 'data\\lotr.str', 'misc\\readme.txt')), 'other files byte for byte the same')
    check(d['data\\small.str'] == small.replace('"Text 5 of the small file"', '"Змінено 3"').encode('utf-8'),
          'compressed .str written back unpacked, only the edited line changed')
    tmp = os.path.join(W, 'entry.csf'); open(tmp, 'wb').write(d['lang\\english\\lotr.csf'])
    c = csfread.read(tmp)
    check(c.get('OBJECT:GondorImrahil') == 'BIG ТЕСТ ✓' and len(c) == csf_n, f'.csf in the archive: edit saved, {len(c)} labels')
    check(csfread.read(OUT) == c, 'save as: the same labels in a separate file')
    check(not os.path.exists(MULTI + '.tmp'), 'no temporary file left')
    check(open(EMPTY, 'rb').read() == empty0 and open(ONE, 'rb').read() == one0, 'archives only opened are untouched')
    check(not os.path.exists(EMPTY + '.bak') and not os.path.exists(ONE + '.bak'), 'no .bak for archives that were not saved')

    # a copy of a real game archive: BFME2 englishpatch105.big (DATA\LOTR.STR, Windows-1252)
    RD = os.path.join(W, 'real'); os.makedirs(RD)
    REAL = os.path.join(RD, 'englishpatch105.big')
    shutil.copy(os.path.join(repo, '002_BFME_2', '002_BFME2_PORTUGAL', 'englishpatch105.big'), REAL)
    orig = open(REAL, 'rb').read()
    _, orig_e = bigtool.read(REAL)
    cfg = lambda step: {'step': step, 'big': REAL}

    def str_lines(b):
        return b.decode('cp1252').split('\r\n')

    def changed_lines():
        ok, now = bigtool.read(REAL)
        others = all(a == b for (n, a), (_, b) in zip(orig_e, now) if n != 'DATA\\LOTR.STR') and len(now) == len(orig_e)
        a, b = str_lines(dict(orig_e)['DATA\\LOTR.STR']), str_lines(dict(now)['DATA\\LOTR.STR'])
        return ok and others, [y for x, y in zip(a, b) if x != y], len(a) == len(b)

    clear_session()
    run('t_big_real.js', [REAL], cfg=cfg('same'))
    check(open(REAL, 'rb').read() == orig, 'real archive saved without changes: byte for byte the same')
    check(open(REAL + '.bak', 'rb').read() == orig, 'real archive: .bak made')
    clear_session()
    run('t_big_real.js', [REAL], cfg=cfg('edit'))
    others, ch, same_n = changed_lines()
    check(others, 'real archive: the other 41 files unchanged, header right')
    check(len(ch) == 1 and 'Teste ção' in ch[0] and same_n, f'real archive: exactly one line of LOTR.STR changed: {ch[:2]}')
    check(open(REAL + '.bak', 'rb').read() == orig, '.bak not overwritten by later saves')
    saved = open(REAL, 'rb').read()
    # the game (or another program) has the archive open
    clear_session()
    hold = open(REAL, 'rb')
    try:
        run('t_big_real.js', [REAL], cfg=cfg('locked'))
    finally:
        hold.close()
    check(open(REAL, 'rb').read() == saved and not os.path.exists(REAL + '.tmp'), 'archive in use: unchanged, no temporary file')
    # no permission to write into the folder (like Program Files)
    clear_session()
    user = os.environ.get('USERNAME', '')
    subprocess.run(['icacls', RD, '/deny', f'{user}:(WD,AD)'], capture_output=True)
    try:
        run('t_big_real.js', [REAL], cfg=cfg('denied'))
    finally:
        subprocess.run(['icacls', RD, '/remove:d', user], capture_output=True)
    check(open(REAL, 'rb').read() == saved, 'no permission: archive unchanged')
    # power cut while editing a file inside the archive, then the next start restores it
    clear_session()
    run('t_big_real.js', [REAL], cfg=cfg('hot'), kill_after=12)
    check(open(REAL, 'rb').read() == saved, 'power cut: archive untouched')
    ses = json.load(open(os.path.join(DATA, 'session.json'), encoding='utf-8'))
    check(ses.get('entry') == 'DATA\\LOTR.STR' and ses.get('dirty') is True, f'session.json remembers the file in the archive: {ses.get("entry")}')
    run('t_big_real.js', [], cfg=cfg('restore'))
    others, ch, same_n = changed_lines()
    check(others and len(ch) == 1 and ch[0].strip() == '"HOT BIG"' and same_n, f'restored work saved into the archive: {ch[:2]}')


if __name__ == '__main__':
    shutil.rmtree(W, ignore_errors=True); os.makedirs(DATA)
    shutil.copy(SRC, FILE)
    open(BAD, 'wb').write(b'not a csf file at all')
    orig = open(FILE, 'rb').read()
    which = sys.argv[2:] or ['main', 'hot', 'bytes', 'str', 'big']
    if 'main' in which:
        run('t_main.js', [FILE])
        check(not os.path.exists(os.path.join(DATA, 'recovery.csf')), 'after save + revert + discard: no recovery.csf left')
        a, b = csfread.read(FILE), csfread.read(SAVEAS)
        check(a == b, 'save as wrote the same labels as save')
        check('TEST:NewLabel' in a and a['TEST:NewLabel'] == 'Новий текст', 'new label in the file')
        check(a.get('OBJECT:GondorImrahilX', '').startswith('Тест Ґґ'), 'renamed label with new text in the file')
        check('OBJECT:GondorImrahil' not in a, 'old name gone')
        check(len(a) == 29486, f'labels in the file: {len(a)}')
        st = json.load(open(os.path.join(DATA, 'settings.json'), encoding='utf-8'))
        check(st.get('theme') == 'dark' and st.get('lang') == 'uk', f'settings saved: theme={st.get("theme")} lang={st.get("lang")}')
    if 'hot' in which:
        shutil.copy(SRC, FILE)
        for f in ('session.json', 'recovery.csf'):
            if os.path.exists(os.path.join(DATA, f)): os.remove(os.path.join(DATA, f))
        run('t_hot1.js', [FILE], kill_after=7)
        rec = os.path.join(DATA, 'recovery.csf')
        check(os.path.exists(rec), 'power cut: recovery.csf was written')
        check(open(FILE, 'rb').read() == orig, 'power cut: the .csf itself is untouched')
        check(csfread.read(rec).get('OBJECT:GondorImrahil') == 'HOT EXIT ТЕКСТ', 'recovery.csf has the edit')
        os.utime(FILE, (time.time() + 100, time.time() + 100))   # the file changes on disk meanwhile
        run('t_hot2.js', [], close=True)
        check(csfread.read(rec).get('OBJECT:GondorImrahil') == 'CLOSED NORMALLY', 'normal close: recovery.csf has the newest edit')
        check(json.load(open(os.path.join(DATA, 'session.json'), encoding='utf-8')).get('dirty') is True, 'session.json: dirty')
        shutil.copy(FILE, SAVEAS)
        run('t_hot3.js', [SAVEAS])
        check(not os.path.exists(rec), '«No»: old unsaved work thrown away')
        # the same again, now answering «Yes»
        shutil.copy(FILE, FILE + '.bak')
        run('t_hot1.js', [FILE], kill_after=7)
        os.utime(FILE, (time.time() + 200, time.time() + 200))
        run('t_hot2.js', [], close=True)
        run('t_hot4.js', [SAVEAS])
        check(csfread.read(FILE).get('OBJECT:GondorImrahil') == 'CLOSED NORMALLY', '«Yes» + save: the edit is in the file')
        check(not os.path.exists(rec), 'after save: no recovery.csf')
    if 'bytes' in which:
        shutil.copy(SRC, FILE)
        run('t_bytes.js', [FILE])
        check(open(FILE, 'rb').read() == orig, 'opened + saved without changes: byte for byte the same')
    if 'str' in which:
        # needs the repository: the old Ukrainian BFME2 patch (Windows-1251) and the UTF-8 subtitles
        repo = os.path.abspath(os.path.join(H, '..', '..', '..'))
        s1251 = os.path.join(repo, '002_BFME_2', '005_BFME2_UKRAINIAN', 'prototype', 'lang', 'ukrainianpatch105', 'lotr.str')
        ssub = os.path.join(repo, '009_CINEMATICS', 'subtitles', 'game', 'uk', 'subtitles_uk.str')
        SF, SUB = os.path.join(W, 'p.str'), os.path.join(W, 'sub.str')
        CSF2, STR2 = os.path.join(W, 'p_conv.csf'), os.path.join(W, 'p_conv.str')
        shutil.copy(s1251, SF); shutil.copy(ssub, SUB)
        for f in ('session.json', 'recovery.csf'):
            if os.path.exists(os.path.join(DATA, f)): os.remove(os.path.join(DATA, f))
        before = open(SF, 'rb').read().decode('cp1251').split('\r\n')
        run('t_str.js', [SF], cfg={'csf': CSF2, 'str2': STR2, 'sub': SUB, 'p': SF}, kill_after=25)
        after_b = open(SF, 'rb').read()
        try:
            after_b.decode('utf-8'); utf = True
        except UnicodeDecodeError:
            utf = False
        check(not utf, '.str stays Windows-1251 (not UTF-8)')
        after = after_b.decode('cp1251').split('\r\n')
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        check(len(changed) == 1 and 'Ґанок' in changed[0][1], f'exactly one line changed in the old part: {changed[:2]}')
        check(after[-5:-1] == ['', 'TEST:StrNew', '\t"Рядок 1\\nРядок 2 з \\"лапками\\""', 'End'], f'new label at the end in the file\'s style: {after[-5:]}')
        a = csfread.read(CSF2)
        check(len(a) == 10900 and a.get('TEST:StrNew') == 'Рядок 1\nРядок 2 з "лапками"', '.str -> .csf conversion')
        s2 = open(STR2, 'rb').read().decode('utf-8')
        check('APT:AcceptChanges\r\n"Прийняти зміни: Ґанок, їжак, «лапки»"\r\nEND' in s2, '.csf -> .str conversion (UTF-8)')
        sub = open(SUB, 'rb').read()
        check(sub == open(ssub, 'rb').read().decode('utf-8').encode('cp1251'), 'subtitles re-encoded to Windows-1251, nothing else changed')
        run('t_str_hot.js', [], close=False)
        check(open(SF, 'rb').read().decode('cp1251').count('"HOT STR"') == 1, 'unsaved .str work restored and saved in Windows-1251')
    if 'big' in which:
        big_tests()
    print('ALL OK' if not fails else f'FAILED: {fails}')
