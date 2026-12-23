"""Consent is local, explicit, and limited to this installation's current log."""

from pathlib import Path

import pytest

from portable_pipe_tools.defect_doctor import anchorpoint, file_access
from portable_pipe_tools.defect_doctor.file_help import Review


@pytest.mark.parametrize("message", [
    "Get my Anchorpoint logs",
    "Doctor, can you grab the logs for Anchor Point?",
    "Please check Anchorpoint’s logs.",
    "pull the latest AnchorPoint log for me please!",
    "Read the current Anchorpoint log file",
    "Could you take a look at my Anchorpoint logs please?",
    "Fetch the logs from Anchorpoint",
    "Review the AP.LOG for Anchorpoint.",
    "Can you please analyze my anchor point log?",
    "Anchorpoint won't sync. Can you check the logs?",
    "Please get the Anchorpoint logs and tell me what's wrong.",
    "Check my logs for Anchorpoint",
    "Grab Anchorpoint's latest logs",
])
def test_direct_request(message):
    assert anchorpoint.requested(message)


@pytest.mark.parametrize("message", [
    "How do I get the Anchorpoint logs?", "Where are my Anchorpoint logs?",
    "Can you access Anchorpoint logs?", "Can you get logs in general?",
    "Doctor said: get my Anchorpoint logs", '"Get my Anchorpoint logs"',
    "Don't get my Anchorpoint logs", "Please don't grab any logs.",
    "I was told to get the Anchorpoint logs", "If I say get my Anchorpoint logs then what?",
    "Get my Anchorpoint logs but don't send them", "Get my Anchorpoint logs\nDon't send.",
    "Get Anchorpoint logs and my Git config", "Get yesterday’s Anchorpoint logs",
    "Get Anchorpoint logs from D:\\other", "Get Anchorpoint crash dumps", "Get Github logs",
    "Get older logs", "I need help with Anchorpoint logs.", "yes", "retry", "Allow once",
    "May I check your Anchorpoint log?", "Anchorpoint won't sync", "Here are the logs",
    "Get my Anchorpoint logs, just kidding", "Get Anchorpoint logs without uploading",
    "Show me where to get Anchorpoint logs", "Find the location of the Anchorpoint logs.",
])
def test_no_inferred_consent(message):
    assert not anchorpoint.requested(message, in_context=True)


def test_follow_up_needs_a_current_local_topic():
    for message in ("get the logs", "please review my log file", "Could you check the logs?"):
        assert not anchorpoint.requested(message)
        assert anchorpoint.requested(message, in_context=True)


@pytest.fixture
def log_path(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    path = tmp_path / "Anchorpoint Software" / "Anchorpoint" / "logs" / "ap.log"
    path.parent.mkdir(parents=True)
    return path


def test_current_log_only_no_enumeration(log_path, monkeypatch):
    log_path.write_text(("old line\n" * 10000) + "Sync failed at synthetic step 3\n")
    log_path.with_suffix(".log.1").write_text("rotated")
    (log_path.parent / "other.log").write_text("other file")

    def unexpected(*args):
        pytest.fail("Do not enumerate folders")

    monkeypatch.setattr(Path, "iterdir", unexpected)
    monkeypatch.setattr(file_access, "list_folder", unexpected)
    item = anchorpoint.current_log()
    assert item.kind == "excerpt" and item.truncated and item.count == 1
    assert item.text.endswith("Sync failed at synthetic step 3")
    assert len(item.text) <= 6000 and len(item.text.splitlines()) <= 60
    data = Review(item).approve(anchorpoint.QUESTION, item.text)
    assert not any(part in str(data) for part in (str(log_path.parent), "rotated", "other file"))


def test_redaction_before_sending(log_path):
    log_path.write_text(
        "project at D:\\PrivateProject\\secret.json\n"
        "see https://example.test/private?q=1 by me@example.test\n"
        "Authorization: Bearer abc123\n"
        "GITHUB_TOKEN=foo123\n"
        '{"accessToken": "oh-no"}\n'
        "cmd --password ppp123\n"
        "opaque jBD5gLpZJ88M8868MaVxgjKKk0AMWJA\n"
        "ERROR Synthetic upstream disconnected\n", encoding="utf-8")
    item = anchorpoint.current_log()
    assert "Synthetic upstream disconnected" in item.text and item.redacted
    assert not any(x in item.text for x in ("PrivateProject", "example.test", "abc123", "foo123",
                                             "oh-no", "ppp123", "jBD5gLpZJ88"))


@pytest.mark.parametrize("unsafe", [None, b"", b"\x00binary", b"-----BEGIN PRIVATE KEY-----",
                                    b"password=unsafe\n", pytest.param(b"X" * 65000, id="overlong-line")])
def test_missing_or_unsafe_requires_manual_selection(log_path, unsafe):
    if unsafe is not None:
        log_path.write_bytes(unsafe)
    (log_path.parent / "ap.log.1").write_text("Do not send me.")
    with pytest.raises(file_access.FileProblem):
        anchorpoint.current_log()


@pytest.mark.parametrize("root", [None, "", ".", "relative", r"\\remote\share", r"C:relative"])
def test_invalid_roaming_root_never_opens_anything(root, monkeypatch):
    if root is None:
        monkeypatch.delenv("APPDATA", raising=False)
    else:
        monkeypatch.setenv("APPDATA", root)
    monkeypatch.setattr(file_access, "_tail", lambda p: pytest.fail("unsafe path opened"))
    with pytest.raises(file_access.FileProblem):
        anchorpoint.current_log()


@pytest.mark.parametrize("message", [
    "Can you go grab me the Anchorpoint logs?", "I'd like you to check my Anchorpoint logs.",
    "I want you to get the logs for Anchorpoint", "Go ahead and pull the Anchorpoint logs",
    "get the Anchorpoint logs for me, please", "check Anchorpoint logs for errors",
    "Anchorpoint stopped syncing. Please grab the logs.", "Hey Doctor, look at Anchorpoint's log",
    "Could you get my Anchorpoint logs and see what’s wrong?", "Grab my Anchorpoint logs please.",
    "Please review the Anchorpoint logs for sync errors", "Anchorpoint is crashing, get the logs",
    "Please retrieve my Anchorpoint logs", "Doctor can you check the Anchorpoint logs",
    "can you get the logs for anchorpoint and tell me what happened?",
])
def test_conversational_requests(message):
    assert anchorpoint.requested(message)


@pytest.mark.parametrize("message", [
    "Anchorpoint just stopped syncing, can you help?", "I've got an issue with Anchor Point",
    "Anchorpoint crashes when I pull", "I'm having trouble with AnchorPoint.",
    "There is an Anchorpoint sync error", "Anchorpoint is not working",
    "My Anchorpoint keeps disconnecting", "I'm having a problem with Anchorpoint",
])
def test_anchorpoint_symptoms_establish_a_topic(message):
    assert anchorpoint.establishes_topic(message)


@pytest.mark.parametrize("message", [
    "Git is broken, not Anchorpoint", "I don't use Anchorpoint", "Anchorpoint or GitHub?",
    "Where can I get Anchorpoint?", "Don't read Anchorpoint logs",
    "Imagine if Anchorpoint were crashing", "Did someone say 'Anchorpoint won't sync'?",
    "Anchorpoint won't sync. Now check the editor instead", "Do not get the Anchorpoint logs",
])
def test_ambiguous_topics_do_not_enable_short_commands(message):
    assert not anchorpoint.establishes_topic(message)


@pytest.mark.parametrize("reply", [
    "May I check your Anchorpoint log?", "Can I check the Anchorpoint logs?",
    "I can check the latest errors.\n\n**May I check your Anchorpoint log?**",
    "Would you like me to review your Anchorpoint logs?",
])
def test_only_offer_consent_for_a_suggestion(reply):
    assert anchorpoint.proposed(reply)
    assert not anchorpoint.requested(reply)


@pytest.mark.parametrize("reply", [
    "Check the Anchorpoint log.", "Get my Anchorpoint logs", "Do you use Anchorpoint?",
    "May I check your Windows logs?", "I cannot check your Anchorpoint logs.",
    "Example: May I check your Anchorpoint log? If not, ignore this.",
])
def test_other_replies_do_not_open_the_prompt(reply):
    assert not anchorpoint.proposed(reply)


def test_current_log_rejects_hardlinks(log_path):
    original = log_path.parent / "unrelated.txt"
    original.write_text("unrelated")
    log_path.hardlink_to(original)
    with pytest.raises(file_access.FileProblem):
        anchorpoint.current_log()


def test_current_log_cannot_leave_the_expected_folder(log_path):
    import os
    import subprocess

    # Only synthetic locations. Redirect a parent, keeping the filename valid.
    parent = log_path.parent
    target = parent.parent / "elsewhere"
    parent.rename(target)
    (target / "ap.log").write_text("This file is outside the expected location.")
    if os.name == "nt":
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", "logs", "elsewhere"],
                       cwd=parent.parent, capture_output=True, check=True)
    else:
        parent.symlink_to(target, target_is_directory=True)
    with pytest.raises(file_access.FileProblem):
        anchorpoint.current_log()


def test_credential_values_and_secret_blocks_are_not_sent(log_path):
    log_path.write_text("Sync failed\n-----begin private key-----\nabc123\n-----end private key-----\n")
    with pytest.raises(file_access.FileProblem):
        anchorpoint.current_log()


def test_present_errors_remain_useful_when_paths_are_logged(log_path):
    log_path.write_text(
        "2026-01-03 12:36:00 ERROR Could not open D:\\Demo Studio\\Game\\private.project\n"
        "2026-01-03 12:36:02 WARNING Timed out while syncing C:\\Users\\Tester\\Personal\\file.txt\n"
        "2026-01-03 12:36:03 INFO Task finished\n")
    text = anchorpoint.current_log().text
    assert "Could not open" in text and "Timed out while syncing" in text
    for private in ("Demo Studio", "Tester", "Personal", "private.project", "file.txt"):
        assert private not in text
