//! Small Windows helpers: DPI, window icon from the real .ico, dark title bar, window rectangle, system language, links.
use windows_sys::Win32::Foundation::{HWND, RECT};
use windows_sys::Win32::Graphics::Dwm::DwmSetWindowAttribute;
use windows_sys::Win32::UI::HiDpi::{GetDpiForSystem, GetDpiForWindow, SetProcessDpiAwarenessContext, DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2};
use windows_sys::Win32::UI::Shell::ShellExecuteW;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateIconFromResourceEx, GetClientRect, GetSystemMetrics, GetWindowRect, IsIconic, IsZoomed, SendMessageW, SetWindowPos,
    SM_CXICON, SM_CXSMICON, SWP_FRAMECHANGED, SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER, WM_SETICON,
};

pub const ICO: &[u8] = include_bytes!("../../ASSETS/icon.ico");

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(std::iter::once(0)).collect()
}

/// sharp text on 125 % / 150 % screens; must run before the window exists
pub fn dpi_aware() {
    unsafe {
        SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    }
}

/// screen scale of the system: 1.0, 1.25, 1.5...
pub fn system_scale() -> f32 {
    let dpi = unsafe { GetDpiForSystem() };
    if dpi == 0 {
        1.0
    } else {
        dpi as f32 / 96.0
    }
}

pub fn window_scale(hwnd: isize) -> f32 {
    let dpi = unsafe { GetDpiForWindow(hwnd as HWND) };
    if dpi == 0 {
        system_scale()
    } else {
        dpi as f32 / 96.0
    }
}

/// the picture of the .ico closest to n px (the smallest one that is not smaller)
fn ico_entry(n: u32) -> Option<&'static [u8]> {
    let count = u16::from_le_bytes([ICO[4], ICO[5]]) as usize;
    let mut best: Option<(u32, usize, usize)> = None;
    for i in 0..count {
        let e = &ICO[6 + 16 * i..22 + 16 * i];
        let w = if e[0] == 0 { 256 } else { e[0] as u32 };
        let size = u32::from_le_bytes([e[8], e[9], e[10], e[11]]) as usize;
        let off = u32::from_le_bytes([e[12], e[13], e[14], e[15]]) as usize;
        let better = match best {
            None => true,
            Some((bw, _, _)) => (w >= n && (bw < n || w < bw)) || (bw < n && w > bw),
        };
        if better {
            best = Some((w, off, size));
        }
    }
    best.map(|(_, off, size)| &ICO[off..off + size])
}

/// title-bar and taskbar icons straight from the .ico: Windows gets the picture drawn for its exact size
/// (24 px in the title bar at 150 %), instead of one picture stretched
pub fn set_icons(hwnd: isize) {
    unsafe {
        for (which, metric) in [(0usize, SM_CXSMICON), (1usize, SM_CXICON)] {
            let n = GetSystemMetrics(metric).max(16) as u32;
            let n = (n as f32 * window_scale(hwnd) / system_scale()).round() as u32;
            if let Some(bits) = ico_entry(n) {
                let h = CreateIconFromResourceEx(bits.as_ptr(), bits.len() as u32, 1, 0x0003_0000, n as i32, n as i32, 0);
                if !h.is_null() {
                    SendMessageW(hwnd as HWND, WM_SETICON, which, h as isize);
                }
            }
        }
    }
}

/// Windows 10/11 dark title bar (DWMWA_USE_IMMERSIVE_DARK_MODE), repainted at once
pub fn dark_title(hwnd: isize, dark: bool) {
    unsafe {
        let v: i32 = dark as i32;
        for attr in [20, 19] {
            if DwmSetWindowAttribute(hwnd as HWND, attr, &v as *const i32 as *const _, 4) == 0 {
                break;
            }
        }
        SetWindowPos(hwnd as HWND, std::ptr::null_mut(), 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    }
}

/// "WxH+X+Y" in physical pixels (the same format the Python version keeps): client size, outer position.
/// None while minimized or maximized (then the last normal geometry is kept)
pub fn geometry(hwnd: isize) -> Option<String> {
    unsafe {
        if IsIconic(hwnd as HWND) != 0 || IsZoomed(hwnd as HWND) != 0 {
            return None;
        }
        let mut w: RECT = std::mem::zeroed();
        let mut c: RECT = std::mem::zeroed();
        if GetWindowRect(hwnd as HWND, &mut w) == 0 || GetClientRect(hwnd as HWND, &mut c) == 0 {
            return None;
        }
        Some(format!("{}x{}+{}+{}", c.right - c.left, c.bottom - c.top, w.left, w.top))
    }
}

/// parse "WxH+X+Y" (X / Y may be negative: "+-8")
pub fn parse_geometry(s: &str) -> Option<(f32, f32, f32, f32)> {
    let (size, pos) = s.split_once('+')?;
    let (w, h) = size.split_once('x')?;
    let (x, y) = if let Some(rest) = pos.strip_prefix('-') {
        let (x, y) = rest.split_once('+')?;
        (format!("-{x}"), y.to_string())
    } else {
        let (x, y) = pos.split_once('+')?;
        (x.to_string(), y.to_string())
    };
    Some((w.parse().ok()?, h.parse().ok()?, x.parse().ok()?, y.parse().ok()?))
}

/// interface language from the Windows display language (primary language id); None if the program has no such
/// translation (e.g. Russian Windows -> English). pt-PT also gets the Brazilian text, zh-TW the simplified one.
pub fn system_lang() -> Option<&'static str> {
    let id = unsafe { windows_sys::Win32::Globalization::GetUserDefaultUILanguage() } & 0x3ff;
    Some(match id {
        0x09 => "en",
        0x22 => "uk",
        0x04 => "zh",
        0x0c => "fr",
        0x0a => "es",
        0x10 => "it",
        0x16 => "pt",
        0x15 => "pl",
        0x07 => "de",
        0x01 => "ar",
        0x1e => "th",
        0x05 => "cs",
        0x1f => "tr",
        _ => return None,
    })
}

pub fn open_url(url: &str) {
    let (op, u) = (wide("open"), wide(url));
    unsafe {
        ShellExecuteW(std::ptr::null_mut(), op.as_ptr(), u.as_ptr(), std::ptr::null(), std::ptr::null(), 1);
    }
}
