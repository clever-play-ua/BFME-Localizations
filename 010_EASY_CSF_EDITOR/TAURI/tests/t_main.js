// main functions: search, select, edit, rename, new, delete, save, save as, revert, open, themes, languages, keys
const S = app.S, $ = app.$;
const W = window.__TAURI__;
T.eq(S.names.length, 29486, 'file opened: number of labels');
T.ok(app.title().includes('t.csf') && !app.title().startsWith('●'), 'title has the path, no ● ' + app.title());
T.ok($('found').textContent.includes('29'), 'found shows the count: ' + $('found').textContent);
T.ok(!$('total').textContent.includes('shown') && !$('state').textContent.includes('language'), 'status bar without «shown» / «language»: ' + $('total').textContent + ' | ' + $('state').textContent);

// search
app.search('GondorImrahil');
T.eq(S.shown.length, 5, 'search GondorImrahil: 5 labels');
T.eq(S.names[S.cur], 'OBJECT:GondorImrahil', 'first match selected');
T.eq($('name').value, 'OBJECT:GondorImrahil', 'label field');
T.eq($('text').value, 'Принц Імрагіль', 'text field');
T.ok($('found').textContent.includes('5'), 'found: 5 -> ' + $('found').textContent);
app.search('gondorimrahil');
T.eq(S.shown.length, 5, 'search ignores case');
app.search('Імрагіль');
T.eq(S.shown.length, 0, 'text search off: no label names with Cyrillic');
T.eq($('name').value, '', 'nothing selected when nothing found');
$('in_text').checked = true; $('in_text').dispatchEvent(new Event('change'));
T.ok(S.shown.length > 0, 'also search in text: found ' + S.shown.length);
$('in_text').checked = false; $('in_text').dispatchEvent(new Event('change'));
app.search('GondorImrahil');

// keys in the list
$('search').focus();
app.key('ArrowDown', { code: 'ArrowDown' });
await T.wait(50);
T.eq(S.names[S.cur], 'CONTROLBAR:GondorImrahilRecruit', 'arrow down moves to the next label');
app.key('ArrowUp', { code: 'ArrowUp' });
await T.wait(50);
T.eq(S.names[S.cur], 'OBJECT:GondorImrahil', 'arrow up moves back');
$('list').focus();
app.key('End', { code: 'End' }); await T.wait(50);
T.eq(S.names[S.cur], 'CONTROLBAR:GondorImrahilHotKey_GC', 'End = last label');
app.key('Home', { code: 'Home' }); await T.wait(50);
T.eq(S.names[S.cur], 'OBJECT:GondorImrahil', 'Home = first label');

// edit text in 13 scripts
const MULTI = 'Тест Ґґ Її ąęł 中文 العربية ไทย Čř Ğş é ñ ü ß\nдругий рядок';
app.type(MULTI);
await T.wait(100);
T.ok(S.dirty, 'edit -> unsaved');
T.ok(app.title().startsWith('● '), 'title gets ●');
T.ok($('dot').classList.contains('dirty'), 'status dot yellow');
T.log('waiting 2 s for recovery.csf');
await T.wait(2200);

// rename
T.ok(await app.rename('OBJECT:GondorImrahilX'), 'rename to a new name');
T.eq(S.names[S.cur], 'OBJECT:GondorImrahilX', 'list shows the new name');
let p = app.rename('LETTER:G');
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().body.includes('LETTER:G'), 'rename to an existing name refused: ' + (app.modal() && app.modal().body));
app.modal().answer('ok'); await p;
T.eq($('name').value, 'OBJECT:GondorImrahilX', 'field returns to the old name');
p = app.rename('OBJECT:Кирилиця');
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().body.length > 5, 'non-Latin name refused: ' + (app.modal() && app.modal().body));
app.modal().answer('ok'); await p;

// new label
p = app.cmdNew();
await T.until(() => app.modal());
T.eq(app.modal().title, app.t('new_title'), 'New label dialog');
app.modal().answer('ok', 'letter:g');
await T.wait(150);
T.ok(app.modal() && app.modal().error().length > 0, 'existing name (other case) refused inside the dialog: ' + (app.modal() && app.modal().error()));
app.modal().answer('ok', 'TEST:NewLabel');
await p;
T.eq(S.names[S.cur], 'TEST:NewLabel', 'new label selected');
T.eq(S.names.length, 29487, 'one label more');
T.eq(S.shown.length, 1, 'search shows the new label');
T.eq($('name').value, 'TEST:NewLabel', 'the Label field shows the new label');
T.eq($('text').value, '', 'and its empty text');
app.type('Новий текст');
await T.wait(50);

// delete
app.search('LETTER:');
const before = S.names.length, victim = S.names[S.cur];
$('list').focus();
p = app.cmdDelete();
await T.until(() => app.modal());
app.modal().answer('ok', 'delete');
await T.wait(100);
T.ok(app.modal() !== null, 'lower-case «delete» does not delete');
app.modal().answer('ok', 'DELETE');
await p;
T.eq(S.names.length, before - 1, 'deleted with DELETE');
T.ok(!S.names.includes(victim), victim + ' is gone');
T.ok(S.cur >= 0, 'next label selected after delete: ' + S.names[S.cur]);
// Delete key opens the same dialog; Escape cancels
$('list').focus();
app.key('Delete', { code: 'Delete' });
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().title === app.t('del_title'), 'Delete key opens the dialog');
app.key('Escape', { code: 'Escape' }); await T.wait(50);
T.ok(app.modal() === null, 'Escape closes it');
T.eq(S.names.length, before - 1, 'nothing deleted on Escape');

// save
T.ok(await app.cmdSave(), 'Ctrl+S saved');
T.ok(!S.dirty && !app.title().startsWith('●'), 'saved: no ●');
T.ok(!$('dot').classList.contains('dirty'), 'status dot green');

// save as
T.ok(await app.cmdSaveAs(CFG.saveas), 'save as');
T.ok(app.title().includes('t_saveas.csf'), 'title has the new path: ' + app.title());

// revert
app.search('TEST:NewLabel');
app.type('this will be thrown away');
await T.wait(50);
p = app.cmdRevert();
await T.until(() => app.modal());
app.modal().answer('yes');
await p;
T.eq($('text').value, 'Новий текст', 'revert: text from disk');
T.ok(!S.dirty, 'revert: saved state');

// open another file with unsaved work: Cancel keeps it, Don't save opens
app.type('unsaved again');
await T.wait(50);
p = app.guard();
await T.until(() => app.modal());
app.modal().answer(null);
T.eq(await p, false, 'Cancel keeps the work');
T.ok(S.dirty, 'still unsaved');
p = app.guard();
await T.until(() => app.modal());
app.modal().answer('discard');
T.eq(await p, true, "Don't save continues");
T.ok(await app.openPath(CFG.file), 'open the first file again');
app.search('GondorImrahilX');
T.eq($('text').value, MULTI, 'text in 13 scripts survived save + open');
app.search('TEST:NewLabel');
T.eq($('text').value, 'Новий текст', 'new label saved');
// open a broken file
const bad = app.openPath(CFG.bad);
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().body.length > 0, 'broken file: message ' + JSON.stringify(app.modal() && app.modal().body.slice(0, 80)));
app.modal().answer('ok'); await bad;
T.eq(S.names.length, 29486, 'broken file did not replace the open one');

// themes
for (const th of ['dark', 'light']) {
  app.applyTheme(th, true);
  T.ok(document.documentElement.classList.contains(th) || th === 'light', 'theme ' + th + ': ' + $('theme').textContent);
}
app.applyTheme('sublime', true);   // a setting saved by an older build
T.eq(S.theme, 'dark', 'old «sublime» setting = dark theme');
T.eq(getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), '#a6e22e', 'dark theme has the Sublime colours');
// languages
app.setLang('uk');
T.ok($('found').textContent.startsWith('знайдено'), 'Ukrainian: ' + $('found').textContent);
T.ok($('theme').textContent.includes('Темна тема'), 'theme button: ' + $('theme').textContent);
app.setLang('ar');
T.eq(document.documentElement.dir, 'rtl', 'Arabic: right to left');
app.setLang('uk');
T.eq(document.documentElement.dir, 'ltr', 'back to left to right');

// keys: Ctrl+N with any layout (by key position), F1
app.key('т', { code: 'KeyN', ctrl: true });
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().title === app.t('new_title'), 'Ctrl+N (Ukrainian layout letter «т») opens New label');
app.key('Escape', { code: 'Escape' }); await T.wait(50);
app.key('F1', { code: 'F1' });
await T.until(() => app.modal());
T.ok(document.querySelector('.about') !== null, 'F1 opens About');
T.ok(document.querySelector('.about .made').textContent.includes('УКРАЇНІ'), 'About: made in Ukraine in Ukrainian');
app.key('Escape', { code: 'Escape' }); await T.wait(50);
T.ok(app.modal() === null, 'About closed');
