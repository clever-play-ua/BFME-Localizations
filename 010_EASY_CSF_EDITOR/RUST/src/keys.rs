//! Ctrl+C / Ctrl+V / Ctrl+X / Ctrl+A / Ctrl+Z work on any keyboard layout.
//! iced 0.13 text fields look at the letter the layout produces, so with the Ukrainian layout Ctrl+C arrives as
//! Ctrl+«С» and nothing happens. This wrapper sits around the whole window and, while Ctrl is held, turns such a key
//! back into the Latin letter of the same physical key before any field sees it.
use iced::advanced::layout::{self, Layout};
use iced::advanced::renderer;
use iced::advanced::widget::{self, tree::Tree, Widget};
use iced::advanced::{overlay, Clipboard, Shell};
use iced::event::{self, Event};
use iced::keyboard::{self, key::Code, key::Physical, Key};
use iced::{mouse, Element, Length, Rectangle, Size, Vector};

pub struct LatinKeys<'a, Message, Theme, Renderer> {
    content: Element<'a, Message, Theme, Renderer>,
}

pub fn latin_keys<'a, Message, Theme, Renderer>(content: impl Into<Element<'a, Message, Theme, Renderer>>) -> LatinKeys<'a, Message, Theme, Renderer> {
    LatinKeys { content: content.into() }
}

pub fn latin_letter(code: Code) -> Option<char> {
    use Code::*;
    Some(match code {
        KeyA => 'a', KeyB => 'b', KeyC => 'c', KeyD => 'd', KeyE => 'e', KeyF => 'f', KeyG => 'g', KeyH => 'h', KeyI => 'i',
        KeyJ => 'j', KeyK => 'k', KeyL => 'l', KeyM => 'm', KeyN => 'n', KeyO => 'o', KeyP => 'p', KeyQ => 'q', KeyR => 'r',
        KeyS => 's', KeyT => 't', KeyU => 'u', KeyV => 'v', KeyW => 'w', KeyX => 'x', KeyY => 'y', KeyZ => 'z',
        _ => return None,
    })
}

/// the Latin letter of a Ctrl+key press on a non-Latin layout, else the event as it is
fn fix(event: Event) -> Event {
    if let Event::Keyboard(keyboard::Event::KeyPressed { key, modified_key, physical_key, location, modifiers, text }) = &event {
        if modifiers.command() && !modifiers.alt() {
            let latin = matches!(key.as_ref(), Key::Character(c) if c.chars().all(|ch| ch.is_ascii()));
            if let (false, Physical::Code(code)) = (latin, physical_key) {
                if let Some(ch) = latin_letter(*code) {
                    let k = Key::Character(ch.to_string().into());
                    let _ = (modified_key, text);
                    return Event::Keyboard(keyboard::Event::KeyPressed {
                        key: k.clone(),
                        modified_key: k,
                        physical_key: *physical_key,
                        location: *location,
                        modifiers: *modifiers,
                        text: None,
                    });
                }
            }
        }
    }
    event
}

impl<'a, Message, Theme, Renderer> Widget<Message, Theme, Renderer> for LatinKeys<'a, Message, Theme, Renderer>
where
    Renderer: iced::advanced::Renderer,
{
    fn tag(&self) -> widget::tree::Tag {
        self.content.as_widget().tag()
    }
    fn state(&self) -> widget::tree::State {
        self.content.as_widget().state()
    }
    fn children(&self) -> Vec<Tree> {
        self.content.as_widget().children()
    }
    fn diff(&self, tree: &mut Tree) {
        self.content.as_widget().diff(tree)
    }
    fn size(&self) -> Size<Length> {
        self.content.as_widget().size()
    }
    fn size_hint(&self) -> Size<Length> {
        self.content.as_widget().size_hint()
    }
    fn layout(&self, tree: &mut Tree, renderer: &Renderer, limits: &layout::Limits) -> layout::Node {
        self.content.as_widget().layout(tree, renderer, limits)
    }
    fn operate(&self, tree: &mut Tree, layout: Layout<'_>, renderer: &Renderer, operation: &mut dyn widget::Operation) {
        self.content.as_widget().operate(tree, layout, renderer, operation)
    }
    fn on_event(
        &mut self,
        tree: &mut Tree,
        event: Event,
        layout: Layout<'_>,
        cursor: mouse::Cursor,
        renderer: &Renderer,
        clipboard: &mut dyn Clipboard,
        shell: &mut Shell<'_, Message>,
        viewport: &Rectangle,
    ) -> event::Status {
        self.content.as_widget_mut().on_event(tree, fix(event), layout, cursor, renderer, clipboard, shell, viewport)
    }
    fn draw(
        &self,
        tree: &Tree,
        renderer: &mut Renderer,
        theme: &Theme,
        style: &renderer::Style,
        layout: Layout<'_>,
        cursor: mouse::Cursor,
        viewport: &Rectangle,
    ) {
        self.content.as_widget().draw(tree, renderer, theme, style, layout, cursor, viewport)
    }
    fn mouse_interaction(&self, tree: &Tree, layout: Layout<'_>, cursor: mouse::Cursor, viewport: &Rectangle, renderer: &Renderer) -> mouse::Interaction {
        self.content.as_widget().mouse_interaction(tree, layout, cursor, viewport, renderer)
    }
    fn overlay<'b>(
        &'b mut self,
        tree: &'b mut Tree,
        layout: Layout<'_>,
        renderer: &Renderer,
        translation: Vector,
    ) -> Option<overlay::Element<'b, Message, Theme, Renderer>> {
        self.content.as_widget_mut().overlay(tree, layout, renderer, translation)
    }
}

impl<'a, Message: 'a, Theme: 'a, Renderer: iced::advanced::Renderer + 'a> From<LatinKeys<'a, Message, Theme, Renderer>>
    for Element<'a, Message, Theme, Renderer>
{
    fn from(w: LatinKeys<'a, Message, Theme, Renderer>) -> Self {
        Element::new(w)
    }
}
