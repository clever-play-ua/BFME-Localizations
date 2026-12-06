// .str files: Windows-1251 kept, only the edited line changes, unsupported characters, encodings, .str <-> .csf
const S = app.S, $ = app.$;
T.eq(S.kind, 'str', 'opened as .str');
T.eq(S.enc, 'windows-1251', 'encoding detected');
T.ok($('encbox').classList.contains('show'), 'encoding list visible for .str');
T.eq(S.names.length, 10899, 'labels');
app.search('APT:AcceptChanges');
T.eq($('text').value, 'ПРИЙНЯТИ ЗМІНИ', 'Cyrillic from Windows-1251 reads right: ' + $('text').value);
app.type('Прийняти зміни: Ґанок, їжак, «лапки»');
T.ok(await app.cmdSave(), 'saved in Windows-1251');
app.type('Китайською: 中文');
let p = app.cmdSave();
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().body.includes('中'), 'character Windows-1251 cannot hold: ' + (app.modal() && app.modal().body));
app.modal().answer('ok');
T.eq(await p, false, 'not saved');
T.ok(S.dirty, 'still unsaved');
app.type('Прийняти зміни: Ґанок, їжак, «лапки»');
await T.wait(100);
// new label at the end
p = app.cmdNew();
await T.until(() => app.modal());
app.modal().answer('ok', 'TEST:StrNew');
await p;
app.type('Рядок 1\nРядок 2 з "лапками"');
T.ok(await app.cmdSave(), 'saved with a new label');
// save as .csf converts
T.ok(await app.cmdSaveAs(CFG.csf), 'save as .csf');
T.eq(S.kind, 'csf', 'now a .csf');
T.ok(!$('encbox').classList.contains('show'), 'no encoding list for .csf');
// and back to .str (new file, UTF-8)
T.ok(await app.cmdSaveAs(CFG.str2), 'save as .str');
T.eq(S.kind, 'str', 'a .str again');
T.eq(S.enc, 'utf-8', 'a new .str is UTF-8');
// the UTF-8 subtitles file: change the encoding list
T.ok(await app.openPath(CFG.sub), 'open the UTF-8 subtitles');
T.eq(S.enc, 'utf-8', 'UTF-8 detected');
app.setEnc('windows-1251');
await T.wait(100);
T.ok(S.dirty, 'changing the encoding = unsaved change');
T.ok(await app.cmdSave(), 'subtitles saved as Windows-1251');
// unsaved work on a .str (the Windows-1251 file again)
T.ok(await app.openPath(CFG.p), 'open the Windows-1251 file again');
app.search('APT:Accept');
app.type('HOT STR');
await T.flush();
await T.wait(60000);
