//! The window: own dark/light menu bar, label list (only the visible rows are built, so 30 000 labels stay fast),
//! text editor, status bar, dialogs drawn inside the window, About with the «Made in Ukraine» mark and the QR code.
use crate::{i18n, keys, App, Choice, LangItem, MenuKind, Modal, Msg, CHAT, ROW_H, VERSION};
use iced::advanced::text::Paragraph as _;
use iced::alignment::{Horizontal, Vertical};
use iced::font::Weight;
use iced::widget::text::{LineHeight, Shaping, Wrapping};
use iced::widget::{
    button, checkbox, column, container, horizontal_space, image, mouse_area, pick_list, responsive, row, scrollable, slider,
    stack, text, text_editor, text_input, vertical_slider, Column, Space, Text,
};
use iced::{mouse, Alignment, Background, Border, Color, Element, Font, Length, Pixels, Shadow, Size, Theme};
use std::num::NonZeroIsize;

pub const SEGOE: Font = Font::with_name("Segoe UI");
pub const MONO: Font = Font::with_name("Consolas");
pub const BOLD: Font = Font { weight: Weight::Bold, ..SEGOE };
const TOP_H: f32 = 34.0;
const MENU_BTN_H: f32 = 26.0;

#[derive(Clone, Copy)]
pub struct Pal {
    pub bg: Color,
    pub fg: Color,
    pub field: Color,
    pub sel: Color,
    pub selfg: Color,
    pub muted: Color,
    pub border: Color,
    pub btn: Color,
    pub btnhover: Color,
    pub status: Color,
    pub thumb: Color,
    pub thumbhover: Color,
    pub ok: Color,
    pub warn: Color,
}

fn hex(s: &str) -> Color {
    let v = u32::from_str_radix(&s[1..], 16).unwrap_or(0);
    Color::from_rgb8((v >> 16) as u8, (v >> 8) as u8, v as u8)
}

/// the same colours as the Python version
pub fn pal(dark: bool) -> Pal {
    if dark {
        Pal {
            bg: hex("#1f1f1f"), fg: hex("#e6e6e6"), field: hex("#2a2a2a"), sel: hex("#2f6fca"), selfg: hex("#ffffff"),
            muted: hex("#9a9a9a"), border: hex("#3c3c3c"), btn: hex("#333333"), btnhover: hex("#3f3f3f"),
            status: hex("#3c3c3c"), thumb: hex("#4d4d4d"), thumbhover: hex("#686868"), ok: hex("#3ccf5a"), warn: hex("#ffc400"),
        }
    } else {
        Pal {
            bg: hex("#f3f3f3"), fg: hex("#1b1b1b"), field: hex("#ffffff"), sel: hex("#0a64d8"), selfg: hex("#ffffff"),
            muted: hex("#666666"), border: hex("#c8c8c8"), btn: hex("#e6e6e6"), btnhover: hex("#dadada"),
            status: hex("#e4e4e4"), thumb: hex("#c2c2c2"), thumbhover: hex("#a6a6a6"), ok: hex("#1f9d3a"), warn: hex("#e0a800"),
        }
    }
}

pub fn make_theme(dark: bool) -> Theme {
    let p = pal(dark);
    Theme::custom(
        if dark { "dark" } else { "light" }.into(),
        iced::theme::Palette { background: p.bg, text: p.fg, primary: p.sel, success: p.ok, danger: hex("#d9534f") },
    )
}

// ---------- images ----------
pub struct Images {
    pub icon: image::Handle,
    pub qr: image::Handle,
    pub qr_size: f32,
}

fn png(bytes: &[u8]) -> (image::Handle, u32) {
    let im = ::image::load_from_memory_with_format(bytes, ::image::ImageFormat::Png).expect("png").to_rgba8();
    let (w, h) = im.dimensions();
    (image::Handle::from_rgba(w, h, im.into_raw()), w)
}

impl Images {
    /// 150 % screens get the bigger pictures shown at the same size (sharp instead of stretched)
    pub fn load(k: f32) -> Self {
        let big = k >= 1.4;
        let (icon, _) = png(if big { include_bytes!("../../ASSETS/icon_96.png") } else { include_bytes!("../../ASSETS/icon_64.png") });
        let (qr, w) = png(if big { include_bytes!("../../ASSETS/qr_big.png") } else { include_bytes!("../../ASSETS/qr.png") });
        let qr_size = if big { w as f32 * 6.0 / 9.0 } else { w as f32 };
        Images { icon, qr, qr_size }
    }
}

/// the main window as the owner of the file dialogs (they stay on top of it)
pub struct Parent(pub isize);

impl raw_window_handle::HasWindowHandle for Parent {
    fn window_handle(&self) -> Result<raw_window_handle::WindowHandle<'_>, raw_window_handle::HandleError> {
        let h = NonZeroIsize::new(self.0).ok_or(raw_window_handle::HandleError::Unavailable)?;
        let raw = raw_window_handle::RawWindowHandle::Win32(raw_window_handle::Win32WindowHandle::new(h));
        Ok(unsafe { raw_window_handle::WindowHandle::borrow_raw(raw) })
    }
}
impl raw_window_handle::HasDisplayHandle for Parent {
    fn display_handle(&self) -> Result<raw_window_handle::DisplayHandle<'_>, raw_window_handle::HandleError> {
        Ok(raw_window_handle::DisplayHandle::windows())
    }
}

// ---------- helpers ----------
/// text with full shaping: Cyrillic, Arabic (right to left), Thai, Chinese...
pub fn tx<'a>(s: impl text::IntoFragment<'a>) -> Text<'a> {
    text(s).shaping(Shaping::Advanced)
}

/// width of a line of text in logical pixels
pub fn measure(s: &str, size: f32, font: Font) -> f32 {
    let p = iced::advanced::graphics::text::Paragraph::with_text(iced::advanced::Text {
        content: s,
        bounds: Size::INFINITY,
        size: Pixels(size),
        line_height: LineHeight::default(),
        font,
        horizontal_alignment: Horizontal::Left,
        vertical_alignment: Vertical::Top,
        shaping: Shaping::Advanced,
        wrapping: Wrapping::None,
    });
    p.min_width()
}

fn border(c: Color, w: f32, r: f32) -> Border {
    Border { color: c, width: w, radius: r.into() }
}

fn btn<'a>(p: Pal, label: impl Into<Element<'a, Msg>>, on: Option<Msg>) -> button::Button<'a, Msg> {
    button(label).padding([4, 10]).on_press_maybe(on).style(move |_, s| button::Style {
        background: Some(Background::Color(match s {
            button::Status::Hovered => p.btnhover,
            button::Status::Pressed => p.border,
            _ => p.btn,
        })),
        text_color: if s == button::Status::Disabled { p.muted } else { p.fg },
        border: border(p.border, 1.0, 3.0),
        shadow: Shadow::default(),
    })
}

fn flat_btn<'a>(p: Pal, label: impl Into<Element<'a, Msg>>, on: Option<Msg>, open: bool) -> button::Button<'a, Msg> {
    button(label).on_press_maybe(on).style(move |_, s| button::Style {
        background: Some(Background::Color(if open || matches!(s, button::Status::Hovered | button::Status::Pressed) {
            p.btnhover
        } else {
            Color::TRANSPARENT
        })),
        text_color: p.fg,
        border: border(Color::TRANSPARENT, 0.0, 3.0),
        shadow: Shadow::default(),
    })
}

fn input_style(p: Pal) -> impl Fn(&Theme, text_input::Status) -> text_input::Style {
    move |_, s| text_input::Style {
        background: Background::Color(p.field),
        border: border(if s == text_input::Status::Focused { p.sel } else { p.border }, 1.0, 2.0),
        icon: p.fg,
        placeholder: p.muted,
        value: p.fg,
        selection: Color { a: 0.45, ..p.sel },
    }
}

fn scroll_style(p: Pal) -> impl Fn(&Theme, scrollable::Status) -> scrollable::Style {
    move |_, s| {
        let thumb = if matches!(s, scrollable::Status::Active) { p.thumb } else { p.thumbhover };
        let rail = scrollable::Rail {
            background: Some(Background::Color(p.field)),
            border: border(Color::TRANSPARENT, 0.0, 0.0),
            scroller: scrollable::Scroller { color: thumb, border: border(Color::TRANSPARENT, 0.0, 4.0) },
        };
        scrollable::Style { container: container::Style::default(), vertical_rail: rail, horizontal_rail: rail, gap: None }
    }
}

fn panel(c: Color, b: Color, w: f32) -> impl Fn(&Theme) -> container::Style {
    move |_| container::Style { background: Some(Background::Color(c)), border: border(b, w, 0.0), ..Default::default() }
}

// ---------- the window ----------
pub fn view(app: &App) -> Element<'_, Msg> {
    let p = pal(app.dark);
    let live = app.modal.is_none() && app.menu.is_none();
    let main = column![top_bar(app, p, live), body(app, p, live), status_bar(app, p)];
    let root = container(main).width(Length::Fill).height(Length::Fill).style(move |_| container::Style {
        background: Some(Background::Color(p.bg)),
        text_color: Some(p.fg),
        ..Default::default()
    });
    let mut layers: Vec<Element<Msg>> = vec![root.into()];
    if let Some(m) = app.menu {
        layers.push(menu_layer(app, p, m));
    }
    if let Some(m) = &app.modal {
        layers.push(modal_layer(app, p, m));
    }
    keys::latin_keys(stack(layers).width(Length::Fill).height(Length::Fill)).into()
}

fn menu_titles(app: &App) -> Vec<(MenuKind, String, f32)> {
    [(MenuKind::File, "file"), (MenuKind::Edit, "edit"), (MenuKind::View, "view")]
        .into_iter()
        .map(|(k, key)| {
            let s = app.t(key);
            let w = (measure(&s, 14.0, crate::ui::SEGOE) + 20.0).ceil();
            (k, s, w)
        })
        .collect()
}

fn top_bar(app: &App, p: Pal, live: bool) -> Element<'_, Msg> {
    let mut r = row![].spacing(0).align_y(Alignment::Center);
    for (k, label, w) in menu_titles(app) {
        let b = flat_btn(p, tx(label).align_x(Horizontal::Center).width(Length::Fill), Some(Msg::Menu(Some(k))), app.menu == Some(k))
            .width(w)
            .height(MENU_BTN_H)
            .padding([3, 4]);
        r = r.push(b);
    }
    let about = app.t("about");
    let aw = (measure(&about, 14.0, SEGOE) + 20.0).ceil();
    r = r.push(
        flat_btn(p, tx(about).align_x(Horizontal::Center).width(Length::Fill), live.then_some(Msg::About), false)
            .width(aw)
            .height(MENU_BTN_H)
            .padding([3, 4]),
    );
    let items: Vec<LangItem> =
        i18n::data().languages.iter().map(|(c, n)| LangItem { code: c.clone(), name: n.clone() }).collect();
    let selected = items.iter().find(|i| i.code == app.lang).cloned();
    let langs = pick_list(items, selected, Msg::Lang)
        .text_shaping(Shaping::Advanced)
        .width(230)
        .padding([3, 8])
        .style(move |_, s| pick_list::Style {
            text_color: p.fg,
            placeholder_color: p.muted,
            handle_color: p.fg,
            background: Background::Color(if s == pick_list::Status::Hovered { p.btnhover } else { p.field }),
            border: border(p.border, 1.0, 3.0),
        })
        .menu_style(move |_| iced::overlay::menu::Style {
            background: Background::Color(p.field),
            border: border(p.border, 1.0, 0.0),
            text_color: p.fg,
            selected_text_color: p.selfg,
            selected_background: Background::Color(p.sel),
        });
    let theme_btn = btn(p, tx(app.t(if app.dark { "theme_light" } else { "theme_dark" })), Some(Msg::ToggleTheme)).padding([3, 10]);
    r = r.push(horizontal_space()).push(tx("LANGUAGE:")).push(Space::with_width(6)).push(langs).push(Space::with_width(6)).push(theme_btn);
    container(r).padding([0, 6]).height(TOP_H).align_y(Vertical::Center).into()
}

fn body(app: &App, p: Pal, live: bool) -> Element<'_, Msg> {
    // left: search, list, add / delete
    let search = text_input("", &app.query).id(crate::search_id()).on_input_maybe(live.then_some(Msg::Query)).padding([4, 6]).style(input_style(p));
    let also = checkbox(app.t("also_text"), app.in_text)
        .on_toggle_maybe(live.then_some(Msg::InText))
        .text_shaping(Shaping::Advanced)
        .size(15)
        .spacing(6)
        .style(move |_, s| {
            let checked = matches!(s, checkbox::Status::Active { is_checked: true } | checkbox::Status::Hovered { is_checked: true } | checkbox::Status::Disabled { is_checked: true });
            checkbox::Style {
                background: Background::Color(if checked { p.sel } else { p.field }),
                icon_color: p.selfg,
                border: border(if checked { p.sel } else { p.border }, 1.0, 2.0),
                text_color: Some(p.fg),
            }
        });
    let list = label_list(app, p, live);
    let buttons = row![
        btn(p, tx(app.t("add_btn")).align_x(Horizontal::Center).width(Length::Fill), live.then_some(Msg::NewLabel)).width(Length::Fill),
        btn(p, tx(app.t("del_btn")).align_x(Horizontal::Center).width(Length::Fill), live.then_some(Msg::DeleteLabel)).width(Length::Fill),
    ]
    .spacing(6);
    let left = column![tx(app.t("search_label")), search, Space::with_height(3), also, Space::with_height(4), list, Space::with_height(6), buttons]
        .spacing(2);
    let left = container(left).padding(6).width(app.list_w).height(Length::Fill);

    // the border between list and text can be dragged (the width is remembered)
    let divider = mouse_area(container(Space::new(7, Length::Fill)).style(panel(p.border, p.border, 0.0)))
        .on_press(Msg::SplitStart)
        .interaction(mouse::Interaction::ResizingHorizontally);

    // right: label name, text
    let has = app.csf.is_some() && app.cur.is_some();
    let copy_n = btn(p, tx(app.t("copy")), (live && has).then_some(Msg::CopyName)).padding([2, 10]);
    let copy_t = btn(p, tx(app.t("copy")), (live && has).then_some(Msg::CopyText)).padding([2, 10]);
    let name = text_input("", &app.name)
        .font(MONO)
        .size(15)
        .padding([4, 6])
        .on_input_maybe((live && has).then_some(Msg::Name))
        .on_submit(Msg::Rename)
        .style(input_style(p));
    let mut editor = text_editor(&app.editor)
        .height(Length::Fill)
        .font(SEGOE)
        .size(16)
        .padding([6, 8])
        .wrapping(Wrapping::WordOrGlyph)
        .key_binding(|kp| {
            use iced::keyboard::Key;
            use text_editor::Binding;
            if kp.status == text_editor::Status::Focused && kp.modifiers.command() {
                if let Key::Character(c) = kp.key.as_ref() {
                    match c {
                        "z" | "Z" if kp.modifiers.shift() => return Some(Binding::Custom(Msg::Redo)),
                        "z" | "Z" => return Some(Binding::Custom(Msg::Undo)),
                        "y" | "Y" => return Some(Binding::Custom(Msg::Redo)),
                        _ => {}
                    }
                }
            }
            Binding::from_key_press(kp)
        })
        .style(move |_, s| text_editor::Style {
            background: Background::Color(p.field),
            border: border(if matches!(s, text_editor::Status::Focused) { p.sel } else { p.border }, 1.0, 2.0),
            icon: p.fg,
            placeholder: p.muted,
            value: p.fg,
            selection: Color { a: 0.45, ..p.sel },
        });
    if live && has {
        editor = editor.on_action(Msg::Edit);
    }
    let right = column![
        row![tx(app.t("label")), horizontal_space(), copy_n].align_y(Alignment::End),
        Space::with_height(3),
        name,
        Space::with_height(8),
        row![tx(app.t("text")), horizontal_space(), copy_t].align_y(Alignment::End),
        Space::with_height(3),
        editor,
        Space::with_height(4),
        tx(&app.extra).color(p.muted).size(13),
    ];
    let right = container(right).padding(6).width(Length::Fill).height(Length::Fill);
    row![left, divider, right].height(Length::Fill).into()
}

/// only the rows that can be seen are built (30 000 labels stay fast); the height is measured while drawing.
/// Own scroll bar with a thumb that can always be grabbed (a native one would be 1 px tall for such a list).
fn label_list(app: &App, p: Pal, live: bool) -> Element<'_, Msg> {
    let rows_view = responsive(move |size| {
        let rows = ((size.height / ROW_H).floor() as usize).max(1);
        app.rows.set(rows);
        let n = app.shown.len();
        let max = n.saturating_sub(rows);
        let first = app.top.min(max);
        let last = (first + rows + 1).min(n);
        let mut col = Column::new().width(Length::Fill);
        if let Some(c) = &app.csf {
            for &i in &app.shown[first..last] {
                let selected = app.cur == Some(i);
                let name = &c.labels[i].name;
                let b = button(text(name.as_str()).font(MONO).size(13).wrapping(Wrapping::None))
                    .width(Length::Fill)
                    .height(ROW_H)
                    .padding([1, 6])
                    .clip(true)
                    .on_press_maybe(live.then_some(Msg::Select(i)))
                    .style(move |_, s| button::Style {
                        background: Some(Background::Color(if selected {
                            p.sel
                        } else if s == button::Status::Hovered {
                            p.btnhover
                        } else {
                            p.field
                        })),
                        text_color: if selected { p.selfg } else { p.fg },
                        border: Border::default(),
                        shadow: Shadow::default(),
                    });
                col = col.push(b);
            }
        }
        let list = container(col).width(Length::Fill).height(Length::Fill).clip(true);
        let bar: Element<Msg> = if max > 0 {
            vertical_slider(0.0..=max as f32, (max - first) as f32, Msg::ScrollTo)
                .step(1.0)
                .width(10)
                .height(Length::Fill)
                .style(move |_, s| slider::Style {
                    rail: slider::Rail {
                        backgrounds: (Background::Color(p.field), Background::Color(p.field)),
                        width: 10.0,
                        border: border(Color::TRANSPARENT, 0.0, 0.0),
                    },
                    handle: slider::Handle {
                        shape: slider::HandleShape::Rectangle { width: 40, border_radius: 4.0.into() },
                        background: Background::Color(if s == slider::Status::Active { p.thumb } else { p.thumbhover }),
                        border_width: 0.0,
                        border_color: Color::TRANSPARENT,
                    },
                })
                .into()
        } else {
            Space::with_width(10).into()
        };
        row![list, bar].into()
    });
    let area = mouse_area(rows_view).on_scroll(Msg::Wheel);
    container(area).padding(1).height(Length::Fill).style(panel(p.field, p.border, 1.0)).into()
}

fn status_bar(app: &App, p: Pal) -> Element<'_, Msg> {
    let rtl = app.rtl();
    let info;
    let mut state = String::new();
    let mut dot: Option<Color> = None;
    if let Some((f, _)) = &app.flash {
        info = f.clone();
    } else if let Some(c) = &app.csf {
        let lang = crate::csf::language_name(c.language);
        info = format!(
            "{}: {}  ·  {}: {}  ·  {}: {}  ·  ",
            app.t("labels"),
            c.labels.len(),
            app.t("shown"),
            app.shown.len(),
            app.t("lang_csf"),
            lang
        );
    } else {
        info = app.t("open_hint");
    }
    if app.csf.is_some() {
        state = if app.restored && app.dirty {
            app.t("restored")
        } else if app.dirty {
            app.t("unsaved")
        } else {
            app.t("saved")
        };
        dot = Some(if app.dirty {
            // unsaved: the yellow dot slowly fades in and out (one calm breath every 2.4 s)
            let t = app.started.elapsed().as_secs_f32();
            let k = 0.65 * (1.0 - (t * 2.0 * std::f32::consts::PI / 2.4).cos()) / 2.0;
            let mix = |a: f32, b: f32| a + (b - a) * k;
            Color::from_rgb(mix(p.warn.r, p.status.r), mix(p.warn.g, p.status.g), mix(p.warn.b, p.status.b))
        } else {
            p.ok
        });
    }
    let info_t = tx(info).size(13);
    let dot_t = tx(if dot.is_some() { "●" } else { "" }).size(15).color(dot.unwrap_or(p.status));
    let state_t = tx(state).size(13);
    let r = if rtl {
        row![horizontal_space(), state_t, Space::with_width(4), dot_t, info_t]
    } else {
        row![info_t, dot_t, Space::with_width(4), state_t, horizontal_space()]
    };
    container(r.align_y(Alignment::Center)).padding([3, 8]).width(Length::Fill).style(panel(p.status, p.status, 0.0)).into()
}

// ---------- menus ----------
fn menu_layer<'a>(app: &'a App, p: Pal, m: MenuKind) -> Element<'a, Msg> {
    let titles = menu_titles(app);
    let mut x = 6.0;
    for (k, _, w) in &titles {
        if *k == m {
            break;
        }
        x += w;
    }
    let rtl = app.rtl();
    let entries: Vec<Option<(String, &'static str, Msg, bool)>> = match m {
        MenuKind::File => vec![
            Some((app.t("open"), "Ctrl+O", Msg::Open, false)),
            Some((app.t("save"), "Ctrl+S", Msg::Save, false)),
            Some((app.t("save_as"), "Ctrl+Shift+S", Msg::SaveAs, false)),
            None,
            Some((app.t("revert"), "", Msg::Revert, false)),
            None,
            Some((app.t("exit"), "", Msg::Exit, false)),
        ],
        MenuKind::Edit => vec![
            Some((app.t("find"), "Ctrl+F", Msg::Find, false)),
            Some((app.t("new_label"), "Ctrl+N", Msg::NewLabel, false)),
            Some((app.t("delete_label"), "Del", Msg::DeleteLabel, false)),
        ],
        MenuKind::View => vec![Some((app.t("dark"), "", Msg::ToggleTheme, app.dark))],
    };
    // as wide as the longest item (French and German items are long), so nothing wraps
    let width = entries
        .iter()
        .flatten()
        .map(|(l, k, _, _)| measure(l, 14.0, SEGOE) + measure(k, 12.0, SEGOE) + 18.0 + 24.0 + 26.0)
        .fold(220.0_f32, f32::max)
        .ceil();
    let items: Vec<Element<Msg>> = entries
        .into_iter()
        .map(|e| -> Element<'a, Msg> {
            let Some((label, keys, msg, checked)) = e else {
                // a thin line between groups
                return container(container(Space::new(Length::Fill, 1)).style(panel(p.border, p.border, 0.0)))
                    .padding([4, 8])
                    .into();
            };
            let mark = text(if checked { "✓" } else { "" }).width(18).size(13);
            let label = tx(label).width(Length::Fill).align_x(if rtl { Horizontal::Right } else { Horizontal::Left });
            let keys = text(keys).color(p.muted).size(12);
            // Arabic: the whole row is mirrored (shortcut on the left, text on the right)
            let r = if rtl {
                row![keys, Space::with_width(24), label, mark]
            } else {
                row![mark, label, Space::with_width(24), keys]
            };
            button(r.align_y(Alignment::Center))
                .width(Length::Fill)
                .padding([5, 10])
                .on_press(Msg::MenuPick(Box::new(msg)))
                .style(move |_, s| {
                    let hot = matches!(s, button::Status::Hovered | button::Status::Pressed);
                    button::Style {
                        background: Some(Background::Color(if hot { p.sel } else { p.field })),
                        text_color: if hot { p.selfg } else { p.fg },
                        border: Border::default(),
                        shadow: Shadow::default(),
                    }
                })
                .into()
        })
        .collect();
    let drop = container(Column::with_children(items).width(Length::Fill))
        .width(width)
        .padding(3)
        .style(move |_| container::Style {
            background: Some(Background::Color(p.field)),
            border: border(p.border, 1.0, 3.0),
            shadow: Shadow::default(), // a blurred shadow is drawn wrongly by the software renderer
            ..Default::default()
        });
    let catcher = mouse_area(Space::new(Length::Fill, Length::Fill)).on_press(Msg::Menu(None));
    let placed = column![Space::with_height((TOP_H + MENU_BTN_H) / 2.0), row![Space::with_width(x), drop]];
    stack![catcher, placed].into()
}

// ---------- dialogs ----------
fn modal_layer<'a>(app: &'a App, p: Pal, m: &'a Modal) -> Element<'a, Msg> {
    let rtl = app.rtl();
    let side = if rtl { Horizontal::Right } else { Horizontal::Left };
    let para = |s: String| tx(s).width(Length::Fill).align_x(side);
    let title = |s: String| tx(s).font(BOLD).size(16).width(Length::Fill).align_x(side);
    let (content, width): (Element<Msg>, f32) = match m {
        Modal::Info { title: t, body } => (
            column![title(t.clone()), para(body.clone()), row![horizontal_space(), btn(p, tx(app.t("ok")), Some(Msg::ModalClose))]]
                .spacing(14)
                .into(),
            460.0,
        ),
        Modal::Unsaved { question, .. } => {
            let path = app.path.as_ref().map(|p| p.to_string_lossy().into_owned()).unwrap_or("—".into());
            let msg = app.tf("unsaved_msg", &[("path", &path)]);
            let text_col = column![tx(msg).font(BOLD).size(15).width(Length::Fill).align_x(side), para(app.t(question))].spacing(8);
            let warn = tx("⚠").size(34).color(hex("#e0a000"));
            let head = if rtl { row![text_col, warn].spacing(14) } else { row![warn, text_col].spacing(14) };
            let buttons = if *question == "unsaved_revert" {
                row![btn(p, tx(app.t("btn_revert")), Some(Msg::Choice(Choice::Discard))), horizontal_space(), btn(p, tx(app.t("btn_cancel")), Some(Msg::ModalClose))]
            } else {
                row![
                    btn(p, tx(app.t("btn_save")), Some(Msg::Choice(Choice::Save))),
                    btn(p, tx(app.t("btn_discard")), Some(Msg::Choice(Choice::Discard))),
                    horizontal_space(),
                    btn(p, tx(app.t("btn_cancel")), Some(Msg::ModalClose))
                ]
                .spacing(6)
            };
            (column![title(app.t("unsaved_title")), head, buttons].spacing(16).into(), 580.0)
        }
        Modal::NewLabel { input, error } => {
            let field = text_input("", input).id(crate::modal_input_id()).on_input(Msg::ModalInput).on_submit(Msg::ModalOk).font(MONO).padding([5, 6]).style(input_style(p));
            let mut c = column![title(app.t("new_title")), para(app.t("new_prompt")), field].spacing(10);
            if let Some(e) = error {
                c = c.push(para(e.clone()).color(hex("#e05050")));
            }
            c = c.push(row![btn(p, tx(app.t("add")), Some(Msg::ModalOk)), horizontal_space(), btn(p, tx(app.t("btn_cancel")), Some(Msg::ModalClose))]);
            (c.into(), 480.0)
        }
        Modal::Delete { name, input } => {
            let ok = input.trim() == "DELETE";
            let field = text_input("DELETE", input).id(crate::modal_input_id()).on_input(Msg::ModalInput).on_submit(Msg::ModalOk).font(MONO).padding([5, 6]).style(input_style(p));
            (
                column![
                    title(app.t("del_title")),
                    para(app.tf("del_prompt", &[("n", name)])),
                    field,
                    row![btn(p, tx(app.t("delete")), ok.then_some(Msg::ModalOk)), horizontal_space(), btn(p, tx(app.t("btn_cancel")), Some(Msg::ModalClose))]
                ]
                .spacing(10)
                .into(),
                420.0,
            )
        }
        Modal::Restore { ses, .. } => {
            let sp = ses.path.clone().unwrap_or("?".into());
            (
                column![
                    title(app.t("restore_title")),
                    para(app.tf("restore_msg", &[("path", &sp)])),
                    row![btn(p, tx(app.t("yes")), Some(Msg::Choice(Choice::Yes))), btn(p, tx(app.t("no")), Some(Msg::Choice(Choice::No))), horizontal_space()].spacing(6)
                ]
                .spacing(14)
                .into(),
                520.0,
            )
        }
        Modal::About => (about(app, p), 500.0),
    };
    let card = container(scrollable(container(content).padding(20)).direction(scrollable::Direction::Vertical(scrollable::Scrollbar::new().width(6).scroller_width(6))).style(scroll_style(p)))
        .width(width)
        .max_height((app.win_size.height - 40.0).max(200.0))
        .style(move |_| container::Style {
            background: Some(Background::Color(p.bg)),
            text_color: Some(p.fg),
            border: border(p.border, 1.0, 6.0),
            shadow: Shadow::default(),
        });
    let shade = mouse_area(container(Space::new(Length::Fill, Length::Fill)).style(move |_| container::Style {
        background: Some(Background::Color(Color { a: 0.45, ..Color::BLACK })),
        ..Default::default()
    }))
    .on_press(Msg::Noop);
    stack![shade, container(card).center(Length::Fill)].into()
}

/// the «Made in Ukraine» mark: 3 blue + 3 yellow bars, the text below in the interface language. Proportions of the
/// original (units of a 1590 wide mark): bars 650 high, capitals 166 high starting 107 below the bars, 243 from line
/// to line; a line too long for the width gets a smaller font
fn made_in_ukraine<'a>(app: &App, p: Pal) -> Element<'a, Msg> {
    let w = 210.0_f32;
    let u = w / 1590.0;
    let blue = hex("#0360b5");
    let yellow = hex("#fbd605");
    let bars = [(0.0, 239.0, blue), (318.0, 438.0, blue), (516.0, 756.0, blue), (834.0, 1074.0, yellow), (1153.0, 1273.0, yellow), (1351.0, 1591.0, yellow)];
    let bh = (650.0 * u).round();
    let mut r = row![];
    let mut x = 0.0;
    for (x0, x1, c) in bars {
        let (a, b) = ((x0 * u).round(), (x1 * u).round());
        r = r.push(Space::with_width(a - x));
        r = r.push(container(Space::new(b - a, bh)).style(panel(c, c, 0.0)));
        x = b;
    }
    let made = app.t("made_in");
    let lines: Vec<&str> = made.split('\n').collect();
    let base = (166.0 * u / 0.70).round();
    let mut size = base;
    while size > 6.0 && lines.iter().map(|l| measure(l, size, SEGOE)).fold(0.0, f32::max) > w {
        size -= 1.0;
    }
    let pitch = (243.0 * u * size / base).max(size * 1.15);
    // Segoe UI: the line box is centred on ascent+descent (1.33 em), capitals are 0.70 em above the baseline
    let cap_top = pitch / 2.0 - 0.665 * size + 1.079 * size - 0.70 * size;
    let gap = (107.0 * u * size / base - cap_top).max(0.0);
    let txt = text(made.clone()).shaping(Shaping::Advanced).size(size).line_height(LineHeight::Absolute(Pixels(pitch))).color(p.fg).width(w).align_x(Horizontal::Center);
    column![r, Space::with_height(gap), txt].width(w).into()
}

fn about<'a>(app: &'a App, p: Pal) -> Element<'a, Msg> {
    let rtl = app.rtl();
    let side = if rtl { Horizontal::Right } else { Horizontal::Left };
    let link = Color::from_rgb8(0x2f, 0x8f, 0xff);
    let head_text = column![tx(app.t("about_name")).font(BOLD).size(24), tx(app.tf("version", &[("v", VERSION)])).color(p.muted)].spacing(2);
    let icon = image(app.images.icon.clone()).width(64).height(64);
    let head = if rtl { row![horizontal_space(), head_text, icon].spacing(14) } else { row![icon, head_text].spacing(14) };
    let qr = button(image(app.images.qr.clone()).width(app.images.qr_size).height(app.images.qr_size).filter_method(image::FilterMethod::Nearest))
        .padding(0)
        .on_press(Msg::OpenUrl)
        .style(|_, _| button::Style::default());
    let url = button(text(CHAT).color(link))
        .padding(0)
        .on_press(Msg::OpenUrl)
        .style(|_, _| button::Style::default());
    let url_row = if rtl { row![horizontal_space(), url] } else { row![url, horizontal_space()] };
    column![
        container(made_in_ukraine(app, p)).center_x(Length::Fill),
        Space::with_height(18),
        head,
        Space::with_height(14),
        tx(app.t("about_text")).width(Length::Fill).align_x(side),
        Space::with_height(8),
        tx(app.t("about_dev")).font(BOLD).width(Length::Fill).align_x(side),
        Space::with_height(10),
        tx(app.t("about_chat")).width(Length::Fill).align_x(side),
        Space::with_height(2),
        url_row,
        Space::with_height(12),
        container(qr).center_x(Length::Fill),
        Space::with_height(14),
        container(btn(p, tx(app.t("close")), Some(Msg::ModalClose))).center_x(Length::Fill),
    ]
    .into()
}
