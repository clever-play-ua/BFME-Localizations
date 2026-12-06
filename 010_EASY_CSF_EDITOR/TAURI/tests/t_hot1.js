// edit, then the process is killed (power cut) without any saving
app.search('GondorImrahil');
app.type('HOT EXIT ТЕКСТ');
app.applyTheme('dark', true);
await T.flush();
await T.wait(60000);
