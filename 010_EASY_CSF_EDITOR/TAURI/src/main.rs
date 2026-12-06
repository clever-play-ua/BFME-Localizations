//! Easy CSF Editor 0.5 (Tauri): the window is a web page (`ui/index.html`), shown by the system's own browser engine
//! (WebView2 on Windows, WebKit on macOS and Linux), so all text, input fields, undo and right-to-left text are drawn
//! by the system. The .csf file, saving and the unsaved-work copy live here in Rust: the page only shows them.
//!
//! Closing never asks: unsaved work is kept for next time (recovery.csf, written 1.5 s after a change, like Sublime
//! Text's hot exit). Files: see store.rs; they are the same as in the Python version 0.4.
#![cfg_attr(not(test), windows_subsystem = "windows")]
mod big;
mod csf;
mod store;
mod strfile;

use base64::Engine;
use big::Big;
use csf::{Csf, Label};
use strfile::{Enc, StrFile};
use serde::Serialize;
use serde_json::{json, Map, Value};
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use tauri::{Manager, State, WebviewWindow};
use tauri_plugin_dialog::DialogExt;

const VERSION: &str = env!("CARGO_PKG_VERSION");
const CHAT: &str = "https://t.me/clever_play_chat";
const I18N: &str = include_str!("../../ASSETS/i18n.json");
const ICON_PNG: &[u8] = include_bytes!("../../ASSETS/icon_96.png");
const QR_PNG: &[u8] = include_bytes!("../../ASSETS/qr_big.png");

#[derive(Default)]
struct Doc {
    csf: Option<Csf>,
    /// the layout and encoding of an open .str file (None = .csf)
    strf: Option<StrFile>,
    path: Option<PathBuf>,
    /// the .csf / .str inside the .big archive `path` that is being edited
    entry: Option<String>,
    dirty: bool,
    /// change counter; snap = the counter when recovery.csf was last written
    rev: u64,
    snap: u64,
    /// what the page shows, for session.json
    label: Option<String>,
    search: String,
    in_text: bool,
    settings: Map<String, Value>,
}

struct App(Mutex<Doc>);

#[derive(Serialize)]
struct FileData {
    path: Option<String>,
    /// the file inside the archive `path`
    entry: Option<String>,
    /// all .csf / .str of that archive (the page lets the user switch between them)
    siblings: Vec<String>,
    /// "csf" or "str"; for .str also the encoding ("utf-8", "windows-1251", ...)
    kind: &'static str,
    encoding: Option<&'static str>,
    language: String,
    /// [name, first text, number of strings, sound / extra value]
    labels: Vec<(String, String, usize, Option<String>)>,
    dirty: bool,
    select: Option<String>,
    search: String,
    in_text: bool,
}

fn file_data(d: &Doc) -> FileData {
    let c = d.csf.as_ref();
    FileData {
        path: d.path.as_ref().map(|p| p.display().to_string()),
        entry: d.entry.clone(),
        siblings: match (&d.path, &d.entry) {
            (Some(p), Some(_)) => Big::open(p).map(|a| text_entries(&a).into_iter().map(|(n, _)| n).collect()).unwrap_or_default(),
            _ => Vec::new(),
        },
        kind: if d.strf.is_some() { "str" } else { "csf" },
        encoding: d.strf.as_ref().map(|f| f.enc.id()),
        language: c.map(|c| csf::language_name(c.language)).unwrap_or_default(),
        labels: c
            .map(|c| {
                c.labels
                    .iter()
                    .map(|l| (l.name.clone(), l.text().to_string(), l.strings.len(), l.strings.first().and_then(|s| s.extra.clone())))
                    .collect()
            })
            .unwrap_or_default(),
        dirty: d.dirty,
        select: d.label.clone(),
        search: d.search.clone(),
        in_text: d.in_text,
    }
}

/// tests: CSF_LOG=<file> collects what happened (closing, saving the session)
fn log(m: &str) {
    if let Some(p) = std::env::var_os("CSF_LOG") {
        use std::io::Write;
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(p) {
            let _ = writeln!(f, "{:.3} {m}", store::now());
        }
    }
}

fn is_str_name(p: &Path) -> bool {
    p.extension().map(|e| e.eq_ignore_ascii_case("str")).unwrap_or(false)
}

/// a .csf (binary, starts with " FSC") or a .str (text), whatever the file name says
fn parse_any(b: &[u8], name: &Path) -> Result<(Csf, Option<StrFile>), String> {
    if b.starts_with(b" FSC") {
        return Ok((Csf::parse(b)?, None));
    }
    let (f, c) = StrFile::parse(b).map_err(|e| if is_str_name(name) { e } else { format!("not a .csf or .str file ({e})") })?;
    Ok((c, Some(f)))
}

fn is_big(path: &Path) -> bool {
    use std::io::Read;
    let mut m = [0u8; 4];
    std::fs::File::open(path).and_then(|mut f| f.read_exact(&mut m)).is_ok() && (&m == b"BIGF" || &m == b"BIG4")
}

/// the bytes of the file itself, or of `entry` inside the .big archive `path` (unpacked if RefPack-compressed)
fn read_source(path: &Path, entry: Option<&str>) -> Result<Vec<u8>, String> {
    let Some(name) = entry else { return std::fs::read(path).map_err(|e| e.to_string()) };
    let a = Big::open(path)?;
    let e = a.find(name).ok_or_else(|| format!("{name}: not in the archive any more"))?;
    let b = Big::read(path, e)?;
    if big::is_refpack(&b) { big::unrefpack(&b) } else { Ok(b) }
}

/// the .csf / .str files in an archive: [name, size]
fn text_entries(a: &Big) -> Vec<(String, u64)> {
    let mut v: Vec<(String, u64)> = a
        .entries
        .iter()
        .filter(|e| { let l = e.name.to_lowercase(); l.ends_with(".csf") || l.ends_with(".str") })
        .map(|e| (e.name.clone(), e.size))
        .collect();
    v.sort_by_key(|(n, _)| n.to_lowercase());
    v
}

/// an error from writing an archive, in words the user understands. A new file that cannot be created next to the
/// archive = no permission for the folder (Program Files); the archive that cannot be replaced = in use (the game,
/// World Builder or FinalBIG has it open)
fn big_error(e: &std::io::Error, path: &Path, replacing: bool) -> String {
    let p = path.display().to_string();
    let denied = e.kind() == std::io::ErrorKind::PermissionDenied || matches!(e.raw_os_error(), Some(5) | Some(32) | Some(33));
    if denied && replacing {
        json!({ "key": "big_locked", "path": p }).to_string()
    } else if denied {
        json!({ "key": "no_permission", "path": p }).to_string()
    } else {
        json!({ "key": "cannot_save", "err": e.to_string() }).to_string()
    }
}

fn abs(p: &Path) -> PathBuf {
    std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf())
}

impl Doc {
    fn changed(&mut self) {
        self.rev += 1;
        self.dirty = true;
    }

    /// session.json, plus recovery.csf while there is unsaved work (removed when everything is saved)
    fn write_session(&mut self) {
        log(&format!("write_session dirty={} rev={} snap={}", self.dirty, self.rev, self.snap));
        let _ = std::fs::create_dir_all(store::data_dir());
        let rec = store::recovery_path();
        let dirty = self.csf.is_some() && self.dirty;
        if dirty && self.rev != self.snap {
            if let Some(c) = &self.csf {
                if c.save(&rec, true).is_ok() {
                    self.snap = self.rev;
                }
            }
        } else if !dirty && rec.exists() {
            let _ = std::fs::remove_file(&rec);
        }
        let ses = store::Session {
            path: self.path.as_ref().map(|p| p.to_string_lossy().into_owned()),
            entry: self.entry.clone(),
            dirty,
            stamp: self.path.as_ref().and_then(|p| store::file_stamp(p)),
            label: self.label.clone(),
            search: self.search.clone(),
            in_text: self.in_text,
            saved_at: store::now(),
        };
        let _ = store::write_json(&store::session_path(), &ses);
    }

    /// a .big without `entry`: Err {"key": "big", "entries": [[name, size]...], "total": files in it}, the page then
    /// lets the user pick one (or says there is nothing to edit)
    fn load(&mut self, path: &Path, entry: Option<String>, select: Option<String>, search: String, in_text: bool) -> Result<FileData, String> {
        let shown = match &entry {
            Some(e) => format!("{} › {e}", path.display()),
            None => path.display().to_string(),
        };
        let fail = |e: String| json!({ "key": "cannot_open", "path": shown, "err": e }).to_string();
        if entry.is_none() && is_big(path) {
            let a = Big::open(path).map_err(fail)?;
            return Err(json!({ "key": "big", "path": path.display().to_string(), "entries": text_entries(&a), "total": a.entries.len() }).to_string());
        }
        let b = read_source(path, entry.as_deref()).map_err(fail)?;
        let (c, f) = parse_any(&b, Path::new(entry.as_deref().unwrap_or(&path.to_string_lossy()))).map_err(fail)?;
        self.csf = Some(c);
        self.strf = f;
        self.path = Some(abs(path));
        self.entry = entry;
        self.dirty = false;
        self.rev = 0;
        self.snap = 0;
        self.label = select;
        self.search = search;
        self.in_text = in_text;
        self.write_session();
        Ok(file_data(self))
    }

    /// a name ending in .str is written as .str (keeping the open file's layout and encoding), anything else as .csf;
    /// so «Save as» also converts between the two
    fn save_to(&mut self, path: &Path) -> Result<(), String> {
        let Some(c) = &self.csf else { return Ok(()) };
        let fail = |e: String| json!({ "key": "cannot_save", "err": e }).to_string();
        if is_str_name(path) {
            let f = self.strf.clone().unwrap_or_else(StrFile::empty);
            let bytes = f.to_bytes(c).map_err(|ch| json!({ "key": "cannot_encode", "ch": ch.to_string(), "enc": f.enc.name() }).to_string())?;
            csf::write_atomic(path, &bytes, false).map_err(fail)?;
            // read back what was written: the layout (line numbers) of the file has changed
            let (nf, nc) = StrFile::parse(&bytes).map_err(fail)?;
            self.strf = Some(nf);
            self.csf = Some(nc);
        } else {
            c.save(path, false).map_err(fail)?;
            self.strf = None;
            if let Some(c) = self.csf.as_mut() {
                c.labels.iter_mut().for_each(|l| l.src = None); // no longer tied to the lines of a .str
            }
        }
        self.path = Some(abs(path));
        self.entry = None;
        self.dirty = false;
        self.write_session();
        Ok(())
    }

    /// Ctrl+S on a file from a .big: the archive is written again with this one file replaced (through a new file
    /// next to it, so a power cut cannot break it). Before the first save <name>.big.bak is made (never overwritten:
    /// it keeps the original archive). Returns the .bak path when it was made now.
    fn save_into_big(&mut self) -> Result<Option<String>, String> {
        let (Some(path), Some(name), Some(c)) = (self.path.clone(), self.entry.clone(), self.csf.as_ref()) else { return Ok(None) };
        let fail = |e: String| json!({ "key": "cannot_save", "err": e }).to_string();
        let bytes = match &self.strf {
            Some(f) => f.to_bytes(c).map_err(|ch| json!({ "key": "cannot_encode", "ch": ch.to_string(), "enc": f.enc.name() }).to_string())?,
            None => c.to_bytes(),
        };
        let a = Big::open(&path).map_err(fail)?;
        let mut tmp = path.as_os_str().to_owned();
        tmp.push(".tmp");
        let tmp = PathBuf::from(tmp);
        if let Err(e) = a.replace(&path, &tmp, &name, &bytes) {
            let _ = std::fs::remove_file(&tmp);
            return Err(big_error(&e, &path, false));
        }
        let mut bak = path.as_os_str().to_owned();
        bak.push(".bak");
        let bak = PathBuf::from(bak);
        let made = if bak.exists() {
            None
        } else {
            if let Err(e) = std::fs::copy(&path, &bak) {
                let _ = std::fs::remove_file(&tmp);
                return Err(big_error(&e, &path, false));
            }
            Some(bak.display().to_string())
        };
        if let Err(e) = std::fs::rename(&tmp, &path) {
            let _ = std::fs::remove_file(&tmp);
            return Err(big_error(&e, &path, true));
        }
        if self.strf.is_some() {
            let (nf, nc) = StrFile::parse(&bytes).map_err(fail)?;
            self.strf = Some(nf);
            self.csf = Some(nc);
        }
        self.dirty = false;
        self.write_session();
        Ok(made)
    }
}

/// the language picked by the user, else the system language if the program has it, else English
fn start_lang(settings: &Map<String, Value>) -> (String, bool) {
    let langs: Value = serde_json::from_str(I18N).unwrap_or(Value::Null);
    let known = |code: &str| langs["strings"].get(code).is_some();
    if let Some(l) = settings.get("lang").and_then(|v| v.as_str()).filter(|l| known(l)) {
        return (l.to_string(), true);
    }
    let sys = sys_locale::get_locale().unwrap_or_default().to_lowercase();
    let code = sys.split(['-', '_']).next().unwrap_or("en").to_string();
    (if known(&code) { code } else { "en".into() }, false)
}

// ---------- commands (called from the page) ----------

/// everything the page needs at start, and what to do with the file / unsaved work from last time
#[tauri::command]
fn init(app: State<App>) -> Value {
    let mut d = app.0.lock().unwrap();
    let (lang, picked) = start_lang(&d.settings);
    let b64 = |b: &[u8]| format!("data:image/png;base64,{}", base64::engine::general_purpose::STANDARD.encode(b));
    let arg = std::env::args_os().skip(1).map(PathBuf::from).find(|p| p.is_file());
    let ses = store::read_session();
    let ses_path = ses.path.clone().map(PathBuf::from);
    let has_recovery = ses.dirty && store::recovery_path().exists();
    let start = if has_recovery {
        match &arg {
            Some(a) if !ses_path.as_ref().map(|s| store::same_path(a, s)).unwrap_or(false) => {
                let shown = match (&ses.path, &ses.entry) {
                    (Some(p), Some(e)) => Some(format!("{p} › {e}")),
                    (p, _) => p.clone(),
                };
                json!({ "kind": "ask_restore", "path": shown, "arg": a.display().to_string() })
            }
            _ => json!({ "kind": "restore" }),
        }
    } else if let Some(a) = arg {
        json!({ "kind": "open", "path": a.display().to_string() })
    } else if let Some(p) = ses_path.filter(|p| p.is_file()) {
        json!({ "kind": "open", "path": p.display().to_string(), "entry": ses.entry, "select": ses.label, "search": ses.search, "in_text": ses.in_text })
    } else {
        json!({ "kind": "none" })
    };
    let s = &d.settings;
    let out = json!({
        "i18n": serde_json::from_str::<Value>(I18N).unwrap_or(Value::Null),
        "lang": lang, "lang_picked": picked,
        "theme": s.get("theme").and_then(|v| v.as_str()).unwrap_or("light"),
        "list_width": s.get("list_width").and_then(|v| v.as_f64()),
        "version": VERSION, "chat": CHAT, "icon": b64(ICON_PNG), "qr": b64(QR_PNG),
        "start": start,
        "test": std::env::var("CSF_TEST_SCRIPT").ok().and_then(|p| std::fs::read_to_string(p).ok()),
        "platform": std::env::consts::OS,
    });
    d.label = None;
    out
}

#[tauri::command]
fn load(app: State<App>, path: String, entry: Option<String>, select: Option<String>, search: Option<String>, in_text: Option<bool>) -> Result<FileData, String> {
    app.0.lock().unwrap().load(Path::new(&path), entry, select, search.unwrap_or_default(), in_text.unwrap_or(false))
}

/// unsaved work from last time; "changed" = the file on disk was changed after that
#[tauri::command]
fn restore(app: State<App>) -> Result<Value, String> {
    let mut d = app.0.lock().unwrap();
    let ses = store::read_session();
    let rec = store::recovery_path();
    let c = Csf::load(&rec).map_err(|e| json!({ "key": "cannot_open", "path": rec.display().to_string(), "err": e }).to_string())?;
    d.csf = Some(c);
    d.path = ses.path.clone().map(PathBuf::from);
    d.entry = ses.entry.clone();
    // unsaved work on a .str: take the layout and encoding from the file on disk (or in the archive), labels matched by name
    d.strf = None;
    let src_name = d.entry.clone().map(PathBuf::from).or(d.path.clone());
    if let (Some(p), true) = (d.path.clone(), src_name.as_deref().map(is_str_name).unwrap_or(false)) {
        let f = read_source(&p, d.entry.as_deref()).ok().and_then(|b| StrFile::parse(&b).ok()).map(|(f, _)| f).unwrap_or_else(StrFile::empty);
        if let Some(c) = d.csf.as_mut() {
            f.link_by_name(c);
        }
        d.strf = Some(f);
    }
    d.dirty = true;
    d.rev = 1;
    d.snap = 1;
    d.label = ses.label.clone();
    d.search = ses.search.clone();
    d.in_text = ses.in_text;
    let changed = match (&d.path, ses.stamp) {
        (Some(p), Some(st)) => store::file_stamp(p) != Some(st),
        _ => false,
    };
    Ok(json!({ "data": file_data(&d), "changed": changed }))
}

/// throw away the unsaved changes: read the file from disk again
#[tauri::command]
fn revert(app: State<App>) -> Result<FileData, String> {
    let mut d = app.0.lock().unwrap();
    let Some(p) = d.path.clone() else { return Err("no file".into()) };
    let (e, l, s, t) = (d.entry.clone(), d.label.clone(), d.search.clone(), d.in_text);
    d.load(&p, e, l, s, t)
}

#[tauri::command]
async fn pick_open(window: WebviewWindow, app: State<'_, App>) -> Result<Option<String>, String> {
    let dir = app.0.lock().unwrap().path.as_ref().and_then(|p| p.parent().map(|d| d.to_path_buf()));
    let mut d = window.dialog().file().add_filter("CSF, STR, BIG", &["csf", "str", "big"]).add_filter("*", &["*"]).set_parent(&window);
    if let Some(dir) = dir {
        d = d.set_directory(dir);
    }
    Ok(d.blocking_pick_file().and_then(|f| f.into_path().ok()).map(|p| p.display().to_string()))
}

#[tauri::command]
async fn pick_save(window: WebviewWindow, app: State<'_, App>) -> Result<Option<String>, String> {
    let (dir, name) = {
        let d = app.0.lock().unwrap();
        let name = match &d.entry {
            Some(e) => e.rsplit(['\\', '/']).next().unwrap_or(e).to_string(),
            None => d.path.as_ref().and_then(|p| p.file_name()).map(|n| n.to_string_lossy().into_owned()).unwrap_or("lotr.csf".into()),
        };
        (d.path.as_ref().and_then(|p| p.parent().map(|d| d.to_path_buf())), name)
    };
    // the current kind first, so a plain «Save as» keeps it; picking the other one converts
    let is_str = name.to_lowercase().ends_with(".str");
    let mut d = window.dialog().file().set_file_name(name).set_parent(&window);
    d = if is_str { d.add_filter("STR", &["str"]).add_filter("CSF", &["csf"]) } else { d.add_filter("CSF", &["csf"]).add_filter("STR", &["str"]) };
    if let Some(dir) = dir {
        d = d.set_directory(dir);
    }
    Ok(d.blocking_save_file().and_then(|f| f.into_path().ok()).map(|p| p.display().to_string()))
}

/// the text of label i changed (called on every edit); returns "dirty"
#[tauri::command]
fn set_text(app: State<App>, i: usize, text: String) -> bool {
    let mut d = app.0.lock().unwrap();
    let Some(l) = d.csf.as_mut().and_then(|c| c.labels.get_mut(i)) else { return d.dirty };
    if l.text() != text {
        l.set_text(&text);
        d.changed();
    }
    d.dirty
}

fn name_error(c: &Csf, name: &str, except: Option<usize>, empty_key: &str) -> Option<String> {
    if name.is_empty() || !name.is_ascii() || name.chars().any(|ch| ch.is_ascii_control()) {
        return Some(json!({ "key": empty_key }).to_string());
    }
    let lc = name.to_lowercase();
    if c.labels.iter().enumerate().any(|(j, l)| Some(j) != except && l.name_lc == lc) {
        return Some(json!({ "key": "exists", "n": name }).to_string());
    }
    None
}

#[tauri::command]
fn rename(app: State<App>, i: usize, name: String) -> Result<bool, String> {
    let mut d = app.0.lock().unwrap();
    let name = name.trim().to_string();
    let Some(c) = d.csf.as_mut() else { return Ok(false) };
    if i >= c.labels.len() || c.labels[i].name == name {
        return Ok(d.dirty);
    }
    if let Some(e) = name_error(c, &name, Some(i), "ascii") {
        return Err(e);
    }
    c.labels[i].set_name(&name);
    d.label = Some(name);
    d.changed();
    Ok(true)
}

/// new label at the end; a new empty file if none is open
#[tauri::command]
fn add(app: State<App>, name: String) -> Result<usize, String> {
    let mut d = app.0.lock().unwrap();
    let name = name.trim().to_string();
    if d.csf.is_none() {
        d.csf = Some(Csf::default());
        d.path = None;
    }
    let c = d.csf.as_mut().unwrap();
    if let Some(e) = name_error(c, &name, None, "enter_ascii") {
        return Err(e);
    }
    c.labels.push(Label::new(&name));
    let i = c.labels.len() - 1;
    d.label = Some(name);
    d.changed();
    Ok(i)
}

#[tauri::command]
fn delete(app: State<App>, i: usize) -> bool {
    let mut d = app.0.lock().unwrap();
    if let Some(c) = d.csf.as_mut() {
        if i < c.labels.len() {
            c.labels.remove(i);
            d.label = None;
            d.changed();
        }
    }
    d.dirty
}

/// .str: change the encoding the file is saved in
#[tauri::command]
fn set_encoding(app: State<App>, enc: String) -> bool {
    let mut d = app.0.lock().unwrap();
    if let (Some(f), Some(e)) = (d.strf.as_mut(), Enc::from_id(&enc)) {
        if f.enc != e {
            f.enc = e;
            d.changed();
        }
    }
    d.dirty
}

/// false = there is no file name yet (the page then asks for one with pick_save); {"bak": path} = a file from an
/// archive was saved into it and the backup of the archive was made now
#[tauri::command]
fn save(app: State<App>) -> Result<Value, String> {
    let mut d = app.0.lock().unwrap();
    let Some(p) = d.path.clone() else { return Ok(Value::Bool(false)) };
    if d.entry.is_some() {
        return Ok(json!({ "bak": d.save_into_big()? }));
    }
    d.save_to(&p)?;
    Ok(Value::Bool(true))
}

/// returns the new path and what the file now is (Save as .str / .csf converts)
#[tauri::command]
fn save_as(app: State<App>, path: String) -> Result<Value, String> {
    let mut d = app.0.lock().unwrap();
    d.save_to(Path::new(&path))?;
    Ok(json!({
        "path": d.path.as_ref().map(|p| p.display().to_string()).unwrap_or_default(),
        "kind": if d.strf.is_some() { "str" } else { "csf" },
        "encoding": d.strf.as_ref().map(|f| f.enc.id()),
    }))
}

/// what the page shows (selected label, search); write=true also writes session.json / recovery.csf
#[tauri::command]
fn ui_state(app: State<App>, label: Option<String>, search: String, in_text: bool, write: bool) {
    let mut d = app.0.lock().unwrap();
    d.label = label;
    d.search = search;
    d.in_text = in_text;
    if write {
        d.write_session();
    }
}

#[tauri::command]
fn set_settings(app: State<App>, theme: Option<String>, lang: Option<String>, list_width: Option<f64>) {
    let mut d = app.0.lock().unwrap();
    if let Some(t) = theme {
        d.settings.insert("theme".into(), Value::from(t));
    }
    if let Some(l) = lang {
        d.settings.insert("lang".into(), Value::from(l));
    }
    if let Some(w) = list_width {
        d.settings.insert("list_width".into(), Value::from(w.round() as i64));
    }
    let _ = store::write_json(&store::settings_path(), &d.settings);
}

#[tauri::command]
fn set_title(window: WebviewWindow, title: String) {
    let _ = window.set_title(&title);
}

/// title bar colours: dark / light, and on Windows 11 the exact background colour of the theme
#[tauri::command]
fn window_theme(window: WebviewWindow, dark: bool, caption: Option<String>, text: Option<String>) {
    let _ = window.set_theme(Some(if dark { tauri::Theme::Dark } else { tauri::Theme::Light }));
    #[cfg(windows)]
    if let Ok(h) = window.hwnd() {
        use windows_sys::Win32::Graphics::Dwm::DwmSetWindowAttribute;
        let color = |s: &Option<String>| -> u32 {
            match s.as_deref().map(|s| s.trim_start_matches('#')).and_then(|s| u32::from_str_radix(s, 16).ok()) {
                Some(v) => ((v & 0xff) << 16) | (v & 0xff00) | ((v >> 16) & 0xff), // RGB -> COLORREF (BGR)
                None => 0xFFFF_FFFF,                                              // DWMWA_COLOR_DEFAULT
            }
        };
        unsafe {
            let hwnd = h.0 as windows_sys::Win32::Foundation::HWND;
            let c = color(&caption);
            DwmSetWindowAttribute(hwnd, 35, &c as *const u32 as *const _, 4); // DWMWA_CAPTION_COLOR (Windows 11)
            let t = color(&text);
            DwmSetWindowAttribute(hwnd, 36, &t as *const u32 as *const _, 4); // DWMWA_TEXT_COLOR
        }
    }
}

/// File > Exit: the same as closing the window (unsaved work is kept for next time)
#[tauri::command]
fn quit(window: WebviewWindow) {
    let _ = window.close();
}

/// the window starts hidden and is shown after the page has drawn itself (no white flash in the dark theme)
#[tauri::command]
fn show_window(window: WebviewWindow) {
    if std::env::var_os("CSF_HIDDEN").is_some() {
        return; // tests run without a visible window, so they never get in the user's way
    }
    let _ = window.show();
    let _ = window.set_focus();
}

#[tauri::command]
fn open_chat(app: tauri::AppHandle) {
    use tauri_plugin_opener::OpenerExt;
    let _ = app.opener().open_url(CHAT, None::<&str>);
}

/// tests: write the report and end the program; close=true leaves the window open, the test then closes it from
/// outside with WM_CLOSE, exactly like the ✕ button
#[tauri::command]
fn test_done(app: tauri::AppHandle, report: String, close: Option<bool>) {
    if let Ok(p) = std::env::var("CSF_TEST_REPORT") {
        let _ = std::fs::write(p, report);
    }
    if close != Some(true) {
        app.exit(0);
    }
}

// ---------- window size and position (settings.json "geometry" = "WxH+X+Y", like the Python version) ----------

fn restore_geometry(w: &WebviewWindow, settings: &Map<String, Value>) {
    use tauri::{PhysicalPosition, PhysicalSize};
    let g = settings.get("geometry").and_then(|v| v.as_str()).and_then(parse_geometry);
    if let Some((gw, gh, x, y)) = g {
        // only if the window would be on a screen that exists now
        let on_screen = w.available_monitors().unwrap_or_default().iter().any(|m| {
            let (p, s) = (m.position(), m.size());
            x + 80 > p.x && x < p.x + s.width as i32 - 80 && y >= p.y - 10 && y < p.y + s.height as i32 - 60
        });
        if on_screen && gw >= 400 && gh >= 300 {
            let _ = w.set_size(PhysicalSize::new(gw as u32, gh as u32));
            let _ = w.set_position(PhysicalPosition::new(x, y));
        }
    }
    if settings.get("maximized").and_then(|v| v.as_bool()) == Some(true) {
        let _ = w.maximize();
    }
}

/// "WxH+X+Y" as Tk writes it (a negative X / Y is written "+-1800")
fn parse_geometry(s: &str) -> Option<(i32, i32, i32, i32)> {
    let i = s.find(['+', '-'])?;
    let (size, rest) = s.split_at(i);
    let (w, h) = size.split_once('x')?;
    let mut parts = Vec::new();
    let mut cur = String::new();
    for ch in rest.chars() {
        if ch == '+' {
            if !cur.is_empty() {
                parts.push(std::mem::take(&mut cur));
            }
            continue;
        }
        if ch == '-' && !cur.is_empty() {
            parts.push(std::mem::take(&mut cur));
        }
        cur.push(ch);
    }
    parts.push(cur);
    if parts.len() != 2 {
        return None;
    }
    Some((w.parse().ok()?, h.parse().ok()?, parts[0].parse().ok()?, parts[1].parse().ok()?))
}

fn save_geometry(w: &WebviewWindow, d: &mut Doc) {
    let max = w.is_maximized().unwrap_or(false);
    d.settings.insert("maximized".into(), Value::from(max));
    if !max && !w.is_minimized().unwrap_or(false) {
        if let (Ok(s), Ok(p)) = (w.inner_size(), w.outer_position()) {
            d.settings.insert("geometry".into(), Value::from(format!("{}x{}+{}+{}", s.width, s.height, p.x, p.y)));
        }
    }
    let _ = store::write_json(&store::settings_path(), &d.settings);
}

fn main() {
    let settings = store::read_settings();
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(App(Mutex::new(Doc { settings: settings.clone(), ..Default::default() })))
        .setup(move |app| {
            if let Some(w) = app.get_webview_window("main") {
                restore_geometry(&w, &settings);
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            log(&format!("window event {event:?}"));
            if let tauri::WindowEvent::CloseRequested { .. } = event {
                // closing never asks: unsaved work is written to recovery.csf and comes back next time
                if let Some(w) = window.app_handle().get_webview_window(window.label()) {
                    let app = window.app_handle().state::<App>();
                    let mut d = app.0.lock().unwrap();
                    log(&format!("close: dirty={} rev={} snap={}", d.dirty, d.rev, d.snap));
                    d.write_session();
                    save_geometry(&w, &mut d);
                    log("close: session written");
                    drop(d);
                    window.app_handle().exit(0); // the only window: end the program right away
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            init, load, restore, revert, pick_open, pick_save, set_text, rename, add, delete, save, save_as, ui_state,
            set_settings, set_title, window_theme, open_chat, test_done, quit, show_window, set_encoding
        ])
        .run(tauri::generate_context!())
        .expect("Easy CSF Editor");
}

#[cfg(test)]
mod tests {
    use super::parse_geometry;
    #[test]
    fn geometry() {
        assert_eq!(parse_geometry("1150x720+120+60"), Some((1150, 720, 120, 60)));
        assert_eq!(parse_geometry("1150x720-1800+60"), Some((1150, 720, -1800, 60)));
        assert_eq!(parse_geometry("1150x720+-1800+-5"), Some((1150, 720, -1800, -5)));
        assert_eq!(parse_geometry("junk"), None);
    }
}
