"""Local-only picker, editable preview and one-time submission for Doctor."""

from __future__ import annotations

import os
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, ttk

from . import anchorpoint as ap
from . import file_access as files
from .app import ACCENT, ACCENT_DARK, BG, BORDER, FG, FONT, GREEN, MUTED, PANEL, SURFACE, button, label
from .file_help import MAX_GOAL, Review


def _work(events, cancel, operation, argument):
    # A worker never touches Tk or consults a chat message to locate files.
    try:
        if cancel.is_set():
            return
        result = operation(argument)
    except files.FileProblem as exc:
        result = str(exc)
    except Exception:
        result = "This selection couldn’t be opened. Choose an accessible local file or folder."
    if not cancel.is_set():
        events.put(result)


class FilePrompt:
    """An in-chat affordance. The composer stays available while the user decides."""

    def __init__(self, parent, on_allow, on_decline, on_choose, *, missing=False):
        self.frame = frame = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        frame.pack(fill="x", pady=(0, 9))
        self.unlock = None
        self.disclosure = label(frame, anchor="w", justify="left", wraplength=510, size=9)
        self.disclosure.pack(fill="x", padx=12, pady=(9, 6))
        self.disclosure.bind("<Configure>", lambda e: self.disclosure.configure(wraplength=max(160, e.width - 3)))
        actions = tk.Frame(frame, bg=PANEL)
        actions.pack(fill="x", padx=12, pady=(0, 9))
        if missing:
            self.disclosure.configure(text="I couldn’t read the current Anchorpoint log. Nothing was sent. "
                                           "You can select another file or continue here.")
            self.choose_button = button(actions, "Choose a file", on_choose, primary=True, pady=4)
            self.choose_button.pack(side="left")
        else:
            self.disclosure.configure(text="Read ap.log once and send up to 60 filtered lines (6,000 characters) "
                                           "to OpenAI through the team portal? Private details may remain. "
                                           "The answer will be saved in this chat.")
            self.allow_button = button(actions, "Allow once", on_allow, primary=True, pady=4, state="disabled")
            self.allow_button.pack(side="left")
            self.unlock = frame.after(500, self._enable)
        self.decline_button = button(actions, "Not now", on_decline, pady=4)
        self.decline_button.pack(side="left", padx=8)
        if not missing:
            label(actions, "Anchorpoint  ·  Read only", color=MUTED, size=9).pack(side="right")

    def _enable(self):
        self.unlock = None
        self.allow_button.configure(state="normal")

    def close(self):
        if self.unlock:
            self.frame.after_cancel(self.unlock)
        self.frame.destroy()


class FilePanel:
    """Manual selection and local preview, embedded in the chat column."""

    def __init__(self, parent, ended, *, last_question="", anchorpoint=False):
        self.ended = ended
        self.previewing_log = False
        self.anchorpoint, self.last_question = anchorpoint, last_question
        self.closed = False
        self.cancel, self.poll, self.review = None, None, None
        self.unlock = None
        self.folders = []
        self.frame = dlg = tk.Frame(parent, bg=BG)
        dlg.pack(fill="both", expand=True)
        self.scale = max(1, dlg.winfo_fpixels("1i") / 96)
        self.fonts = {}
        self.ratio = None
        dlg.columnconfigure(0, weight=1)
        dlg.rowconfigure(1, weight=1)
        top = tk.Frame(dlg, bg=BG)
        top.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 12))
        self.stop_button = button(top, "‹  Back to chat", self.stop, pady=6)
        self.stop_button.pack(side="right")
        label(top, "Files & logs", size=16, bold=True).pack(side="left")
        self.state = label(top, color=GREEN, bold=True)
        self.state.pack(side="left", padx=16)
        self.body = tk.Frame(dlg, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        self.body.grid(row=1, column=0, sticky="nsew", padx=22)
        self.footer = tk.Frame(dlg, bg=BG)
        self.footer.grid(row=2, column=0, sticky="ew", padx=22, pady=(12, 18))
        self._home()
        dlg.bind("<Configure>", self._resize, add="+")
        self.ap_button.focus_set()

    def _resize(self, event):
        if event.widget == self.frame and not self.closed:
            self._fit(event.width, event.height)

    def _fit(self, width, height):
        # Scale down point sizes only when the panel would clip controls at high DPI.
        ratio = round(max(1, min(self.scale, width / 795, height / 615)), 2)
        if self.ratio == ratio:
            return
        self.ratio = ratio
        pending = self.frame.winfo_children()
        while pending:
            widget = pending.pop()
            pending.extend(widget.winfo_children())
            if "font" not in widget.keys():
                continue
            if widget not in self.fonts:
                face, size, *style = widget.tk.splitlist(widget.cget("font"))
                self.fonts[widget] = (face, int(size), style)
            face, points, style = self.fonts[widget]
            widget.configure(font=(face, -round(points * ratio * 96 / 72), *style))
        style = ttk.Style(self.frame)
        style.configure("Doctor.Treeview", font=(FONT, -round(14 * ratio)), rowheight=round(29 * ratio))
        style.configure("Doctor.Treeview.Heading", font=(FONT, -round(12 * ratio), "bold"))
        if hasattr(self, "tree") and self.tree.winfo_exists():
            self.tree.column("when", width=round(158 * ratio))
            self.tree.column("kind", width=round(105 * ratio))

    def _fit_page(self):
        if not self.closed:
            self._fit(self.frame.winfo_width(), self.frame.winfo_height())

    def _page(self, state):
        if self.unlock:
            self.frame.after_cancel(self.unlock)
            self.unlock = None
        if self.review:
            self.review.stop()
            self.review = None
        self.state.configure(text=state)
        for frame in (self.body, self.footer):
            for child in frame.winfo_children():
                child.destroy()
        self.fonts = {widget: font for widget, font in self.fonts.items() if widget.winfo_exists()}
        self.ratio = None
        self.frame.after_idle(self._fit_page)
        self.notice = self._wrap(self.footer, "", color=MUTED, size=9)
        self.notice.pack(side="left", fill="x", expand=True, padx=(0, 8))
        return self.body

    @staticmethod
    def _wrap(parent, text, **kwargs):
        line = label(parent, text, anchor="w", justify="left", wraplength=500, **kwargs)
        line.bind("<Configure>", lambda event: line.configure(wraplength=max(160, event.width - 3)))
        return line

    def _action(self, text, command, *, primary=False):
        control = button(self.footer, text, command, primary=primary)
        control.pack(side="right", before=self.notice, padx=(8, 0))
        return control

    def _home(self):
        self.previewing_log = False
        self.folders.clear()
        body = self._page("Only on this PC")
        self.heading = self._wrap(body, "Review Anchorpoint logs" if self.anchorpoint
                                  else "Which files can Doctor help with?", size=14, bold=True)
        self.heading.pack(fill="x", padx=22, pady=(20, 6))
        self._wrap(body, "Preview the current Anchorpoint log, browse a folder or select up to three text files.",
                   color=MUTED).pack(fill="x", padx=22)
        choices = tk.Frame(body, bg=PANEL)
        choices.pack(fill="x", padx=22, pady=18)
        self.ap_button = button(choices, "Preview Anchorpoint log", self._preview_anchorpoint, primary=True)
        self.ap_button.pack(side="left", padx=(0, 10))
        self.folder_button = button(choices, "Choose folder…", self.choose_folder)
        self.folder_button.pack(side="left")
        self.files_button = button(choices, "Choose files…", self.choose_files)
        self.files_button.pack(side="left", padx=10)
        tk.Frame(body, bg=BORDER, height=1).pack(fill="x", padx=22)
        label(body, "ANCHORPOINT LOCATIONS", color=ACCENT, size=9, bold=True).pack(
            anchor="w", padx=22, pady=(16, 5))
        self._wrap(body, "For a different file, browse one folder at a time.", color=MUTED).pack(fill="x", padx=22)
        self.locations = []
        for title, variable, suffix in (
            ("Installation", "LOCALAPPDATA", "Anchorpoint"),
            ("App data", "APPDATA", r"Anchorpoint Software\Anchorpoint"),
        ):
            line = tk.Frame(body, bg=SURFACE)
            line.pack(fill="x", padx=22, pady=(9, 0))
            open_button = button(line, "Open folder", lambda var=variable, name=suffix: self._known(var, name),
                                 bg=ACCENT_DARK, fg=ACCENT, pady=6)
            open_button.pack(side="right", padx=8, pady=8)
            self.locations.append(open_button)
            label(line, title, bold=True).pack(anchor="w", padx=12, pady=(5, 0))
            self._wrap(line, f"%{variable}%\\{suffix}", color=MUTED, size=9).pack(fill="x", padx=12, pady=(0, 5))
        self.notice.configure(text="Nothing leaves this PC until you review the text and choose Send to Doctor.")

    def _preview_anchorpoint(self):
        self.previewing_log = True
        self.anchorpoint = True
        self._run(lambda _: ap.current_log(), None, self._preview)

    def _known(self, variable, suffix):
        self.anchorpoint = True
        base = os.environ.get(variable)
        if not base:
            self.notice.configure(text="That location is unavailable. Choose the folder manually.")
            return
        self._open(Path(base) / suffix)

    def choose_folder(self):
        chosen = filedialog.askdirectory(parent=self.frame, mustexist=True, title="Choose a folder to list locally")
        if chosen and not self.closed:
            self._open(Path(chosen))

    def choose_files(self):
        chosen = filedialog.askopenfilenames(
            parent=self.frame, title="Choose up to 3 files to preview locally",
            filetypes=[("Logs and text", "*.log *.log.* *.out *.err *.jsonl *.txt *.md *.csv *.json *.ini "
                        "*.xml *.yaml *.yml *.toml"), ("All files", "*.*")])
        if chosen and not self.closed:
            self._run(files.preview_files, tuple(map(Path, chosen)), self._preview)

    def _open(self, path):
        self._run(files.list_folder, path, self._listed)

    def stop(self, event=None, *, submission=None):
        if self.closed:
            return
        self.closed = True
        if self.cancel:
            self.cancel.set()
        if self.poll:
            self.frame.after_cancel(self.poll)
        if self.unlock:
            self.frame.after_cancel(self.unlock)
        if self.review:
            self.review.stop()
        self.folders.clear()
        self.fonts.clear()
        self.frame.destroy()
        self.ended(submission)


    def _run(self, operation, argument, done):
        if self.closed or self.cancel:
            return
        body = self._page("Only on this PC")
        message = "Filtering the current Anchorpoint log…" if self.previewing_log else "Opening your selection…"
        self.progress = self._wrap(body, message, color=MUTED)
        self.progress.pack(expand=True, padx=22)
        self.notice.configure(text="No text has been sent.")
        events = queue.SimpleQueue()
        self.cancel = cancel = threading.Event()
        deadline = time.monotonic() + 8
        threading.Thread(target=_work, args=(events, cancel, operation, argument), daemon=True,
                         name="doctor-file-review").start()

        def poll():
            self.poll = None
            if self.closed or cancel.is_set():
                return
            try:
                value = events.get_nowait()
            except queue.Empty:
                if time.monotonic() < deadline:
                    self.poll = self.frame.after(40, poll)
                    return
                cancel.set()
                value = "The selection took too long to open. Choose a different location."
            self.cancel = None
            try:
                if isinstance(value, str):
                    raise files.FileProblem(value)
                done(value)
            except files.FileProblem as exc:
                message = str(exc)
                if self.previewing_log:
                    message = "Couldn’t use the standard ap.log. Nothing was sent. Choose a file above."
                self._back()
                self.notice.configure(text=message, fg="#ffc382")

        self.poll = self.frame.after(40, poll)

    def _back(self):
        if self.folders:
            self._browse()
        else:
            self._home()

    def _listed(self, folder):
        self.folders.append(folder)
        self._browse()

    def _up(self):
        self.folders.pop()
        self._back()

    def _browse(self):
        folder = self.folders[-1]
        body = self._page("Only on this PC")
        row = tk.Frame(body, bg=PANEL)
        row.pack(fill="x", padx=16, pady=(14, 5))
        self.up_button = button(row, "‹  Back", self._up, pady=5)
        self.up_button.pack(side="left")
        button(row, "Start over", self._home, pady=5).pack(side="right")
        location = tk.Entry(row, font=(FONT, 10), readonlybackground=PANEL, fg=FG, relief="flat",
                            highlightthickness=0, selectbackground=ACCENT_DARK)
        location.pack(side="left", expand=True, fill="x", padx=10)
        location.insert(0, str(folder.path))
        location.configure(state="readonly")
        location.xview_moveto(1)
        self._wrap(body, "Open a folder or select up to three logs or text files for preview. "
                   "Use Ctrl to select multiple files.", color=MUTED).pack(fill="x", padx=16, pady=(6, 12))
        latest = next((item for item in folder.items if item.kind == "log"), None)
        if latest:
            strip = tk.Frame(body, bg=SURFACE)
            strip.pack(fill="x", padx=16, pady=(0, 8))
            self.latest_button = button(strip, "Preview latest log", lambda: self._read([latest]),
                                        bg=ACCENT_DARK, fg=ACCENT, pady=5)
            self.latest_button.pack(side="right", padx=6, pady=5)
            name = latest.name if len(latest.name) <= 44 else latest.name[:22] + "…" + latest.name[-20:]
            self.latest_label = label(strip, f"Latest log shown   ·   {name}", anchor="w", color=GREEN, size=9)
            self.latest_label.pack(side="left", fill="x", expand=True, padx=10)
        table = tk.Frame(body, bg=SURFACE)
        table.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        style = ttk.Style(self.frame)
        style.configure("Doctor.Treeview", background=SURFACE, foreground=FG, fieldbackground=SURFACE,
                        rowheight=max(28, int(self.frame.winfo_fpixels("20p"))), borderwidth=0,
                        font=(FONT, 10))
        style.map("Doctor.Treeview", background=[("selected", ACCENT_DARK)], foreground=[("selected", ACCENT)])
        style.configure("Doctor.Treeview.Heading", background=BORDER, foreground=FG, relief="flat",
                        font=(FONT, 9, "bold"), padding=5)
        style.map("Doctor.Treeview.Heading", background=[("active", BORDER)])
        self.tree = tree = ttk.Treeview(table, columns=("name", "kind", "when"), show="headings",
                                        style="Doctor.Treeview", selectmode="extended", height=3)
        for key, title, width in (("name", "Name", 290), ("kind", "Type", 110), ("when", "Modified", 170)):
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, stretch=key == "name", minwidth=80)
        scroll = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        tree.tag_configure("log", foreground=GREEN)
        tree.tag_configure("other", foreground=MUTED)
        kinds = {"folder": "Folder", "log": "Log", "text": "Text", "other": "Name only"}
        for index, item in enumerate(folder.items):
            try:
                stamp = datetime.fromtimestamp(item.modified).strftime("%d %b %Y   %H:%M")
            except (OSError, OverflowError, ValueError):
                stamp = ""
            tree.insert("", "end", iid=str(index), values=(item.name, kinds[item.kind], stamp), tags=(item.kind,))
        info = (f"Showing the first {files.MAX_ENTRIES} entries only. Use Choose files to pick another log."
                if folder.truncated else f"{len(folder.items)} items shown. No file contents opened."
                if folder.items else "No supported items here. Go back to choose another location.")
        self._wrap(body, info, color=MUTED, size=9).pack(fill="x", padx=16, pady=(0, 12))
        self.open_button = self._action("Preview files", self._selected, primary=True)
        self.names_button = self._action("Preview names", self._names)
        if not folder.items:
            self.names_button.configure(state="disabled")
        tree.bind("<<TreeviewSelect>>", self._selection)
        tree.bind("<Return>", self._selected)
        tree.bind("<Double-Button-1>", self._double)
        self._selection()
        tree.focus_set()

    def _double(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.selection() == (row,):
            self._selected()

    def _choices(self):
        folder = self.folders[-1]
        return [folder.items[int(i)] for i in self.tree.selection()]

    def _selection(self, event=None):
        items = self._choices()
        folder = len(items) == 1 and items[0].kind == "folder"
        valid = 1 <= len(items) <= files.MAX_FILES and all(i.kind in ("log", "text") for i in items)
        self.open_button.configure(text="Open folder" if folder else "Preview files",
                                   state="normal" if folder or valid else "disabled")
        self.names_button.configure(text="Preview names" if items else "Preview all names")
        self.notice.configure(text="Preview the names shown here without opening files." if not items else
                              "Open this folder or preview its name only." if folder else
                              "Preview the selected text or just the selected names." if valid else
                              "Only the selected names can be previewed together.")

    def _selected(self, event=None):
        if self.cancel or self.open_button.cget("state") == "disabled":
            return
        folder = self.folders[-1]
        items = self._choices()
        if len(items) == 1 and items[0].kind == "folder":
            self._open(folder.path / items[0].name)
        elif items:
            self._read(items)

    def _read(self, items):
        self._run(files.preview_files, tuple(self.folders[-1].path / item.name for item in items), self._preview)

    def _names(self):
        folder = self.folders[-1]
        selection = self._choices()
        if selection:
            folder = files.Folder(folder.path, tuple(selection), False)
        self._run(files.preview_names, folder, self._preview)

    def _editor(self, body):
        frame = tk.Frame(body, bg=SURFACE)
        frame.pack(fill="both", expand=True, padx=16, pady=(6, 12))
        self.text = tk.Text(frame, bg=SURFACE, fg=FG, insertbackground=FG, relief="flat", wrap="word",
                            font=("Consolas", 10), spacing1=2, height=3, width=20, padx=10, pady=8,
                            highlightthickness=0, selectbackground=ACCENT_DARK, undo=False, exportselection=False)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=scroll.set)
        self.text.pack(side="left", fill="both", expand=True)

    def _preview(self, item):
        self.previewing_log = False
        body = self._page("Private preview")
        self.review = Review(item)
        title = (f"Folder names only  ·  {item.count} items" if item.kind == "listing" else
                 "Text from one file" if item.count == 1 else f"Text from {item.count} files")
        if item.truncated:
            title += "  ·  Partial listing" if item.kind == "listing" else "  ·  Latest lines only"
        self._wrap(body, title, size=12, bold=True).pack(fill="x", padx=16, pady=(15, 6))
        if item.sources:
            names = [name if len(name) <= 44 else name[:22] + "…" + name[-20:] for name in item.sources]
            local = "   ·   ".join(f"{i}. {name}" for i, name in enumerate(names, 1))
            self.sources = self._wrap(body, "Local only   " + local, size=9, color=ACCENT)
            self.sources.pack(fill="x", padx=16, pady=(0, 5))
        note = "Some details were hidden. " if item.redacted else ""
        self.warning = self._wrap(body, note + "Remove any sensitive details the automatic checks missed.",
                                  color=MUTED)
        self.warning.pack(fill="x", padx=16)
        question = tk.Frame(body, bg=PANEL)
        question.pack(side="bottom", fill="x", padx=16, pady=(0, 16))
        label(question, "YOUR QUESTION", color=ACCENT, size=9, bold=True).pack(anchor="w", pady=(0, 5))
        self.use_last = button(question, "Use last question", self._reuse, pady=5)
        if not self.last_question:
            self.use_last.configure(state="disabled")
        self.use_last.pack(side="right", padx=(10, 0))
        self.goal = tk.Entry(question, font=(FONT, 10), bg=SURFACE, fg=FG, insertbackground=FG,
                             relief="flat", selectbackground=ACCENT_DARK)
        self.goal.pack(side="left", fill="both", expand=True, ipady=6)
        topic = "Anchorpoint" if self.anchorpoint else "the application"
        self.goal.insert(0, f"Which item might contain logs for {topic}?" if item.kind == "listing" else
                         f"What does this show about {topic}, and what should I try next?")
        self._editor(body)
        self.text.insert("1.0", item.text)
        self.send_button = self._action("Send to Doctor", self.send, primary=True)
        # The preview control can occupy the same screen position. Ignore
        # the second half of a double-click that opened this preview.
        self.send_button.configure(state="disabled")
        self.unlock = self.frame.after(650, self._enable_send)
        self.back = self._action("Discard", self._back)
        self.notice.configure(text="Send this text through the portal to OpenAI. Your question and Doctor’s "
                              "answer will be saved in chat.")
        self.text.focus_set()

    def _enable_send(self):
        self.unlock = None
        if not self.closed and self.review and not self.cancel:
            self.send_button.configure(state="normal")

    def _reuse(self):
        last = " ".join(self.last_question.split())[:MAX_GOAL]
        try:
            cleaned = files.redact(last)
        except files.FileProblem as exc:
            self.warning.configure(text=str(exc), fg="#ffc382")
            return
        self.goal.delete(0, "end")
        self.goal.insert(0, cleaned)
        self.goal.focus_set()

    def send(self):
        if self.closed or self.cancel or self.unlock or not self.review:
            return
        try:
            payload = self.review.approve(self.goal.get().strip(), self.text.get("1.0", "end-1c"))
        except files.FileProblem as exc:
            self.warning.configure(text=str(exc), fg="#ffc382")
            return
        # Transfer the frozen submission once and destroy all local preview widgets.
        review, self.review = self.review, None
        self.stop(submission=(review, payload))
