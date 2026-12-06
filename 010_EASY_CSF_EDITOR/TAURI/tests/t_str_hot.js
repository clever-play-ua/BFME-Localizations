const S = app.S, $ = app.$;
await T.until(() => app.modal());
app.modal().answer('ok');
T.eq(S.kind, 'str', 'restored work is a .str again');
T.eq(S.enc, 'windows-1251', 'with its encoding');
T.eq($('text').value, 'HOT STR', 'restored text');
T.ok(await app.cmdSave(), 'saved');
