// .big archive with several .csf / .str inside: the picker, a RefPack-compressed .str, saving into the archive
// (.bak on the first save only), Cancel, an archive with nothing to edit, Save as out of the archive
const S = app.S, $ = app.$;
const sel = () => { const e = document.querySelector('.biglist .sel .nm'); return e ? e.textContent : null; };
const items = () => [...document.querySelectorAll('.biglist .it .nm')].map(e => e.textContent);
const filt = v => { $('bigfilter').value = v; $('bigfilter').dispatchEvent(new Event('input')); };

// the archive came from the command line: the picker is open
await T.until(() => app.modal());
T.eq(app.modal() && app.modal().title, app.t('big_title'), 'picker opened');
T.eq(items(), ['data\\lotr.str', 'data\\small.str', 'lang\\english\\lotr.csf'], 'only .csf / .str listed, by name');
T.eq(sel(), 'lang\\english\\lotr.csf', 'lotr.csf picked by default');
filt('SMALL');
T.eq(items(), ['data\\small.str'], 'filter (any case)');
T.eq(sel(), 'data\\small.str', 'the only match is picked');
app.modal().answer('ok');
await T.until(() => S.entry === 'data\\small.str');
T.eq(S.entry, 'data\\small.str', 'compressed .str opened');
T.eq(S.kind, 'str', 'as .str');
T.eq(S.names.length, 200, 'labels from the RefPack-compressed file');
T.eq(S.texts[S.names.indexOf('TEST:L5')], 'Text 5 of the small file', 'text unpacked right');
T.ok(app.title().includes(CFG.multi + ' › data\\small.str'), 'title shows archive › file: ' + app.title());

app.search('TEST:L5');
app.type('Змінено 1');
T.ok(await app.cmdSave(), 'saved into the archive');
T.ok(!S.dirty, 'saved state');
T.ok($('flash').textContent.includes(CFG.multi + '.bak'), 'first save tells about the .bak: ' + $('flash').textContent);
app.type('Змінено 2');
T.ok(await app.cmdSave(), 'saved again');
T.eq($('flash').textContent, app.t('saved'), 'second save: no new .bak');

// switching to another file of the same archive (the list at the top)
const sw = v => { $('entry').value = v; $('entry').dispatchEvent(new Event('change')); };
T.ok($('entrybox').classList.contains('show'), 'switcher shown');
T.eq([...$('entry').options].map(o => o.value), ['data\\lotr.str', 'data\\small.str', 'lang\\english\\lotr.csf'], 'switcher lists the files of the archive');
T.eq($('entry').value, 'data\\small.str', 'switcher shows the open file');
app.type('Змінено 3');
sw('data\\lotr.str');
await T.until(() => app.modal());
T.eq(app.modal() && app.modal().title, app.t('unsaved_title'), 'unsaved changes: asks first');
app.modal().answer(null);
await T.wait(300);
T.eq(S.entry, 'data\\small.str', 'Cancel: the same file stays');
T.eq($('entry').value, 'data\\small.str', 'Cancel: the list shows the open file again');
sw('data\\lotr.str');
await T.until(() => app.modal());
app.modal().answer('save');
await T.until(() => S.entry === 'data\\lotr.str');
T.eq(S.entry, 'data\\lotr.str', 'saved and switched');
T.eq(S.enc, 'windows-1251', 'the other .str with its own encoding');
T.eq($('entry').value, 'data\\lotr.str', 'the list follows');
T.ok(app.title().includes('› data\\lotr.str'), 'title follows: ' + app.title());
sw('data\\small.str');
await T.until(() => S.entry === 'data\\small.str');
T.ok(!app.modal(), 'nothing unsaved: switches without asking');
T.eq(S.texts[S.names.indexOf('TEST:L5')], 'Змінено 3', 'the edit was saved when switching');

// Cancel in the picker leaves the open file alone
let p = app.openPath(CFG.multi);
await T.until(() => app.modal());
app.modal().answer(null);
T.eq(await p, false, 'Cancel: nothing opened');
T.eq(S.entry, 'data\\small.str', 'still the same file');

// the big .csf from the same archive (the picker by default)
p = app.openPath(CFG.multi);
await T.until(() => app.modal());
T.eq(items().length, 3, 'picker again');
app.modal().answer('ok');
T.ok(await p, 'opened');
T.eq(S.entry, 'lang\\english\\lotr.csf', 'lotr.csf from the archive');
T.eq(S.kind, 'csf', 'as .csf');
T.eq(S.names.length, CFG.csf_n, 'all labels');
app.search('OBJECT:GondorImrahil');
app.type('BIG ТЕСТ ✓');
T.ok(await app.cmdSave(), 'saved .csf into the archive');

// an archive without .csf / .str: say there is nothing to edit
p = app.openPath(CFG.empty);
await T.until(() => app.modal());
T.ok(app.modal().body.includes(CFG.empty) && app.modal().body.includes('.csf'), 'nothing to edit: ' + app.modal().body);
app.modal().answer('ok');
T.eq(await p, false, 'nothing opened');
T.eq(S.entry, 'lang\\english\\lotr.csf', 'the open file stays');

// a .big with one .str: opens at once, no picker
T.ok(await app.openPath(CFG.one), 'archive with one file');
T.ok(!app.modal(), 'no picker');
T.eq(S.entry, 'data\\only.str', 'opened at once');
T.ok(!$('entrybox').classList.contains('show'), 'one file in the archive: no switcher');

// Save as takes the file out of the archive
T.ok(await app.openPath(CFG.multi, { entry: 'lang\\english\\lotr.csf' }), 'open by entry name');
T.ok(await app.cmdSaveAs(CFG.out), 'save as a separate file');
T.eq(S.entry, null, 'no longer tied to the archive');
T.ok(!app.title().includes('›'), 'title without the archive: ' + app.title());
T.ok(!$('entrybox').classList.contains('show'), 'a separate file: no switcher');
