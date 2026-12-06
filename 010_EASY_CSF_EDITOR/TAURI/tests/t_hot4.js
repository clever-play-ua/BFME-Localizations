// after «Yes» on the restore question the old work comes back
const S = app.S, $ = app.$;
await T.until(() => app.modal());
app.modal().answer('yes');
await T.until(() => app.modal());
app.modal().answer('ok');
T.eq($('text').value, 'CLOSED NORMALLY', 'work after a normal close is restored');
T.ok(await app.cmdSave(), 'saved');
