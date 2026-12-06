// start without a file: the unsaved work from last time must come back
const S = app.S, $ = app.$;
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().title === app.t('restored_title'), 'restored message: ' + (app.modal() && app.modal().title));
T.ok(app.modal() && app.modal().body.includes(app.t('changed_on_disk').trim()), 'warns that the file on disk changed after that');
app.modal().answer('ok');
T.ok(S.dirty && app.title().startsWith('● '), 'restored work is unsaved (●)');
T.eq($('name').value, 'OBJECT:GondorImrahil', 'same label selected');
T.eq($('text').value, 'HOT EXIT ТЕКСТ', 'text from before the power cut');
T.eq($('search').value, 'GondorImrahil', 'same search');
T.ok(document.documentElement.classList.contains('dark'), 'theme remembered (dark)');
app.type('CLOSED NORMALLY');
T.closeWindow = true;   // the test then closes the window with ✕ (WM_CLOSE): no question, work kept
