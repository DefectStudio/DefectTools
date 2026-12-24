"""The Python/Tk desktop client. All widget access happens on the UI thread."""

from __future__ import annotations

import argparse
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from time import monotonic
from uuid import UUID
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import anchorpoint
from .file_access import FileProblem
from .file_help import Review
from .agent import AgentClient, DisconnectedAgent
from .credentials import delete_connection, load_connection, save_connection
from .portal import DEFAULT_PORTAL_URL, PortalAgent, PortalError, validate_portal_url
from .storage import InstanceLock, Message, Session, Store, default_data_dir, timestamp


BG = "#12141c"
PANEL = "#191c27"
SURFACE = "#202432"
BORDER = "#2d3243"
FG = "#eceef6"
MUTED = "#a0a8bd"
ACCENT = "#bba7ff"
ACCENT_DARK = "#2b2542"
GREEN = "#8edbc5"
FONT = "Segoe UI"


def label(parent, text="", *, color=FG, size=10, bold=False, **kwargs):
    return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                    font=(FONT, size, "bold" if bold else "normal"), **kwargs)


def button(parent, text, command, *, primary=False, **kwargs):
    options = dict(
        text=text, command=command, relief="flat", bd=0,
        bg=ACCENT if primary else SURFACE, fg=BG if primary else FG,
        activebackground="#cbbcff" if primary else BORDER,
        activeforeground=BG if primary else FG, disabledforeground=MUTED,
        font=(FONT, 10, "bold"), cursor="hand2", padx=14, pady=9,
        highlightthickness=1, highlightbackground=BORDER,
        highlightcolor=ACCENT,
    )
    options.update(kwargs)
    return tk.Button(parent, **options)


class ScrollPanel(tk.Frame):
    def __init__(self, parent, *, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=bg)
        self.window = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda event: self.canvas.itemconfigure(self.window, width=event.width))

    def wheel(self, event):
        # Bind only this panel and its rows; scrolling chat never scrolls sessions.
        if self.body.winfo_reqheight() > self.canvas.winfo_height():
            amount = -1 if event.delta > 0 or getattr(event, "num", None) == 4 else 1
            self.canvas.yview_scroll(amount * 3, "units")
        return "break"


class DoctorApp:
    def __init__(self, root: tk.Tk, store: Store, agent: AgentClient | None = None, *, portal_url=DEFAULT_PORTAL_URL):
        self.portal_url = validate_portal_url(portal_url)
        self.checking = False
        self.sign_in_needed = False
        self.recheck_timer = None
        self.root = root
        self.store = store
        self.agent = agent or DisconnectedAgent()
        self.sessions = store.list_sessions()
        self.session = self.sessions[0] if self.sessions else Session()
        preferences = store.preferences()
        for session in self.sessions:
            if session.id == preferences.get("last_session"):
                self.session = session
                break
        if not self.sessions:
            store.save(self.session)
            self.sessions.append(self.session)
        if isinstance(self.agent, PortalAgent):
            self.portal_url = self.agent.portal_url
            if not self._session_matches():
                self.session = Session(portal_profile=self.agent.profile)
                store.save(self.session)
                self.sessions.append(self.session)
            elif not self.session.portal_profile:
                self.session.portal_profile = self.agent.profile
                store.save(self.session)
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.reply_message: Message | None = None
        self.draft_timer = None
        self.poll_timer = None
        self.closed = False
        self.window_help = None
        self.window_available = False
        self.file_dialog = self.file_prompt = None
        self.files_available = False
        self.context_menu: tk.Menu | None = None
        self.search = tk.StringVar()
        self.status = tk.StringVar(value="Connect to Doctor to send messages. Local notes stay on this computer.")
        self.root.title("Defect Doctor")
        self.root.configure(bg=BG)
        self.root.geometry("1160x800")
        self.root.minsize(940, 660)
        geometry = preferences.get("geometry", "")
        if isinstance(geometry, str) and geometry:
            try:
                self.root.geometry(geometry)
            except tk.TclError:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._style()
        self._build()
        self._show_session()
        self.search.trace_add("write", lambda *_: self._render_sessions())
        self.root.bind("<Control-n>", lambda event: self.new_session())
        self.root.bind("<Control-f>", lambda event: self.search_entry.focus_set())
        self.root.bind("<Escape>", self._escape)
        self._poll()
        if isinstance(self.agent, PortalAgent):
            self._check_connection()
        if store.warnings:
            self.root.after_idle(lambda: messagebox.showwarning(
                "Some history could not be opened",
                "These files were left untouched:\n\n" + "\n".join(store.warnings[:8]), parent=root,
            ))

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Vertical.TScrollbar", background=BORDER, troughcolor=PANEL,
                        bordercolor=PANEL, arrowcolor=MUTED, width=9)
        style.map("Vertical.TScrollbar", background=[("active", MUTED)])
        if sys.platform == "win32":
            try:
                import ctypes
                self.root.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
                enabled = ctypes.c_int(1)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(enabled), 4)
            except (AttributeError, OSError):
                pass

    def _build(self):
        sidebar = tk.Frame(self.root, bg=PANEL, width=260)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Frame(self.root, bg=BORDER, width=1).pack(side="left", fill="y")
        brand = tk.Frame(sidebar, bg=PANEL)
        brand.pack(fill="x", padx=22, pady=(28, 24))
        mark = tk.Canvas(brand, width=34, height=34, bg=PANEL, highlightthickness=0)
        mark.pack(side="left", padx=(0, 10))
        mark.create_oval(1, 1, 33, 33, fill=ACCENT_DARK, outline=ACCENT)
        mark.create_line(17, 10, 17, 24, fill=ACCENT, width=3)
        mark.create_line(10, 17, 24, 17, fill=ACCENT, width=3)
        words = tk.Frame(brand, bg=PANEL)
        words.pack(side="left")
        label(words, "DEFECT", size=9, color=MUTED, bold=True).pack(anchor="w")
        label(words, "Doctor", size=17, bold=True).pack(anchor="w")
        self.new_button = button(sidebar, "+  New session", self.new_session, primary=True)
        self.new_button.pack(fill="x", padx=18, pady=(0, 18))
        label(sidebar, "SEARCH CONVERSATIONS", color=MUTED, size=8, bold=True).pack(anchor="w", padx=22)
        self.search_entry = tk.Entry(sidebar, textvariable=self.search, bg=SURFACE, fg=FG,
                                     insertbackground=ACCENT, relief="flat", font=(FONT, 10),
                                     highlightthickness=1, highlightbackground=BORDER,
                                     highlightcolor=ACCENT)
        self.search_entry.pack(fill="x", padx=18, pady=(8, 22), ipady=8)
        label(sidebar, "RECENT SESSIONS", color=MUTED, size=8, bold=True).pack(anchor="w", padx=22, pady=(0, 10))
        foot = tk.Frame(sidebar, bg=PANEL)
        foot.pack(side="bottom", fill="x", padx=18, pady=18)
        tk.Frame(foot, height=1, bg=BORDER).pack(fill="x", pady=(0, 16))
        self.connection_button = button(foot, "Connect to portal", self.connection_action)
        self.connection_button.pack(fill="x", pady=(0, 14))
        label(foot, "LOCAL HISTORY", color=GREEN, size=8, bold=True).pack(anchor="w")
        self.history_label = label(foot, color=MUTED, size=9)
        self.history_label.pack(anchor="w", pady=(5, 12))
        button(foot, "Open history folder", self.open_folder).pack(fill="x")
        self.session_panel = ScrollPanel(sidebar, bg=PANEL)
        self.session_panel.pack(fill="both", expand=True, padx=(10, 4))
        self.session_panel.canvas.bind("<MouseWheel>", self.session_panel.wheel)
        self.session_panel.canvas.bind("<Button-4>", self.session_panel.wheel)
        self.session_panel.canvas.bind("<Button-5>", self.session_panel.wheel)

        self.chat_scale = max(1, self.root.winfo_fpixels("1i") / 96)
        self.chat_fonts = {}
        self.chat_ratio = None
        main = self.main = tk.Frame(self.root, bg=BG)
        main.bind("<Configure>", self._fit_chat)
        main.pack(side="left", fill="both", expand=True)
        header = tk.Frame(main, bg=BG)
        header.pack(fill="x", padx=32, pady=(27, 20))
        left = tk.Frame(header, bg=BG)
        left.pack(side="left", fill="x", expand=True)
        label(left, "YOUR DEFECT SUPPORT DESK", color=MUTED, size=8, bold=True).pack(anchor="w")
        self.title_label = label(left, "New session", size=17, bold=True, anchor="w")
        self.title_label.pack(fill="x", pady=(7, 0))
        self.title_label.bind("<Configure>", lambda event: self.title_label.configure(wraplength=max(250, event.width - 5)))
        tk.Frame(main, height=1, bg=BORDER).pack(fill="x")

        connection = tk.Frame(main, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        connection.pack(fill="x", padx=32, pady=(18, 0))
        access = tk.Frame(connection, bg=PANEL)
        access.pack(side="right", padx=(6, 14))
        label(access, "COMPUTER ACCESS", color=MUTED, size=8, bold=True).pack(pady=(0, 4))
        self.access_button = button(access, "Share window", self.open_window_help, state="disabled", pady=4)
        self.access_button.pack(side="left")
        self.file_button = button(access, "Files & logs", self.open_file_help, state="disabled", pady=4)
        self.file_button.pack(side="left", padx=(6, 0))
        self.retry_button = button(connection, "Retry", self._check_connection)
        details = tk.Frame(connection, bg=PANEL)
        details.pack(side="left", fill="x", expand=True, padx=16, pady=12)
        self.connection_label = label(details, color=GREEN, size=10, bold=True)
        self.connection_label.pack(anchor="w")
        self.status_label = label(details, textvariable=self.status, size=9, color=MUTED,
                                  anchor="w", justify="left", wraplength=460)
        self.status_label.pack(fill="x", pady=(4, 0))
        details.bind("<Configure>", lambda event: self.status_label.configure(wraplength=max(150, event.width - 4)))

        self.content = tk.Frame(main, bg=BG)
        self.welcome = tk.Frame(self.content, bg=BG)
        self._build_welcome()
        self.transcript_frame = tk.Frame(self.content, bg=BG)
        self.transcript = tk.Text(self.transcript_frame, bg=BG, fg=FG, relief="flat", bd=0,
                                  wrap="word", font=(FONT, 11), padx=8, pady=14, cursor="arrow",
                                  selectbackground=ACCENT_DARK, selectforeground=FG, state="disabled",
                                  highlightthickness=0, spacing1=4, spacing3=12)
        scroll = ttk.Scrollbar(self.transcript_frame, orient="vertical", command=self.transcript.yview)
        self.transcript.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.transcript.pack(side="left", fill="both", expand=True)
        self.transcript.tag_configure("user", foreground=ACCENT, font=(FONT, 9, "bold"), spacing1=18, spacing3=4)
        self.transcript.tag_configure("assistant", foreground=GREEN, font=(FONT, 9, "bold"), spacing1=18, spacing3=4)
        self.transcript.tag_configure("body", lmargin1=0, lmargin2=0, spacing3=18)
        self.transcript.bind("<Control-a>", self._select_transcript)
        self.transcript.bind("<Control-c>", self._copy_transcript)
        # The inline permission row changes the available height after the
        # reply is rendered. Keep its final question next to the buttons.
        self.transcript.bind("<Configure>", self._fit_transcript)

        bottom = tk.Frame(main, bg=BG)
        # Reserve space for typing before the scrollable transcript requests
        # its natural height. Only the transcript should shrink in a short window.
        bottom.pack(side="bottom", fill="x", padx=32, pady=(10, 16))
        self.content.pack(fill="both", expand=True, padx=32, pady=(18, 0))
        self.prompt_host = tk.Frame(bottom, bg=BG)
        self.composer_border = tk.Frame(bottom, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER)
        self.composer_border.pack(fill="x")
        self.composer = tk.Text(self.composer_border, height=3, wrap="word", bg=SURFACE, fg=FG,
                                insertbackground=ACCENT, relief="flat", bd=0, padx=16, pady=13,
                                font=(FONT, 11), undo=True, selectbackground=ACCENT_DARK,
                                highlightthickness=0)
        self.composer.pack(fill="x")
        self.composer.bind("<Return>", self._enter)
        self.composer.bind("<Shift-Return>", lambda event: None)
        self.composer.bind("<Control-Return>", self._enter)
        self.composer.bind("<<Modified>>", self._draft_changed)
        self.composer.bind("<FocusIn>", lambda event: self.composer_border.configure(highlightbackground=ACCENT))
        self.composer.bind("<FocusOut>", lambda event: self.composer_border.configure(highlightbackground=BORDER))
        composer_actions = tk.Frame(self.composer_border, bg=SURFACE)
        composer_actions.pack(fill="x", padx=13, pady=(0, 11))
        self.action_button = button(composer_actions, "Save locally", self._primary_action, primary=True, pady=5)
        self.stop_button = button(composer_actions, "Stop waiting  ■", self.stop_reply, primary=True, pady=5)
        self.hint = label(composer_actions, color=MUTED, size=9, anchor="w", justify="left", wraplength=370)
        self.hint.pack(side="left", fill="x", expand=True)
        self.hint.bind("<Configure>", lambda event: self.hint.configure(wraplength=max(100, event.width - 4)))

    def _fit_chat(self, event=None):
        """Keep the composer and the last line visible on short, high-DPI displays."""
        ratio = round(max(1, min(self.chat_scale, self.main.winfo_width() / 700,
                                 self.main.winfo_height() / 660)), 2)
        if self.chat_ratio == ratio and event is not None:
            return
        self.chat_ratio = ratio
        self.chat_fonts = {w: spec for w, spec in self.chat_fonts.items() if w.winfo_exists()}
        pending = self.main.winfo_children()
        while pending:
            widget = pending.pop()
            pending.extend(widget.winfo_children())
            if not isinstance(widget, (tk.Button, tk.Label, tk.Text)):
                continue
            if widget not in self.chat_fonts:
                face, size, *style = widget.tk.splitlist(widget.cget("font"))
                self.chat_fonts[widget] = (face, int(size), style)
            face, size, style = self.chat_fonts[widget]
            widget.configure(font=(face, -round(size * ratio * 96 / 72), *style))
        for role in ("user", "assistant"):
            self.transcript.tag_configure(role, font=(FONT, -round(12 * ratio), "bold"))

    def _build_welcome(self):
        center = tk.Frame(self.welcome, bg=BG)
        center.place(relx=.5, rely=.48, anchor="center", relwidth=.90)
        label(center, "+", color=ACCENT, size=32).pack()
        label(center, "How can I help?", size=16, bold=True).pack(pady=(4, 8))
        label(center, "Describe what happened and what you were trying to do.", color=MUTED,
              size=10, wraplength=420, justify="center").pack()

    def _select_transcript(self, event=None):
        self.transcript.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _copy_transcript(self, event=None):
        try:
            content = self.transcript.get("sel.first", "sel.last")
        except tk.TclError:
            return "break"
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        return "break"

    def _render_sessions(self):
        for child in self.session_panel.body.winfo_children():
            child.destroy()
        query = self.search.get().casefold().strip()
        visible = 0
        for session in sorted(self.sessions, key=lambda item: item.updated_at, reverse=True):
            haystack = session.title + " " + " ".join(message.content for message in session.messages)
            if query and query not in haystack.casefold():
                continue
            visible += 1
            selected = session.id == self.session.id
            bg = ACCENT_DARK if selected else PANEL
            row = tk.Frame(self.session_panel.body, bg=bg, cursor="hand2", padx=12, pady=12)
            row.pack(fill="x", pady=3, padx=(0, 4))
            title = label(row, session.title, color=FG if selected else MUTED, size=10,
                          bold=selected, wraplength=194, justify="left", anchor="w")
            title.pack(fill="x")
            count = len(session.messages)
            try:
                date = datetime.fromisoformat(session.updated_at).astimezone().strftime("%b %d")
            except ValueError:
                date = ""
            detail = label(row, f"{date}  ·  {count} message{'s' if count != 1 else ''}", color=MUTED, size=8)
            detail.pack(anchor="w", pady=(6, 0))
            for widget in (row, title, detail):
                widget.bind("<Button-1>", lambda event, item=session: self.select_session(item))
                widget.bind("<Button-3>", lambda event, item=session: self.session_menu(item))
                widget.bind("<MouseWheel>", self.session_panel.wheel)
                widget.bind("<Button-4>", self.session_panel.wheel)
                widget.bind("<Button-5>", self.session_panel.wheel)
        if not visible:
            label(self.session_panel.body, "No matching sessions", color=MUTED, size=10).pack(pady=20)

    def _render_transcript(self):
        if not self.session.messages:
            self.transcript_frame.pack_forget()
            self.welcome.pack(fill="both", expand=True)
            return
        self.welcome.pack_forget()
        self.transcript_frame.pack(fill="both", expand=True)
        self.transcript.configure(state="normal")
        self.transcript.delete("1.0", "end")
        for message in self.session.messages:
            time = datetime.fromisoformat(message.created_at).astimezone().strftime("%I:%M %p").lstrip("0")
            who = "YOU" if message.role == "user" else self.agent.name.upper()
            self.transcript.insert("end", f"{who}    {time}\n", message.role)
            self.transcript.insert("end", message.content + "\n", "body")
        self.transcript.configure(state="disabled")
        self.transcript.yview_moveto(1.0)

    def _fit_transcript(self, event=None):
        if self.file_prompt or self.busy:
            self.transcript.yview_moveto(1.0)

    def _show_session(self):
        self._dismiss_prompt()
        self.log_topic_until = 0
        if self.draft_timer is not None:
            self.root.after_cancel(self.draft_timer)
            self.draft_timer = None
        self.composer.configure(state="normal")
        self.title_label.configure(text=self.session.title)
        self.composer.delete("1.0", "end")
        self.composer.insert("1.0", self.session.draft)
        self.composer.edit_modified(False)
        self.composer.edit_reset()
        self._render_sessions()
        self._render_transcript()
        self._refresh_controls()
        self.composer.focus_set()

    def _draft_changed(self, event=None):
        if not self.composer.edit_modified():
            return
        self.composer.edit_modified(False)
        if self.draft_timer is not None:
            self.root.after_cancel(self.draft_timer)
        self.draft_timer = self.root.after(400, self._save_draft)
        self._draft_action()

    def _persist(self, session: Session) -> bool:
        try:
            self.store.save(session)
            return True
        except OSError as exc:
            self.status.set("Could not save to disk. Keep this window open and try again.")
            messagebox.showerror("History could not be saved", str(exc), parent=self.root)
            return False

    def _save_draft(self) -> bool:
        if self.draft_timer is not None:
            self.root.after_cancel(self.draft_timer)
            self.draft_timer = None
        draft = self.composer.get("1.0", "end-1c")
        old = self.session.draft
        old_profile, old_retry = self.session.portal_profile, self.session.retry_id
        if draft.strip() != old.strip():
            self.session.retry_id = ""
        if not draft.strip():
            self.session.retry_id = ""
        self.session.draft = draft
        # Also retries an earlier failed reply save before leaving this session.
        if not self._persist(self.session):
            self.session.draft = old
            self.session.portal_profile, self.session.retry_id = old_profile, old_retry
            return False
        return True

    def select_session(self, session: Session):
        if self.busy or self.file_dialog or session.id == self.session.id or not self._save_draft():
            return
        self.session = session
        self.status.set("Conversation restored from this computer.")
        self._show_session()

    def new_session(self):
        if self.busy or self.file_dialog or not self._save_draft():
            return
        self._dismiss_prompt()
        if not self.session.messages and not self.session.draft and self._session_matches():
            self.search.set("")
            self.composer.focus_set()
            return
        session = Session(portal_profile=self.agent.profile if isinstance(self.agent, PortalAgent) else "")
        if not self._persist(session):
            return
        self.session = session
        self.sessions.append(session)
        self.search.set("")
        self.status.set("New session. Your other conversations are saved.")
        self._show_session()

    def _enter(self, event=None):
        self.submit()
        return "break"

    def _session_matches(self):
        if not isinstance(self.agent, PortalAgent):
            return not self.session.portal_profile and not self.session.pending_id
        if self.session.portal_profile:
            return self.session.portal_profile == self.agent.profile
        if self.session.messages:
            try:
                return self.agent.has_chat(self.session.messages[0].id)
            except PortalError:
                return False
        return not self.session.draft

    def _can_share(self, *, files=False):
        return (sys.platform == "win32" and isinstance(self.agent, PortalAgent)
                and self.agent.portal_url == DEFAULT_PORTAL_URL and self.agent.connected
                and (self.files_available if files else self.window_available)
                and self.file_dialog is None and self.window_help is None
                and self._session_matches() and not self.session.pending_id
                and not (self.busy or self.checking or self.closed or self.sign_in_needed))

    def _draft_action(self):
        if (self.busy or self.checking or self.sign_in_needed or self.session.pending_id
                or not self.agent.connected or not isinstance(self.agent, PortalAgent)
                or not self._session_matches()):
            return
        content = self.composer.get("1.0", "end-1c").strip()
        direct = anchorpoint.requested(content, in_context=monotonic() < self.log_topic_until)
        if direct and self._can_share(files=True):
            action, hint = "Review log", "Sends filtered ap.log to OpenAI once. The answer stays in chat."
        elif direct:
            action, hint = "Review log", "File review unavailable. Nothing will be read."
        else:
            action, hint = "Send", "Enter to send  ·  Shift+Enter for a new line"
        self.action_button.configure(text=action)
        self.hint.configure(text=hint)

    def _escape(self, event=None):
        if self.busy:
            self.stop_reply()
        elif self.file_dialog:
            self.file_dialog.stop()
        elif self.file_prompt:
            self._dismiss_prompt()
            self.composer.focus_set()

    def _dismiss_prompt(self):
        if self.file_prompt is not None:
            self.file_prompt.close()
            self.prompt_host.pack_forget()
            self.file_prompt = None
            self._fit_chat()

    def _offer_log(self, *, missing=False):
        from .file_dialog import FilePrompt

        self._dismiss_prompt()

        def allow():
            if self.file_prompt is prompt and not prompt.unlock and self._can_share(files=True):
                self._send_turn("Check my Anchorpoint log.", review="anchorpoint", keep_draft=True)

        def decline():
            self._dismiss_prompt()
            self.status.set("Nothing was shared. Continue in chat when you’re ready.")
            self.composer.focus_set()

        prompt = FilePrompt(self.prompt_host, allow, decline, self.open_file_help, missing=missing)
        self.file_prompt = prompt
        self.prompt_host.pack(fill="x", before=self.composer_border)
        self._fit_chat()
        self.transcript.after_idle(self._fit_transcript)

    def open_file_help(self):
        if not self._can_share(files=True):
            return
        from .file_dialog import FilePanel

        self._dismiss_prompt()
        # Manual selection uses the existing right-hand column. The chat is
        # still mounted, so its draft, scroll position and text survive Back.
        self.main.pack_forget()
        self.new_button.configure(state="disabled")

        def ended(submission):
            self.file_dialog = None
            self.main.pack(side="left", fill="both", expand=True)
            self.new_button.configure(state="normal")
            self._refresh_controls()
            self.composer.focus_set()
            if submission is not None and self._can_share(files=True):
                self._send_turn(submission[1]["goal"], review=submission, keep_draft=True)

        recent = self.session.messages[-4:]
        question = next((m.content for m in reversed(recent) if m.role == "user"), "")
        is_anchorpoint = any("anchorpoint" in m.content.casefold().replace(" ", "") for m in recent)
        self.file_dialog = FilePanel(self.root, ended, last_question=question, anchorpoint=is_anchorpoint)
        self._refresh_controls()

    def open_window_help(self):
        self._dismiss_prompt()
        if self.window_help is not None:
            self.window_help.stop()
            return
        if not self._can_share():
            return
        try:
            from .window_dialog import WindowDialog
            from .win32_window import WindowsDriver
        except (ImportError, OSError, AttributeError):
            messagebox.showerror("Window help unavailable", "This PC could not load window sharing.", parent=self.root)
            return

        def ended():
            self.window_help = None
            self._refresh_controls()

        last_question = next((message.content for message in reversed(self.session.messages)
                              if message.role == "user"), "")
        self.window_help = WindowDialog(self.root, self.agent, WindowsDriver(), ended, last_question=last_question)
        self._refresh_controls()

    def _refresh_controls(self):
        online = isinstance(self.agent, PortalAgent)
        ready = self.agent.connected and not self.checking
        matches = self._session_matches()
        pending = bool(self.session.pending_id)
        active = self.busy or self.checking
        sharing = self.window_help is not None
        self.access_button.configure(text="Stop" if sharing else "Share window",
                                     state="normal" if sharing or self._can_share() else "disabled")
        self.file_button.configure(state="normal" if self._can_share(files=True) else "disabled")
        self.connection_button.configure(
            text="Checking…" if self.checking else "Sign in again" if self.sign_in_needed else
                 "Disconnect portal" if online else "Connect to portal",
            state="disabled" if active or self.file_dialog else "normal")
        self.retry_button.pack_forget()
        if online and not active and not ready and not self.sign_in_needed:
            self.retry_button.pack(side="right", padx=(10, 0))
        self.action_button.pack_forget()
        if not self.busy:
            if not matches:
                action = "New session"
            elif pending:
                action = "Check reply"
            elif self.sign_in_needed or self.checking or (online and not ready):
                action = "Save draft"
            else:
                action = "Send" if ready else "Save locally"
            self.action_button.configure(text=action, state="disabled" if pending and matches and not ready
                                         else "normal")
            self.action_button.pack(side="right", before=self.hint, padx=(8, 0))
        if self.checking:
            title, color = "Checking connection…", MUTED
        elif self.sign_in_needed:
            title, color = "Sign-in required", ACCENT
        elif online and not ready:
            title, color = "Doctor unavailable", "#ffc382"
        elif ready:
            title, color = "Doctor online", GREEN
        else:
            title, color = "Local only", MUTED
        self.connection_label.configure(text="●  " + title, fg=color)
        self.history_label.configure(text="Also saved on this computer" if online else "Saved on this computer")
        self.composer.configure(state="disabled" if self.busy or pending or not matches else "normal")
        if self.busy:
            hint = "Esc to stop waiting"
        elif not matches:
            hint = "Saved history  ·  Start a new session to write"
        elif pending:
            hint = "Waiting for confirmation  ·  No automatic resend"
        elif self.checking or self.sign_in_needed or (online and not ready):
            hint = "Draft stays here until you send it"
        elif ready:
            hint = "Enter to send  ·  Shift+Enter for a new line"
        else:
            hint = "Enter to save  ·  Shift+Enter for a new line"
        self.hint.configure(text=hint)
        self._draft_action()

    def _primary_action(self):
        if self.busy:
            return
        if not self._session_matches():
            self.new_session()
        elif self.session.pending_id:
            if self.agent.connected and not self.checking:
                self._start_reply(check_only=True)
        else:
            self.submit()

    def _check_connection(self, agent=None):
        if self.busy or self.checking or self.closed:
            return
        agent = agent or self.agent
        if not isinstance(agent, PortalAgent):
            return
        self._cancel_recheck()
        self.checking = True
        self.status.set("Checking portal access and Doctor availability…")
        self._refresh_controls()
        events = self.events

        def work():
            try:
                result = agent.status()
                if type(result.get("connected")) is not bool:
                    raise PortalError("Could not verify Doctor’s status.", kind="offline")
                events.put(("connection", (agent, result)))
            except Exception as exc:
                events.put(("connection_error", (agent, exc)))

        threading.Thread(target=work, daemon=True, name="defect-doctor-connect").start()

    def _cancel_recheck(self):
        if self.recheck_timer is not None:
            self.root.after_cancel(self.recheck_timer)
            self.recheck_timer = None

    def _schedule_recheck(self):
        self._cancel_recheck()
        if isinstance(self.agent, PortalAgent) and not self.sign_in_needed and not self.agent.connected:
            self.recheck_timer = self.root.after(30000, self._check_connection)

    def _unavailable(self, error):
        self.agent.connected = False
        self.sign_in_needed = getattr(error, "kind", "") == "auth"
        if self.sign_in_needed:
            self._cancel_recheck()
            try:
                delete_connection(self.store.directory)
            except OSError:
                self.status.set("Sign in again. The old key could not be removed from disk.")
                return
        self.status.set(str(error))
        self._schedule_recheck()

    def _connected(self, agent, result):
        self._dismiss_prompt()
        self.log_topic_until = 0
        self.checking = False
        if agent is not self.agent:
            if not self._save_draft():
                self._refresh_controls()
                return
            try:
                save_connection(self.store.directory, agent.portal_url, agent.token)
            except (OSError, ValueError, RuntimeError) as exc:
                self.status.set(f"Could not save the desktop key. {exc}")
                self._refresh_controls()
                return
            self.agent = agent
            if not self._session_matches():
                self.new_session()
            elif not self.session.messages:
                self.session.portal_profile = agent.profile
                self._persist(self.session)
        self.sign_in_needed = False
        agent.connected = result.get("connected") is True
        self.window_available = result.get("window_help") is True
        self.files_available = result.get("file_help") is True
        self._refresh_controls()
        if not agent.connected:
            self.status.set("Signed in. Doctor is unavailable. Drafts stay here until you send them.")
            self._schedule_recheck()
        elif not self._session_matches():
            self.status.set("This history stays on this computer. Start a new session to chat with Doctor.")
        elif self.session.pending_id:
            self._start_reply(check_only=True)
        else:
            self.status.set("Connected through the team portal. Nothing is being shared.")
            self.composer.focus_set()

    def connection_action(self):
        if self.busy or self.checking or self.file_dialog:
            return
        if isinstance(self.agent, PortalAgent) and not self.sign_in_needed:
            if not messagebox.askyesno("Disconnect Doctor", "Remove the saved key from this app? History stays on this PC. "
                                       "You can also revoke the key in the portal.", parent=self.root):
                return
            if not self._save_draft():
                return
            try:
                delete_connection(self.store.directory)
            except OSError as exc:
                messagebox.showerror("Could not disconnect", str(exc), parent=self.root)
                return
            self._cancel_recheck()
            self.agent = DisconnectedAgent()
            if self.session.messages or self.session.draft or self.session.portal_profile:
                self.new_session()
            self.status.set("Disconnected. New messages stay on this computer.")
            self._refresh_controls()
            return
        url = self.portal_url
        try:
            webbrowser.open(url + "/doctor/desktop/")
        except (OSError, webbrowser.Error):
            pass  # The dialog also shows the address for manual sign-in.
        token = simpledialog.askstring("Connect to Doctor", f"Create a desktop key at {url}/doctor/desktop/\n"
                                       "Paste the key here. Never share it in a chat.", show="*", parent=self.root)
        if token is None:
            return
        try:
            agent = PortalAgent(url, token.strip(), self.store.directory)
        except ValueError as exc:
            messagebox.showerror("Invalid desktop key", str(exc), parent=self.root)
            return
        self._check_connection(agent)

    def submit(self):
        if self.busy or self.file_dialog or self.session.pending_id or not self._session_matches():
            return
        raw = self.composer.get("1.0", "end-1c")
        content = raw.strip()
        if not content:
            return
        online = isinstance(self.agent, PortalAgent)
        if self.checking or self.sign_in_needed or (online and not self.agent.connected):
            if self._save_draft():
                self.status.set("Draft saved locally. Check the connection before sending.")
            return
        if online and (len(content) > 8000 or "\x00" in content):
            self._save_draft()
            self.status.set("Use up to 8,000 characters per message. Your draft is saved.")
            return
        # Only a fresh local submission can bypass the one-time consent prompt.
        if online and anchorpoint.requested(content, in_context=monotonic() < self.log_topic_until):
            if not self._can_share(files=True):
                self.status.set("File review is unavailable. Nothing was read or sent.")
                return
            self._send_turn(content, review="anchorpoint")
            return
        self._send_turn(content)

    def _send_turn(self, content, *, review=None, keep_draft=False):
        online = isinstance(self.agent, PortalAgent)
        self._dismiss_prompt()
        if not self._save_draft():
            return
        session = self.session
        old = session.title, session.updated_at, session.draft, session.retry_id
        turn = session.add("user", content)
        if online:
            if review is not None:
                session.pending_review = True
                if review != "anchorpoint":
                    turn.id = str(UUID(review[1]["request_id"]))
            elif session.retry_id:
                turn.id = session.retry_id
            session.portal_profile = self.agent.profile
            session.pending_id = turn.id
            session.retry_id = ""
        if not keep_draft:
            session.draft = ""
        if not self._persist(session):
            session.messages.pop()
            session.title, session.updated_at, session.draft, session.retry_id = old
            session.pending_id = ""
            session.pending_review = False
            return
        if not keep_draft:
            self.composer.delete("1.0", "end")
            self.composer.edit_modified(False)
            self.composer.edit_reset()
        self.title_label.configure(text=session.title)
        self._render_sessions()
        self._render_transcript()
        if not self.agent.connected:
            self.status.set("Saved locally. Doctor is disconnected, so no message has been sent.")
            return
        self._start_reply(review=review)

    def _start_reply(self, *, check_only=False, review=None):
        self.busy = True
        self.fresh_reply = not check_only and review is None
        self.log_topic_until = 0
        self.cancel = threading.Event()
        self.reply_message = None
        self.new_button.configure(state="disabled")
        self._refresh_controls()
        self.stop_button.configure(text="Stop waiting  ■")
        self.stop_button.pack(side="right", before=self.hint, padx=(8, 0))
        if review is not None:
            self.status.set("Reading the current Anchorpoint log…" if review == "anchorpoint"
                            else "Doctor is reviewing your selection…")
        else:
            self.status.set("Checking the portal for your reply…" if check_only else f"{self.agent.name} is replying…")
        messages = tuple(Message(item.role, item.content, item.created_at, item.id) for item in self.session.messages)
        cancel, events, agent = self.cancel, self.events, self.agent

        def work():
            try:
                if review is not None:
                    self._review_turn(agent, messages, review, cancel, events)
                    return
                replies = (agent.reply(messages, cancel, check_only=check_only) if isinstance(agent, PortalAgent)
                           else agent.reply(messages, cancel))
                for delta in replies:
                    if cancel.is_set():
                        break
                    if not isinstance(delta, str):
                        raise TypeError("The agent adapter returned a non-text response.")
                    if delta:
                        events.put(("chunk", delta))
                events.put(("done", None))
            except Exception as exc:
                events.put(("error", exc))

        threading.Thread(target=work, daemon=True, name="defect-doctor-agent").start()

    @staticmethod
    def _review_turn(agent, messages, submission, cancel, events):
        # No raw evidence enters Message, Session, the UI event queue or a retry.
        if submission == "anchorpoint":
            try:
                if cancel.is_set():
                    raise FileProblem("Cancelled")
                item = anchorpoint.current_log()
                review = Review(item)
                payload = review.approve(anchorpoint.QUESTION, item.text, turn_id=messages[-1].id)
            except (FileProblem, OSError):
                events.put(("file_missing", None))
                return
        else:
            review, payload = submission
        try:
            if cancel.is_set():
                raise PortalError("Cancelled before sending.")
            events.put(("reviewing", None))
            result = agent.review_in_chat(messages, cancel, payload)
            try:
                advice = review.receive(result)
            except FileProblem:
                raise PortalError("Could not verify this answer.", delivery="unknown") from None
            if not cancel.is_set():
                events.put(("chunk", advice))
            events.put(("done", None))
        finally:
            review.stop()

    def _discard_review_turn(self):
        session = self.session
        if session.pending_review and session.pending_id:
            session.messages.pop()
            session.pending_id = ""
            session.pending_review = False
            if not session.messages:
                session.title = "New session"
                self.title_label.configure(text=session.title)
            self._render_transcript()

    def _portal_error(self, error):
        delivery = getattr(error, "delivery", "unknown")
        kind = getattr(error, "kind", "")
        if kind in ("offline", "auth"):
            self._unavailable(error)
        if delivery == "unsent" and self.session.pending_review:
            self._discard_review_turn()
            self.status.set("File review cancelled. Nothing was sent." if self.cancel.is_set() else
                            "Doctor couldn’t complete the file review. Nothing will be retried automatically.")
            return
        if delivery == "unsent":
            # Never count a rejected turn as portal history. Explicit retries keep the same ID.
            session = self.session
            draft = session.messages.pop()
            session.pending_id = ""
            session.draft = draft.content
            session.retry_id = draft.id
            self.composer.configure(state="normal")
            self.composer.delete("1.0", "end")
            self.composer.insert("1.0", session.draft)
            self.composer.edit_modified(False)
            self._render_transcript()
            self.status.set(f"Not sent. {error} Your draft is saved.")
        elif delivery == "accepted":
            self.session.pending_review = False
            self.session.pending_id = ""
            self.status.set(str(error))
        else:
            self.status.set(f"{error} Check the reply before sending again.")

    def _poll(self):
        if self.closed:
            return
        changed = False
        completed = None
        for _ in range(200):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "connection":
                self._connected(*value)
            elif kind == "connection_error":
                self.checking = False
                agent, error = value
                if agent is self.agent:
                    self._unavailable(error)
                else:
                    self.status.set(f"Could not connect. {error}")
                self._refresh_controls()
            elif kind == "reviewing" and not self.cancel.is_set():
                self.status.set("Doctor is reviewing the text… A sent request can’t be recalled.")
            elif kind == "chunk" and not self.cancel.is_set():
                if self.reply_message is None:
                    self.session.pending_review = False
                    self.session.pending_id = ""
                    self.reply_message = self.session.add("assistant", "")
                self.reply_message.content += str(value)
                self.session.updated_at = timestamp()
                changed = True
            elif kind in ("done", "error", "file_missing"):
                completed = (kind, value)
                break
        if changed:
            self._render_transcript()
        if completed is not None:
            self.busy = False
            self.new_button.configure(state="normal")
            self.composer.configure(state="normal")
            self.stop_button.pack_forget()
            kind, value = completed
            online = isinstance(self.agent, PortalAgent)
            if kind == "file_missing":
                self._discard_review_turn()
                self.status.set("No log was sent.")
                if not self.cancel.is_set() and self._can_share(files=True):
                    self._offer_log(missing=True)
            elif kind == "error" and online:
                self._portal_error(value)
            elif kind == "error":
                self.status.set(f"Agent connection failed: {value}. Your conversation is saved.")
                messagebox.showerror("Agent connection failed", f"{value}\n\nYour conversation is saved.", parent=self.root)
            elif self.cancel.is_set():
                self.status.set("Stopped waiting. Check the reply to see whether Doctor finished." if online
                                else "Reply stopped. The conversation is saved.")
            elif self.reply_message is None:
                self.status.set("No reply received. Your message is saved.")
            else:
                self.status.set("Reply saved in the portal and on this computer." if online
                                else "Conversation saved on this computer.")
            self._persist(self.session)
            self._render_sessions()
            self._refresh_controls()
            self.composer.focus_set()
            if (online and kind == "done" and self.fresh_reply and not self.cancel.is_set()
                    and self.reply_message and self._can_share(files=True)):
                last = self.session.messages[-2]
                if last.role == "user" and anchorpoint.establishes_topic(last.content):
                    # One recent local turn can disambiguate "get the logs".
                    self.log_topic_until = monotonic() + 300
                if anchorpoint.proposed(self.reply_message.content):
                    self._offer_log()
        self.poll_timer = self.root.after(60, self._poll)

    def stop_reply(self):
        if self.busy:
            self.cancel.set()
            self.status.set("Stopping reply…")
            self.stop_button.configure(text="Stopping…")

    def session_menu(self, session: Session):
        if self.busy or self.file_dialog:
            return
        self.select_session(session)
        if self.session.id != session.id:
            return
        if self.context_menu is None:
            self.context_menu = tk.Menu(self.root, tearoff=False, bg=SURFACE, fg=FG,
                                        activebackground=ACCENT_DARK, activeforeground=FG, bd=0)
            self.context_menu.add_command(label="Rename session…", command=self.rename_session)
            self.context_menu.add_command(label="Export conversation…", command=self.export_session)
        menu = self.context_menu
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()

    def rename_session(self):
        if self.busy:
            return
        title = simpledialog.askstring("Rename session", "Session name:", initialvalue=self.session.title, parent=self.root)
        if not title or not title.strip():
            return
        old = self.session.title
        self.session.title = " ".join(title.split())[:100]
        if self._persist(self.session):
            self.title_label.configure(text=self.session.title)
            self._render_sessions()
        else:
            self.session.title = old

    def export_session(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="Export conversation",
                                           defaultextension=".txt", filetypes=[("Text file", "*.txt")],
                                           initialfile="defect-doctor-conversation.txt")
        if not path:
            return
        lines = [self.session.title, "=" * len(self.session.title), ""]
        for message in self.session.messages:
            who = "You" if message.role == "user" else self.agent.name
            lines.extend([f"{who} ({message.created_at})", message.content, ""])
        try:
            Path(path).write_text("\n".join(lines), encoding="utf-8")
            self.status.set("Conversation exported.")
        except OSError as exc:
            messagebox.showerror("Export failed", str(exc), parent=self.root)

    def open_folder(self):
        try:
            if sys.platform == "win32":
                os.startfile(self.store.directory)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(self.store.directory)])
        except OSError as exc:
            messagebox.showerror("Could not open history folder", str(exc), parent=self.root)

    def close(self):
        self._dismiss_prompt()
        if self.file_dialog is not None:
            self.file_dialog.stop()
        if self.window_help is not None:
            self.window_help.stop()
        if not self._save_draft():
            return
        try:
            self.store.save_preferences({"last_session": self.session.id, "geometry": self.root.geometry()})
        except OSError as exc:
            messagebox.showerror("Could not save settings", str(exc), parent=self.root)
            return
        self.cancel.set()
        self.closed = True
        self._cancel_recheck()
        if self.poll_timer is not None:
            self.root.after_cancel(self.poll_timer)
        self.root.destroy()


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Defect Doctor desktop chat client")
    parser.add_argument("--data-dir", type=Path, help="Override the local history directory")
    parser.add_argument("--portal", type=validate_portal_url, default=DEFAULT_PORTAL_URL,
                        help="Team portal origin. Use a separate data folder for staging.")
    args = parser.parse_args(argv)
    if args.portal != DEFAULT_PORTAL_URL and not args.data_dir:
        parser.error("Use --data-dir with a test portal to keep accounts separate.")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    root.withdraw()
    lock = None
    try:
        store = Store(args.data_dir or default_data_dir())
        lock = InstanceLock(store.directory)
        try:
            saved_connection = load_connection(store.directory)
        except ValueError as exc:
            saved_connection = None
            warning = str(exc)
            root.after_idle(lambda: messagebox.showwarning("Portal connection needs attention", warning, parent=root))
        agent = PortalAgent(saved_connection[0], saved_connection[1], store.directory) if saved_connection else None
        if agent and agent.portal_url != args.portal:
            raise RuntimeError("This folder belongs to a different portal. Select its original portal or a separate folder.")
        DoctorApp(root, store, agent=agent, portal_url=args.portal)
        root.deiconify()
        root.mainloop()
    except (OSError, RuntimeError) as exc:
        messagebox.showerror("Defect Doctor could not start", str(exc), parent=root)
        root.destroy()
    finally:
        if lock is not None:
            lock.close()


if __name__ == "__main__":
    main()
