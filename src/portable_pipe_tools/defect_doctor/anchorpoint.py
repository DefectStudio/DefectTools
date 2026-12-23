"""One-shot Anchorpoint review. Never accept a path or permission from a reply."""

import os
import re
from pathlib import Path

from . import file_access as files


_PARTS = ("Anchorpoint Software", "Anchorpoint", "logs", "ap.log")
LOG_PATH = "\\".join(("%APPDATA%", *_PARTS))
QUESTION = ("Diagnose the most recent Anchorpoint errors in this redacted excerpt from ap.log. "
            "Explain the evidence and suggest one safe next step. If the log is inconclusive, "
            "say what information would help.")

# Match the *entire* local command. A mention, quotation, negation, location
# question, conditional or extra instruction must not silently share a file.
_APP = r"anchor ?point"
_PREFIX = (r"(?:hey )?(?:doctor,? )?(?:please,? )?"
           r"(?:(?:could|can|will|would) you (?:please )?|i(?:'d like| want| need) you to )?"
           r"(?:go (?:ahead and )?)?")
_ACTION = (r"(?:(?:get|grab|fetch|pull|retrieve)(?: me)?|check|read|review|inspect|analyse|analyze|"
           r"look (?:at|through|over)|take a look at|go through)")
_LOG = r"(?:logs?|log files?|ap\.log)"
_CURRENT = r"(?:(?:current|latest|most recent) )?"
_OBJECT = rf"(?:(?:the|my) )?{_CURRENT}{_LOG}"
_TARGET = (rf"(?:(?:(?:the|my) )?{_CURRENT}{_APP}(?:'s)? {_CURRENT}{_LOG}"
           rf"|{_OBJECT} (?:for|from|of) (?:my )?{_APP})")
_END = (r"(?: for me)?(?: for (?:sync )?errors| and (?:tell me what's wrong|diagnose the problem|"
        r"check for errors|see what's wrong|tell me what happened))?(?:,? please)?[.?!]*")
_ISSUE = (rf"(?:my )?{_APP} (?:just )?(?:won't sync|isn't syncing|stopped syncing|"
          r"keeps (?:crashing|disconnecting|freezing)|is crashing|is stuck|won't open|"
          r"won't start|isn't working|is not working|crashes(?: when i (?:pull|push|sync))?)")
_SYMPTOM = rf"{_ISSUE}[.,!]+ "
_TOPIC = re.compile(
    rf"(?:{_ISSUE}|(?:i'm having|i have|i've got) (?:trouble|issues|an issue|a problem) with {_APP}"
    rf"|there(?: is|'s) an {_APP} (?:sync )?error)(?:[,.!] (?:can|could) you help)?[.?!]*"
)
_OFFER = re.compile(
    rf"(?:^|[.!?\n]\s*)(?:may i|can i|could i|would you like me to) {_ACTION} "
    rf"(?:(?:your|the) )?{_CURRENT}{_APP}(?:'s)? {_LOG}\?$"
)
_DIRECT = re.compile(rf"(?:{_SYMPTOM})?{_PREFIX}{_ACTION} {_TARGET}{_END}")
_FOLLOW_UP = re.compile(rf"{_PREFIX}{_ACTION} {_OBJECT}{_END}")
_WITH_SYMPTOM = re.compile(rf"{_SYMPTOM}{_PREFIX}{_ACTION} {_OBJECT}{_END}")


def requested(message: str, *, in_context=False) -> bool:
    """Only call for a draft in the local composer, never a received message."""
    if len(message) > 240 or not message.isprintable():
        return False
    text = " ".join(message.casefold().replace("’", "'").split())
    return bool(_DIRECT.fullmatch(text) or _WITH_SYMPTOM.fullmatch(text)
                or (in_context and _FOLLOW_UP.fullmatch(text)))


def establishes_topic(message: str) -> bool:
    """Scope a short follow-up to a fresh, unambiguous Anchorpoint symptom."""
    return bool(_TOPIC.fullmatch(message.strip().casefold().replace("’", "'")))


def proposed(reply: str) -> bool:
    """The assistant may display a consent question. It cannot authorize it."""
    text = reply.strip().replace("**", "").replace("’", "'").casefold()
    return bool(_OFFER.search(text))


# The automatic route has no editing step. Drop suspect lines and retain only
# the diagnostic prefix before a path (including a previously hidden username).
_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]|\\\\|\[hidden\][\\/]|(?:^|[\s='\"])/[^/])")
_OMIT = re.compile(
    r"(?i)password|passwd|passphrase|credential|secret|token|cookie|authorization|"
    r"bearer|api[_ -]?key|private[_ -]?key|session[_ -]?id|connectionstring|"
    r"signature|://|@|[a-z0-9_+/=-]{30,}"
)
_MAX_LINES = 60
_MAX_TEXT = 6000


def current_log() -> files.Preview:
    """Called only after consent. Use the same pinned, local-only reader as Files & logs."""
    root = os.environ.get("APPDATA")
    if not root or not Path(root).is_absolute():
        raise files.FileProblem("The standard Anchorpoint log location is unavailable.")
    path = Path(root).joinpath(*_PARTS)
    item = files.preview_files([path])
    lines = item.text.splitlines()
    chosen = []
    size = 0
    redacted = item.redacted
    for line in reversed(lines[-_MAX_LINES:]):
        if _OMIT.search(line) or line.strip() == "[hidden]":
            redacted = True
            continue
        path = _PATH.search(line)
        if path:
            redacted = True
            prefix = line[:path.start()].strip()
            if not prefix:
                continue
            line = prefix + " [path hidden]"
        if size + len(line) > _MAX_TEXT:
            break
        chosen.append(line)
        size += len(line) + 1
    text = "\n".join(reversed(chosen)).strip()
    if not text:
        raise files.FileProblem("There is no usable excerpt to send.")
    return files.Preview("excerpt", text, 1, item.truncated or len(chosen) < len(lines),
                         redacted, item.sources)
