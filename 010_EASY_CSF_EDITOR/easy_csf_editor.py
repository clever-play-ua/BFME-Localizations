"""Easy CSF Editor - open an EA .csf string table, find a label, edit its text, save.
Text is shown as real Unicode (Cyrillic, Arabic, Chinese... all readable), not in a one-byte code page.

Keys: Ctrl+O open, Ctrl+S save, Ctrl+Shift+S save as, Ctrl+F search, Ctrl+N new label, Delete (in the list) delete label.
A .csf path given on the command line (or dropped on the .exe) is opened at start."""
import os, sys, tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from csf import LANGUAGES, CsfError, CsfFile, Label

APP = 'Easy CSF Editor'


class Editor(tk.Tk):
    def __init__(self, path=None):
        super().__init__()
        self.csf, self.path, self.dirty = None, None, False
        self.shown = []           # indexes into self.csf.labels, in list order
        self.cur = None           # index of the label in the editor
        self.loading = False
        self.geometry('1150x720')
        self.minsize(700, 400)
        base = font.nametofont('TkDefaultFont'); base.configure(size=10)
        self.txt_font = font.Font(family='Segoe UI', size=12)  # Windows falls back per character for Arabic / CJK
        self._menu(); self._layout(); self._title()
        self.protocol('WM_DELETE_WINDOW', self.quit_app)
        if path:
            self.after(50, lambda: self.open(path))

    # ---------- UI ----------
    def _menu(self):
        m = tk.Menu(self)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label='Open…', accelerator='Ctrl+O', command=self.open)
        f.add_command(label='Save', accelerator='Ctrl+S', command=self.save)
        f.add_command(label='Save as…', accelerator='Ctrl+Shift+S', command=self.save_as)
        f.add_separator(); f.add_command(label='Exit', command=self.quit_app)
        m.add_cascade(label='File', menu=f)
        e = tk.Menu(m, tearoff=0)
        e.add_command(label='Find', accelerator='Ctrl+F', command=lambda: self.search.focus_set())
        e.add_command(label='New label…', accelerator='Ctrl+N', command=self.add_label)
        e.add_command(label='Delete label', accelerator='Del', command=self.delete_label)
        m.add_cascade(label='Edit', menu=e)
        self.config(menu=m)
        self.bind_all('<Control-o>', lambda e: self.open()); self.bind_all('<Control-O>', lambda e: self.open())
        self.bind_all('<Control-s>', lambda e: self.save()); self.bind_all('<Control-S>', lambda e: self.save_as())
        self.bind_all('<Control-f>', lambda e: self.search.focus_set()); self.bind_all('<Control-n>', lambda e: self.add_label())

    def _layout(self):
        pw = ttk.PanedWindow(self, orient='horizontal'); pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw, padding=6); right = ttk.Frame(pw, padding=6)
        pw.add(left, weight=1); pw.add(right, weight=3)

        ttk.Label(left, text='Search label:').pack(anchor='w')
        self.q = tk.StringVar(); self.q.trace_add('write', lambda *_: self.refilter())
        self.search = ttk.Entry(left, textvariable=self.q); self.search.pack(fill='x')
        self.in_text = tk.BooleanVar(value=False)
        ttk.Checkbutton(left, text='also search in text', variable=self.in_text, command=self.refilter).pack(anchor='w', pady=(2, 4))
        box = ttk.Frame(left); box.pack(fill='both', expand=True)
        self.lst = tk.Listbox(box, activestyle='none', exportselection=False, font=('Consolas', 10))
        sb = ttk.Scrollbar(box, command=self.lst.yview); self.lst.config(yscrollcommand=sb.set)
        self.lst.pack(side='left', fill='both', expand=True); sb.pack(side='right', fill='y')
        self.lst.bind('<<ListboxSelect>>', self.on_select)
        self.lst.bind('<Delete>', lambda e: self.delete_label())

        ttk.Label(right, text='Label:').pack(anchor='w')
        self.name = tk.StringVar()
        self.name_entry = ttk.Entry(right, textvariable=self.name, font=('Consolas', 11)); self.name_entry.pack(fill='x')
        self.name_entry.bind('<Return>', lambda e: self.rename())
        self.name_entry.bind('<FocusOut>', lambda e: self.rename())
        ttk.Label(right, text='Text:').pack(anchor='w', pady=(8, 0))
        tbox = ttk.Frame(right); tbox.pack(fill='both', expand=True)
        self.text = tk.Text(tbox, wrap='word', undo=True, font=self.txt_font)
        tsb = ttk.Scrollbar(tbox, command=self.text.yview); self.text.config(yscrollcommand=tsb.set)
        self.text.pack(side='left', fill='both', expand=True); tsb.pack(side='right', fill='y')
        self.text.bind('<<Modified>>', self.on_text_change)
        self.extra = ttk.Label(right, text='', foreground='#666'); self.extra.pack(anchor='w', pady=(4, 0))

        self.status = ttk.Label(self, text='Open a .csf file (File > Open or Ctrl+O)', relief='sunken', anchor='w', padding=(6, 2))
        self.status.pack(fill='x', side='bottom')

    def _title(self):
        name = os.path.basename(self.path) if self.path else 'no file'
        self.title(f"{'*' if self.dirty else ''}{name} — {APP}")

    def _status(self):
        if not self.csf:
            return
        lang = LANGUAGES.get(self.csf.language, str(self.csf.language))
        self.status.config(text=f'{len(self.csf.labels)} labels  ·  shown {len(self.shown)}  ·  language {lang}  ·  '
                                f'{"unsaved changes" if self.dirty else "saved"}  ·  {self.path}')

    def mark_dirty(self):
        if not self.dirty:
            self.dirty = True; self._title()
        self._status()

    # ---------- file ----------
    def confirm_discard(self):
        if not self.dirty:
            return True
        r = messagebox.askyesnocancel(APP, 'Save changes first?')
        if r is None:
            return False
        return self.save() if r else True

    def open(self, path=None):
        if not self.confirm_discard():
            return
        path = path or filedialog.askopenfilename(filetypes=[('CSF string table', '*.csf'), ('All files', '*.*')])
        if not path:
            return
        try:
            self.csf = CsfFile.load(path)
        except (CsfError, OSError) as e:
            messagebox.showerror(APP, f'Cannot open {path}:\n{e}'); return
        self.path, self.dirty, self.cur = path, False, None
        self.q.set('')
        self.refilter(); self._title()
        if self.shown:
            self.lst.selection_set(0); self.on_select()

    def save(self):
        if not self.csf:
            return False
        if not self.path:
            return self.save_as()
        self.commit()
        try:
            self.csf.save(self.path)
        except OSError as e:
            messagebox.showerror(APP, f'Cannot save:\n{e}'); return False
        self.dirty = False; self._title(); self._status()
        return True

    def save_as(self):
        if not self.csf:
            return False
        p = filedialog.asksaveasfilename(defaultextension='.csf', filetypes=[('CSF string table', '*.csf')],
                                         initialfile=os.path.basename(self.path or 'lotr.csf'))
        if not p:
            return False
        self.path = p
        return self.save()

    def quit_app(self):
        self.commit()
        if self.confirm_discard():
            self.destroy()

    # ---------- list / editing ----------
    def refilter(self):
        if not self.csf:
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
        l = self.csf.labels[self.cur]
        self.loading = True
        self.name.set(l.name)
        self.text.delete('1.0', 'end'); self.text.insert('1.0', l.text)
        self.text.edit_reset(); self.text.edit_modified(False)
        self.loading = False
        extra = []
        if len(l.strings) != 1:
            extra.append(f'this label has {len(l.strings)} strings; the first one is edited')
        if l.strings and l.strings[0][1] is not None:
            extra.append(f'sound / extra value: {l.strings[0][1]}')
        self.extra.config(text='   '.join(extra))

    def on_text_change(self, _e=None):
        if self.text.edit_modified() and not self.loading:
            self.text.edit_modified(False)
            self.commit()

    def commit(self):
        """write the text box back into the label (Tk adds a final newline we strip)"""
        if self.cur is None or not self.csf or self.cur >= len(self.csf.labels):
            return
        new = self.text.get('1.0', 'end-1c')
        l = self.csf.labels[self.cur]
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
            messagebox.showwarning(APP, 'Label names must be plain Latin (ASCII).'); self.name.set(l.name); return
        if any(x.name.lower() == new.lower() for x in self.csf.labels):
            messagebox.showwarning(APP, f'Label {new} already exists.'); self.name.set(l.name); return
        l.name = new; self.mark_dirty(); self.refilter()

    def add_label(self):
        if not self.csf:
            self.csf, self.path = CsfFile(), None
        win = tk.Toplevel(self); win.title('New label'); win.transient(self); win.grab_set()
        ttk.Label(win, text='Label name (e.g. CONTROLBAR:MyButton):', padding=8).pack(anchor='w')
        v = tk.StringVar(value=self.q.get().strip()); e = ttk.Entry(win, textvariable=v, width=50); e.pack(padx=8, fill='x'); e.focus_set()

        def ok(_e=None):
            n = v.get().strip()
            if not n or not n.isascii():
                messagebox.showwarning(APP, 'Enter a plain Latin (ASCII) name.', parent=win); return
            if any(x.name.lower() == n.lower() for x in self.csf.labels):
                messagebox.showwarning(APP, f'Label {n} already exists.', parent=win); return
            self.csf.labels.append(Label(n)); win.destroy()
            self.mark_dirty(); self.q.set(n)
            if self.shown:
                self.lst.selection_clear(0, 'end'); self.lst.selection_set(len(self.shown) - 1); self.on_select(); self.text.focus_set()
        ttk.Button(win, text='Add', command=ok).pack(pady=8); e.bind('<Return>', ok)

    def delete_label(self):
        if self.cur is None or not self.csf:
            return
        n = self.csf.labels[self.cur].name
        if not messagebox.askyesno(APP, f'Delete label {n}?'):
            return
        del self.csf.labels[self.cur]
        self.cur = None; self.name.set(''); self.text.delete('1.0', 'end')
        self.mark_dirty(); self.refilter()


if __name__ == '__main__':
    Editor(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
