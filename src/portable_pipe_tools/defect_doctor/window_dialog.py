"""A local window picker and a separate review step for each action."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from .app import ACCENT, BG, BORDER, FG, FONT, GREEN, MUTED, PANEL, SURFACE, button, label
from .portal import PortalError
from .window_help import ACTIONS, MAX_AGE, MAX_GOAL, Review, Snapshot, WindowError, clean_text


def _worker(events, cancelled, operation, argument):
    """Nothing in this function references a widget or delivers input."""
    try:
        if cancelled.is_set():
            return
        result = operation(argument)
    except WindowError as exc:
        result = str(exc)
    except PortalError as exc:
        result = ("Your portal sign-in expired. Reconnect before sharing." if exc.kind == "auth"
                  else "Doctor couldn’t review this image. Nothing will be retried automatically.")
    except Exception:
        result = "Window help is unavailable. Try a different window or use chat."
    if not cancelled.is_set():
        events.put(result)


def _capture(args):
    driver, window = args
    return Snapshot.from_shot(driver.capture(window))


class WindowDialog:
    def __init__(self, parent, agent, driver, ended, *, last_question=""):
        self.agent, self.driver, self.ended = agent, driver, ended
        self.review = self.marker = self.photo = self.image = None
        self.display_rect = self.lens = None
        self.closed = False
        self.poll = self.timer = self.cancelled = self.unlock = None
        self.choices = []
        self.dialog = dlg = tk.Toplevel(parent, bg=BG)
        dlg.withdraw()
        dlg.title("Window help  ·  Defect Doctor")
        dlg.transient(parent)
        dlg.protocol("WM_DELETE_WINDOW", self.stop)
        dlg.bind("<Escape>", self.stop)
        self.zoom = max(1.0, dlg.winfo_fpixels("1i") / 96)
        w = min(round(880 * self.zoom), dlg.winfo_screenwidth() - 60)
        h = min(round(784 * self.zoom), dlg.winfo_screenheight() - 100)
        dlg.geometry(f"{w}x{h}")
        dlg.minsize(680, 570)
        dlg.columnconfigure(0, weight=1)
        dlg.rowconfigure(3, weight=1)
        self.state = tk.StringVar(dlg, value="Private preview")
        self.allow = tk.BooleanVar(dlg, False)

        header = tk.Frame(dlg, bg=BG)
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(15, 10))
        self.stop_button = button(header, "Stop  ·  Esc", self.stop, fg="#ffb7ab", pady=6)
        self.stop_button.pack(side="right")
        label(header, "Window help", size=16, bold=True).pack(side="left")
        label(header, textvariable=self.state, color=GREEN, size=10, bold=True).pack(side="left", padx=16)

        picker = tk.Frame(dlg, bg=PANEL)
        picker.grid(row=1, column=0, sticky="ew", padx=22)
        self.preview_button = button(picker, "Preview", self.preview, pady=6)
        self.preview_button.pack(side="right", padx=(0, 10), pady=9)
        self.refresh = button(picker, "Refresh list", self.list_windows, pady=6)
        self.refresh.pack(side="right", padx=8)
        self.combo = ttk.Combobox(picker, state="readonly", font=(FONT, 10), height=10, exportselection=False)
        self.combo.pack(side="left", fill="x", expand=True, padx=(12, 0))
        self.combo.bind("<<ComboboxSelected>>", self._selected)

        instructions = tk.Frame(dlg, bg=BG)
        instructions.grid(row=2, column=0, sticky="ew", padx=22, pady=(10, 9))
        prompt = tk.Frame(instructions, bg=BG)
        prompt.pack(fill="x")
        label(prompt, "What should Doctor help with?", bold=True).pack(side="left")
        self.last_question = clean_text(last_question, MAX_GOAL)
        self.reuse = button(prompt, "Use last question", self._reuse, pady=2, padx=8)
        if self.last_question:
            self.reuse.pack(side="right")
        self.goal = tk.Entry(instructions, font=(FONT, 11), relief="flat", bg=SURFACE, fg=FG,
                             insertbackground=FG, disabledbackground=PANEL, disabledforeground=MUTED,
                             selectbackground=ACCENT, selectforeground=BG)
        self.goal.pack(fill="x", ipady=6, pady=(5, 0))

        self.canvas = tk.Canvas(dlg, bg="#0e1017", highlightbackground=BORDER,
                                highlightthickness=1, height=160, width=360)
        self.canvas.grid(row=3, column=0, sticky="nsew", padx=22)
        self.canvas.bind("<Configure>", lambda _: self._draw())
        self.canvas.bind("<Motion>", self._magnify)
        self.canvas.bind("<Leave>", self._hide_lens)

        self.details = label(dlg, color=FG, anchor="w", justify="left", wraplength=620)
        self.details.grid(row=4, column=0, sticky="ew", padx=22, pady=(9, 2))
        self.details.bind("<Configure>", lambda e: self.details.configure(wraplength=max(560, e.width - 4)))
        self.check = tk.Checkbutton(
            dlg, text="Ask for one click or scroll. I’ll review the target before it runs.",
            variable=self.allow, bg=BG, fg=FG, font=(FONT, 10), activeforeground=FG, activebackground=BG,
            selectcolor=SURFACE, disabledforeground=MUTED, highlightthickness=0, padx=0, anchor="w")
        self.check.grid(row=5, column=0, sticky="ew", padx=21, pady=(1, 3))
        footer = tk.Frame(dlg, bg=BG)
        footer.grid(row=6, column=0, sticky="ew", padx=22, pady=(4, 16))
        self.send_button = button(footer, "Send this image", self.send, primary=True, state="disabled")
        self.send_button.pack(side="right")
        self.approve_button = button(footer, "Approve once", self.approve, primary=True, state="disabled")
        self.reject_button = button(footer, "Decline", self.decline)
        self.notice = label(footer, color=MUTED, size=9, justify="left", anchor="w", wraplength=370)
        self.notice.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.notice.bind("<Configure>", lambda e: self.notice.configure(wraplength=max(245, e.width - 6)))
        self.font_sizes = {}
        self.text_scale = None
        self._fit(w, h)
        dlg.bind("<Configure>", self._resize, add="+")
        self.list_windows()
        dlg.deiconify()
        dlg.grab_set()
        self.combo.focus_set()

    def _resize(self, event):
        if event.widget is self.dialog and not self.closed:
            self._fit(event.width, event.height)

    def _fit(self, width, height):
        # Honor Windows scaling when there is room, but preserve a legible
        # preview and the consent buttons even on a short or resized display.
        scale = round(max(1., min(self.zoom, width / 820, height / 725)), 2)
        if self.text_scale == scale:
            return
        self.text_scale = scale
        if not self.font_sizes:
            remaining = self.dialog.winfo_children()
            while remaining:
                item = remaining.pop()
                remaining.extend(item.winfo_children())
                if "font" in item.keys():
                    face, points, *style = item.tk.splitlist(item.cget("font"))
                    self.font_sizes[item] = (face, int(points), style)
        for widget, (face, points, style) in self.font_sizes.items():
            widget.configure(font=(face, -round(points * 96 / 72 * scale), *style))

    def _reuse(self):
        self.goal.delete(0, "end")
        self.goal.insert(0, self.last_question)
        self.goal.focus_set()

    def list_windows(self):
        self._discard()
        try:
            self.choices = self.driver.windows()
        except WindowError as exc:
            self.choices = []
            self.details.configure(text=str(exc))
        # Only labels are listed locally. Do not read or send any window contents here.
        titles = ["".join(c if c.isprintable() else " " for c in w.title) for w in self.choices]
        self.combo.configure(values=[f"{i + 1}. {' '.join(t.split())[:120]}" for i, t in enumerate(titles)])
        self.combo.set("Choose a window" if self.choices else "Open or restore a window, then refresh")
        self._selected()

    def _selected(self, event=None):
        self._discard()
        self._editable()
        self.allow.set(False)
        self.state.set("Nothing shared")
        self.details.configure(text="Select one window to preview it on this PC. Hide passwords and private details first.")
        self.notice.configure(text="Doctor only receives an image and your question when you choose Send.")
        self.preview_button.configure(state="normal" if self.combo.current() >= 0 else "disabled")
        self._draw()

    def _discard(self):
        if self.review:
            self.review.stop()
        self._hide_lens()
        self.review = self.marker = self.photo = self.image = self.display_rect = None
        if self.timer is not None:
            self.dialog.after_cancel(self.timer)
            self.timer = None
        if self.unlock is not None:
            self.dialog.after_cancel(self.unlock)
            self.unlock = None
        self.canvas.delete("all")
        self.send_button.configure(state="disabled")
        self.approve_button.configure(state="disabled")
        self.approve_button.pack_forget()
        self.reject_button.pack_forget()
        self.send_button.pack(side="right")

    def _editable(self, editable=True):
        state = "normal" if editable else "disabled"
        self.combo.configure(state="readonly" if editable else "disabled")
        for widget in (self.preview_button, self.refresh, self.goal, self.check, self.reuse):
            widget.configure(state=state)

    def _start(self, operation, argument, callback):
        self._editable(False)
        self.send_button.configure(state="disabled")
        events = queue.SimpleQueue()
        self.cancelled = cancelled = threading.Event()
        deadline = time.monotonic() + (34 if callback == self._received else 6)
        threading.Thread(target=_worker, args=(events, cancelled, operation, argument),
                         daemon=True, name="doctor-window-review").start()

        def poll():
            self.poll = None
            if self.closed or cancelled.is_set():
                return
            if time.monotonic() >= deadline:
                cancelled.set()
                self._end_step("The request timed out. Check the window before starting a new step.")
                return
            try:
                result = events.get_nowait()
            except queue.Empty:
                self.poll = self.dialog.after(45, poll)
                return
            if isinstance(result, str):
                self._end_step(result)
                return
            try:
                callback(result)
            except WindowError as exc:
                self._end_step(str(exc))

        self.poll = self.dialog.after(45, poll)

    def preview(self):
        index = self.combo.current()
        if index < 0 or self.poll is not None or self.closed:
            return
        self._discard()
        self.state.set("Getting local preview…")
        self.details.configure(text="Only this window’s content will appear here.")
        self.notice.configure(text="Nothing is being sent.")
        self._start(_capture, (self.driver, self.choices[index]), self._previewed)

    def _previewed(self, snapshot):
        self.review = Review(snapshot)
        self.image = snapshot.preview()
        self.state.set("Local preview")
        self.details.configure(text="Hover to zoom. Check for private details before sending this image and your question to Doctor.")
        self.notice.configure(text="Processed by OpenAI through the team portal. The image stays out of chat history.")
        self._editable()
        self._draw()
        self.send_button.configure(state="normal")
        self.goal.focus_set()
        self.timer = self.dialog.after(MAX_AGE * 1000, self._expire)

    def _expire(self):
        self.timer = None
        if self.cancelled:
            self.cancelled.set()
        if self.poll is not None:
            self.dialog.after_cancel(self.poll)
            self.poll = None
        self._end_step("This step expired. Preview the window again.")

    def _hide_lens(self, _=None):
        self.canvas.delete("lens")
        self.lens = None

    def _magnify(self, event):
        self._hide_lens()
        if self.image is None or self.display_rect is None:
            return
        left, top, width, height = self.display_rect
        if not left <= event.x < left + width or not top <= event.y < top + height:
            return
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        x = int((event.x - left) * self.image.width / width)
        y = int((event.y - top) * self.image.height / height)
        a = min(self.image.width, 146)
        b = min(self.image.height, 72, (h - 20) // 2)
        if b < 20:
            return
        x0 = min(max(0, x - a // 2), self.image.width - a)
        y0 = min(max(0, y - b // 2), self.image.height - b)
        region = self.image.crop((x0, y0, x0 + a, y0 + b)).resize((a * 2, b * 2))
        self.lens = ImageTk.PhotoImage(region, master=self.canvas)
        lx = 10 if event.x > w / 2 else w - 2*a - 10
        ly = min(h - 2*b - 10, max(10, event.y - b))
        self.canvas.create_rectangle(lx-2, ly-2, lx+2*a+2, ly+2*b+2, fill=ACCENT, outline=BG, tags="lens")
        self.canvas.create_image(lx, ly, anchor="nw", image=self.lens, tags="lens")
        if self.marker:
            mx, my = self.marker
            if x0 <= mx < x0+a and y0 <= my < y0+b:
                self._mark(lx + 2*(mx-x0) + 1, ly + 2*(my-y0) + 1, "lens")

    def _mark(self, x, y, tag="target"):
        for radius, color, thickness in ((14, "#15121e", 5), (14, "#ffda59", 3), (2, "#ffda59", 2)):
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius, width=thickness, outline=color, tags=tag)

    def _draw(self):
        self._hide_lens()
        self.display_rect = None
        canvas = self.canvas
        canvas.delete("all")
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if min(w, h) < 8:
            return
        if self.image is None:
            canvas.create_text(w // 2, h // 2, text="Your preview will appear here", fill=MUTED, font=(FONT, 11))
            return
        image = self.image.copy()
        image.thumbnail((w - 6, h - 6), Image.Resampling.LANCZOS)
        left, top = (w - image.width) // 2, (h - image.height) // 2
        self.display_rect = (left, top, image.width, image.height)
        self.photo = ImageTk.PhotoImage(image, master=canvas)
        canvas.create_image(left, top, image=self.photo, anchor="nw")
        if self.marker is not None:
            x, y = self.marker
            x = left + (x + .5) * image.width / self.image.width
            y = top + (y + .5) * image.height / self.image.height
            self._mark(x, y)

    def send(self):
        if self.closed or not self.review or self.poll is not None:
            return
        try:
            payload = self.review.submit(self.goal.get(), allow_suggestion=self.allow.get())
        except WindowError as exc:
            self.details.configure(text=str(exc))
            return
        self.state.set("Waiting for Doctor…")
        self.details.configure(text="Doctor is reviewing this image. No control has been granted.")
        self.notice.configure(text="Stop discards the reply. It can’t recall an image already sent.")
        self._start(self.agent.window_help, payload, self._received)

    def _received(self, response):
        suggestion = self.review.receive(response, self.driver)
        if suggestion.point is None:
            self._end_step(suggestion.advice, advice=True)
            return
        self.marker = suggestion.point
        self._draw()
        self.state.set("Review the yellow marker")
        self.details.configure(text=suggestion.advice)
        self.notice.configure(text="Hover to zoom. Approve only if the marker is correct. Doctor checks for changes locally.")
        self.send_button.pack_forget()
        self.approve_button.configure(text=f"Approve · {ACTIONS[suggestion.action].lower()}", state="disabled")
        self.reject_button.pack(side="right")
        self.approve_button.pack(side="right", padx=(0, 8))
        self.reject_button.focus_set()
        # A rapid second click on Send must not land on a newly shown approval.
        self.unlock = self.dialog.after(650, self._enable_approval)

    def _enable_approval(self):
        self.unlock = None
        if not self.closed and self.marker is not None:
            self.approve_button.configure(state="normal")

    def approve(self):
        if self.closed or self.poll is not None or self.marker is None or self.unlock is not None:
            return
        try:
            window = self.review.approve()
        except WindowError as exc:
            self._end_step(str(exc))
            return
        self.state.set("Checking the target locally…")
        self.approve_button.configure(state="disabled")
        self.reject_button.pack_forget()
        self._start(self.driver.capture, window, self._perform)

    def _perform(self, current):
        # Invoked on the Tk thread. Stop/close can cancel a waiting worker, which
        # never owns the code path for input. Recheck immediately before delivery.
        self.review.finish(current, self.driver)
        self._end_step("One action sent. Check the app for a change. Some apps ignore direct window input.")

    def decline(self):
        self._end_step("Declined. Doctor didn’t take any action.")

    def _end_step(self, message, *, advice=False):
        if advice:
            # Retain only the displayed photo until its original expiry so the
            # user can compare it with the answer. Discard all action state.
            self.review.stop()
            self.review = None
        else:
            self._discard()
        self._editable()
        self.allow.set(False)
        self.state.set("Doctor’s advice" if advice else "No access")
        self.details.configure(text=message)
        self.notice.configure(text="Take a fresh preview to continue. Each image and action needs your approval.")
        self._draw()

    def stop(self, event=None):
        if self.closed:
            return
        self.closed = True
        if self.cancelled:
            self.cancelled.set()
        if self.poll is not None:
            self.dialog.after_cancel(self.poll)
        self._discard()
        self.choices.clear()
        self.font_sizes.clear()
        self.dialog.grab_release()
        self.dialog.destroy()
        self.ended()
