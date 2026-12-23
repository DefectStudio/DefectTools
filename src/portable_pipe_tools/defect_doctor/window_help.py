"""Local, single-use consent for one window. No timers or remote command listener."""

from __future__ import annotations

import base64
import io
import time
import uuid
from dataclasses import dataclass, field
from typing import Protocol

from PIL import Image


MAX_IMAGE = (1440, 1000)
MAX_JPEG = 512 * 1024
MAX_GOAL = 600
MAX_AGE = 120
ACTIONS = {"click": "Click once", "scroll_up": "Scroll up", "scroll_down": "Scroll down"}


class WindowError(RuntimeError):
    pass


@dataclass(frozen=True)
class Window:
    handle: int
    process: int
    thread: int
    title: str = field(repr=False)
    kind: str = ""


@dataclass(frozen=True)
class Shot:
    window: Window
    origin: tuple[int, int]
    pixels: Image.Image = field(repr=False, compare=False)


@dataclass(frozen=True)
class Snapshot:
    shot: Shot = field(repr=False)
    jpeg: bytes = field(repr=False)
    size: tuple[int, int]
    created: float

    @classmethod
    def from_shot(cls, shot: Shot):
        image = shot.pixels.copy()
        image.thumbnail(MAX_IMAGE, Image.Resampling.LANCZOS)
        for quality in (91, 80, 68, 55):
            out = io.BytesIO()
            image.save(out, format="JPEG", quality=quality)
            if out.tell() <= MAX_JPEG:
                return cls(shot, out.getvalue(), image.size, time.monotonic())
        raise WindowError("The picture is too large. Make the window smaller and preview it again.")

    def preview(self):
        # Render the exact submitted JPEG, never a second capture.
        with Image.open(io.BytesIO(self.jpeg)) as image:
            return image.convert("RGB")

    def check_age(self):
        if not 0 <= time.monotonic() - self.created < MAX_AGE:
            raise WindowError("This preview expired. Take a new preview.")

    def check_current(self, current: Shot):
        from PIL import ImageChops

        self.check_age()
        if (current.window != self.shot.window or current.origin != self.shot.origin
                or current.pixels.size != self.shot.pixels.size
                or ImageChops.difference(self.shot.pixels, current.pixels).getbbox() is not None):
            raise WindowError("The window changed. Nothing was sent to it. Take a new preview.")


@dataclass(frozen=True)
class Suggestion:
    advice: str
    action: str
    point: tuple[int, int] | None


def clean_text(value, limit):
    if not isinstance(value, str) or not 0 < len(value) <= limit:
        return ""
    return " ".join(value.split()) if all(c.isprintable() or c in "\n\t\r" for c in value) else ""


class Driver(Protocol):
    def capture(self, window: Window) -> Shot: ...
    def target(self, shot: Shot, point: tuple[int, int]) -> object: ...
    def perform(self, shot: Shot, point: tuple[int, int], target: object, action: str) -> None: ...


class Review:
    """A preview can be submitted once. A response alone can never act on the PC."""

    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot
        self._request_id = uuid.uuid4().hex
        self._allow_suggestion = False
        self._action = None
        self._state = "preview"

    def _require(self, state):
        if self._state != state:
            raise WindowError("This step is no longer available. Take a new preview.")
        self.snapshot.check_age()

    def submit(self, goal: str, *, allow_suggestion: bool):
        self._require("preview")
        goal = clean_text(goal, MAX_GOAL)
        if not goal:
            raise WindowError(f"Describe the problem in 1 to {MAX_GOAL} characters.")
        self._state = "sent"
        self._allow_suggestion = allow_suggestion is True
        return {
            "request_id": self._request_id, "goal": goal, "suggest": self._allow_suggestion,
            "image": base64.b64encode(self.snapshot.jpeg).decode("ascii"),
        }

    def receive(self, response, driver: Driver) -> Suggestion:
        self._require("sent")
        self._state = "finished"
        invalid = WindowError("Doctor could not suggest a safe step. Take a new preview or ask in chat.")
        if not isinstance(response, dict) or set(response) != {"request_id", "advice", "action", "x", "y"}:
            raise invalid
        advice = clean_text(response["advice"], 500)
        action, x, y = response["action"], response["x"], response["y"]
        if (response["request_id"] != self._request_id or not advice or not isinstance(action, str)
                or type(x) is not int or type(y) is not int):
            raise invalid
        if action == "none" and (x, y) == (0, 0):
            return Suggestion(advice, action, None)
        width, height = self.snapshot.size
        if (not self._allow_suggestion or action not in ACTIONS or not (0 <= x < width and 0 <= y < height)):
            raise invalid
        shot = self.snapshot.shot
        w, h = shot.pixels.size
        point = (int((x + .5) * w / width), int((y + .5) * h / height))
        self._action = (point, driver.target(shot, point), action)
        self._state = "suggested"
        return Suggestion(advice, action, (x, y))

    def approve(self):
        """Only the local approval button calls this, before local revalidation."""
        self._require("suggested")
        self._state = "checking"
        return self.snapshot.shot.window

    def finish(self, current: Shot, driver: Driver):
        self._require("checking")
        self._state = "finished"
        point, target, action = self._action
        self._action = None
        self.snapshot.check_current(current)
        if driver.target(current, point) != target:
            raise WindowError("The control under the marker changed. Take a new preview.")
        driver.perform(current, point, target, action)

    def stop(self):
        self._state = "stopped"
        self._action = None
