// a real archive of the game (BFME2 englishpatch105.big, one .str inside); CFG.step says which part runs
const S = app.S, $ = app.$;
// the label that gets edited: the first one with a short one-line text
const pick = () => S.names.findIndex((n, i) => S.texts[i] && !S.texts[i].includes('\n') && S.texts[i].length < 60);
async function saveFails(key) {
  const p = app.cmdSave();
  await T.until(() => app.modal(), 30000);
  const body = app.modal() ? app.modal().body : '';
  const want = app.tf(key, { path: CFG.big, ch: 'Т', enc: 'Windows-1252' }).split('{')[0].slice(0, 25);
  T.ok(body.includes(want), `${key}: ${body}`);
  if (app.modal()) app.modal().answer('ok');
  T.eq(await p, false, `${key}: not saved`);
  T.ok(S.dirty, `${key}: the work stays unsaved`);
}

if (CFG.step === 'restore') {
  await T.until(() => app.modal());
  app.modal().answer('ok');   // «unsaved work restored»
  T.eq(S.entry, 'DATA\\LOTR.STR', 'restored the file inside the archive');
  T.ok(app.title().includes('› DATA\\LOTR.STR'), 'title: ' + app.title());
  T.eq(S.texts[pick()], 'HOT BIG', 'restored text');
  T.ok(S.dirty, 'restored as unsaved');
  T.ok(await app.cmdSave(), 'saved into the archive');
} else {
  T.ok(!app.modal(), 'one .str inside: no picker');
  T.eq(S.entry, 'DATA\\LOTR.STR', 'opened at once');
  T.eq(S.kind, 'str', '.str');
  T.ok(S.names.length > 1000, 'labels: ' + S.names.length);
  const i = pick();
  app.search(S.names[i]);
  if (CFG.step === 'same') {
    T.ok(await app.cmdSave(), 'saved without changes');
  } else if (CFG.step === 'edit') {
    T.eq(S.enc, 'windows-1252', 'encoding of the file');
    app.type('Тест Ж');
    await saveFails('cannot_encode');
    app.type('Teste ção');
    T.ok(await app.cmdSave(), 'saved into the archive');
  } else if (CFG.step === 'locked') {
    app.type('LOCKED');
    await saveFails('big_locked');
  } else if (CFG.step === 'denied') {
    app.type('DENIED');
    await saveFails('no_permission');
  } else if (CFG.step === 'hot') {
    app.type('HOT BIG');
    await T.wait(2500);   // recovery.csf is written 1.5 s after the change
    await T.flush();
    await T.wait(60000);  // the test kills the process here (power cut)
  }
}
