// open + save without any change
T.ok(!app.S.dirty, 'opened');
T.ok(await app.cmdSave(), 'saved without changes');
