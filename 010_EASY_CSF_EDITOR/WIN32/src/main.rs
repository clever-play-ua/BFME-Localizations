//! Easy CSF Editor - Win32 prototype: standard Windows controls (Windows draws all text), dark mode like Notepad++.
#![windows_subsystem = "windows"]
#![allow(non_snake_case, clippy::missing_safety_doc)]

mod csf;
mod i18n;

use csf::Csf;
use std::ffi::c_void;
use std::path::PathBuf;
use std::ptr::{null, null_mut};
use windows_sys::Win32::Foundation::*;
use windows_sys::Win32::Graphics::Dwm::DwmSetWindowAttribute;
use windows_sys::Win32::Graphics::Gdi::*;
use windows_sys::Win32::System::DataExchange::*;
use windows_sys::Win32::System::LibraryLoader::*;
use windows_sys::Win32::System::Memory::*;
use windows_sys::Win32::UI::Controls::*;
use windows_sys::Win32::UI::HiDpi::GetDpiForWindow;
use windows_sys::Win32::UI::Input::KeyboardAndMouse::{ReleaseCapture, SetCapture, TrackMouseEvent, TRACKMOUSEEVENT};
use windows_sys::Win32::UI::WindowsAndMessaging::*;

// ---------- constants (numeric, to keep the imports simple) ----------
const C_WS_CHILD: u32 = 0x4000_0000;
const C_WS_VISIBLE: u32 = 0x1000_0000;
const C_WS_TABSTOP: u32 = 0x0001_0000;
const C_WS_VSCROLL: u32 = 0x0020_0000;
const C_WS_CLIPCHILDREN: u32 = 0x0200_0000;
const C_WS_OVERLAPPEDWINDOW: u32 = 0x00CF_0000;
const ES_AUTOHSCROLL_: u32 = 0x80;
const ES_MULTILINE_: u32 = 0x4;
const ES_WANTRETURN_: u32 = 0x1000;
const ES_AUTOVSCROLL_: u32 = 0x40;
const ES_NOHIDESEL_: u32 = 0x100;
const BS_AUTOCHECKBOX_: u32 = 3;
const SS_NOTIFY_: u32 = 0x100;
const SS_NOPREFIX_: u32 = 0x80;
const SS_CENTERIMAGE_: u32 = 0x200;
const CBS_DROPDOWNLIST_: u32 = 3;
const LVS_REPORT_: u32 = 1;
const LVS_SINGLESEL_: u32 = 4;
const LVS_SHOWSELALWAYS_: u32 = 8;
const LVS_OWNERDATA_: u32 = 0x1000;
const LVS_NOCOLUMNHEADER_: u32 = 0x4000;
const LVM_SETBKCOLOR_: u32 = 0x1001;
const LVM_SETTEXTCOLOR_: u32 = 0x1024;
const LVM_SETTEXTBKCOLOR_: u32 = 0x1026;
const LVM_SETITEMCOUNT_: u32 = 0x102F;
const LVM_SETITEMSTATE_: u32 = 0x102B;
const LVM_ENSUREVISIBLE_: u32 = 0x1013;
const LVM_INSERTCOLUMNW_: u32 = 0x1061;
const LVM_SETCOLUMNWIDTH_: u32 = 0x101E;
const LVM_SETEXTENDEDLISTVIEWSTYLE_: u32 = 0x1036;
const LVN_ITEMCHANGED_: i32 = -101;
const LVN_GETDISPINFOW_: i32 = -177;
const EN_CHANGE_: u32 = 0x300;
const CBN_SELCHANGE_: u32 = 1;
const EM_SETRECT_: u32 = 0xB3;
const EM_SETMARGINS_: u32 = 0xD3;
const CB_ADDSTRING_: u32 = 0x143;
const CB_SETCURSEL_: u32 = 0x14E;
const CB_GETCURSEL_: u32 = 0x147;
const CB_RESETCONTENT_: u32 = 0x14B;
const BM_GETCHECK_: u32 = 0xF0;
const BM_SETCHECK_: u32 = 0xF1;

// control ids
const ID_SEARCH: u16 = 10;
const ID_CHECK: u16 = 11;
const ID_CHECK_LABEL: u16 = 12;
const ID_LIST: u16 = 13;
const ID_ADD: u16 = 14;
const ID_DEL: u16 = 15;
const ID_NAME: u16 = 16;
const ID_TEXT: u16 = 17;
const ID_COPY_N: u16 = 18;
const ID_COPY_T: u16 = 19;
const ID_LANG: u16 = 20;
const ID_THEME: u16 = 21;
// menu commands
const CMD_OPEN: u16 = 101;
const CMD_SAVE: u16 = 102;
const CMD_SAVE_AS: u16 = 103;
const CMD_REVERT: u16 = 104;
const CMD_EXIT: u16 = 105;
const CMD_FIND: u16 = 201;
const CMD_NEW: u16 = 202;
const CMD_DELETE: u16 = 203;
const CMD_DARK: u16 = 301;

const TOP_H: i32 = 34;
const STATUS_H: i32 = 26;
const SPLIT_W: i32 = 7;

fn w(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

fn rgb(hex: u32) -> COLORREF {
    ((hex >> 16) & 0xff) | (hex & 0xff00) | ((hex & 0xff) << 16)
}

#[derive(Clone, Copy)]
struct Pal {
    bg: u32,
    fg: u32,
    field: u32,
    muted: u32,
    border: u32,
    hover: u32,
    status: u32,
    ok: u32,
    warn: u32,
}

fn pal(dark: bool) -> Pal {
    if dark {
        Pal { bg: 0x1f1f1f, fg: 0xe6e6e6, field: 0x2a2a2a, muted: 0x9a9a9a, border: 0x3c3c3c, hover: 0x3f3f3f, status: 0x3c3c3c, ok: 0x3ccf5a, warn: 0xffc400 }
    } else {
        Pal { bg: 0xf3f3f3, fg: 0x1b1b1b, field: 0xffffff, muted: 0x666666, border: 0xc8c8c8, hover: 0xdadada, status: 0xe4e4e4, ok: 0x1f9d3a, warn: 0xe0a800 }
    }
}

struct Ctl {
    lbl_search: HWND,
    search: HWND,
    check: HWND,
    lbl_check: HWND,
    list: HWND,
    add: HWND,
    del: HWND,
    lbl_name: HWND,
    name: HWND,
    copy_n: HWND,
    lbl_text: HWND,
    text: HWND,
    copy_t: HWND,
    lbl_lang: HWND,
    lang: HWND,
    theme: HWND,
}

struct App {
    hwnd: HWND,
    dpi: u32,
    dark: bool,
    lang: String,
    csf: Option<Csf>,
    path: Option<PathBuf>,
    shown: Vec<usize>,
    cur: Option<usize>,
    dirty: bool,
    loading: bool,
    list_w: i32, // logical px
    dragging: bool,
    c: Ctl,
    font_ui: HFONT,
    font_mono: HFONT,
    font_text: HFONT,
    font_name: HFONT,
    br_bg: HBRUSH,
    br_field: HBRUSH,
    menus: Vec<(String, Option<HMENU>, u16, RECT)>, // title, popup, direct command, rect
    hot: Option<usize>,
    frames: Vec<RECT>, // borders painted around fields
}

static mut APP: *mut App = null_mut();
fn app() -> &'static mut App {
    unsafe { &mut *APP }
}

impl App {
    fn s(&self, v: i32) -> i32 {
        (v as i64 * self.dpi as i64 / 96) as i32
    }
    fn t(&self, k: &str) -> String {
        i18n::tr(&self.lang, k)
    }
}

// ---------- undocumented dark mode of uxtheme (the same calls Notepad++ and Windows Explorer use) ----------
type FnAllowDark = unsafe extern "system" fn(HWND, BOOL) -> BOOL;
type FnSetMode = unsafe extern "system" fn(i32) -> i32;
type FnFlush = unsafe extern "system" fn();

unsafe fn uxtheme(ordinal: usize) -> Option<unsafe extern "system" fn() -> isize> {
    let h = LoadLibraryW(w("uxtheme.dll").as_ptr());
    if h.is_null() {
        return None;
    }
    GetProcAddress(h, ordinal as *const u8)
}

unsafe fn set_app_dark(dark: bool) {
    if let Some(f) = uxtheme(135) {
        let f: FnSetMode = std::mem::transmute(f);
        f(if dark { 2 } else { 3 }); // ForceDark / ForceLight: popup menus follow
    }
    if let Some(f) = uxtheme(136) {
        let f: FnFlush = std::mem::transmute(f);
        f();
    }
}

unsafe fn allow_dark(h: HWND, dark: bool) {
    if let Some(f) = uxtheme(133) {
        let f: FnAllowDark = std::mem::transmute(f);
        f(h, dark as BOOL);
    }
}

unsafe fn theme(h: HWND, name: &str) {
    let n = w(name);
    SetWindowTheme(h, n.as_ptr(), null());
}

// ---------- helpers ----------
unsafe fn set_text(h: HWND, s: &str) {
    SetWindowTextW(h, w(s).as_ptr());
}

unsafe fn get_text(h: HWND) -> String {
    let n = GetWindowTextLengthW(h);
    let mut buf = vec![0u16; n as usize + 1];
    GetWindowTextW(h, buf.as_mut_ptr(), n + 1);
    String::from_utf16_lossy(&buf[..n as usize])
}

unsafe fn child(parent: HWND, class: &str, text: &str, style: u32, ex: u32, id: u16) -> HWND {
    CreateWindowExW(
        ex,
        w(class).as_ptr(),
        w(text).as_ptr(),
        C_WS_CHILD | C_WS_VISIBLE | style,
        0,
        0,
        10,
        10,
        parent,
        id as usize as HMENU,
        GetModuleHandleW(null()),
        null(),
    )
}

unsafe fn font(face: &str, pt: i32, dpi: u32, bold: bool) -> HFONT {
    CreateFontW(-(pt * dpi as i32 / 72), 0, 0, 0, if bold { 700 } else { 400 }, 0, 0, 0, 1, 0, 0, 5, 0, w(face).as_ptr())
}

unsafe fn copy_to_clipboard(hwnd: HWND, s: &str) {
    let data: Vec<u16> = w(&s.replace('\n', "\r\n"));
    if OpenClipboard(hwnd) == 0 {
        return;
    }
    EmptyClipboard();
    let h = GlobalAlloc(2, data.len() * 2);
    let p = GlobalLock(h) as *mut u16;
    std::ptr::copy_nonoverlapping(data.as_ptr(), p, data.len());
    GlobalUnlock(h);
    SetClipboardData(13, h as HANDLE);
    CloseClipboard();
}

// ---------- building ----------
unsafe fn create_controls(hwnd: HWND) {
    let a = app();
    let edit_style = C_WS_TABSTOP | ES_AUTOHSCROLL_;
    a.c = Ctl {
        lbl_search: child(hwnd, "STATIC", "", SS_NOPREFIX_, 0, 0),
        search: child(hwnd, "EDIT", "", edit_style, 0, ID_SEARCH),
        check: child(hwnd, "BUTTON", "", C_WS_TABSTOP | BS_AUTOCHECKBOX_, 0, ID_CHECK),
        lbl_check: child(hwnd, "STATIC", "", SS_NOTIFY_ | SS_NOPREFIX_ | SS_CENTERIMAGE_, 0, ID_CHECK_LABEL),
        list: child(hwnd, "SysListView32", "", C_WS_TABSTOP | LVS_REPORT_ | LVS_SINGLESEL_ | LVS_SHOWSELALWAYS_ | LVS_OWNERDATA_ | LVS_NOCOLUMNHEADER_, 0, ID_LIST),
        add: child(hwnd, "BUTTON", "", C_WS_TABSTOP, 0, ID_ADD),
        del: child(hwnd, "BUTTON", "", C_WS_TABSTOP, 0, ID_DEL),
        lbl_name: child(hwnd, "STATIC", "", SS_NOPREFIX_, 0, 0),
        name: child(hwnd, "EDIT", "", edit_style, 0, ID_NAME),
        copy_n: child(hwnd, "BUTTON", "", C_WS_TABSTOP, 0, ID_COPY_N),
        lbl_text: child(hwnd, "STATIC", "", SS_NOPREFIX_, 0, 0),
        text: child(hwnd, "EDIT", "", C_WS_TABSTOP | ES_MULTILINE_ | ES_WANTRETURN_ | ES_AUTOVSCROLL_ | ES_NOHIDESEL_ | C_WS_VSCROLL, 0, ID_TEXT),
        copy_t: child(hwnd, "BUTTON", "", C_WS_TABSTOP, 0, ID_COPY_T),
        lbl_lang: child(hwnd, "STATIC", "LANGUAGE:", SS_NOPREFIX_ | SS_CENTERIMAGE_, 0, 0),
        lang: child(hwnd, "COMBOBOX", "", C_WS_TABSTOP | CBS_DROPDOWNLIST_ | C_WS_VSCROLL, 0, ID_LANG),
        theme: child(hwnd, "BUTTON", "", C_WS_TABSTOP, 0, ID_THEME),
    };
    let c = &a.c;
    SendMessageW(c.list, LVM_SETEXTENDEDLISTVIEWSTYLE_, 0, (0x20 | 0x10000) as isize); // full row select, double buffer
    let mut col: LVCOLUMNW = std::mem::zeroed();
    col.mask = 2; // LVCF_WIDTH
    col.cx = 300;
    SendMessageW(c.list, LVM_INSERTCOLUMNW_, 0, &col as *const _ as isize);
    for (i, (_, name)) in i18n::data().languages.iter().enumerate() {
        SendMessageW(c.lang, CB_ADDSTRING_, 0, w(name).as_ptr() as isize);
        if i18n::data().languages[i].0 == a.lang {
            SendMessageW(c.lang, CB_SETCURSEL_, i, 0);
        }
    }
    make_fonts();
    apply_texts();
    apply_theme();
}

unsafe fn make_fonts() {
    let a = app();
    for f in [a.font_ui, a.font_mono, a.font_text, a.font_name] {
        if !f.is_null() {
            DeleteObject(f);
        }
    }
    a.font_ui = font("Segoe UI", 10, a.dpi, false);
    a.font_mono = font("Consolas", 10, a.dpi, false);
    a.font_text = font("Segoe UI", 12, a.dpi, false);
    a.font_name = font("Consolas", 11, a.dpi, false);
    let c = &a.c;
    for h in [c.lbl_search, c.search, c.check, c.lbl_check, c.add, c.del, c.lbl_name, c.copy_n, c.lbl_text, c.copy_t, c.lbl_lang, c.lang, c.theme] {
        SendMessageW(h, WM_SETFONT, a.font_ui as usize, 1);
    }
    SendMessageW(c.list, WM_SETFONT, a.font_mono as usize, 1);
    SendMessageW(c.name, WM_SETFONT, a.font_name as usize, 1);
    SendMessageW(c.text, WM_SETFONT, a.font_text as usize, 1);
}

unsafe fn apply_texts() {
    let a = app();
    let c = &a.c;
    set_text(c.lbl_search, &a.t("search_label"));
    set_text(c.lbl_check, &a.t("also_text"));
    set_text(c.add, &a.t("add_btn"));
    set_text(c.del, &a.t("del_btn"));
    set_text(c.lbl_name, &a.t("label"));
    set_text(c.lbl_text, &a.t("text"));
    set_text(c.copy_n, &a.t("copy"));
    set_text(c.copy_t, &a.t("copy"));
    set_text(c.theme, &a.t(if a.dark { "theme_light" } else { "theme_dark" }));
    // the menu titles are drawn in the top row; each opens a normal Windows popup menu (dark in dark mode)
    for (_, m, _, _) in &a.menus {
        if let Some(m) = m {
            DestroyMenu(*m);
        }
    }
    let item = |m: HMENU, id: u16, label: String, keys: &str| {
        let s = if keys.is_empty() { label } else { format!("{label}\t{keys}") };
        AppendMenuW(m, 0, id as usize, w(&s).as_ptr());
    };
    let file = CreatePopupMenu();
    item(file, CMD_OPEN, a.t("open"), "Ctrl+O");
    item(file, CMD_SAVE, a.t("save"), "Ctrl+S");
    item(file, CMD_SAVE_AS, a.t("save_as"), "Ctrl+Shift+S");
    AppendMenuW(file, 0x800, 0, null());
    item(file, CMD_REVERT, a.t("revert"), "");
    AppendMenuW(file, 0x800, 0, null());
    item(file, CMD_EXIT, a.t("exit"), "");
    let edit = CreatePopupMenu();
    item(edit, CMD_FIND, a.t("find"), "Ctrl+F");
    item(edit, CMD_NEW, a.t("new_label"), "Ctrl+N");
    item(edit, CMD_DELETE, a.t("delete_label"), "Del");
    let view = CreatePopupMenu();
    AppendMenuW(view, if a.dark { 8 } else { 0 }, CMD_DARK as usize, w(&a.t("dark")).as_ptr());
    a.menus = vec![
        (a.t("file"), Some(file), 0, RECT { left: 0, top: 0, right: 0, bottom: 0 }),
        (a.t("edit"), Some(edit), 0, RECT { left: 0, top: 0, right: 0, bottom: 0 }),
        (a.t("view"), Some(view), 0, RECT { left: 0, top: 0, right: 0, bottom: 0 }),
        (a.t("about"), None, 999, RECT { left: 0, top: 0, right: 0, bottom: 0 }),
    ];
    layout();
}

unsafe fn apply_theme() {
    let a = app();
    let p = pal(a.dark);
    set_app_dark(a.dark);
    allow_dark(a.hwnd, a.dark);
    let v: i32 = a.dark as i32;
    DwmSetWindowAttribute(a.hwnd, 20, &v as *const i32 as *const c_void, 4);
    if !a.br_bg.is_null() {
        DeleteObject(a.br_bg);
        DeleteObject(a.br_field);
    }
    a.br_bg = CreateSolidBrush(rgb(p.bg));
    a.br_field = CreateSolidBrush(rgb(p.field));
    let c = &a.c;
    let explorer = if a.dark { "DarkMode_Explorer" } else { "Explorer" };
    let cfd = if a.dark { "DarkMode_CFD" } else { "CFD" };
    for h in [c.list, c.text, c.add, c.del, c.copy_n, c.copy_t, c.theme, c.check] {
        allow_dark(h, a.dark);
        theme(h, explorer);
    }
    for h in [c.search, c.name, c.lang] {
        allow_dark(h, a.dark);
        theme(h, cfd);
    }
    SendMessageW(c.list, LVM_SETBKCOLOR_, 0, rgb(p.field) as isize);
    SendMessageW(c.list, LVM_SETTEXTBKCOLOR_, 0, rgb(p.field) as isize);
    SendMessageW(c.list, LVM_SETTEXTCOLOR_, 0, rgb(p.fg) as isize);
    set_text(c.theme, &a.t(if a.dark { "theme_light" } else { "theme_dark" }));
    apply_texts();
    RedrawWindow(a.hwnd, null(), null_mut(), 0x1 | 0x4 | 0x80 | 0x400 | 0x100);
}

/// place a field inside a painted frame: the frame is drawn by the main window, the edit sits inside it
unsafe fn place_field(a: &mut App, h: HWND, x: i32, y: i32, wd: i32, ht: i32, single: bool) {
    a.frames.push(RECT { left: x, top: y, right: x + wd, bottom: y + ht });
    if single {
        // single-line edit: as tall as its text, centred in the frame
        let fh = a.s(20);
        MoveWindow(h, x + a.s(6), y + (ht - fh) / 2, wd - a.s(12), fh, 1);
    } else {
        MoveWindow(h, x + 1, y + 1, wd - 2, ht - 2, 1);
    }
}

unsafe fn layout() {
    let a = app();
    if a.c.list.is_null() {
        return;
    }
    let mut rc: RECT = std::mem::zeroed();
    GetClientRect(a.hwnd, &mut rc);
    let (cw, ch) = (rc.right, rc.bottom);
    a.frames.clear();
    let dpi = a.dpi;
    let s = move |v: i32| (v as i64 * dpi as i64 / 96) as i32;
    let top = s(TOP_H);
    let bottom = ch - s(STATUS_H);
    // top row: menu titles (painted), LANGUAGE combo and theme button on the right
    let hdc = GetDC(a.hwnd);
    let old = SelectObject(hdc, a.font_ui);
    let mut x = s(4);
    let mut menus = std::mem::take(&mut a.menus);
    for (title, _, _, r) in menus.iter_mut() {
        let t = w(title);
        let mut sz: SIZE = std::mem::zeroed();
        GetTextExtentPoint32W(hdc, t.as_ptr(), t.len() as i32 - 1, &mut sz);
        let wd = sz.cx + s(20);
        *r = RECT { left: x, top: s(4), right: x + wd, bottom: s(30) };
        x += wd;
    }
    a.menus = menus;
    SelectObject(hdc, old);
    ReleaseDC(a.hwnd, hdc);
    let c = &a.c;
    let (tw, lw) = (s(110), s(230));
    MoveWindow(c.theme, cw - s(6) - tw, s(4), tw, s(26), 1);
    MoveWindow(c.lang, cw - s(12) - tw - lw, s(5), lw, s(300), 1);
    MoveWindow(c.lbl_lang, cw - s(18) - tw - lw - s(80), s(4), s(80), s(26), 1);

    // left panel
    let lw = s(a.list_w).clamp(s(200), (cw - s(320)).max(s(200)));
    let (x0, x1) = (s(6), lw - s(6));
    let mut y = top + s(4);
    MoveWindow(c.lbl_search, x0, y, x1 - x0, s(20), 1);
    y += s(21);
    let search = c.search;
    place_field(a, search, x0, y, x1 - x0, s(28), true);
    y += s(32);
    let c = &a.c;
    MoveWindow(c.check, x0, y + s(3), s(18), s(18), 1);
    MoveWindow(c.lbl_check, x0 + s(22), y, x1 - x0 - s(22), s(24), 1);
    y += s(28);
    let btn_h = s(30);
    let list_bottom = bottom - s(6) - btn_h - s(6);
    let list = c.list;
    place_field(a, list, x0, y, x1 - x0, list_bottom - y, false);
    let c = &a.c;
    let half = (x1 - x0 - s(6)) / 2;
    MoveWindow(c.add, x0, bottom - s(6) - btn_h, half, btn_h, 1);
    MoveWindow(c.del, x0 + half + s(6), bottom - s(6) - btn_h, x1 - x0 - half - s(6), btn_h, 1);
    SendMessageW(c.list, LVM_SETCOLUMNWIDTH_, 0, (x1 - x0 - 2 - GetSystemMetrics(SM_CXVSCROLL)) as isize);

    // right panel
    let (r0, r1) = (lw + s(SPLIT_W) + s(6), cw - s(6));
    let mut y = top + s(4);
    let bw = s(110);
    MoveWindow(c.lbl_name, r0, y + s(6), r1 - r0 - bw, s(20), 1);
    MoveWindow(c.copy_n, r1 - bw, y, bw, s(28), 1);
    y += s(31);
    let name = c.name;
    place_field(a, name, r0, y, r1 - r0, s(28), true);
    y += s(36);
    let c = &a.c;
    MoveWindow(c.lbl_text, r0, y + s(6), r1 - r0 - bw, s(20), 1);
    MoveWindow(c.copy_t, r1 - bw, y, bw, s(28), 1);
    y += s(31);
    let text = c.text;
    place_field(a, text, r0, y, r1 - r0, bottom - s(8) - y, false);
    let pad = RECT { left: s(6), top: s(4), right: r1 - r0 - 2 - s(6) - GetSystemMetrics(SM_CXVSCROLL), bottom: bottom - s(8) - y - 2 - s(4) };
    SendMessageW(a.c.text, EM_SETRECT_, 0, &pad as *const RECT as isize);
    for h in [a.c.search, a.c.name] {
        SendMessageW(h, EM_SETMARGINS_, 3, 0);
    }
    InvalidateRect(a.hwnd, null(), 1);
}

// ---------- data ----------
unsafe fn refilter() {
    let a = app();
    let q = get_text(a.c.search).trim().to_lowercase();
    let txt = SendMessageW(a.c.check, BM_GETCHECK_, 0, 0) == 1;
    a.shown = match &a.csf {
        Some(c) => c
            .labels
            .iter()
            .enumerate()
            .filter(|(_, l)| q.is_empty() || l.name_lc.contains(&q) || (txt && l.text_lc.contains(&q)))
            .map(|(i, _)| i)
            .collect(),
        None => Vec::new(),
    };
    SendMessageW(a.c.list, LVM_SETITEMCOUNT_, a.shown.len(), 0);
    InvalidateRect(a.c.list, null(), 1);
    // keep the current label selected if it is still in the list, otherwise select the first row
    match a.cur.and_then(|c| a.shown.iter().position(|&x| x == c)) {
        Some(pos) => select_row(pos),
        None if !a.shown.is_empty() => select_row(0),
        None => {}
    }
    status_changed();
}

unsafe fn select_row(pos: usize) {
    let a = app();
    let mut it: LVITEMW = std::mem::zeroed();
    // clear the old selection first (index -1 = all rows): after filtering, the row numbers point at other labels
    it.stateMask = 3;
    it.state = 0;
    SendMessageW(a.c.list, LVM_SETITEMSTATE_, usize::MAX, &it as *const _ as isize);
    it.state = 3;
    SendMessageW(a.c.list, LVM_SETITEMSTATE_, pos, &it as *const _ as isize);
    SendMessageW(a.c.list, LVM_ENSUREVISIBLE_, pos, 0);
    // show the label even if Windows sent no change notice (same row number as before)
    if let Some(&i) = a.shown.get(pos) {
        a.cur = Some(i);
        show_label(i);
    }
}

unsafe fn show_label(i: usize) {
    let a = app();
    let Some(c) = &a.csf else { return };
    let l = &c.labels[i];
    a.loading = true;
    set_text(a.c.name, &l.name);
    set_text(a.c.text, &l.text().replace('\n', "\r\n"));
    a.loading = false;
}

unsafe fn open(path: PathBuf) {
    let a = app();
    match Csf::load(&path) {
        Ok(c) => {
            a.csf = Some(c);
            a.path = Some(path);
            a.cur = Some(0);
            a.dirty = false;
            refilter();
            update_title();
        }
        Err(e) => {
            MessageBoxW(a.hwnd, w(&e).as_ptr(), w("Easy CSF Editor").as_ptr(), 0x10);
        }
    }
}

unsafe fn update_title() {
    let a = app();
    let p = a.path.as_ref().map(|p| format!("{} — ", p.display())).unwrap_or_default();
    set_text(a.hwnd, &format!("{}{}Easy CSF Editor 0.5 (Win32)", if a.dirty { "● " } else { "" }, p));
}

unsafe fn status_changed() {
    let a = app();
    let mut rc: RECT = std::mem::zeroed();
    GetClientRect(a.hwnd, &mut rc);
    rc.top = rc.bottom - a.s(STATUS_H);
    InvalidateRect(a.hwnd, &rc, 0);
}

// ---------- painting ----------
unsafe fn paint(hwnd: HWND) {
    let a = app();
    let p = pal(a.dark);
    let mut ps: PAINTSTRUCT = std::mem::zeroed();
    let hdc = BeginPaint(hwnd, &mut ps);
    let mut rc: RECT = std::mem::zeroed();
    GetClientRect(hwnd, &mut rc);
    FillRect(hdc, &rc, a.br_bg);
    SetBkMode(hdc, 1);
    SelectObject(hdc, a.font_ui);
    // menu titles
    for (i, (title, _, _, r)) in a.menus.iter().enumerate() {
        if a.hot == Some(i) {
            let b = CreateSolidBrush(rgb(p.hover));
            FillRect(hdc, r, b);
            DeleteObject(b);
        }
        SetTextColor(hdc, rgb(p.fg));
        let mut r2 = *r;
        let t = w(title);
        DrawTextW(hdc, t.as_ptr(), -1, &mut r2, 0x1 | 0x4 | 0x20 | 0x800);
    }
    // field frames
    let field = CreateSolidBrush(rgb(p.field));
    let border = CreateSolidBrush(rgb(p.border));
    for f in &a.frames {
        FillRect(hdc, f, field);
        FrameRect(hdc, f, border);
    }
    // splitter
    let lw = a.s(a.list_w).clamp(a.s(200), (rc.right - a.s(320)).max(a.s(200)));
    let split = RECT { left: lw, top: a.s(TOP_H), right: lw + a.s(SPLIT_W), bottom: rc.bottom - a.s(STATUS_H) };
    FillRect(hdc, &split, border);
    DeleteObject(field);
    DeleteObject(border);
    // status bar
    let sb = RECT { left: 0, top: rc.bottom - a.s(STATUS_H), right: rc.right, bottom: rc.bottom };
    let b = CreateSolidBrush(rgb(p.status));
    FillRect(hdc, &sb, b);
    DeleteObject(b);
    let rtl = i18n::is_rtl(&a.lang);
    let info = match &a.csf {
        Some(c) => format!(
            "{}: {}  ·  {}: {}  ·  {}: {}  ·  ",
            a.t("labels"),
            c.labels.len(),
            a.t("shown"),
            a.shown.len(),
            a.t("lang_csf"),
            csf::language_name(c.language)
        ),
        None => a.t("open_hint"),
    };
    let state = if a.csf.is_none() { String::new() } else { a.t(if a.dirty { "unsaved" } else { "saved" }) };
    let flags = 0x4 | 0x20 | 0x800 | if rtl { 0x2 | 0x20000 } else { 0 };
    let mut r = RECT { left: sb.left + a.s(8), right: sb.right - a.s(8), ..sb };
    let line = if a.csf.is_some() { format!("{info}●  {state}") } else { info.clone() };
    SetTextColor(hdc, rgb(p.fg));
    let t = w(&line);
    DrawTextW(hdc, t.as_ptr(), -1, &mut r, flags);
    if a.csf.is_some() && !rtl {
        // the coloured dot: drawn again over the plain one
        let ti = w(&format!("{info}"));
        let mut sz: SIZE = std::mem::zeroed();
        GetTextExtentPoint32W(hdc, ti.as_ptr(), ti.len() as i32 - 1, &mut sz);
        let mut rd = RECT { left: r.left + sz.cx, ..r };
        let b = CreateSolidBrush(rgb(p.status));
        let dot = w("●");
        let mut dsz: SIZE = std::mem::zeroed();
        GetTextExtentPoint32W(hdc, dot.as_ptr(), 1, &mut dsz);
        let rr = RECT { left: rd.left, top: rd.top, right: rd.left + dsz.cx, bottom: rd.bottom };
        FillRect(hdc, &rr, b);
        DeleteObject(b);
        SetTextColor(hdc, rgb(if a.dirty { p.warn } else { p.ok }));
        DrawTextW(hdc, dot.as_ptr(), -1, &mut rd, 0x4 | 0x20 | 0x800);
    }
    EndPaint(hwnd, &ps);
}

// ---------- window procedure ----------
unsafe extern "system" fn wndproc(hwnd: HWND, msg: u32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    let a = app();
    match msg {
        WM_SIZE => {
            layout();
            0
        }
        WM_ERASEBKGND => 1,
        WM_PAINT => {
            paint(hwnd);
            0
        }
        WM_CTLCOLORSTATIC | WM_CTLCOLOREDIT | WM_CTLCOLORLISTBOX | WM_CTLCOLORBTN => {
            let p = pal(a.dark);
            let hdc = wp as HDC;
            let ctl = lp as HWND;
            let is_field = msg == WM_CTLCOLOREDIT || msg == WM_CTLCOLORLISTBOX;
            SetTextColor(hdc, rgb(p.fg));
            SetBkColor(hdc, rgb(if is_field { p.field } else { p.bg }));
            let _ = ctl;
            (if is_field { a.br_field } else { a.br_bg }) as LRESULT
        }
        WM_NOTIFY => {
            let hdr = &*(lp as *const NMHDR);
            if hdr.hwndFrom == a.c.list {
                if hdr.code == LVN_GETDISPINFOW_ as u32 {
                    let di = &mut *(lp as *mut NMLVDISPINFOW);
                    if di.item.mask & 1 != 0 {
                        if let (Some(c), Some(&i)) = (&a.csf, a.shown.get(di.item.iItem as usize)) {
                            let name: Vec<u16> = c.labels[i].name.encode_utf16().collect();
                            let n = name.len().min(di.item.cchTextMax as usize - 1);
                            std::ptr::copy_nonoverlapping(name.as_ptr(), di.item.pszText, n);
                            *di.item.pszText.add(n) = 0;
                        }
                    }
                } else if hdr.code == LVN_ITEMCHANGED_ as u32 {
                    let nm = &*(lp as *const NMLISTVIEW);
                    if nm.uNewState & 2 != 0 && nm.uOldState & 2 == 0 && nm.iItem >= 0 {
                        if let Some(&i) = a.shown.get(nm.iItem as usize) {
                            a.cur = Some(i);
                            show_label(i);
                        }
                    }
                }
            }
            0
        }
        WM_COMMAND => {
            let id = (wp & 0xffff) as u16;
            let code = ((wp >> 16) & 0xffff) as u32;
            match (id, code) {
                (ID_SEARCH, EN_CHANGE_) => refilter(),
                (ID_TEXT, EN_CHANGE_) if !a.loading => {
                    let t = get_text(a.c.text).replace("\r\n", "\n");
                    if let (Some(c), Some(i)) = (&mut a.csf, a.cur) {
                        if c.labels[i].text() != t {
                            c.labels[i].set_text(&t);
                            if !a.dirty {
                                a.dirty = true;
                                update_title();
                            }
                            status_changed();
                        }
                    }
                }
                (ID_CHECK, 0) => refilter(),
                (ID_CHECK_LABEL, 0) => {
                    let v = SendMessageW(a.c.check, BM_GETCHECK_, 0, 0);
                    SendMessageW(a.c.check, BM_SETCHECK_, (v == 0) as usize, 0);
                    refilter();
                }
                (ID_LANG, CBN_SELCHANGE_) => {
                    let i = SendMessageW(a.c.lang, CB_GETCURSEL_, 0, 0) as usize;
                    if let Some((code, _)) = i18n::data().languages.get(i) {
                        a.lang = code.clone();
                        apply_texts();
                    }
                }
                (ID_THEME, 0) | (CMD_DARK, _) => {
                    a.dark = !a.dark;
                    apply_theme();
                }
                (ID_COPY_N, 0) => copy_to_clipboard(hwnd, &get_text(a.c.name)),
                (ID_COPY_T, 0) => copy_to_clipboard(hwnd, &get_text(a.c.text).replace("\r\n", "\n")),
                (CMD_EXIT, _) => {
                    DestroyWindow(hwnd);
                }
                (CMD_FIND, _) => {
                    windows_sys::Win32::UI::Input::KeyboardAndMouse::SetFocus(a.c.search);
                }
                (999, _) => {
                    MessageBoxW(hwnd, w(&a.t("about_text")).as_ptr(), w(&a.t("about_title")).as_ptr(), 0x40);
                }
                _ => {}
            }
            0
        }
        WM_MOUSEMOVE => {
            let (x, y) = ((lp & 0xffff) as i16 as i32, ((lp >> 16) & 0xffff) as i16 as i32);
            if a.dragging {
                a.list_w = ((x - a.s(SPLIT_W) / 2) * 96 / a.dpi as i32).max(200);
                layout();
                return 0;
            }
            let hot = a.menus.iter().position(|(_, _, _, r)| x >= r.left && x < r.right && y >= r.top && y < r.bottom);
            if hot != a.hot {
                a.hot = hot;
                let r = RECT { left: 0, top: 0, right: a.s(600), bottom: a.s(TOP_H) };
                InvalidateRect(hwnd, &r, 0);
                let mut tme = TRACKMOUSEEVENT { cbSize: std::mem::size_of::<TRACKMOUSEEVENT>() as u32, dwFlags: 2, hwndTrack: hwnd, dwHoverTime: 0 };
                TrackMouseEvent(&mut tme);
            }
            0
        }
        0x2A3 => {
            // WM_MOUSELEAVE
            if a.hot.is_some() {
                a.hot = None;
                InvalidateRect(hwnd, null(), 0);
            }
            0
        }
        WM_LBUTTONDOWN => {
            let (x, y) = ((lp & 0xffff) as i16 as i32, ((lp >> 16) & 0xffff) as i16 as i32);
            let mut rc: RECT = std::mem::zeroed();
            GetClientRect(hwnd, &mut rc);
            let lw = a.s(a.list_w).clamp(a.s(200), (rc.right - a.s(320)).max(a.s(200)));
            if x >= lw && x < lw + a.s(SPLIT_W) && y > a.s(TOP_H) {
                a.dragging = true;
                SetCapture(hwnd);
                return 0;
            }
            if let Some(i) = a.menus.iter().position(|(_, _, _, r)| x >= r.left && x < r.right && y >= r.top && y < r.bottom) {
                let (_, menu, cmd, r) = a.menus[i].clone();
                match menu {
                    Some(m) => {
                        let mut pt = POINT { x: r.left, y: r.bottom };
                        ClientToScreen(hwnd, &mut pt);
                        TrackPopupMenuEx(m, 0, pt.x, pt.y, hwnd, null());
                    }
                    None => {
                        SendMessageW(hwnd, WM_COMMAND, cmd as usize, 0);
                    }
                }
            }
            0
        }
        WM_LBUTTONUP => {
            if a.dragging {
                a.dragging = false;
                ReleaseCapture();
            }
            0
        }
        WM_SETCURSOR => {
            let mut pt: POINT = std::mem::zeroed();
            GetCursorPos(&mut pt);
            ScreenToClient(hwnd, &mut pt);
            let mut rc: RECT = std::mem::zeroed();
            GetClientRect(hwnd, &mut rc);
            let lw = a.s(a.list_w).clamp(a.s(200), (rc.right - a.s(320)).max(a.s(200)));
            if wp as HWND == hwnd && pt.x >= lw && pt.x < lw + a.s(SPLIT_W) && pt.y > a.s(TOP_H) && pt.y < rc.bottom - a.s(STATUS_H) {
                SetCursor(LoadCursorW(null_mut(), IDC_SIZEWE));
                return 1;
            }
            DefWindowProcW(hwnd, msg, wp, lp)
        }
        WM_DPICHANGED => {
            a.dpi = ((wp >> 16) & 0xffff) as u32;
            let r = &*(lp as *const RECT);
            make_fonts();
            SetWindowPos(hwnd, null_mut(), r.left, r.top, r.right - r.left, r.bottom - r.top, 0x4 | 0x10);
            layout();
            0
        }
        WM_GETMINMAXINFO => {
            let mm = &mut *(lp as *mut MINMAXINFO);
            if !APP.is_null() && a.dpi != 0 {
                mm.ptMinTrackSize = POINT { x: a.s(760), y: a.s(420) };
            }
            0
        }
        WM_DESTROY => {
            PostQuitMessage(0);
            0
        }
        _ => DefWindowProcW(hwnd, msg, wp, lp),
    }
}

fn main() {
    unsafe {
        let icc = INITCOMMONCONTROLSEX { dwSize: std::mem::size_of::<INITCOMMONCONTROLSEX>() as u32, dwICC: 0x1 | 0x4000 };
        InitCommonControlsEx(&icc);
        let lang = std::env::var("CSF_LANG").unwrap_or_else(|_| "uk".into());
        let dark = std::env::var("CSF_THEME").map(|t| t != "light").unwrap_or(true);
        let mut state = Box::new(App {
            hwnd: null_mut(),
            dpi: 96,
            dark,
            lang,
            csf: None,
            path: None,
            shown: Vec::new(),
            cur: None,
            dirty: false,
            loading: false,
            list_w: 380,
            dragging: false,
            c: std::mem::zeroed(),
            font_ui: null_mut(),
            font_mono: null_mut(),
            font_text: null_mut(),
            font_name: null_mut(),
            br_bg: null_mut(),
            br_field: null_mut(),
            menus: Vec::new(),
            hot: None,
            frames: Vec::new(),
        });
        APP = &mut *state;
        let hinst = GetModuleHandleW(null());
        let class = w("EasyCsfEditorWin32");
        let wc = WNDCLASSEXW {
            cbSize: std::mem::size_of::<WNDCLASSEXW>() as u32,
            style: 0x3,
            lpfnWndProc: Some(wndproc),
            cbClsExtra: 0,
            cbWndExtra: 0,
            hInstance: hinst,
            hIcon: LoadIconW(hinst, 1 as *const u16),
            hCursor: LoadCursorW(null_mut(), IDC_ARROW),
            hbrBackground: null_mut(),
            lpszMenuName: null(),
            lpszClassName: class.as_ptr(),
            hIconSm: null_mut(),
        };
        RegisterClassExW(&wc);
        set_app_dark(dark);
        let hwnd = CreateWindowExW(
            0,
            class.as_ptr(),
            w("Easy CSF Editor").as_ptr(),
            C_WS_OVERLAPPEDWINDOW | C_WS_CLIPCHILDREN,
            CW_USEDEFAULT,
            CW_USEDEFAULT,
            1150,
            720,
            null_mut(),
            null_mut(),
            hinst,
            null(),
        );
        app().hwnd = hwnd;
        app().dpi = GetDpiForWindow(hwnd).max(96);
        let s = |v: i32| app().s(v);
        SetWindowPos(hwnd, null_mut(), s(120), s(60), s(1150), s(720), 0x4 | 0x10);
        create_controls(hwnd);
        update_title();
        ShowWindow(hwnd, 1);
        if let Some(p) = std::env::args_os().nth(1) {
            open(PathBuf::from(p));
        }
        // test hooks (screenshots without touching the mouse or keyboard): CSF_SEARCH fills the search field,
        // CSF_MENU=1 opens the File menu
        if let Ok(q) = std::env::var("CSF_SEARCH") {
            set_text(app().c.search, &q);
        }
        if std::env::var("CSF_MENU").is_ok() {
            PostMessageW(hwnd, WM_LBUTTONDOWN, 0, ((app().s(12) << 16) | app().s(20)) as isize);
        }
        let mut msg: MSG = std::mem::zeroed();
        while GetMessageW(&mut msg, null_mut(), 0, 0) > 0 {
            if IsDialogMessageW(hwnd, &msg) == 0 {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
        }
    }
}
