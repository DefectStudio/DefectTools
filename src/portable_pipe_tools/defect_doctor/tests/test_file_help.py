from pathlib import Path

import pytest

from portable_pipe_tools.defect_doctor import file_access as files


def test_open_only_the_folder_the_person_chose(tmp_path, monkeypatch):
    install = tmp_path / "Anchorpoint"
    logs = install / "Logs"
    logs.mkdir(parents=True)
    (install / "Anchorpoint.exe").touch()
    (install / "recent.log").write_text("first")
    (logs / "client.log.1").write_text("rotated")
    (tmp_path / "outside.log").write_text("outside")
    listed = []
    scan = files.os.scandir

    def track(path):
        listed.append(Path(path))
        return scan(path)

    monkeypatch.setattr(files.os, "scandir", track)
    result = files.list_folder(install)
    assert listed == [install]
    assert not result.truncated
    assert [(entry.name, entry.kind) for entry in result.items] == [
        ("Logs", "folder"), ("recent.log", "log"), ("Anchorpoint.exe", "other"),
    ]
    assert files.list_folder(logs).items[0].kind == "log"
    assert listed == [install, logs]


def test_restrict_folder_before_enumerating(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(files.os, "scandir", lambda path: calls.append(path))
    for path in [Path(tmp_path.anchor), tmp_path / ".." / tmp_path.name,
                 Path("relative"), Path("//host.invalid/share/reports"), tmp_path / "file:stream",
                 tmp_path / "NUL.txt", tmp_path / "looks-normal."]:
        with pytest.raises(files.FileProblem):
            files.list_folder(path)
    assert calls == []


def test_windows_junction_cannot_escape_user_choice(tmp_path):
    import subprocess
    import sys

    if sys.platform != "win32":
        pytest.skip("Windows folder junction")
    outside = tmp_path / "elsewhere"
    (outside / "sub").mkdir(parents=True)
    chosen = tmp_path / "chosen"
    chosen.mkdir()
    link = chosen / "Logs"
    # Use the documented Windows shell command solely to create a test junction.
    subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", "Logs", r"..\elsewhere"],
                   cwd=chosen, capture_output=True, check=True)
    assert files.list_folder(chosen).items == ()
    for folder in (link, link / "sub"):
        with pytest.raises(files.FileProblem):
            files.list_folder(folder)


def test_preview_bounded_tail_of_chosen_files_only(tmp_path):
    log = tmp_path / "private-name.log"
    log.write_bytes(b"opening noise\n" * 40000 + b"error: sync stalled\n")
    second = tmp_path / "client.txt"
    second.write_text("More details\r\n", encoding="utf-16")
    (tmp_path / "other.log").write_bytes(b"unselected")
    result = files.preview_files([log, second])
    assert "error: sync stalled" in result.text
    assert "More details" in result.text
    assert "unselected" not in result.text
    assert "private-name" not in result.text
    assert str(tmp_path) not in result.text
    assert len(result.text) <= files.MAX_TEXT
    assert result.truncated and result.count == 2
    assert result.kind == "excerpt"


def test_bad_selections_fail_before_any_content_is_sent(tmp_path):
    real = tmp_path / "one.log"
    real.write_bytes(b"yes\n")
    linked = tmp_path / "linked.log"
    linked.hardlink_to(real)
    for name in ("one.log", "linked.log", "account.json", "credentials.txt", ".env", "thing.dll",
                 "blank.txt", "private-key.log", "id_rsa.txt", "binary.log", "empty.log"):
        path = tmp_path / name
        if not path.exists():
            path.write_bytes({"blank.txt": b" \n", "binary.log": b"X\x00\x01\x04",
                              "empty.log": b""}.get(name, b"never read"))
        with pytest.raises(files.FileProblem):
            files.preview_files([path])
    logs = [tmp_path / f"f{i}.log" for i in range(4)]
    for item in logs:
        item.write_text("error")
    for selection in ([], [logs[0], logs[0]], logs):
        with pytest.raises(files.FileProblem):
            files.preview_files(selection)


def test_local_redaction_prevents_common_leaks(tmp_path):
    log = tmp_path / "application.log"
    samples = [
        r"C:\Users\First Last\Project\scene.blend",
        "user.name+tag@example.org",
        "Authorization: Bearer fake-token-with-letters",
        "Cookie: session=private-value",
        'request: {"apiKey": "sample-key","access_token":"sample-access","password":"sample password"}',
        "https://alice:example@dev.example.org/repo?secret=sample-secret",
        "device=" + "ddt_" + "x" * 43,
        "Anchorpoint failed to sync project (E401)",
    ]
    log.write_text("\n".join(samples), encoding="utf-8")
    preview = files.preview_files([log])
    for private in ("First Last", "example.org", "alice:", "private-value", "fake-token",
                    "sample-key", "sample-access", "sample password", "sample-secret",
                    "ddt_", "not-a-real-key"):
        assert private not in preview.text
    assert "Anchorpoint failed to sync project (E401)" in preview.text
    assert preview.redacted
    log.write_text("-----BEGIN PRIVATE KEY-----\nnot-a-real-key\n-----END PRIVATE KEY-----")
    with pytest.raises(files.FileProblem):
        files.preview_files([log])


def test_share_a_folder_list_without_opening_any_file(tmp_path):
    (tmp_path / "Anchorpoint.exe").touch()
    (tmp_path / "Data").mkdir()
    (tmp_path / "client.log").write_text("do not share these contents")
    (tmp_path / "credentials.json").write_text("private")
    folder = files.list_folder(tmp_path)
    preview = files.preview_names(folder)
    assert preview.kind == "listing"
    assert "Data/" in preview.text and "client.log" in preview.text and "Anchorpoint.exe" in preview.text
    assert str(tmp_path) not in preview.text
    assert "credentials" not in preview.text and "contents" not in preview.text
    assert preview.count == 3


def test_directory_is_bounded(tmp_path):
    for i in range(files.MAX_ENTRIES + 7):
        (tmp_path / f"a{i:04d}.log").touch()
    result = files.list_folder(tmp_path)
    assert len(result.items) == files.MAX_ENTRIES
    assert result.truncated
    assert files.preview_names(result).truncated


def test_only_the_edited_review_is_sent_once(tmp_path):
    from portable_pipe_tools.defect_doctor.file_help import Review

    chosen = tmp_path / "private filename.log"
    chosen.write_text("first error\nthis private line must go")
    local = files.preview_files([chosen])
    review = Review(local)
    chosen.write_text("a later file change must never be sent")
    approved = review.approve("What failed?", "first error")
    assert set(approved) == {"request_id", "kind", "goal", "text"}
    assert approved["kind"] == "excerpt"
    assert approved["text"] == "first error"
    assert approved["goal"] == "What failed?"
    assert len(approved["request_id"]) == 32
    with pytest.raises(files.FileProblem):
        review.approve("Retry?", "first error")
    reply = {"request_id": approved["request_id"], "advice": "Reconnect the project."}
    assert review.receive(reply) == reply["advice"]
    with pytest.raises(files.FileProblem):
        review.receive(reply)


def test_review_rejects_cancelled_oversized_or_mismatched_responses():
    from portable_pipe_tools.defect_doctor.file_help import Review

    item = files.Preview("listing", "Logs/", 1, False)
    for bad in ("", "a" * (files.MAX_TEXT + 1), "ok\u202eexe", "password=oops", "abc\x00"):
        with pytest.raises(files.FileProblem):
            Review(item).approve("Find a log", bad)
    review = Review(item)
    review.stop()
    with pytest.raises(files.FileProblem):
        review.approve("Find a log", item.text)
    for invalid in ({"request_id": "mismatch"}, {"action": "click"}, {"advice": "a" * 2001},
                    {"advice": "abc\x00"}, {"advice": "  "}, {"advice": "https://example.invalid"}):
        review = Review(item)
        data = review.approve("Find a log", item.text)
        with pytest.raises(files.FileProblem):
            review.receive({"request_id": data["request_id"], "advice": "Suggestion", **invalid})


def test_private_review_only_on_the_paired_team_portal(tmp_path):
    import io
    import json

    from portable_pipe_tools.defect_doctor.portal import DEFAULT_PORTAL_URL, PortalAgent, PortalError
    token = "ddt_" + "q"*43
    calls = []

    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            return io.BytesIO(b'{"advice":"Review the issue."}')

    agent = PortalAgent(DEFAULT_PORTAL_URL, token, tmp_path)
    agent.opener = Opener()
    other = PortalAgent("https://example.com", token, tmp_path)
    other.opener = Opener()
    other.connected = True
    for item in (agent, other):
        with pytest.raises(PortalError):
            item.file_help({})
    assert not calls
    agent.connected = True
    payload = {"text": "reviewed", "kind": "listing", "request_id": "x"*32, "goal": "help"}
    agent.file_help(payload)
    request, = calls
    assert request.full_url == DEFAULT_PORTAL_URL + "/doctor/api/file-help/"
    assert request.get_method() == "POST" and json.loads(request.data) == payload
    assert request.get_header("Authorization") == "Bearer " + token
    assert not list(tmp_path.iterdir())


def test_logs_with_color_codes_and_unicode_spacing_are_readable(tmp_path):
    sample = tmp_path / "sync.log"
    sample.write_text("\x1b[31mERROR\x1b[0m\u00a0E401\nclient\u200b_secret=synthetic\n", encoding="utf-8")
    result = files.preview_files([sample])
    assert result.text == "ERROR E401\n[hidden]\n"
    assert result.redacted
    for invalid in ("path\u202egol.exe", "command\x1b]8;;example", "a\x7fb"):
        sample.write_text(invalid, encoding="utf-8")
        with pytest.raises(files.FileProblem):
            files.preview_files([sample])


def test_multi_file_content_bounded_even_for_redaction_expansion(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("a@b " * 2900 + "\nlast useful message", encoding="utf-8")
    result = files.preview_files([path])
    assert len(result.text) <= files.MAX_TEXT and result.text.endswith("last useful message")
    assert "a@b" not in result.text


def test_empty_unavailable_choices_explain_how_to_recover(tmp_path):
    for operation in (lambda: files.list_folder(tmp_path / "gone"),
                      lambda: files.preview_files([tmp_path / "missing.log"])):
        with pytest.raises(files.FileProblem) as info:
            operation()
        assert str(tmp_path) not in str(info.value)
