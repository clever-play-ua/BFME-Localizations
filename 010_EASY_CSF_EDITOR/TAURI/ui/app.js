// Easy CSF Editor 0.5: the window. The .csf file itself lives in Rust (src/main.rs); this page shows it and sends
// every change there at once. Unsaved work is written to recovery.csf 1.5 s after the last change.
'use strict';
const { invoke: rawInvoke } = window.__TAURI__.core;
// calls to Rust go strictly one after another: the browser may deliver parallel calls out of order, and then a
// fast typist's older text could overwrite the newer one
let queue = Promise.resolve();
function invoke(cmd, args) {
  const p = queue.then(() => rawInvoke(cmd, args));
  queue = p.catch(() => {});
  return p;
}
const $ = id => document.getElementById(id);
const root = document.documentElement;
const ROW = 22;
const APP = 'Easy CSF Editor';

const S = {
  names: [], texts: [], counts: [], extras: [], lc: [], tlc: [],
  shown: [], cur: -1, path: null, entry: null, dirty: false, hasFile: false, kind: 'csf', enc: null,
  lang: 'en', theme: 'light',
};
let I = null;        // what Rust sent at start: texts, settings, pictures
let IS_MAC = false;

// ---------- texts ----------
function t(key) {
  const s = I.i18n.strings;
  return (s[S.lang] && s[S.lang][key]) ?? s.en[key] ?? key;
}
function tf(key, args) { return t(key).replace(/\{(\w+)\}/g, (m, k) => (args[k] ?? m)); }
/** errors from Rust come as {"key": ..., placeholders} or as plain text */
function errText(e) {
  try { const o = JSON.parse(e); if (o && o.key) return tf(o.key, o); } catch (_) { /* plain text */ }
  return String(e);
}
function keys(s) { return IS_MAC ? s.replace('Ctrl+Shift+', '⇧⌘').replace('Ctrl+', '⌘') : s; }

function applyTexts() {
  root.lang = S.lang;
  root.dir = S.lang === 'ar' ? 'rtl' : 'ltr';
  document.querySelectorAll('[data-t]').forEach(el => { el.textContent = t(el.dataset.t); });
  $('hint').textContent = t('open_hint');
  applyTheme(S.theme, false);
  updateStatus();
  updateFound();
  updateExtra();
}

// ---------- themes ----------
const THEMES = {
  light: { dark: false, caption: '#f3f3f3', text: '#1b1b1b', icon: '☀' },
  dark: { dark: true, caption: '#1e1f1c', text: '#f8f8f2', icon: '🌙' },   // the colours of Sublime Text
};
function applyTheme(name, save) {
  if (name === 'sublime') name = 'dark';   // 0.5 test builds had a separate Sublime theme: it is the dark one now
  if (!THEMES[name]) name = 'light';
  S.theme = name;
  root.classList.toggle('dark', name === 'dark');
  $('theme').textContent = `${THEMES[name].icon}  ${t(name + '_theme')}  ▾`;
  const th = THEMES[name];
  invoke('window_theme', { dark: th.dark, caption: th.caption, text: th.text });
  if (save) invoke('set_settings', { theme: name });
}
function themeItems() {
  return Object.keys(THEMES).map(n => ({ label: `${THEMES[n].icon}  ${t(n + '_theme')}`, on: S.theme === n, run: () => applyTheme(n, true) }));
}

// ---------- popup menus ----------
let popup = null, popupOwner = null;
function closePopup() {
  if (popup) popup.remove();
  popup = null;
  if (popupOwner) popupOwner.classList.remove('open');
  popupOwner = null;
}
function showPopup(items, owner) {
  closePopup();
  const r = owner.getBoundingClientRect();
  const p = document.createElement('div');
  p.className = 'popup';
  for (const it of items) {
    if (it === '-') { p.appendChild(document.createElement('hr')); continue; }
    const d = document.createElement('div');
    d.className = 'item' + (it.dis ? ' dis' : '') + (it.on ? ' on' : '');
    const l = document.createElement('span'); l.textContent = it.label; d.appendChild(l);
    if (it.keys) { const k = document.createElement('span'); k.className = 'keys'; k.textContent = keys(it.keys); d.appendChild(k); }
    d.onmousedown = e => e.preventDefault();
    d.onclick = () => { if (it.dis) return; closePopup(); it.run(); };
    p.appendChild(d);
  }
  document.body.appendChild(p);
  const w = p.offsetWidth;
  let x = root.dir === 'rtl' ? r.right - w : r.left;
  x = Math.max(4, Math.min(x, innerWidth - w - 4));
  p.style.left = x + 'px';
  p.style.top = r.bottom + 2 + 'px';
  popup = p; popupOwner = owner;
  owner.classList.add('open');
}
function menuItems(which) {
  const has = S.hasFile, sel = S.cur >= 0;
  if (which === 'file') return [
    { label: t('open'), keys: 'Ctrl+O', run: cmdOpen },
    { label: t('save'), keys: 'Ctrl+S', run: cmdSave, dis: !has },
    { label: t('save_as'), keys: 'Ctrl+Shift+S', run: cmdSaveAs, dis: !has },
    '-',
    { label: t('revert'), run: cmdRevert, dis: !(S.dirty && S.path) },
    '-',
    { label: t('exit'), run: cmdExit },
  ];
  if (which === 'edit') return [
    { label: t('find'), keys: 'Ctrl+F', run: focusSearch },
    { label: t('new_label'), keys: 'Ctrl+N', run: cmdNew },
    { label: t('delete_label'), keys: 'Del', run: cmdDelete, dis: !sel },
  ];
  return themeItems();
}
document.querySelectorAll('.menutitle[data-menu]').forEach(el => {
  el.onmousedown = e => {
    e.preventDefault();
    if (popupOwner === el) closePopup(); else showPopup(menuItems(el.dataset.menu), el);
  };
  el.onmouseenter = () => { if (popup && popupOwner !== el && popupOwner.dataset.menu) showPopup(menuItems(el.dataset.menu), el); };
});
$('about_btn').onclick = () => { closePopup(); cmdAbout(); };
$('theme').onmousedown = e => {
  e.preventDefault();
  if (popupOwner === $('theme')) closePopup(); else showPopup(themeItems(), $('theme'));
};
document.addEventListener('mousedown', e => {
  if (popup && !popup.contains(e.target) && !e.target.closest('.menutitle, #theme')) closePopup();
});
window.addEventListener('blur', closePopup);

// ---------- language ----------
function fillLangs() {
  const sel = $('lang');
  sel.innerHTML = '';
  for (const [code, name] of I.i18n.languages) {
    const o = document.createElement('option'); o.value = code; o.textContent = name; sel.appendChild(o);
  }
  sel.value = S.lang;
}
$('lang').onchange = () => {
  S.lang = $('lang').value;
  applyTexts();
  updateTitle();
  invoke('set_settings', { lang: S.lang });
};

// ---------- list ----------
const list = $('list');
let pool = [];
function render() {
  const top = list.scrollTop, h = list.clientHeight;
  $('spacer').style.height = S.shown.length * ROW + 'px';
  const first = Math.max(0, Math.floor(top / ROW));
  const last = Math.min(S.shown.length, first + Math.ceil(h / ROW) + 1);
  const need = Math.max(0, last - first);
  while (pool.length < need) {
    const r = document.createElement('div'); r.className = 'row mono'; list.appendChild(r); pool.push(r);
  }
  pool.forEach((r, k) => {
    if (k < need) {
      const p = first + k, i = S.shown[p];
      r.style.display = '';
      r.style.top = p * ROW + 'px';
      if (r.dataset.i !== String(i) || r.textContent !== S.names[i]) { r.textContent = S.names[i]; r.dataset.i = i; }
      r.classList.toggle('sel', i === S.cur);
    } else {
      r.style.display = 'none';
    }
  });
  $('hint').style.display = S.hasFile ? 'none' : 'flex';
}
list.addEventListener('scroll', render);
window.addEventListener('resize', () => { render(); clampListWidth(); });
list.addEventListener('mousedown', e => {
  const r = e.target.closest('.row');
  if (r) select(+r.dataset.i);
});

/** scroll so that label i is in sight (centre = put it in the middle) */
function reveal(i, centre) {
  const p = S.shown.indexOf(i);
  if (p < 0) return;
  const y = p * ROW, h = list.clientHeight;
  if (centre) list.scrollTop = Math.max(0, y - h / 2 + ROW / 2);
  else if (y < list.scrollTop) list.scrollTop = y;
  else if (y + ROW > list.scrollTop + h) list.scrollTop = y + ROW - h;
  render();
}

function updateFound() {
  $('found').textContent = S.hasFile ? tf('found', { n: S.shown.length.toLocaleString(S.lang) }) : '';
}

/** apply the search; keep the selected label if it still matches, else select the first one */
function filter(opts = {}) {
  const q = $('search').value.trim().toLowerCase(), it = $('in_text').checked;
  const out = [];
  for (let i = 0; i < S.names.length; i++) {
    if (!q || S.lc[i].includes(q) || (it && S.tlc[i].includes(q))) out.push(i);
  }
  S.shown = out;
  updateFound();
  if (S.cur >= 0 && out.includes(S.cur)) {
    reveal(S.cur, true);
  } else if (out.length) {
    const p = Math.min(opts.pos ?? 0, out.length - 1);
    showLabel(out[p]);
    reveal(out[p], opts.pos !== undefined);
  } else {
    showLabel(-1);
    list.scrollTop = 0;
    render();
  }
  uiState(false);
}
$('search').addEventListener('input', () => { list.scrollTop = 0; filter(); scheduleWrite(); });
$('in_text').addEventListener('change', () => { filter(); scheduleWrite(); });

async function select(i) {
  if (i === S.cur) return;
  if (!(await commitName())) return;
  showLabel(i);
  reveal(i, false);
  uiState(false);
  scheduleWrite();
}

function showLabel(i) {
  S.cur = i;
  const has = i >= 0;
  $('name').value = has ? S.names[i] : '';
  $('text').value = has ? S.texts[i] : '';
  $('name').disabled = !has;
  $('text').disabled = !has;
  $('del').disabled = !has;
  $('copy_name').disabled = !has;
  $('copy_text').disabled = !has;
  updateExtra();
  render();
}
function updateExtra() {
  const i = S.cur, parts = [];
  if (i >= 0 && S.counts[i] !== 1) parts.push(tf('multi', { n: S.counts[i] }));
  if (i >= 0 && S.extras[i]) parts.push(tf('extra', { v: S.extras[i] }));
  $('extra').textContent = parts.join('   ');
}

function move(delta, absolute) {
  if (!S.shown.length) return;
  let p = S.shown.indexOf(S.cur);
  if (absolute !== undefined) p = absolute;
  else p = p < 0 ? 0 : p + delta;
  p = Math.max(0, Math.min(S.shown.length - 1, p));
  select(S.shown[p]);
}
const pageRows = () => Math.max(1, Math.floor(list.clientHeight / ROW) - 1);

// ---------- editing ----------
$('text').addEventListener('input', () => {
  const i = S.cur;
  if (i < 0) return;
  const v = $('text').value;
  S.texts[i] = v;
  S.tlc[i] = v.toLowerCase();
  invoke('set_text', { i, text: v }).then(setDirty);
  scheduleWrite();
});

/** a label name typed in the «Label» field is applied with Enter or when leaving the field; false = refused */
async function commitName() {
  const i = S.cur;
  if (i < 0) return true;
  const v = $('name').value.trim();
  if (v === S.names[i]) return true;
  try {
    await invoke('rename', { i, name: v });
    S.names[i] = v;
    S.lc[i] = v.toLowerCase();
    $('name').value = v;
    setDirty(true);
    render();
    scheduleWrite();
    return true;
  } catch (e) {
    $('name').value = S.names[i];
    await info(APP, errText(e));
    return false;
  }
}
$('name').addEventListener('keydown', e => {
  if (e.key === 'Enter') { e.preventDefault(); commitName(); }
  if (e.key === 'Escape') { $('name').value = S.cur >= 0 ? S.names[S.cur] : ''; }
});
$('name').addEventListener('change', () => commitName());

// ---------- .str files: the encoding they are saved in ----------
function setKind(kind, enc) {
  S.kind = kind;
  S.enc = enc;
  $('encbox').classList.toggle('show', kind === 'str');
  if (enc) $('enc').value = enc;
}
$('enc').addEventListener('change', async () => {
  S.enc = $('enc').value;
  setDirty(await invoke('set_encoding', { enc: S.enc }));
  scheduleWrite();
});

// ---------- status, title ----------
function setDirty(d) {
  if (S.dirty === d) return;
  S.dirty = d;
  updateTitle();
  updateStatus();
}
/** the file as the user sees it: a file from a .big is «archive.big › data\lotr.str» */
function shownPath() {
  return S.path && S.entry ? `${S.path} › ${S.entry}` : S.path;
}
function updateTitle() {
  const title = (S.dirty ? '● ' : '') + (S.path ? shownPath() + ' — ' : '') + `${APP} ${I.version.replace(/\.0$/, '')}`;
  document.title = title;
  invoke('set_title', { title });
}
function updateStatus() {
  $('total').textContent = S.hasFile ? `${t('labels')}: ${S.names.length.toLocaleString(S.lang)}` : '';
  $('dot').style.display = S.hasFile ? '' : 'none';
  $('dot').classList.toggle('dirty', S.dirty);
  $('state').textContent = S.hasFile ? t(S.dirty ? 'unsaved' : 'saved') : '';
}
let flashTimer = 0;
function flash(msg, ms = 4000) {
  $('flash').textContent = msg;
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { $('flash').textContent = ''; }, ms);
}

// ---------- unsaved work: session.json + recovery.csf 1.5 s after the last change ----------
let writeTimer = 0;
function scheduleWrite() {
  clearTimeout(writeTimer);
  writeTimer = setTimeout(() => uiState(true), 1500);
}
function uiState(write) {
  return invoke('ui_state', { label: S.cur >= 0 ? S.names[S.cur] : null, search: $('search').value, inText: $('in_text').checked, write });
}

// ---------- files ----------
function showData(d) {
  S.names = d.labels.map(l => l[0]);
  S.texts = d.labels.map(l => l[1]);
  S.counts = d.labels.map(l => l[2]);
  S.extras = d.labels.map(l => l[3]);
  S.lc = S.names.map(n => n.toLowerCase());
  S.tlc = S.texts.map(x => x.toLowerCase());
  S.path = d.path;
  S.entry = d.entry || null;
  setSiblings(d.siblings || []);
  S.hasFile = true;
  S.dirty = d.dirty;
  setKind(d.kind, d.encoding);
  $('search').value = d.search || '';
  $('in_text').checked = !!d.in_text;
  S.cur = d.select ? S.names.indexOf(d.select) : -1;
  list.scrollTop = 0;
  filter();
  if (S.cur >= 0 && S.shown.includes(S.cur)) showLabel(S.cur);
  updateTitle();
  updateStatus();
}

async function openPath(path, opts = {}) {
  try {
    showData(await invoke('load', { path, entry: opts.entry ?? null, select: opts.select ?? null, search: opts.search ?? null, inText: opts.in_text ?? null }));
    return true;
  } catch (e) {
    let big = null;
    try { big = JSON.parse(e); } catch (_) { /* plain text */ }
    if (big && big.key === 'big') return openFromBig(big);
    await info(APP, errText(e));
    return false;
  }
}

/** the other .csf / .str of the same archive: a list at the top to switch between them (only if there are several) */
function setSiblings(names) {
  S.siblings = names;
  const sel = $('entry');
  sel.innerHTML = '';
  for (const n of names) {
    const o = document.createElement('option'); o.value = n; o.textContent = n; sel.appendChild(o);
  }
  if (S.entry) sel.value = S.entry;
  $('entrybox').classList.toggle('show', names.length > 1 && !!S.entry);
}
$('entry').addEventListener('change', async () => {
  const want = $('entry').value;
  $('entry').value = S.entry;   // stays on the open file until the switch really happens
  if (want === S.entry || !(await guard())) return;
  await openPath(S.path, { entry: want });
  $('entry').value = S.entry;
});

/** a .big archive was opened: nothing to edit in it, its only .csf / .str at once, or the user picks one */
async function openFromBig(big) {
  if (!big.entries.length) {
    await info(t('big_title'), tf('big_empty', { path: big.path, total: big.total.toLocaleString(S.lang) }));
    return false;
  }
  const entry = big.entries.length === 1 ? big.entries[0][0] : await pickEntry(big);
  return entry ? openPath(big.path, { entry }) : false;
}

function pickEntry(big) {
  const box = document.createElement('div');
  const h = document.createElement('h2'); h.textContent = t('big_title'); box.appendChild(h);
  const b = document.createElement('div'); b.className = 'body'; b.textContent = tf('big_pick', { path: big.path }); box.appendChild(b);
  const f = document.createElement('input'); f.type = 'text'; f.id = 'bigfilter'; f.className = 'mono'; f.spellcheck = false;
  f.placeholder = t('big_filter'); box.appendChild(f);
  const lst = document.createElement('div'); lst.className = 'biglist mono'; box.appendChild(lst);
  let shown = [], cur = null;
  const kb = n => n < 1024 ? `${n} B` : `${Math.round(n / 1024).toLocaleString(S.lang)} KB`;
  function fill() {
    const q = f.value.trim().toLowerCase();
    shown = big.entries.filter(([n]) => n.toLowerCase().includes(q)).map(([n]) => n);
    if (!shown.includes(cur)) cur = shown[0] ?? null;
    lst.innerHTML = '';
    for (const [n, size] of big.entries) {
      if (!shown.includes(n)) continue;
      const it = document.createElement('div'); it.className = 'it' + (n === cur ? ' sel' : '');
      const a = document.createElement('span'); a.className = 'nm'; a.textContent = n; it.appendChild(a);
      const s = document.createElement('span'); s.className = 'sz'; s.textContent = kb(size); it.appendChild(s);
      it.onmousedown = e => { e.preventDefault(); cur = n; fill(); };
      it.ondblclick = () => { cur = n; modalApi && modalApi.answer('ok'); };
      lst.appendChild(it);
    }
    const sel = lst.querySelector('.sel');
    if (sel) sel.scrollIntoView({ block: 'nearest' });
  }
  f.addEventListener('input', fill);
  f.addEventListener('keydown', e => {
    const d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
    if (!d || !shown.length) return;
    e.preventDefault();
    cur = shown[Math.max(0, Math.min(shown.length - 1, shown.indexOf(cur) + d))];
    fill();
  });
  // the main .csf / .str of the game first: lotr.csf, then lotr.str
  cur = (big.entries.find(([n]) => /(^|[\\/])lotr\.csf$/i.test(n)) || big.entries.find(([n]) => /(^|[\\/])lotr\.str$/i.test(n)) || big.entries[0])[0];
  fill();
  const p = modal({
    html: box, cls: 'bigpick', title: t('big_title'), body: '',
    buttons: [{ label: t('btn_open'), value: 'ok', primary: true }, { label: t('btn_cancel'), value: null, cancel: true }],
  }).then(r => (r.value === 'ok' ? cur : null));
  f.focus();
  return p;
}

/** before opening something else: if there is unsaved work, ask Save / Don't save / Cancel */
async function guard() {
  if (!(await commitName())) return false;
  await queue;   // edits typed a moment ago are still on their way to Rust: their «unsaved» must count

  if (!S.dirty) return true;
  const r = await modal({
    title: t('unsaved_title'),
    body: tf('unsaved_msg', { path: shownPath() || '—' }) +'\n\n' + t('unsaved_open'),
    buttons: [{ label: t('btn_save'), value: 'save', primary: true }, { label: t('btn_discard'), value: 'discard' }, { label: t('btn_cancel'), value: null, cancel: true }],
  });
  if (r.value === 'save') return await cmdSave();
  return r.value === 'discard';
}

async function cmdOpen() {
  if (!(await guard())) return;
  const p = await invoke('pick_open');
  if (p) await openPath(p);
}
/** true = saved */
async function cmdSave() {
  if (!S.hasFile) return false;
  if (!(await commitName())) return false;
  try {
    const r = await invoke('save');
    if (r === false) return await cmdSaveAs();
    setDirty(false);
    // the first save into a .big: say where the copy of the original archive is
    if (r && r.bak) flash(tf('big_bak', { path: r.bak }), 12000); else flash(t('saved'));
    return true;
  } catch (e) {
    await info(APP, errText(e));
    return false;
  }
}
async function cmdSaveAs(path) {
  if (!S.hasFile) return false;
  if (!(await commitName())) return false;
  const p = typeof path === 'string' ? path : await invoke('pick_save');
  if (!p) return false;
  try {
    const r = await invoke('save_as', { path: p });
    S.path = r.path;
    S.entry = null;   // a file from an archive becomes a file of its own
    setSiblings([]);
    setKind(r.kind, r.encoding);
    setDirty(false);
    updateTitle();
    flash(t('saved'));
    return true;
  } catch (e) {
    await info(APP, errText(e));
    return false;
  }
}
async function cmdRevert() {
  if (!S.dirty || !S.path) return;
  const r = await modal({
    title: t('unsaved_title'),
    body: tf('unsaved_msg', { path: shownPath() }) +'\n\n' + t('unsaved_revert'),
    buttons: [{ label: t('btn_revert'), value: 'yes', primary: true }, { label: t('btn_cancel'), value: null, cancel: true }],
  });
  if (r.value !== 'yes') return;
  try { showData(await invoke('revert')); } catch (e) { await info(APP, errText(e)); }
}

async function cmdNew() {
  if (!(await commitName())) return;
  let added = -1;
  const r = await modal({
    title: t('new_title'), body: t('new_prompt'), input: $('search').value.trim(), mono: true,
    buttons: [{ label: t('add'), value: 'ok', primary: true }, { label: t('btn_cancel'), value: null, cancel: true }],
    validate: async v => {
      try { added = await invoke('add', { name: v }); return null; } catch (e) { return errText(e); }
    },
  });
  if (r.value !== 'ok' || added < 0) return;
  const name = r.input.trim();
  if (!S.hasFile) { S.hasFile = true; S.path = null; setKind('csf', null); }
  S.names.push(name); S.texts.push(''); S.counts.push(1); S.extras.push(null);
  S.lc.push(name.toLowerCase()); S.tlc.push('');
  S.cur = added;
  $('search').value = name;
  filter();
  showLabel(added);   // the fields must show the new label (filter only scrolls when the selection stays)
  setDirty(true);
  updateStatus();
  updateTitle();
  scheduleWrite();
  $('text').focus();
}

async function cmdDelete() {
  if (S.cur < 0) { await info(APP, t('select_first')); return; }
  const i = S.cur, pos = S.shown.indexOf(i);
  const r = await modal({
    title: t('del_title'), body: tf('del_prompt', { n: S.names[i] }), input: '', mono: true,
    buttons: [{ label: t('delete'), value: 'ok', primary: true, needs: v => v.trim() === 'DELETE' }, { label: t('btn_cancel'), value: null, cancel: true }],
  });
  if (r.value !== 'ok') return;
  setDirty(await invoke('delete', { i }));
  for (const a of [S.names, S.texts, S.counts, S.extras, S.lc, S.tlc]) a.splice(i, 1);
  S.cur = -1;
  filter({ pos: Math.max(0, pos) });
  updateStatus();
  scheduleWrite();
}

/** File > Exit: like closing the window; the unsaved work is written first and comes back next time */
async function cmdExit() {
  await commitName();
  clearTimeout(writeTimer);
  await uiState(true);
  invoke('quit');
}

function focusSearch() { $('search').focus(); $('search').select(); }

// ---------- copy ----------
async function copy(value) {
  try { await navigator.clipboard.writeText(value); } catch (_) {
    const ta = document.createElement('textarea'); ta.value = value; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove();
  }
  const one = value.replace(/\n/g, ' ');
  flash(tf('copied', { what: one.length > 60 ? one.slice(0, 60) + '…' : one }));
}
$('copy_name').onclick = () => S.cur >= 0 && copy(S.names[S.cur]);
$('copy_text').onclick = () => S.cur >= 0 && copy($('text').value);
$('add').onclick = cmdNew;
$('del').onclick = cmdDelete;

// ---------- splitter (list width is remembered) ----------
let listW = 380;
function setListWidth(w) {
  listW = Math.round(Math.max(200, Math.min(w, innerWidth - 340)));
  root.style.setProperty('--listw', listW + 'px');
  render();
}
function clampListWidth() { setListWidth(listW); }
$('split').addEventListener('mousedown', e => {
  e.preventDefault();
  const x0 = e.clientX, w0 = listW, rtl = root.dir === 'rtl';
  $('split').classList.add('drag');
  const mv = ev => setListWidth(w0 + (rtl ? x0 - ev.clientX : ev.clientX - x0));
  const up = () => {
    removeEventListener('mousemove', mv); removeEventListener('mouseup', up);
    $('split').classList.remove('drag');
    invoke('set_settings', { listWidth: listW * devicePixelRatio });
  };
  addEventListener('mousemove', mv); addEventListener('mouseup', up);
});

// ---------- dialogs ----------
let modalApi = null;   // the open dialog, for keys and for tests
/** a dialog in the theme of the program; resolves to {value, input} */
function modal(o) {
  closePopup();
  return new Promise(resolve => {
    const shade = $('shade');
    shade.innerHTML = '';
    const d = document.createElement('div');
    d.className = 'dlg' + (o.cls ? ' ' + o.cls : '');
    d.setAttribute('role', 'dialog');
    if (o.html) d.appendChild(o.html);
    else {
      const h = document.createElement('h2'); h.textContent = o.title; d.appendChild(h);
      const b = document.createElement('div'); b.className = 'body'; b.textContent = o.body; d.appendChild(b);
    }
    let inp = null, errEl = null;
    if (o.input !== undefined) {
      inp = document.createElement('input'); inp.type = 'text'; inp.value = o.input; inp.spellcheck = false;
      if (o.mono) inp.className = 'mono';
      d.appendChild(inp);
      errEl = document.createElement('div'); errEl.className = 'err'; d.appendChild(errEl);
    }
    const bar = document.createElement('div'); bar.className = 'btns';
    const btns = o.buttons.map(bt => {
      const el = document.createElement('button'); el.textContent = bt.label;
      if (bt.primary) el.className = 'primary';
      el.onclick = () => finish(bt);
      bar.appendChild(el);
      return [bt, el];
    });
    d.appendChild(bar);
    shade.appendChild(d);
    shade.classList.add('show');
    const refresh = () => btns.forEach(([bt, el]) => { if (bt.needs) el.disabled = !bt.needs(inp ? inp.value : ''); });
    if (inp) inp.addEventListener('input', () => { refresh(); if (errEl) errEl.textContent = ''; });
    refresh();
    let busy = false;
    async function finish(bt) {
      if (busy) return;
      const v = inp ? inp.value : '';
      if (bt.needs && !bt.needs(v)) return;
      if (bt.primary && o.validate) {
        busy = true;
        const e = await o.validate(v.trim());
        busy = false;
        if (e) { errEl.textContent = e; inp.focus(); return; }
      }
      shade.classList.remove('show');
      shade.innerHTML = '';
      modalApi = null;
      resolve({ value: bt.value, input: v });
    }
    const primary = btns.find(([bt]) => bt.primary) || btns[0];
    const cancel = btns.find(([bt]) => bt.cancel) || btns[btns.length - 1];
    modalApi = {
      title: o.title, body: o.body,
      key(e) {
        if (e.key === 'Escape') { e.preventDefault(); finish(cancel[0]); }
        else if (e.key === 'Enter' && document.activeElement.tagName !== 'BUTTON') { e.preventDefault(); finish(primary[0]); }
      },
      answer(value, input) {   // tests: type into the field and press the button with this value
        if (inp && input !== undefined) { inp.value = input; refresh(); }
        const b = btns.find(([bt]) => bt.value === value);
        if (b) finish(b[0]);
      },
      error: () => (errEl ? errEl.textContent : ''),
    };
    (inp || primary[1]).focus();
    if (inp) inp.select();
  });
}
function info(title, body) {
  return modal({ title, body, buttons: [{ label: t('ok'), value: 'ok', primary: true, cancel: true }] });
}

function cmdAbout() {
  const box = document.createElement('div');
  box.className = 'about';
  const u = 210 / 1590, bars = [[0, 239, '#0360b5'], [318, 438, '#0360b5'], [516, 756, '#0360b5'], [834, 1074, '#fbd605'], [1153, 1273, '#fbd605'], [1351, 1591, '#fbd605']];
  const svg = `<svg width="210" height="${Math.round(650 * u)}" viewBox="0 0 1591 650">${bars.map(([a, b, c]) => `<rect x="${a}" y="0" width="${b - a}" height="650" fill="${c}"/>`).join('')}</svg>`;
  box.innerHTML = `
    <div class="flag">${svg}<div class="made"></div></div>
    <div class="headline"><img width="64" height="64" alt=""><div><b></b><span class="ver"></span></div></div>
    <p class="txt"></p><p><b class="dev"></b></p><p class="chat"></p><p><a class="link"></a></p>
    <img class="qr" alt="QR">`;
  box.querySelector('.made').textContent = t('made_in');
  box.querySelector('.headline img').src = I.icon;
  box.querySelector('.headline b').textContent = t('about_name');
  box.querySelector('.ver').textContent = tf('version', { v: I.version });
  box.querySelector('.txt').textContent = t('about_text');
  box.querySelector('.dev').textContent = t('about_dev');
  box.querySelector('.chat').textContent = t('about_chat');
  const link = box.querySelector('.link'); link.textContent = I.chat; link.onclick = () => invoke('open_chat');
  const qr = box.querySelector('.qr'); qr.src = I.qr; qr.onclick = () => invoke('open_chat');
  return modal({ html: box, title: t('about_title'), body: '', buttons: [{ label: t('close'), value: 'ok', primary: true, cancel: true }] });
}

// ---------- keys (work with any keyboard layout: they use the key position, not the letter) ----------
const editable = el => el && (el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && el.type === 'text'));
window.addEventListener('keydown', e => {
  if (modalApi) { modalApi.key(e); return; }
  if (popup && e.key === 'Escape') { closePopup(); return; }
  const mod = IS_MAC ? e.metaKey : e.ctrlKey;
  if (mod && !e.altKey) {
    const k = e.code;
    if (k === 'KeyO') { e.preventDefault(); cmdOpen(); return; }
    if (k === 'KeyS') { e.preventDefault(); e.shiftKey ? cmdSaveAs() : cmdSave(); return; }
    if (k === 'KeyN') { e.preventDefault(); cmdNew(); return; }
    if (k === 'KeyF') { e.preventDefault(); focusSearch(); return; }
    if (['KeyP', 'KeyR', 'KeyG', 'KeyU', 'KeyJ', 'KeyH', 'KeyD', 'KeyL', 'KeyW', 'KeyT'].includes(k)) { e.preventDefault(); return; }
  }
  if (e.key === 'F1') { e.preventDefault(); cmdAbout(); return; }
  if (['F3', 'F5', 'F7', 'F12', 'BrowserBack', 'BrowserForward', 'BrowserRefresh'].includes(e.key)) { e.preventDefault(); return; }
  const a = document.activeElement;
  if (e.key === 'Delete' && !editable(a)) { e.preventDefault(); cmdDelete(); return; }
  if (a === list || a === $('search')) {
    const nav = { ArrowDown: 1, ArrowUp: -1, PageDown: pageRows(), PageUp: -pageRows() };
    if (e.key in nav) { e.preventDefault(); move(nav[e.key]); return; }
    if (a === list && e.key === 'Home') { e.preventDefault(); move(0, 0); return; }
    if (a === list && e.key === 'End') { e.preventDefault(); move(0, S.shown.length - 1); return; }
  }
}, true);
// the browser's own menu only where text can be cut / pasted
document.addEventListener('contextmenu', e => { if (!editable(e.target)) e.preventDefault(); });
// a file dropped on the window
window.__TAURI__.event.listen('tauri://drag-drop', async ev => {
  const p = ev.payload && ev.payload.paths && ev.payload.paths[0];
  if (p && !modalApi && (await guard())) await openPath(p);
});

// ---------- start ----------
async function start() {
  const st = I.start;
  if (st.kind === 'restore') return restore();
  if (st.kind === 'ask_restore') {
    const r = await modal({
      title: t('restore_title'), body: tf('restore_msg', { path: st.path || '?' }),
      buttons: [{ label: t('yes'), value: 'yes', primary: true }, { label: t('no'), value: 'no', cancel: true }],
    });
    if (r.value === 'yes') return restore();
    return openPath(st.arg);
  }
  if (st.kind === 'open') return openPath(st.path, st);
}
async function restore() {
  try {
    const r = await invoke('restore');
    showData(r.data);
    info(t('restored_title'), tf('restored_msg', { path: shownPath() || '?' }) + (r.changed ? t('changed_on_disk') : ''));
    flash(t('restored'));
  } catch (e) {
    await info(APP, errText(e));
  }
}

(async () => {
  I = await invoke('init');
  IS_MAC = I.platform === 'macos';
  S.lang = I.lang;
  S.theme = I.theme;
  fillLangs();
  applyTexts();
  if (I.list_width) setListWidth(I.list_width / devicePixelRatio); else setListWidth(380);
  showLabel(-1);
  updateTitle();
  requestAnimationFrame(() => invoke('show_window'));
  const started = start();
  if (I.test) runTest(started);
})();

// ---------- tests (only when CSF_TEST_SCRIPT is set): the script drives this page and reports back ----------
async function runTest(started) {
  const lines = [];
  let fails = 0;
  const T = {
    log: m => lines.push('   ' + m),
    ok: (c, m) => { lines.push((c ? 'OK   ' : 'FAIL ') + m); if (!c) fails++; },
    eq: (a, b, m) => T.ok(JSON.stringify(a) === JSON.stringify(b), `${m}  (${JSON.stringify(a)} ${JSON.stringify(b) === JSON.stringify(a) ? '=' : '!='} ${JSON.stringify(b)})`),
    wait: ms => new Promise(r => setTimeout(r, ms)),
    // write the report so far (for tests that end with the process being killed)
    flush: () => invoke('test_done', { report: lines.join('\n'), close: true }),
    until: async (f, ms = 5000) => { const t0 = Date.now(); while (!f()) { if (Date.now() - t0 > ms) return false; await T.wait(30); } return true; },
  };
  const app = {
    S, $, t, tf, select, openPath, shownPath, cmdSave, cmdSaveAs, cmdRevert, cmdNew, cmdDelete, cmdAbout, commitName, move, filter,
    applyTheme, guard, info, cmdExit, setKind,
    setEnc(v) { $('enc').value = v; $('enc').dispatchEvent(new Event('change')); },
    modal: () => modalApi,
    search(v) { $('search').value = v; $('search').dispatchEvent(new Event('input')); },
    type(v) { $('text').value = v; $('text').dispatchEvent(new Event('input')); },
    rename(v) { $('name').value = v; return commitName(); },
    setLang(v) { $('lang').value = v; $('lang').dispatchEvent(new Event('change')); },
    key(key, o = {}) { window.dispatchEvent(new KeyboardEvent('keydown', { key, code: o.code || '', ctrlKey: !!o.ctrl, shiftKey: !!o.shift, bubbles: true, cancelable: true })); },
    title: () => document.title,
  };
  try {
    // wait until the file is open, or until the program asks something at start (the test answers it)
    let ready = false;
    started.then(() => { ready = true; });
    await T.until(() => ready || modalApi, 20000);
    const AsyncFn = Object.getPrototypeOf(async function () {}).constructor;
    await new AsyncFn('app', 'T', I.test)(app, T);
  } catch (e) {
    lines.push('FAIL exception: ' + (e && e.stack || e));
    fails++;
  }
  lines.push(fails ? `FAILED: ${fails}` : 'ALL OK');
  await invoke('test_done', { report: lines.join('\n'), close: !!T.closeWindow });
}
