//! Easy CSF Editor 0.5 (Rust + iced): open an EA .csf string table, find a label, edit its text, save.
//! Same behaviour and the same settings / session files as the Python 0.4 (../PYTHON), but a native .exe
//! (the Python one-file .exe was flagged by two antivirus engines because of the PyInstaller loader).
//!
//! Closing never asks: unsaved work is kept for next time (written to %APPDATA%\EasyCSFEditor\recovery.csf with fsync
//! 1.5 s after the last change, so even a power cut loses at most a couple of seconds). The «Not saved» window only
//! appears when work could really be lost: opening another file, or File > Discard unsaved changes.
//! Keys: Ctrl+O open, Ctrl+S save, Ctrl+Shift+S save as, Ctrl+F search, Ctrl+N new label, Delete delete label, F1 about,
//! Up / Down move in the list, Ctrl+Z / Ctrl+Y undo / redo in the text. A .csf given on the command line (or dropped
//! on the .exe or the window) is opened.
#![windows_subsystem = "windows"]

mod csf;
mod i18n;
mod keys;
mod store;
mod ui;
mod win;

use csf::{Csf, Label};
use iced::widget::{text_editor, text_input};
use iced::{event, keyboard, mouse, window, Event, Point, Size, Subscription, Task, Theme};
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};
use store::Session;

pub const VERSION: &str = "0.5";
pub const CHAT: &str = "https://t.me/clever_play_chat";
pub const ROW_H: f32 = 20.0;
const SNAPSHOT: Duration = Duration::from_millis(1500);
const UNDO_JOIN: Duration = Duration::from_millis(900);

pub fn app_name() -> String {
    format!("Easy CSF Editor {VERSION}")
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MenuKind {
    File,
    Edit,
    View,
}

/// what to do after the «Not saved» question was answered
#[derive(Debug, Clone)]
pub enum Then {
    OpenDialog,
    OpenPath(PathBuf),
    Revert,
}

#[derive(Debug, Clone, Copy)]
pub enum Choice {
    Save,
    Discard,
    Yes,
    No,
}

#[derive(Debug, Clone, PartialEq)]
pub struct LangItem {
    pub code: String,
    pub name: String,
}

impl std::fmt::Display for LangItem {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(&self.name)
    }
}

pub enum Modal {
    Info { title: String, body: String },
    Unsaved { question: &'static str, then: Then },
    NewLabel { input: String, error: Option<String> },
    Delete { name: String, input: String },
    Restore { ses: Session, path: PathBuf },
    About,
}

#[derive(Debug, Clone)]
pub enum Msg {
    Ready(window::Id, isize),
    Close(window::Id),
    Menu(Option<MenuKind>),
    MenuPick(Box<Msg>),
    Open,
    OpenPicked(Option<PathBuf>),
    Drop(PathBuf),
    Save,
    SaveAs,
    SaveAsPicked(Option<PathBuf>, Option<Then>),
    Revert,
    Exit,
    Find,
    NewLabel,
    DeleteLabel,
    DeleteKey,
    ToggleTheme,
    About,
    Lang(LangItem),
    Query(String),
    InText(bool),
    Select(usize),
    Move(i32),
    Wheel(mouse::ScrollDelta),
    ScrollTo(f32),
    Name(String),
    Rename,
    Edit(text_editor::Action),
    Undo,
    Redo,
    CopyName,
    CopyText,
    SplitStart,
    SplitMove(f32),
    SplitEnd,
    Resized(Size),
    Tick,
    Esc,
    ModalInput(String),
    ModalOk,
    ModalClose,
    Choice(Choice),
    OpenUrl,
    Noop,
}

pub struct App {
    pub lang: String,
    pub lang_user: Option<String>,
    pub dark: bool,
    pub theme: Theme,
    pub k: f32,
    settings: serde_json::Map<String, serde_json::Value>,
    pub csf: Option<Csf>,
    pub path: Option<PathBuf>,
    pub dirty: bool,
    pub restored: bool,
    pub shown: Vec<usize>,
    pub cur: Option<usize>,
    loaded: Option<usize>,
    pub query: String,
    pub in_text: bool,
    pub name: String,
    pub editor: text_editor::Content,
    pub extra: String,
    rev: u64,
    snap_rev: u64,
    last_change: Instant,
    undo: Vec<String>,
    redo: Vec<String>,
    last_edit: Instant,
    /// first visible row of the list / how many rows fit (measured while drawing)
    pub top: usize,
    pub rows: std::cell::Cell<usize>,
    pub list_w: f32,
    pub dragging: bool,
    pub win_size: Size,
    hwnd: isize,
    pub modal: Option<Modal>,
    pub menu: Option<MenuKind>,
    pub flash: Option<(String, Instant)>,
    pub started: Instant,
    pub images: ui::Images,
}

pub fn search_id() -> text_input::Id {
    text_input::Id::new("search")
}
pub fn modal_input_id() -> text_input::Id {
    text_input::Id::new("modal-input")
}

impl App {
    fn new(arg: Option<PathBuf>, k: f32, settings: serde_json::Map<String, serde_json::Value>, win_size: Size) -> (Self, Task<Msg>) {
        let lang_user = settings.get("lang").and_then(|v| v.as_str()).filter(|l| i18n::has(l)).map(String::from);
        let lang = lang_user.clone().unwrap_or_else(|| win::system_lang().unwrap_or("en").to_string());
        let dark = settings.get("theme").and_then(|v| v.as_str()) == Some("dark");
        let list_w = settings.get("list_width").and_then(|v| v.as_f64()).map(|w| w as f32 / k).unwrap_or(380.0);
        let mut app = App {
            lang,
            lang_user,
            dark,
            theme: ui::make_theme(dark),
            k,
            settings,
            csf: None,
            path: None,
            dirty: false,
            restored: false,
            shown: Vec::new(),
            cur: None,
            loaded: None,
            query: String::new(),
            in_text: false,
            name: String::new(),
            editor: text_editor::Content::new(),
            extra: String::new(),
            rev: 0,
            snap_rev: 0,
            last_change: Instant::now(),
            undo: Vec::new(),
            redo: Vec::new(),
            last_edit: Instant::now(),
            top: 0,
            rows: std::cell::Cell::new(((win_size.height - 182.0) / ROW_H).max(5.0) as usize),
            list_w: list_w.max(200.0),
            dragging: false,
            win_size,
            hwnd: 0,
            modal: None,
            menu: None,
            flash: None,
            started: Instant::now(),
            images: ui::Images::load(k),
        };
        let ready = window::get_oldest().and_then(|id| {
            window::run_with_handle(id, move |h| {
                use raw_window_handle::RawWindowHandle;
                let hwnd = match h.as_raw() {
                    RawWindowHandle::Win32(w) => w.hwnd.get(),
                    _ => 0,
                };
                Msg::Ready(id, hwnd)
            })
        });
        let start = app.start(arg);
        (app, Task::batch([ready, start]))
    }

    pub fn t(&self, key: &str) -> String {
        i18n::tr(&self.lang, key)
    }
    pub fn tf(&self, key: &str, args: &[(&str, &str)]) -> String {
        i18n::trf(&self.lang, key, args)
    }
    pub fn rtl(&self) -> bool {
        i18n::is_rtl(&self.lang)
    }

    fn title(&self) -> String {
        let p = self.path.as_ref().map(|p| format!("{} — ", p.display())).unwrap_or_default();
        format!("{}{}{}", if self.dirty { "● " } else { "" }, p, app_name())
    }

    fn info(&mut self, title: String, body: String) {
        self.modal = Some(Modal::Info { title, body });
    }

    // ---------- session / hot exit ----------
    fn write_session(&mut self, keep_unsaved: bool) {
        let _ = std::fs::create_dir_all(store::data_dir());
        let dirty = self.csf.is_some() && self.dirty && keep_unsaved;
        let rec = store::recovery_path();
        if dirty && self.rev != self.snap_rev {
            if let Some(c) = &self.csf {
                if c.save(&rec, true).is_ok() {
                    self.snap_rev = self.rev;
                }
            }
        } else if !dirty && rec.exists() {
            let _ = std::fs::remove_file(&rec);
        }
        let label = match (&self.csf, self.cur) {
            (Some(c), Some(i)) if i < c.labels.len() => Some(c.labels[i].name.clone()),
            _ => None,
        };
        let ses = Session {
            path: self.path.as_ref().map(|p| p.to_string_lossy().into_owned()),
            dirty,
            stamp: self.path.as_ref().and_then(|p| store::file_stamp(p)),
            label,
            search: self.query.clone(),
            in_text: self.in_text,
            saved_at: store::now(),
        };
        let _ = store::write_json(&store::session_path(), &ses);
    }

    fn save_settings(&mut self) {
        use serde_json::Value;
        let s = &mut self.settings;
        s.insert("theme".into(), Value::from(if self.dark { "dark" } else { "light" }));
        if self.hwnd != 0 {
            if let Some(g) = win::geometry(self.hwnd) {
                s.insert("geometry".into(), Value::from(g));
            }
        }
        s.insert("list_width".into(), Value::from((self.list_w * self.k).round() as i64));
        s.insert("scale".into(), Value::from(self.k as f64));
        if let Some(l) = &self.lang_user {
            s.insert("lang".into(), Value::from(l.clone()));
        }
        let _ = store::write_json(&store::settings_path(), &self.settings);
    }

    fn start(&mut self, arg: Option<PathBuf>) -> Task<Msg> {
        let ses = store::read_session();
        let sp = ses.path.clone().map(PathBuf::from);
        let has_recovery = ses.dirty && store::recovery_path().exists();
        if has_recovery {
            match &arg {
                None => return self.restore(ses),
                Some(a) if sp.as_ref().map(|s| store::same_path(a, s)).unwrap_or(false) => return self.restore(ses),
                Some(a) => {
                    self.modal = Some(Modal::Restore { ses, path: a.clone() });
                    return Task::none();
                }
            }
        }
        if let Some(a) = arg {
            return self.open_path(&a, None, String::new(), false);
        }
        if let Some(p) = sp.filter(|p| p.exists()) {
            return self.open_path(&p, ses.label.clone(), ses.search.clone(), ses.in_text);
        }
        Task::none()
    }

    fn restore(&mut self, ses: Session) -> Task<Msg> {
        let rec = store::recovery_path();
        match Csf::load(&rec) {
            Err(e) => {
                let body = self.tf("cannot_open", &[("path", &rec.to_string_lossy()), ("err", &e)]);
                self.info(app_name(), body);
                Task::none()
            }
            Ok(c) => {
                self.csf = Some(c);
                self.path = ses.path.clone().map(PathBuf::from);
                self.dirty = true;
                self.restored = true;
                self.rev = 1;
                self.snap_rev = 1;
                let task = self.after_open(ses.label.clone(), ses.search.clone(), ses.in_text);
                let changed = match (&self.path, ses.stamp) {
                    (Some(p), Some(st)) => store::file_stamp(p) != Some(st),
                    _ => false,
                };
                let note = if changed { self.t("changed_on_disk") } else { String::new() };
                let shown_path = self.path.as_ref().map(|p| p.to_string_lossy().into_owned()).unwrap_or("?".into());
                let body = self.tf("restored_msg", &[("path", &shown_path)]) + &note;
                self.info(self.t("restored_title"), body);
                task
            }
        }
    }

    // ---------- file ----------
    fn open_path(&mut self, path: &Path, select: Option<String>, search: String, in_text: bool) -> Task<Msg> {
        match Csf::load(path) {
            Err(e) => {
                let body = self.tf("cannot_open", &[("path", &path.to_string_lossy()), ("err", &e)]);
                self.info(app_name(), body);
                Task::none()
            }
            Ok(c) => {
                self.csf = Some(c);
                self.path = Some(std::path::absolute(path).unwrap_or_else(|_| path.to_path_buf()));
                self.dirty = false;
                self.restored = false;
                self.rev = 0;
                self.snap_rev = 0;
                let t = self.after_open(select, search, in_text);
                self.write_session(true);
                t
            }
        }
    }

    fn after_open(&mut self, select: Option<String>, search: String, in_text: bool) -> Task<Msg> {
        self.cur = None;
        self.loaded = None;
        self.in_text = in_text;
        self.query = search;
        if let (Some(sel), Some(c)) = (select, &self.csf) {
            self.cur = c.labels.iter().position(|l| l.name == sel);
        }
        self.refilter_only();
        if self.cur.is_none() {
            self.cur = self.shown.first().copied();
        }
        self.top = 0;
        let mut tasks = vec![];
        if let Some(i) = self.cur {
            if self.shown.contains(&i) {
                self.show_label(i);
                tasks.push(self.reveal(i));
            } else {
                self.clear_editor();
            }
        } else {
            self.clear_editor();
        }
        Task::batch(tasks)
    }

    /// true = saved
    fn save(&mut self) -> bool {
        self.flush_name();
        let (Some(c), Some(p)) = (&self.csf, &self.path) else { return false };
        if let Err(e) = c.save(p, false) {
            let body = self.tf("cannot_save", &[("err", &e)]);
            self.info(app_name(), body);
            return false;
        }
        self.dirty = false;
        self.restored = false;
        self.write_session(true);
        true
    }

    fn save_as_dialog(&self, then: Option<Then>) -> Task<Msg> {
        let name = self
            .path
            .as_ref()
            .and_then(|p| p.file_name())
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_else(|| "lotr.csf".into());
        let dir = self.path.as_ref().and_then(|p| p.parent().map(|d| d.to_path_buf()));
        let parent = ui::Parent(self.hwnd);
        let mut d = rfd::AsyncFileDialog::new().add_filter("CSF string table", &["csf"]).set_file_name(name);
        if let Some(dir) = dir {
            d = d.set_directory(dir);
        }
        if self.hwnd != 0 {
            d = d.set_parent(&parent);
        }
        Task::perform(async move { d.save_file().await.map(|f| f.path().to_path_buf()) }, move |p| {
            Msg::SaveAsPicked(p, then.clone())
        })
    }

    fn open_dialog(&self) -> Task<Msg> {
        let parent = ui::Parent(self.hwnd);
        let mut d = rfd::AsyncFileDialog::new().add_filter("CSF string table", &["csf"]).add_filter("All files", &["*"]);
        if let Some(dir) = self.path.as_ref().and_then(|p| p.parent()) {
            d = d.set_directory(dir);
        }
        if self.hwnd != 0 {
            d = d.set_parent(&parent);
        }
        Task::perform(async move { d.pick_file().await.map(|f| f.path().to_path_buf()) }, Msg::OpenPicked)
    }

    fn run_then(&mut self, then: Then) -> Task<Msg> {
        match then {
            Then::OpenDialog => self.open_dialog(),
            Then::OpenPath(p) => self.open_path(&p, None, String::new(), false),
            Then::Revert => {
                let Some(p) = self.path.clone() else { return Task::none() };
                let cur = match (&self.csf, self.cur) {
                    (Some(c), Some(i)) if i < c.labels.len() => Some(c.labels[i].name.clone()),
                    _ => None,
                };
                let (q, it) = (self.query.clone(), self.in_text);
                self.open_path(&p, cur, q, it)
            }
        }
    }

    /// open something else: ask first if the current work is unsaved
    fn guarded(&mut self, then: Then) -> Task<Msg> {
        self.flush_name();
        if self.dirty {
            self.modal = Some(Modal::Unsaved { question: "unsaved_open", then });
            Task::none()
        } else {
            self.run_then(then)
        }
    }

    fn shutdown(&mut self) -> Task<Msg> {
        self.flush_name();
        self.write_session(true);
        self.save_settings();
        iced::exit()
    }

    // ---------- list / editing ----------
    fn refilter_only(&mut self) {
        let Some(c) = &self.csf else {
            self.shown.clear();
            return;
        };
        let q = self.query.trim().to_lowercase();
        let txt = self.in_text;
        self.shown = c
            .labels
            .iter()
            .enumerate()
            .filter(|(_, l)| q.is_empty() || l.name_lc.contains(&q) || (txt && l.text_lc.contains(&q)))
            .map(|(i, _)| i)
            .collect();
    }

    fn refilter(&mut self) -> Task<Msg> {
        self.refilter_only();
        self.top = match self.cur.and_then(|i| self.shown.iter().position(|&x| x == i)) {
            Some(pos) => pos.saturating_sub(self.rows.get() / 2), // the selected label stays in sight, in the middle
            None => 0,
        };
        self.clamp_top();
        Task::none()
    }

    fn max_top(&self) -> usize {
        self.shown.len().saturating_sub(self.rows.get().max(1))
    }

    fn clamp_top(&mut self) {
        self.top = self.top.min(self.max_top());
    }

    /// scroll the list so that label i is visible
    fn reveal(&mut self, i: usize) -> Task<Msg> {
        let Some(pos) = self.shown.iter().position(|&x| x == i) else { return Task::none() };
        let rows = self.rows.get().max(1);
        if pos < self.top {
            self.top = pos;
        } else if pos >= self.top + rows {
            self.top = pos + 1 - rows;
        }
        self.clamp_top();
        Task::none()
    }

    fn show_label(&mut self, i: usize) {
        let Some(c) = &self.csf else { return };
        let Some(l) = c.labels.get(i) else { return };
        self.loaded = Some(i);
        self.name = l.name.clone();
        self.editor = text_editor::Content::with_text(l.text());
        let mut extra = Vec::new();
        if l.strings.len() != 1 {
            extra.push(i18n::trf(&self.lang, "multi", &[("n", &l.strings.len().to_string())]));
        }
        if let Some(e) = l.strings.first().and_then(|s| s.extra.as_ref()) {
            extra.push(i18n::trf(&self.lang, "extra", &[("v", e)]));
        }
        self.extra = extra.join("   ");
        self.undo.clear();
        self.redo.clear();
    }

    fn clear_editor(&mut self) {
        self.loaded = None;
        self.name.clear();
        self.editor = text_editor::Content::new();
        self.extra.clear();
        self.undo.clear();
        self.redo.clear();
    }

    fn mark_dirty(&mut self) {
        self.rev += 1;
        self.dirty = true;
        self.last_change = Instant::now();
    }

    fn editor_text(&self) -> String {
        self.editor.lines().map(|l| l.to_string()).collect::<Vec<_>>().join("\n")
    }

    /// the text box back into the label (on every change)
    fn commit_text(&mut self, before: String) {
        let new = self.editor_text();
        let (Some(i), Some(c)) = (self.loaded, &mut self.csf) else { return };
        let Some(l) = c.labels.get_mut(i) else { return };
        if new == l.text() {
            return;
        }
        if self.undo.is_empty() || self.last_edit.elapsed() > UNDO_JOIN {
            self.undo.push(before);
            if self.undo.len() > 300 {
                self.undo.remove(0);
            }
        }
        self.redo.clear();
        self.last_edit = Instant::now();
        l.set_text(&new);
        self.mark_dirty();
    }

    fn set_text_from_history(&mut self, s: String) {
        let (Some(i), Some(c)) = (self.loaded, &mut self.csf) else { return };
        if let Some(l) = c.labels.get_mut(i) {
            l.set_text(&s);
        }
        self.editor = text_editor::Content::with_text(&s);
        self.editor.perform(text_editor::Action::Move(text_editor::Motion::DocumentEnd));
        self.last_edit = Instant::now() - UNDO_JOIN * 2;
        self.mark_dirty();
    }

    /// apply a typed label name; Err = message for the user (the field goes back to the old name)
    fn try_rename(&mut self) -> Result<(), String> {
        let (Some(i), Some(c)) = (self.cur, &mut self.csf) else { return Ok(()) };
        if self.loaded != Some(i) || i >= c.labels.len() {
            return Ok(());
        }
        let new = self.name.trim().to_string();
        let old = c.labels[i].name.clone();
        if new.is_empty() || new == old {
            self.name = old;
            return Ok(());
        }
        if !new.is_ascii() {
            self.name = old;
            return Err(i18n::tr(&self.lang, "ascii"));
        }
        let lc = new.to_lowercase();
        if c.labels.iter().enumerate().any(|(j, l)| j != i && l.name_lc == lc) {
            self.name = old;
            return Err(i18n::trf(&self.lang, "exists", &[("n", &new)]));
        }
        c.labels[i].set_name(&new);
        self.name = new;
        self.mark_dirty();
        self.refilter_only();
        Ok(())
    }

    /// a label name typed but not confirmed with Enter is applied before anything else happens
    fn flush_name(&mut self) {
        let differs = match (&self.csf, self.loaded) {
            (Some(c), Some(i)) => c.labels.get(i).map(|l| l.name != self.name).unwrap_or(false),
            _ => false,
        };
        if differs {
            if let Err(e) = self.try_rename() {
                self.info(app_name(), e);
            }
        }
    }

    fn select(&mut self, i: usize) -> Task<Msg> {
        self.flush_name();
        self.cur = Some(i);
        self.show_label(i);
        self.reveal(i)
    }

    fn copy(&mut self, value: String) -> Task<Msg> {
        let short: String = value.replace('\n', " ");
        let cut: String = short.chars().take(60).collect();
        let what = if short.chars().count() > 60 { format!("{cut}…") } else { cut };
        self.flash = Some((self.tf("copied", &[("what", &what)]), Instant::now()));
        iced::clipboard::write(value)
    }

    fn update(&mut self, msg: Msg) -> Task<Msg> {
        let busy = self.modal.is_some();
        match msg {
            Msg::Ready(_id, hwnd) => {
                self.hwnd = hwnd;
                if hwnd != 0 {
                    win::set_icons(hwnd);
                    win::dark_title(hwnd, self.dark);
                }
            }
            Msg::Close(_) | Msg::Exit => return self.shutdown(),
            Msg::Menu(m) => self.menu = if self.menu == m { None } else { m },
            Msg::MenuPick(m) => {
                self.menu = None;
                return self.update(*m);
            }
            Msg::Open if !busy => {
                self.menu = None;
                return self.guarded(Then::OpenDialog);
            }
            Msg::OpenPicked(Some(p)) => return self.open_path(&p, None, String::new(), false),
            Msg::Drop(p) if !busy => return self.guarded(Then::OpenPath(p)),
            Msg::Save if !busy => {
                self.menu = None;
                if self.csf.is_some() {
                    if self.path.is_none() {
                        return self.save_as_dialog(None);
                    }
                    self.save();
                }
            }
            Msg::SaveAs if !busy => {
                self.menu = None;
                if self.csf.is_some() {
                    self.flush_name();
                    return self.save_as_dialog(None);
                }
            }
            Msg::SaveAsPicked(Some(mut p), then) => {
                if p.extension().is_none() {
                    p.set_extension("csf");
                }
                self.path = Some(p);
                if self.save() {
                    if let Some(t) = then {
                        return self.run_then(t);
                    }
                }
            }
            Msg::Revert if !busy => {
                self.flush_name();
                if self.csf.is_some() && self.dirty && self.path.as_ref().map(|p| p.exists()).unwrap_or(false) {
                    self.modal = Some(Modal::Unsaved { question: "unsaved_revert", then: Then::Revert });
                }
            }
            Msg::Find if !busy => {
                self.menu = None;
                return text_input::focus(search_id());
            }
            Msg::NewLabel if !busy => {
                self.menu = None;
                self.flush_name();
                self.modal = Some(Modal::NewLabel { input: self.query.trim().to_string(), error: None });
                return text_input::focus(modal_input_id());
            }
            Msg::DeleteLabel | Msg::DeleteKey if !busy => {
                self.menu = None;
                match (&self.csf, self.cur) {
                    (Some(c), Some(i)) if i < c.labels.len() => {
                        self.modal = Some(Modal::Delete { name: c.labels[i].name.clone(), input: String::new() });
                        return text_input::focus(modal_input_id());
                    }
                    _ => {
                        let b = self.t("select_first");
                        self.info(app_name(), b);
                    }
                }
            }
            Msg::ToggleTheme => {
                self.dark = !self.dark;
                self.theme = ui::make_theme(self.dark);
                if self.hwnd != 0 {
                    win::dark_title(self.hwnd, self.dark);
                }
                self.save_settings();
            }
            Msg::About if !busy => {
                self.menu = None;
                self.modal = Some(Modal::About);
            }
            Msg::Lang(item) => {
                if item.code != self.lang {
                    self.lang = item.code.clone();
                    self.lang_user = Some(item.code);
                    if let Some(i) = self.loaded {
                        let (n, e) = (self.name.clone(), self.editor_text());
                        let (u, r) = (std::mem::take(&mut self.undo), std::mem::take(&mut self.redo));
                        self.show_label(i); // re-made extra info in the new language
                        self.name = n;
                        if e != self.editor_text() {
                            self.editor = text_editor::Content::with_text(&e);
                        }
                        self.undo = u;
                        self.redo = r;
                    }
                    self.save_settings();
                }
            }
            Msg::Query(q) => {
                self.query = q;
                return self.refilter();
            }
            Msg::InText(v) => {
                self.in_text = v;
                return self.refilter();
            }
            Msg::Select(i) if !busy => return self.select(i),
            Msg::Move(d) if !busy && self.menu.is_none() => {
                if self.shown.is_empty() {
                    return Task::none();
                }
                let pos = self.cur.and_then(|c| self.shown.iter().position(|&x| x == c));
                let new = match pos {
                    None => 0,
                    Some(p) => (p as i64 + d as i64).clamp(0, self.shown.len() as i64 - 1) as usize,
                };
                let i = self.shown[new];
                if Some(i) != self.cur {
                    return self.select(i);
                }
            }
            Msg::Wheel(d) => {
                let rows = match d {
                    mouse::ScrollDelta::Lines { y, .. } => -y * 3.0,
                    mouse::ScrollDelta::Pixels { y, .. } => -y / ROW_H,
                };
                let rows = if rows.abs() < 1.0 { rows.signum() } else { rows.round() };
                self.top = (self.top as i64 + rows as i64).max(0) as usize;
                self.clamp_top();
            }
            Msg::ScrollTo(v) => {
                self.top = (self.max_top() as f32 - v).round().max(0.0) as usize; // the slider counts from the bottom
                self.clamp_top();
            }
            Msg::Name(s) => self.name = s,
            Msg::Rename => {
                if let Err(e) = self.try_rename() {
                    self.info(app_name(), e);
                }
            }
            Msg::Edit(a) if !busy => {
                let is_edit = a.is_edit();
                let before = if is_edit { self.editor_text() } else { String::new() };
                self.editor.perform(a);
                if is_edit {
                    self.commit_text(before);
                }
            }
            Msg::Undo if !busy => {
                if let Some(prev) = self.undo.pop() {
                    self.redo.push(self.editor_text());
                    self.set_text_from_history(prev);
                }
            }
            Msg::Redo if !busy => {
                if let Some(next) = self.redo.pop() {
                    self.undo.push(self.editor_text());
                    self.set_text_from_history(next);
                }
            }
            Msg::CopyName => return self.copy(self.name.clone()),
            Msg::CopyText => return self.copy(self.editor_text()),
            Msg::SplitStart => self.dragging = true,
            Msg::SplitMove(x) => {
                if self.dragging {
                    self.list_w = (x - 3.0).clamp(200.0, (self.win_size.width - 307.0).max(200.0));
                }
            }
            Msg::SplitEnd => self.dragging = false,
            Msg::Resized(s) => {
                self.win_size = s;
                self.list_w = self.list_w.min((s.width - 307.0).max(200.0));
            }
            Msg::Tick => {
                if self.dirty && self.rev != self.snap_rev && self.last_change.elapsed() >= SNAPSHOT {
                    self.write_session(true); // recovery copy of the unsaved work
                }
                if self.flash.as_ref().map(|(_, t)| t.elapsed() > Duration::from_millis(2500)).unwrap_or(false) {
                    self.flash = None;
                }
            }
            Msg::Esc => {
                if self.menu.is_some() {
                    self.menu = None;
                } else if !matches!(self.modal, Some(Modal::Restore { .. })) {
                    self.modal = None;
                }
            }
            Msg::ModalInput(s) => match &mut self.modal {
                Some(Modal::NewLabel { input, error }) => {
                    *input = s;
                    *error = None;
                }
                Some(Modal::Delete { input, .. }) => *input = s,
                _ => {}
            },
            Msg::ModalOk => return self.modal_ok(),
            Msg::ModalClose => {
                if !matches!(self.modal, Some(Modal::Restore { .. })) {
                    self.modal = None;
                }
            }
            Msg::Choice(c) => return self.choice(c),
            Msg::OpenUrl => win::open_url(CHAT),
            _ => {}
        }
        Task::none()
    }

    fn modal_ok(&mut self) -> Task<Msg> {
        match self.modal.take() {
            Some(Modal::NewLabel { input, .. }) => {
                let n = input.trim().to_string();
                let err = if n.is_empty() || !n.is_ascii() {
                    Some(self.t("enter_ascii"))
                } else if self.csf.as_ref().map(|c| c.labels.iter().any(|l| l.name_lc == n.to_lowercase())).unwrap_or(false) {
                    Some(self.tf("exists", &[("n", &n)]))
                } else {
                    None
                };
                if let Some(e) = err {
                    self.modal = Some(Modal::NewLabel { input, error: Some(e) });
                    return text_input::focus(modal_input_id());
                }
                if self.csf.is_none() {
                    self.csf = Some(Csf::default());
                    self.path = None;
                }
                let c = self.csf.as_mut().unwrap();
                c.labels.push(Label::new(&n));
                let i = c.labels.len() - 1;
                self.cur = Some(i);
                self.mark_dirty();
                self.query = n;
                self.refilter_only();
                self.show_label(i);
                self.top = 0;
                Task::none()
            }
            Some(Modal::Delete { name, input }) => {
                if input.trim() != "DELETE" {
                    self.modal = Some(Modal::Delete { name, input });
                    return Task::none();
                }
                if let (Some(c), Some(i)) = (&mut self.csf, self.cur) {
                    if i < c.labels.len() {
                        c.labels.remove(i);
                    }
                }
                self.cur = None;
                self.clear_editor();
                self.mark_dirty();
                self.refilter()
            }
            other => {
                if let Some(m @ Modal::Restore { .. }) = other {
                    self.modal = Some(m);
                }
                Task::none()
            }
        }
    }

    fn choice(&mut self, c: Choice) -> Task<Msg> {
        match (self.modal.take(), c) {
            (Some(Modal::Unsaved { then, .. }), Choice::Save) => {
                if self.path.is_none() {
                    return self.save_as_dialog(Some(then));
                }
                if self.save() {
                    return self.run_then(then);
                }
                Task::none()
            }
            (Some(Modal::Unsaved { then, .. }), Choice::Discard) => self.run_then(then),
            (Some(Modal::Restore { ses, .. }), Choice::Yes) => self.restore(ses),
            (Some(Modal::Restore { path, .. }), Choice::No) => self.open_path(&path, None, String::new(), false),
            (m, _) => {
                self.modal = m;
                Task::none()
            }
        }
    }

    fn subscription(&self) -> Subscription<Msg> {
        let mut subs = vec![event::listen_with(on_event), window::close_requests().map(Msg::Close)];
        if self.dirty || self.flash.is_some() {
            subs.push(Subscription::run(ticker)); // slow yellow pulse + recovery snapshot timer
        }
        if self.dragging {
            subs.push(event::listen_with(on_drag));
        }
        Subscription::batch(subs)
    }
}

fn on_event(ev: Event, status: event::Status, _id: window::Id) -> Option<Msg> {
    use keyboard::key::{Named, Physical};
    match ev {
        Event::Keyboard(keyboard::Event::KeyPressed { key, physical_key, modifiers, .. }) => {
            let letter = match physical_key {
                Physical::Code(c) => keys::latin_letter(c),
                _ => None,
            };
            if modifiers.command() && !modifiers.alt() {
                return match letter {
                    Some('o') => Some(Msg::Open),
                    Some('s') if modifiers.shift() => Some(Msg::SaveAs),
                    Some('s') => Some(Msg::Save),
                    Some('f') => Some(Msg::Find),
                    Some('n') => Some(Msg::NewLabel),
                    _ => None,
                };
            }
            let free = status == event::Status::Ignored; // no text field took the key
            match key.as_ref() {
                keyboard::Key::Named(Named::Escape) => Some(Msg::Esc),
                keyboard::Key::Named(Named::F1) => Some(Msg::About),
                keyboard::Key::Named(Named::ArrowUp) if free => Some(Msg::Move(-1)),
                keyboard::Key::Named(Named::ArrowDown) if free => Some(Msg::Move(1)),
                keyboard::Key::Named(Named::PageUp) if free => Some(Msg::Move(-20)),
                keyboard::Key::Named(Named::PageDown) if free => Some(Msg::Move(20)),
                keyboard::Key::Named(Named::Delete) if free => Some(Msg::DeleteKey),
                _ => None,
            }
        }
        Event::Window(window::Event::FileDropped(p)) => Some(Msg::Drop(p)),
        Event::Window(window::Event::Resized(s)) => Some(Msg::Resized(s)),
        _ => None,
    }
}

fn on_drag(ev: Event, _status: event::Status, _id: window::Id) -> Option<Msg> {
    match ev {
        Event::Mouse(mouse::Event::CursorMoved { position }) => Some(Msg::SplitMove(position.x)),
        Event::Mouse(mouse::Event::ButtonReleased(mouse::Button::Left)) => Some(Msg::SplitEnd),
        _ => None,
    }
}

/// a tick every 80 ms from a plain thread (no async runtime needed); stops when the subscription is dropped
fn ticker() -> impl iced::futures::Stream<Item = Msg> {
    iced::stream::channel(8, |mut tx| async move {
        let (done_tx, done_rx) = iced::futures::channel::oneshot::channel::<()>();
        std::thread::spawn(move || {
            loop {
                std::thread::sleep(Duration::from_millis(80));
                match tx.try_send(Msg::Tick) {
                    Ok(()) => {}
                    Err(e) if e.is_disconnected() => break,
                    Err(_) => {}
                }
            }
            let _ = done_tx.send(());
        });
        let _ = done_rx.await;
    })
}

fn main() -> iced::Result {
    win::dpi_aware();
    let k = win::system_scale();
    let arg = std::env::args_os().nth(1).map(PathBuf::from);
    let mut settings = store::read_settings();
    let same_scale = settings.get("scale").and_then(|v| v.as_f64()).map(|s| (s - k as f64).abs() < 0.01).unwrap_or(false);
    if !same_scale {
        // sizes saved for another screen scale: start with the defaults
        settings.remove("geometry");
        settings.remove("list_width");
    }
    let mut size = Size::new(1150.0, 720.0);
    let mut position = window::Position::Centered;
    if let Some((w, h, x, y)) = settings.get("geometry").and_then(|g| g.as_str()).and_then(win::parse_geometry) {
        if w >= 300.0 && h >= 200.0 {
            size = Size::new(w / k, h / k);
            position = window::Position::Specific(Point::new(x / k, y / k));
        }
    }
    let win_settings = window::Settings {
        size,
        position,
        min_size: Some(Size::new(760.0, 420.0)),
        exit_on_close_request: false,
        ..Default::default()
    };
    iced::application(App::title, App::update, ui::view)
        .subscription(App::subscription)
        .theme(|a: &App| a.theme.clone())
        .settings(iced::Settings { default_font: ui::SEGOE, default_text_size: 14.into(), antialiasing: true, ..Default::default() })
        .window(win_settings)
        .run_with(move || App::new(arg, k, settings, size))
}
