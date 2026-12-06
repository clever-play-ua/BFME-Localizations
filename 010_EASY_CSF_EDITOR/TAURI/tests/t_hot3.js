// start with ANOTHER file while unsaved work exists: ask; «No» opens the new file
const S = app.S, $ = app.$;
await T.until(() => app.modal());
T.ok(app.modal() && app.modal().title === app.t('restore_title'), 'asks: ' + (app.modal() && app.modal().title));
app.modal().answer('no');
await T.until(() => S.hasFile);
T.ok(app.title().includes('t_saveas.csf'), 'the new file is open: ' + app.title());
T.ok(!S.dirty, 'no unsaved work');
