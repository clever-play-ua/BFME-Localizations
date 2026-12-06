//! Hot exit storage, the same files and format as the Python version (like Sublime Text's Session.sublime_session):
//!   %APPDATA%\EasyCSFEditor\settings.json   theme, language (only one the user picked), window geometry, list width
//!   %APPDATA%\EasyCSFEditor\session.json    last file, selected label, search, whether there is unsaved work
//!   %APPDATA%\EasyCSFEditor\recovery.csf    the unsaved state of that file (written with fsync 1.5 s after a change)
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::fs;
use std::path::{Path, PathBuf};

pub fn data_dir() -> PathBuf {
    let base = std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."));
    base.join("EasyCSFEditor")
}

pub fn settings_path() -> PathBuf {
    data_dir().join("settings.json")
}
pub fn session_path() -> PathBuf {
    data_dir().join("session.json")
}
pub fn recovery_path() -> PathBuf {
    data_dir().join("recovery.csf")
}

pub fn read_json(p: &Path) -> Option<Value> {
    serde_json::from_str(&fs::read_to_string(p).ok()?).ok()
}

pub fn write_json(p: &Path, v: &impl Serialize) -> Result<(), String> {
    fs::create_dir_all(data_dir()).map_err(|e| e.to_string())?;
    let s = serde_json::to_string_pretty(v).map_err(|e| e.to_string())?;
    crate::csf::write_atomic(p, s.as_bytes(), false)
}

pub fn read_settings() -> Map<String, Value> {
    match read_json(&settings_path()) {
        Some(Value::Object(m)) => m,
        _ => Map::new(),
    }
}

#[derive(Serialize, Deserialize, Default, Debug, Clone)]
pub struct Session {
    #[serde(default)]
    pub path: Option<String>,
    #[serde(default)]
    pub dirty: bool,
    #[serde(default)]
    pub stamp: Option<(u64, i64)>,
    #[serde(default)]
    pub label: Option<String>,
    #[serde(default)]
    pub search: String,
    #[serde(default)]
    pub in_text: bool,
    #[serde(default)]
    pub saved_at: f64,
}

pub fn read_session() -> Session {
    read_json(&session_path()).and_then(|v| serde_json::from_value(v).ok()).unwrap_or_default()
}

/// [size, mtime seconds] of a file, to notice that it was changed on disk later
pub fn file_stamp(p: &Path) -> Option<(u64, i64)> {
    let m = fs::metadata(p).ok()?;
    let t = m.modified().ok()?.duration_since(std::time::UNIX_EPOCH).ok()?.as_secs() as i64;
    Some((m.len(), t))
}

pub fn now() -> f64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

/// same path? (Windows: case-insensitive, absolute)
pub fn same_path(a: &Path, b: &Path) -> bool {
    let n = |p: &Path| std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf()).to_string_lossy().to_lowercase();
    n(a) == n(b)
}
