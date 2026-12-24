"""One consent, one frozen text submission, one plain-text answer."""

import re
import uuid

from .file_access import MAX_TEXT, FileProblem, Preview, redact

MAX_GOAL = 600
MAX_ADVICE = 1800
_REJECT = "Doctor’s reply could not be verified. Nothing else was sent."


def _text(value, limit):
    return (isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip())
            and value.replace("\n", " ").isprintable())


class Review:
    def __init__(self, preview: Preview):
        self._kind = preview.kind
        self._ready = True
        self._pending = None

    def approve(self, goal: str, text: str, *, turn_id=None) -> dict:
        if not self._ready or self._kind not in ("listing", "excerpt"):
            raise FileProblem("Review a new selection before sending.")
        if not _text(goal, MAX_GOAL) or "\n" in goal:
            raise FileProblem("Enter a question on one line, up to 600 characters.")
        if not _text(text, MAX_TEXT):
            raise FileProblem("Use 1–12,000 characters of plain text without special controls.")
        if redact(text) != text or redact(goal) != goal:
            raise FileProblem("Remove sensitive text from the preview or question before sending.")
        self._ready = False
        self._pending = uuid.UUID(turn_id).hex if turn_id else uuid.uuid4().hex
        return {"request_id": self._pending, "kind": self._kind, "goal": goal, "text": text}

    def receive(self, result) -> str:
        pending = self._pending
        self.stop()
        if (not pending or not isinstance(result, dict) or set(result) != {"advice", "request_id"}
                or result["request_id"] != pending or not _text(result["advice"], MAX_ADVICE)
                or re.search(r"(?i)://|www\.", result["advice"])):
            raise FileProblem(_REJECT)
        return result["advice"]

    def stop(self):
        self._ready = False
        self._pending = None
