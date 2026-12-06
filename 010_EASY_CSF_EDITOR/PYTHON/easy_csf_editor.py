"""Easy CSF Editor - open an EA .csf string table, find a label, edit its text, save.
Text is shown as real Unicode (Cyrillic, Arabic, Chinese... all readable), not in a one-byte code page.

0.4: dark mode, interface language (13 languages, see i18n.py), Sublime-style hot exit (unsaved work is kept on close
and restored at the next start, also after a crash or a power cut), full file path in the title, app icon, About window
with a QR code, Copy buttons, resizable label list.
Closing never asks: unsaved work is simply kept for next time. The «Not saved» window only appears when work could
really be lost: opening another file, or File > Discard unsaved changes.

Where things are kept (like Sublime Text's %APPDATA%\\Sublime Text\\Local\\Session.sublime_session):
  %APPDATA%\\EasyCSFEditor\\settings.json   theme, language, window size
  %APPDATA%\\EasyCSFEditor\\session.json    last file, selected label, search, whether there is unsaved work
  %APPDATA%\\EasyCSFEditor\\recovery.csf    the unsaved state of that file, written (and flushed to disk) 1.5 s after
                                           every change and on close, so a power cut loses at most a couple of seconds

Keys: Ctrl+O open, Ctrl+S save, Ctrl+Shift+S save as, Ctrl+F search, Ctrl+N new label, Delete (in the list) delete label.
A .csf path given on the command line (or dropped on the .exe) is opened at start."""
import base64, ctypes, json, math, os, sys, time, tkinter as tk, webbrowser
from tkinter import filedialog, font, messagebox, ttk

from csf import LANGUAGES, CsfError, CsfFile, Label
import assets
from i18n import LANG_NAMES, T

VERSION = '0.4'
APP = f'Easy CSF Editor {VERSION}'
DATA = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'EasyCSFEditor')
SETTINGS, SESSION, RECOVERY = (os.path.join(DATA, n) for n in ('settings.json', 'session.json', 'recovery.csf'))
RTL_LANGS, RLE, PDF = {'ar'}, '\u202b', '\u202c'  # right-to-left embedding / its end (both invisible)
SNAPSHOT_MS = 1500  # recovery copy this long after the last change

THEMES = {
 'light': {'bg': '#f3f3f3', 'fg': '#1b1b1b', 'field': '#ffffff', 'sel': '#0a64d8', 'selfg': '#ffffff', 'muted': '#666666',
           'border': '#c8c8c8', 'btn': '#e6e6e6', 'btnhover': '#dadada', 'cursor': '#000000', 'status': '#e4e4e4',
           'thumb': '#c2c2c2', 'thumbhover': '#a6a6a6', 'ok': '#1f9d3a', 'warn': '#e0a800'},
 'dark': {'bg': '#1f1f1f', 'fg': '#e6e6e6', 'field': '#2a2a2a', 'sel': '#2f6fca', 'selfg': '#ffffff', 'muted': '#9a9a9a',
          'border': '#3c3c3c', 'btn': '#333333', 'btnhover': '#3f3f3f', 'cursor': '#ffffff', 'status': '#3c3c3c',
          'thumb': '#4d4d4d', 'thumbhover': '#686868', 'ok': '#3ccf5a', 'warn': '#ffc400'},
}


def system_lang():
    """interface language from the Windows display language; English if the program has no such translation
    (e.g. Russian Windows -> English). pt_PT also gets the Brazilian translation, zh_TW the simplified one."""
    try:
        import locale
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), '')
    except Exception:
        name = ''
    code = name.split('_')[0].lower()
    return code if code in T else 'en'


def read_json(p, default):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_json(p, data):
    os.makedirs(DATA, exist_ok=True)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def file_stamp(p):
    try:
        st = os.stat(p); return [st.st_size, int(st.st_mtime)]
    except OSError:
        return None


class Editor(tk.Tk):
    def __init__(self, path=None):
        try:  # sharp text and icons on 125 % / 150 % screens (otherwise Windows stretches a 100 % picture = blurry)
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        super().__init__()
        self.k = max(1.0, self.winfo_fpixels('1i') / 96.0)  # screen scale: 1.0, 1.25, 1.5...
        try:  # own taskbar icon instead of Python's
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('CleverPlayUA.EasyCSFEditor')
        except Exception:
            pass
        self.settings = read_json(SETTINGS, {})
        if self.settings.get('scale') != self.k:  # sizes saved for another screen scale: start with the defaults
            for key in ('geometry', 'list_width'):
                self.settings.pop(key, None)
        # language: the one the user picked (kept in settings.json), else the Windows language, else English
        self.lang_user = self.settings.get('lang') if self.settings.get('lang') in T else None
        self.lang = self.lang_user or system_lang()
        self.theme = self.settings.get('theme', 'light') if self.settings.get('theme') in THEMES else 'light'
        self.csf, self.path, self.dirty, self.restored = None, None, False, False
        self.shown, self.cur, self.loading = [], None, False
        self.loaded = None  # index of the label whose text is in the text box (commit writes ONLY there)
        self.rev = self.snap_rev = 0  # change counter / counter at the last recovery snapshot
        self.snap_job, self.closing = None, False
        big = self.k >= 1.4
        self.icon_img = tk.PhotoImage(data=assets.ICON_PNG_BIG if big else assets.ICON_PNG)
        self.qr_data = assets.QR_PNG_BIG if big else assets.QR_PNG
        self.icon_set = [tk.PhotoImage(data=d) for d in assets.ICONS]  # 16..64 px, each drawn for its size
        self.iconphoto(True, *reversed(self.icon_set))
        self.set_ico()
        w, h = self.px(1150), self.px(720)
        x, y = max((self.winfo_screenwidth() - w) // 2, 0), max((self.winfo_screenheight() - h) // 2 - 30, 0)
        self.geometry(self.settings.get('geometry') or f'{w}x{h}+{x}+{y}')
        self.minsize(self.px(760), self.px(420))
        font.nametofont('TkDefaultFont').configure(size=10)
        self.txt_font = font.Font(family='Segoe UI', size=12)  # Windows falls back per character for Arabic / CJK
        self.style = ttk.Style(self)
        self.q, self.in_text, self.name = tk.StringVar(), tk.BooleanVar(value=False), tk.StringVar()
        self.q.trace_add('write', lambda *_: self.refilter())
        self.build_ui()
        self.protocol('WM_DELETE_WINDOW', self.quit_app)
        self.after(60, lambda: self.start(path))

    def px(self, n):
        return int(round(n * self.k))

    def set_ico(self):
        """write the real multi-size .ico next to the settings (win_icon hands it to Windows)"""
        self.ico = None
        try:
            data = base64.b64decode(assets.ICO_B64)
            ico = os.path.join(DATA, 'icon.ico')
            if not os.path.exists(ico) or open(ico, 'rb').read() != data:
                os.makedirs(DATA, exist_ok=True)
                with open(ico, 'wb') as f:
                    f.write(data)
            self.ico = ico
        except OSError:
            pass
        self.after(20, lambda: self.win_icon(self))

    def win_icon(self, win):
        """Set the title-bar and taskbar icons straight through Windows: it picks the exact size for the screen scale
        from the .ico (24 / 48 px at 150 %). Tk itself always hands over the 16 px picture and Windows stretches it."""
        if not self.ico:
            return
        try:
            u = ctypes.windll.user32
            u.LoadImageW.restype = ctypes.c_void_p
            u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
            u.GetParent.restype = ctypes.c_void_p
            win.update_idletasks()
            hwnd = u.GetParent(win.winfo_id())
            for which, metric in ((0, 49), (1, 11)):  # ICON_SMALL / SM_CXSMICON, ICON_BIG / SM_CXICON
                n = u.GetSystemMetrics(metric)
                h = u.LoadImageW(None, self.ico, 1, n, n, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
                if h:
                    u.SendMessageW(hwnd, 0x80, which, h)  # WM_SETICON
        except Exception:
            pass

    def t(self, key, **kw):
        s = T[self.lang].get(key) or T['en'][key]
        s = s.format(**kw) if kw else s
        return self.bidi(s) if self.rtl else s

    @staticmethod
    def bidi(s):
        """Arabic: every line becomes a right-to-left embedding (invisible RLE ... PDF), so «:», «…», numbers and Latin
        words inside it land where an Arabic reader expects them (Tk itself always lays a line out left-to-right)"""
        return '\n'.join(RLE + line.strip(RLE + PDF) + PDF for line in s.split('\n'))

    def para(self, s, width, fnt=None):
        """keyword args for a wrapped ttk.Label. Tk wraps first and lays out each line later, so for Arabic the lines
        are broken here (by measured width) and each one gets its own right-to-left embedding."""
        if not self.rtl:
            return {'text': s, 'wraplength': width, 'justify': 'left'}
        f = font.Font(font=fnt) if fnt else font.nametofont('TkDefaultFont')
        out = []
        for raw in s.replace(RLE, '').replace(PDF, '').split('\n'):
            line = ''
            for word in raw.split(' '):
                test = f'{line} {word}' if line else word
                if line and f.measure(test) > width:
                    out.append(line); line = word
                else:
                    line = test
            out.append(line)
        return {'text': self.bidi('\n'.join(out)), 'justify': 'right'}

    @property
    def rtl(self):
        return self.lang in RTL_LANGS

    # ---------- UI ----------
    def build_ui(self):
        self.remember_width()
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.loaded = None
        self.apply_theme()
        self._layout(); self._title(); self._status()
        if self.csf:
            self.refilter()
            if self.cur is not None and self.cur in self.shown:
                k = self.shown.index(self.cur); self.lst.selection_set(k); self.lst.see(k); self.show_label()

    def _menu(self, bar):
        """0.4: own menu bar drawn by Tk (the native Windows menu bar always stays white, even in dark mode).
        It shares one row with LANGUAGE and the theme button."""
        c = THEMES[self.theme]
        self.config(menu='')
        mk = lambda parent: tk.Menu(parent, tearoff=0, bg=c['field'], fg=c['fg'], activebackground=c['sel'],
                                    activeforeground=c['selfg'], bd=0, relief='flat', activeborderwidth=0)
        look = dict(bg=c['bg'], fg=c['fg'], activebackground=c['btnhover'], activeforeground=c['fg'], relief='flat', bd=0,
                    padx=9, pady=3, highlightthickness=0, font=font.nametofont('TkDefaultFont'))

        def cascade(label):
            mb = tk.Menubutton(bar, text=label, **look); mb.pack(side='left')
            mb.bind('<Enter>', lambda _e: mb.config(bg=c['btnhover'])); mb.bind('<Leave>', lambda _e: mb.config(bg=c['bg']))
            menu = mk(mb); mb.config(menu=menu)
            return menu
        f = cascade(self.t('file'))
        f.add_command(label=self.t('open'), accelerator='Ctrl+O', command=self.open)
        f.add_command(label=self.t('save'), accelerator='Ctrl+S', command=self.save)
        f.add_command(label=self.t('save_as'), accelerator='Ctrl+Shift+S', command=self.save_as)
        f.add_separator(); f.add_command(label=self.t('revert'), command=self.revert)
        f.add_separator(); f.add_command(label=self.t('exit'), command=self.quit_app)
        e = cascade(self.t('edit'))
        e.add_command(label=self.t('find'), accelerator='Ctrl+F', command=lambda: self.search.focus_set())
        e.add_command(label=self.t('new_label'), accelerator='Ctrl+N', command=self.add_label)
        e.add_command(label=self.t('delete_label'), accelerator='Del', command=self.delete_label)
        v = cascade(self.t('view'))
        self.dark_var = tk.BooleanVar(value=self.theme == 'dark')
        v.add_checkbutton(label=self.t('dark'), variable=self.dark_var, command=lambda: self.set_theme('dark' if self.dark_var.get() else 'light'))
        ab = tk.Button(bar, text=self.t('about'), command=self.about, cursor='arrow', **look); ab.pack(side='left')
        ab.bind('<Enter>', lambda _e: ab.config(bg=c['btnhover'])); ab.bind('<Leave>', lambda _e: ab.config(bg=c['bg']))
        for seq, fn in (('<Control-o>', self.open), ('<Control-O>', self.open), ('<Control-s>', self.save), ('<Control-S>', self.save_as),
                        ('<Control-f>', lambda: self.search.focus_set()), ('<Control-n>', self.add_label)):
            self.bind_all(seq, lambda _e, fn=fn: fn())

    def _layout(self):
        c = THEMES[self.theme]
        top = ttk.Frame(self, padding=(4, 3, 6, 0)); top.pack(fill='x')
        self._menu(top)
        ttk.Button(top, text=self.t('theme_light' if self.theme == 'dark' else 'theme_dark'), width=10,
                   command=lambda: self.set_theme('light' if self.theme == 'dark' else 'dark')).pack(side='right')
        self.lang_box = ttk.Combobox(top, state='readonly', width=22, height=len(LANG_NAMES), values=[n for _, n in LANG_NAMES])
        self.lang_box.current([k for k, _ in LANG_NAMES].index(self.lang))
        self.lang_box.bind('<<ComboboxSelected>>', lambda _e: self.set_lang(LANG_NAMES[self.lang_box.current()][0]))
        self.lang_box.pack(side='right', padx=6)
        ttk.Label(top, text='LANGUAGE:').pack(side='right')

        # 0.4: the border between the list and the text can be dragged to see long label names; width is remembered
        self.pw = pw = tk.PanedWindow(self, orient='horizontal', sashwidth=self.px(7), sashrelief='flat', bg=c['border'], bd=0,
                                      opaqueresize=True, sashcursor='sb_h_double_arrow')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw, padding=6); right = ttk.Frame(pw, padding=6)
        pw.add(left, minsize=self.px(200), width=self.settings.get('list_width', self.px(380)), stretch='never')
        pw.add(right, minsize=self.px(300), stretch='always')
        ttk.Label(left, text=self.t('search_label')).pack(anchor='w')
        self.search = ttk.Entry(left, textvariable=self.q); self.search.pack(fill='x')
        ttk.Checkbutton(left, text=self.t('also_text'), variable=self.in_text, command=self.refilter).pack(anchor='w', pady=(2, 4))
        box = ttk.Frame(left); box.pack(fill='both', expand=True)
        self.lst = tk.Listbox(box, width=1, activestyle='none', exportselection=False, font=('Consolas', 10), bg=c['field'], fg=c['fg'],
                              selectbackground=c['sel'], selectforeground=c['selfg'], highlightthickness=1,
                              highlightbackground=c['border'], highlightcolor=c['sel'], relief='flat', borderwidth=0)
        sb = ttk.Scrollbar(box, command=self.lst.yview, style='Flat.Vertical.TScrollbar'); self.lst.config(yscrollcommand=sb.set)
        self.lst.pack(side='left', fill='both', expand=True); sb.pack(side='right', fill='y')
        self.lst.bind('<<ListboxSelect>>', self.on_select)
        self.lst.bind('<Delete>', lambda e: self.delete_label())
        btns = ttk.Frame(left); btns.pack(fill='x', pady=(6, 0))
        ttk.Button(btns, text=self.t('add_btn'), command=self.add_label).pack(side='left', expand=True, fill='x', padx=(0, 3))
        ttk.Button(btns, text=self.t('del_btn'), command=self.delete_label).pack(side='left', expand=True, fill='x', padx=(3, 0))

        hl = ttk.Frame(right); hl.pack(fill='x')
        ttk.Label(hl, text=self.t('label')).pack(side='left', anchor='s')
        ttk.Button(hl, text=self.t('copy'), command=lambda: self.copy(self.name.get())).pack(side='right', pady=(0, 2))
        self.name_entry = ttk.Entry(right, textvariable=self.name, font=('Consolas', 11)); self.name_entry.pack(fill='x')
        self.name_entry.bind('<Return>', lambda e: self.rename())
        self.name_entry.bind('<FocusOut>', lambda e: self.rename())
        ht = ttk.Frame(right); ht.pack(fill='x', pady=(8, 0))
        ttk.Label(ht, text=self.t('text')).pack(side='left', anchor='s')
        ttk.Button(ht, text=self.t('copy'), command=lambda: self.copy(self.text.get('1.0', 'end-1c'))).pack(side='right', pady=(0, 2))
        tbox = ttk.Frame(right); tbox.pack(fill='both', expand=True)
        self.text = tk.Text(tbox, wrap='word', undo=True, font=self.txt_font, bg=c['field'], fg=c['fg'], insertbackground=c['cursor'],
                            selectbackground=c['sel'], selectforeground=c['selfg'], highlightthickness=1,
                            highlightbackground=c['border'], highlightcolor=c['sel'], relief='flat', borderwidth=0, padx=6, pady=4)
        tsb = ttk.Scrollbar(tbox, command=self.text.yview, style='Flat.Vertical.TScrollbar'); self.text.config(yscrollcommand=tsb.set)
        self.text.pack(side='left', fill='both', expand=True); tsb.pack(side='right', fill='y')
        self.text.bind('<<Modified>>', self.on_text_change)
        self.extra = ttk.Label(right, text='', style='Muted.TLabel'); self.extra.pack(anchor='w', pady=(4, 0))
        # status bar: info text, then a coloured dot and the saved / unsaved state
        bar = ttk.Frame(self, style='Status.TFrame', padding=(8, 3)); bar.pack(fill='x', side='bottom')
        side = 'right' if self.rtl else 'left'  # Arabic reads from the right
        self.status = ttk.Label(bar, text=self.t('open_hint'), anchor='w', style='Status.TLabel'); self.status.pack(side=side)
        self.st_dot = tk.Label(bar, text='●', bg=c['status'], fg=c['status'], bd=0, padx=0, font=('Segoe UI', 11))
        self.st_dot.pack(side=side, padx=(0, 4) if side == 'left' else (4, 0))
        self.st_state = ttk.Label(bar, text='', style='Status.TLabel'); self.st_state.pack(side=side)

    def apply_theme(self):
        c = THEMES[self.theme]
        s = self.style
        s.theme_use('clam')
        s.configure('.', background=c['bg'], foreground=c['fg'], fieldbackground=c['field'], bordercolor=c['border'],
                    lightcolor=c['bg'], darkcolor=c['bg'], troughcolor=c['bg'], selectbackground=c['sel'],
                    selectforeground=c['selfg'], insertcolor=c['cursor'], arrowcolor=c['fg'])
        s.configure('TButton', background=c['btn'], padding=(8, 4))
        s.map('TButton', background=[('active', c['btnhover']), ('pressed', c['border'])])
        s.configure('TEntry', fieldbackground=c['field'], foreground=c['fg'])
        s.configure('TCombobox', fieldbackground=c['field'], foreground=c['fg'], background=c['btn'], arrowsize=self.px(11))
        s.map('TCombobox', fieldbackground=[('readonly', c['field'])], foreground=[('readonly', c['fg'])],
              selectbackground=[('readonly', c['field'])], selectforeground=[('readonly', c['fg'])])
        s.configure('TCheckbutton', background=c['bg'], foreground=c['fg'], indicatorbackground=c['field'],
                    indicatorsize=self.px(11), indicatormargin=(0, 0, self.px(5), 0))
        s.map('TCheckbutton', background=[('active', c['bg'])], indicatorbackground=[('selected', c['sel'])])
        s.configure('Muted.TLabel', foreground=c['muted'])
        s.configure('Status.TLabel', background=c['status'], foreground=c['fg'])
        s.configure('Status.TFrame', background=c['status'])
        # flat modern scrollbar: only a trough and a thumb, no arrow buttons, no 3D edges, no grip lines
        s.layout('Flat.Vertical.TScrollbar', [('Vertical.Scrollbar.trough', {'sticky': 'ns', 'children': [
            ('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
        s.configure('Flat.Vertical.TScrollbar', troughcolor=c['field'], background=c['thumb'], bordercolor=c['field'],
                    lightcolor=c['thumb'], darkcolor=c['thumb'], gripcount=0, arrowsize=self.px(11), relief='flat', borderwidth=2)
        s.map('Flat.Vertical.TScrollbar', background=[('pressed', c['thumbhover']), ('active', c['thumbhover'])],
              lightcolor=[('pressed', c['thumbhover']), ('active', c['thumbhover'])],
              darkcolor=[('pressed', c['thumbhover']), ('active', c['thumbhover'])])
        self.configure(bg=c['bg'])
        self.option_add('*TCombobox*Listbox.background', c['field'])
        self.option_add('*TCombobox*Listbox.foreground', c['fg'])
        self.option_add('*TCombobox*Listbox.selectBackground', c['sel'])
        self.dark_titlebar(self)

    def dark_titlebar(self, win):
        """Windows 10/11 dark title bar (DWMWA_USE_IMMERSIVE_DARK_MODE)"""
        try:
            win.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            v = ctypes.c_int(1 if self.theme == 'dark' else 0)
            for attr in (20, 19):
                if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0:
                    break
        except Exception:
            pass

    def set_theme(self, theme):
        self.commit(); self.theme = theme; self.save_settings(); self.build_ui()
        w, h = self.winfo_width(), self.winfo_height()  # nudge Windows to repaint the title bar
        self.geometry(f'{w + 1}x{h}'); self.after(30, lambda: self.geometry(f'{w}x{h}'))

    def set_lang(self, lang):
        if lang == self.lang:
            return
        self.commit(); self.lang = self.lang_user = lang; self.save_settings(); self.build_ui()

    def remember_width(self):
        try:
            self.settings['list_width'] = max(self.px(200), self.pw.sash_coord(0)[0])
        except (AttributeError, tk.TclError):
            pass

    def copy(self, value):
        self.clipboard_clear(); self.clipboard_append(value)
        short = value.replace('\n', ' ')
        self.status.config(text=self.t('copied', what=short[:60] + ('…' if len(short) > 60 else '')))
        self.after(2500, self._status)

    def save_settings(self):
        self.remember_width()
        self.settings.update(theme=self.theme, geometry=self.geometry(), scale=self.k)
        if self.lang_user:  # only a language the user chose is remembered; otherwise follow the Windows language
            self.settings['lang'] = self.lang_user
        try:
            write_json(SETTINGS, self.settings)
        except OSError:
            pass

    def dialog(self, title):
        c = THEMES[self.theme]
        win = tk.Toplevel(self); win.title(title); win.transient(self); win.configure(bg=c['bg'])
        win.resizable(False, False)
        return win

    def center(self, win):
        win.withdraw(); win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = self.winfo_rootx() + (self.winfo_width() - w) // 2
        y = self.winfo_rooty() + (self.winfo_height() - h) // 3
        win.geometry(f'+{max(x, 0)}+{max(y, 0)}'); win.deiconify()
        self.dark_titlebar(win); self.win_icon(win); win.grab_set()

    def _title(self):
        # 0.4: full path in the title
        self.title(f"{'● ' if self.dirty else ''}{self.path or ''}{' — ' if self.path else ''}{APP}")

    def _status(self):
        c = THEMES[self.theme]
        if not self.csf:
            self.status.config(text=self.t('open_hint')); self.st_state.config(text=''); self.st_dot.config(fg=c['status'])
            return
        lang = LANGUAGES.get(self.csf.language, str(self.csf.language))
        state = self.t('restored') if self.restored and self.dirty else self.t('unsaved' if self.dirty else 'saved')
        r = lambda k: T[self.lang].get(k) or T['en'][k]  # plain text: one direction mark for the whole line (bidi below)
        info = f"{r('labels')}: {len(self.csf.labels)}  ·  {r('shown')}: {len(self.shown)}  ·  {r('lang_csf')}: {lang}  ·  "
        self.status.config(text=self.bidi(info) if self.rtl else info)  # RTL: the whole line reads from the right
        self.st_state.config(text=state)
        if self.dirty:
            if not getattr(self, 'pulse_job', None):
                self.pulse()
        else:
            self.st_dot.config(fg=c['ok'])

    def pulse(self):
        """unsaved: the yellow dot slowly fades in and out (one calm breath every 2.4 s)"""
        self.pulse_job = None
        if self.closing or not self.dirty:
            return
        c = THEMES[self.theme]
        k = 0.65 * (1 - math.cos(time.time() * 2 * math.pi / 2.4)) / 2  # 0 = full yellow .. 0.65 = mostly faded
        a, b = (int(c['warn'][i:i + 2], 16) for i in (1, 3, 5)), (int(c['status'][i:i + 2], 16) for i in (1, 3, 5))
        col = '#' + ''.join(f'{round(x + (y - x) * k):02x}' for x, y in zip(a, b))
        try:
            self.st_dot.config(fg=col)
        except tk.TclError:
            return
        self.pulse_job = self.after(70, self.pulse)

    def mark_dirty(self):
        self.rev += 1
        if not self.dirty:
            self.dirty = True; self._title()
        self._status()
        if self.snap_job:
            self.after_cancel(self.snap_job)
        self.snap_job = self.after(SNAPSHOT_MS, self.snapshot)

    # ---------- session / hot exit ----------
    def write_session(self, keep_unsaved=True):
        """remember the file, selection and search; with keep_unsaved and unsaved changes also write recovery.csf"""
        try:
            os.makedirs(DATA, exist_ok=True)
            dirty = bool(self.csf and self.dirty and keep_unsaved)
            if dirty and self.rev != self.snap_rev:
                self.csf.save(RECOVERY, sync=True); self.snap_rev = self.rev
            elif not dirty and os.path.exists(RECOVERY):
                os.remove(RECOVERY)
            cur = self.csf.labels[self.cur].name if self.csf and self.cur is not None and self.cur < len(self.csf.labels) else None
            write_json(SESSION, {'path': self.path, 'dirty': dirty, 'stamp': file_stamp(self.path) if self.path else None,
                                 'label': cur, 'search': self.q.get(), 'in_text': self.in_text.get(), 'saved_at': time.time()})
        except OSError:
            pass

    def snapshot(self):
        """recovery copy of the unsaved work (so a crash / power cut loses at most SNAPSHOT_MS)"""
        self.snap_job = None
        if self.closing:
            return
        self.commit()
        if self.csf and self.dirty:
            self.write_session()

    def start(self, path):
        ses = read_json(SESSION, {})
        sp = ses.get('path')
        has_recovery = ses.get('dirty') and os.path.exists(RECOVERY)
        if has_recovery and (not path or os.path.normcase(os.path.abspath(path)) == os.path.normcase(os.path.abspath(sp or ''))):
            self.restore(ses); return
        if has_recovery and path:  # another file was given: ask about the unsaved work of the last one
            msg = self.t('restore_msg', path=sp or '?')
            if messagebox.askyesno(self.t('restore_title'), msg, parent=self):
                self.restore(ses); return
        if path:
            self.open(path, ask=False)
        elif sp and os.path.exists(sp):
            self.open(sp, ask=False, select=ses.get('label'), search=ses.get('search', ''), in_text=ses.get('in_text', False))

    def restore(self, ses):
        try:
            self.csf = CsfFile.load(RECOVERY)
        except (CsfError, OSError) as e:
            messagebox.showerror(APP, self.t('cannot_open', path=RECOVERY, err=e)); return
        self.path, self.dirty, self.restored = ses.get('path'), True, True
        self.rev, self.snap_rev = 1, 1
        self.after_open(ses.get('label'), ses.get('search', ''), ses.get('in_text', False))
        note = self.t('changed_on_disk') if self.path and ses.get('stamp') and file_stamp(self.path) != ses.get('stamp') else ''
        messagebox.showinfo(self.t('restored_title'), self.t('restored_msg', path=self.path or '?') + note, parent=self)

    def ask_unsaved(self, question):
        """0.4: custom «not saved» dialog, only where work could really be lost. Returns 'save', 'discard' or None."""
        win = self.dialog(self.t('unsaved_title'))
        res = {'v': None}
        body = ttk.Frame(win, padding=16); body.pack(fill='both')
        ttk.Label(body, text='⚠', font=('Segoe UI', 26), foreground='#e0a000').grid(row=0, column=0, rowspan=2, sticky='n', padx=(0, 14))
        ew = 'e' if self.rtl else 'w'
        bold = ('Segoe UI', 11, 'bold')
        ttk.Label(body, font=bold, **self.para(self.t('unsaved_msg', path=self.path or '—'), self.px(520), bold)).grid(row=0, column=1, sticky=ew)
        ttk.Label(body, **self.para(self.t(question), self.px(520))).grid(row=1, column=1, sticky=ew, pady=(8, 0))
        bf = ttk.Frame(win, padding=(16, 0, 16, 14)); bf.pack(fill='x')

        def pick(v):
            res['v'] = v; win.destroy()
        if question == 'unsaved_revert':
            ttk.Button(bf, text=self.t('btn_revert'), command=lambda: pick('discard')).pack(side='left')
        else:
            ttk.Button(bf, text=self.t('btn_save'), command=lambda: pick('save')).pack(side='left')
            ttk.Button(bf, text=self.t('btn_discard'), command=lambda: pick('discard')).pack(side='left', padx=6)
        ttk.Button(bf, text=self.t('btn_cancel'), command=win.destroy).pack(side='right')
        win.bind('<Escape>', lambda _e: win.destroy())
        self.center(win); self.wait_window(win)
        return res['v']

    # ---------- file ----------
    def confirm_discard(self):
        if not self.dirty:
            return True
        r = self.ask_unsaved('unsaved_open')
        if r == 'save':
            return self.save()
        return r == 'discard'

    def open(self, path=None, ask=True, select=None, search='', in_text=False):
        self.commit()
        if ask and not self.confirm_discard():
            return
        path = path or filedialog.askopenfilename(filetypes=[('CSF string table', '*.csf'), ('All files', '*.*')])
        if not path:
            return
        try:
            self.csf = CsfFile.load(path)
        except (CsfError, OSError) as e:
            messagebox.showerror(APP, self.t('cannot_open', path=path, err=e)); return
        self.path, self.dirty, self.restored = os.path.abspath(path), False, False
        self.rev = self.snap_rev = 0
        self.after_open(select, search, in_text)
        self.write_session()

    def after_open(self, select, search, in_text):
        self.cur = self.loaded = None
        self.in_text.set(bool(in_text)); self.q.set(search or '')
        if select:
            self.cur = next((i for i, l in enumerate(self.csf.labels) if l.name == select), None)
        self.refilter(); self._title(); self._status()
        if self.cur is None and self.shown:
            self.cur = self.shown[0]
        if self.cur in self.shown:
            k = self.shown.index(self.cur); self.lst.selection_clear(0, 'end'); self.lst.selection_set(k); self.lst.see(k)
            self.show_label()

    def save(self):
        if not self.csf:
            return False
        if not self.path:
            return self.save_as()
        self.commit()
        try:
            self.csf.save(self.path)
        except OSError as e:
            messagebox.showerror(APP, self.t('cannot_save', err=e)); return False
        self.dirty, self.restored = False, False
        self._title(); self._status(); self.write_session()
        return True

    def save_as(self):
        if not self.csf:
            return False
        p = filedialog.asksaveasfilename(defaultextension='.csf', filetypes=[('CSF string table', '*.csf')],
                                         initialfile=os.path.basename(self.path or 'lotr.csf'))
        if not p:
            return False
        self.path = os.path.abspath(p)
        return self.save()

    def revert(self):
        """File > Discard unsaved changes: the one place to throw work away on purpose"""
        self.commit()
        if not self.csf or not self.dirty:
            return
        if not self.path or not os.path.exists(self.path) or self.ask_unsaved('unsaved_revert') != 'discard':
            return
        cur = self.csf.labels[self.cur].name if self.cur is not None and self.cur < len(self.csf.labels) else None
        self.open(self.path, ask=False, select=cur, search=self.q.get(), in_text=self.in_text.get())

    def quit_app(self):
        """0.4 hot exit: closing never asks and never loses anything; unsaved work comes back at the next start"""
        self.commit()
        self.closing = True
        if self.snap_job:
            self.after_cancel(self.snap_job); self.snap_job = None
        self.write_session(keep_unsaved=True)
        self.save_settings()
        self.destroy()

    # ---------- About ----------
    def made_in_ukraine(self, parent):
        """the «Made in Ukraine» mark (3 blue + 3 yellow bars, text below) drawn on a canvas, text in the current
        interface language. Proportions of the original (units of a 1590 wide mark): bars 650 high, text capitals 166
        high starting 107 below the bars, 243 from line to line; a line too long for the width gets a smaller font."""
        c = THEMES[self.theme]
        W = self.px(210); u = W / 1590
        bars = [(0, 239, '#0360b5'), (318, 438, '#0360b5'), (516, 756, '#0360b5'),
                (834, 1074, '#fbd605'), (1153, 1273, '#fbd605'), (1351, 1591, '#fbd605')]
        bh = round(650 * u)
        lines = self.t('made_in').split('\n')
        size = max(8, round(166 * u / 0.70))  # Segoe UI capitals are ~0.70 of the font size
        while size > 6:
            f = font.Font(family='Segoe UI', size=-size)
            if max(f.measure(l) for l in lines) <= W:
                break
            size -= 1
        ascent, descent = f.metrics('ascent'), f.metrics('descent')
        pitch = max(round(243 * u * size / round(166 * u / 0.70)), f.metrics('linespace'))
        top = bh + round(107 * u) - (ascent - round(0.70 * size))  # line box top so capitals start 107 below bars
        cv = tk.Canvas(parent, width=W, height=top + pitch * (len(lines) - 1) + ascent + descent, bg=c['bg'],
                       highlightthickness=0, bd=0)
        for x0, x1, col in bars:
            cv.create_rectangle(round(x0 * u), 0, round(x1 * u), bh, fill=col, width=0)
        for i, line in enumerate(lines):
            cv.create_text(W / 2, top + i * pitch, text=line, anchor='n', font=f, fill=c['fg'])
        cv.font = f  # keep a reference
        return cv

    def about(self):
        win = self.dialog(self.t('about_title'))
        f = ttk.Frame(win, padding=20); f.pack(fill='both')
        self.made_in_ukraine(f).grid(row=0, column=0, columnspan=2, pady=(0, 18))
        ttk.Label(f, image=self.icon_img).grid(row=1, column=0, rowspan=2, sticky='nw', padx=(0, 14))
        ttk.Label(f, text=self.t('about_name'), font=('Segoe UI', 18, 'bold')).grid(row=1, column=1, sticky='w')
        ttk.Label(f, text=self.t('version', v=VERSION), style='Muted.TLabel').grid(row=2, column=1, sticky='nw')
        ew = 'e' if self.rtl else 'w'
        ttk.Label(f, **self.para(self.t('about_text'), self.px(440))).grid(row=3, column=0, columnspan=2, sticky=ew, pady=(14, 4))
        ttk.Label(f, text=self.t('about_dev'), font=('Segoe UI', 10, 'bold')).grid(row=4, column=0, columnspan=2, sticky=ew, pady=(4, 10))
        ttk.Label(f, **self.para(self.t('about_chat'), self.px(440))).grid(row=5, column=0, columnspan=2, sticky=ew)
        link = ttk.Label(f, text=assets.CHAT, foreground='#2f8fff', cursor='hand2', font=('Segoe UI', 10, 'underline'))
        link.grid(row=6, column=0, columnspan=2, sticky=ew, pady=(2, 12))
        link.bind('<Button-1>', lambda _e: webbrowser.open(assets.CHAT))
        self.qr_img = tk.PhotoImage(data=self.qr_data)
        qr = tk.Label(f, image=self.qr_img, cursor='hand2', bd=0); qr.grid(row=7, column=0, columnspan=2)
        qr.bind('<Button-1>', lambda _e: webbrowser.open(assets.CHAT))
        ttk.Button(f, text=self.t('close'), command=win.destroy).grid(row=8, column=0, columnspan=2, pady=(14, 0))
        win.bind('<Escape>', lambda _e: win.destroy())
        self.center(win)

    # ---------- list / editing ----------
    def refilter(self):
        if not self.csf or not hasattr(self, 'lst'):
            return
        self.commit()
        q = self.q.get().strip().lower()
        txt = self.in_text.get()
        self.shown = [i for i, l in enumerate(self.csf.labels)
                      if not q or q in l.name.lower() or (txt and any(q in s[0].lower() for s in l.strings))]
        self.lst.delete(0, 'end')
        self.lst.insert('end', *[self.csf.labels[i].name for i in self.shown])
        if self.cur in self.shown:
            k = self.shown.index(self.cur); self.lst.selection_set(k); self.lst.see(k)
        self._status()

    def on_select(self, _e=None):
        sel = self.lst.curselection()
        if not sel:
            return
        self.commit()
        self.cur = self.shown[sel[0]]
        self.show_label()

    def show_label(self):
        l = self.csf.labels[self.cur]
        self.loading = True
        self.loaded = self.cur
        self.name.set(l.name)
        self.text.delete('1.0', 'end'); self.text.insert('1.0', l.text)
        self.text.edit_reset(); self.text.edit_modified(False)
        self.loading = False
        extra = []
        if len(l.strings) != 1:
            extra.append(self.t('multi', n=len(l.strings)))
        if l.strings and l.strings[0][1] is not None:
            extra.append(self.t('extra', v=l.strings[0][1]))
        self.extra.config(text='   '.join(extra))

    def on_text_change(self, _e=None):
        if self.text.edit_modified() and not self.loading:
            self.text.edit_modified(False)
            self.commit()

    def commit(self):
        """write the text box back into the label (Tk adds a final newline we strip)"""
        if self.loaded is None or not self.csf or self.loaded >= len(self.csf.labels) or not hasattr(self, 'text'):
            return
        try:
            new = self.text.get('1.0', 'end-1c')
        except tk.TclError:
            return
        l = self.csf.labels[self.loaded]
        if new != l.text:
            l.text = new; self.mark_dirty()

    def rename(self):
        if self.cur is None or not self.csf:
            return
        new = self.name.get().strip()
        l = self.csf.labels[self.cur]
        if not new or new == l.name:
            return
        if not new.isascii():
            messagebox.showwarning(APP, self.t('ascii')); self.name.set(l.name); return
        if any(x.name.lower() == new.lower() for x in self.csf.labels):
            messagebox.showwarning(APP, self.t('exists', n=new)); self.name.set(l.name); return
        l.name = new; self.mark_dirty(); self.refilter()

    def add_label(self):
        if not self.csf:
            self.csf, self.path = CsfFile(), None
        win = self.dialog(self.t('new_title'))
        ttk.Label(win, text=self.t('new_prompt'), padding=10).pack(anchor='w')
        v = tk.StringVar(value=self.q.get().strip()); e = ttk.Entry(win, textvariable=v, width=50); e.pack(padx=10, fill='x')

        def ok(_e=None):
            n = v.get().strip()
            if not n or not n.isascii():
                messagebox.showwarning(APP, self.t('enter_ascii'), parent=win); return
            if any(x.name.lower() == n.lower() for x in self.csf.labels):
                messagebox.showwarning(APP, self.t('exists', n=n), parent=win); return
            self.csf.labels.append(Label(n)); win.destroy()
            self.cur = len(self.csf.labels) - 1
            self.mark_dirty(); self.q.set(n)
            if self.cur in self.shown:
                k = self.shown.index(self.cur); self.lst.selection_clear(0, 'end'); self.lst.selection_set(k); self.show_label()
                self.text.focus_set()
        ttk.Button(win, text=self.t('add'), command=ok).pack(pady=10); e.bind('<Return>', ok)
        win.bind('<Escape>', lambda _e: win.destroy())
        self.center(win); e.focus_set()

    def delete_label(self):
        if self.cur is None or not self.csf:
            messagebox.showinfo(APP, self.t('select_first')); return
        n = self.csf.labels[self.cur].name
        if not self.confirm_delete(n):
            return
        del self.csf.labels[self.cur]
        self.cur = self.loaded = None; self.name.set(''); self.text.delete('1.0', 'end')
        self.mark_dirty(); self.refilter()

    def confirm_delete(self, name):
        """deleting needs the word DELETE typed in, not just a click"""
        win = self.dialog(self.t('del_title'))
        ttk.Label(win, text=self.t('del_prompt', n=name), padding=12, justify='left').pack(anchor='w')
        v = tk.StringVar(); e = ttk.Entry(win, textvariable=v, width=32); e.pack(padx=12, fill='x')
        res = {'ok': False}
        bf = ttk.Frame(win, padding=12); bf.pack(fill='x')
        ok_btn = ttk.Button(bf, text=self.t('delete'), state='disabled')
        v.trace_add('write', lambda *_: ok_btn.config(state='normal' if v.get().strip() == 'DELETE' else 'disabled'))

        def ok(_e=None):
            if v.get().strip() == 'DELETE':
                res['ok'] = True; win.destroy()
        ok_btn.config(command=ok); ok_btn.pack(side='left')
        ttk.Button(bf, text=self.t('btn_cancel'), command=win.destroy).pack(side='right')
        e.bind('<Return>', ok); win.bind('<Escape>', lambda _e: win.destroy())
        self.center(win); e.focus_set()
        self.wait_window(win)
        return res['ok']


if __name__ == '__main__':
    Editor(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
