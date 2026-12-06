//! Hot exit storage, the same files and format as the Python version (like Sublime Text's Session.sublime_session):
//!   %APPDATA%\EasyCSFEditor\settings.json   theme, language (only one the user picked), window geometry, list width
//!   %APPDATA%\EasyCSFEditor\session.json    last file, selected label, search, whether there is unsaved work
//!   %APPDATA%\EasyCSFEditor\recovery.csf    the unsaved state of that file (written with fsync 1.5 s after a change)
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::fs;
use std::path::{Path, PathBuf};

/// %APPDATA%\EasyCSFEditor on Windows (shared with the Python version), ~/Library/Application Support/EasyCSFEditor on
/// macOS, ~/.config/EasyCSFEditor on Linux. CSF_DATA_DIR replaces it (tests must not touch the user's real files).
pub fn data_dir() -> PathBuf {
    if let Some(d) = std::env::var_os("CSF_DATA_DIR") {
        return PathBuf::from(d);
    }
    let home = || std::env::var_os("HOME").map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."));
    let base = if cfg!(windows) {
        std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."))
    } else if cfg!(target_os = "macos") {
        home().join("Library").join("Application Support")
    } else {
        std::env::var_os("XDG_CONFIG_HOME").map(PathBuf::from).unwrap_or_else(|| home().join(".config"))
    };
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
    /// the file inside a .big archive (path = the archive)
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub entry: Option<String>,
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

/// same path? (absolute; case-insensitive on Windows and macOS)
pub fn same_path(a: &Path, b: &Path) -> bool {
    let n = |p: &Path| {
        let s = std::path::absolute(p).unwrap_or_else(|_| p.to_path_buf()).to_string_lossy().into_owned();
        if cfg!(target_os = "linux") { s } else { s.to_lowercase() } // Linux file names are case-sensitive
    };
    n(a) == n(b)
}
