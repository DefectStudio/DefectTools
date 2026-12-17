"""Run offline with python -m unittest test_qwt_ftrack_client."""
import io
import json
import ssl
import traceback
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch, MagicMock

import importlib.util
from pathlib import Path
import os

_file = Path(__file__).resolve().parents[1] / "Content" / "Python" / "qwt_ftrack_client.py"
_spec = importlib.util.spec_from_file_location("qwt_ftrack_client", _file)
ft = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ft)


USER = "artist@example.invalid"
KEY = "synthetic-key-never-show"
SHOW = "my_show"
PROJECT = {"id": "abcd", "name": SHOW, "full_name": "Artist's show"}
ARTIST = {"username": USER, "is_active": True}


def batch(users=None, projects=None):
    return [
        {"data": [ARTIST] if users is None else users, "metadata": {}},
        {"data": [PROJECT] if projects is None else projects, "metadata": {}},
    ]


class TestFtrack(unittest.TestCase):
    def setUp(self):
        connection = patch.object(ft.http.client, "HTTPSConnection")
        self.https = connection.start()
        self.addCleanup(connection.stop)
        self.conn = self.https.return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.getheader.return_value = None
        self.reply(batch())

    def reply(self, data):
        self.response.read.return_value = json.dumps(data).encode("utf-8")

    def rejects(self, expected="", args=(USER, KEY, SHOW)):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            try:
                ft.verify(*args)
            except ft.VerificationError as error:
                self.assertIn(expected, str(error))
                self.assertIsNone(error.__context__)
                self.assertIsNone(error.__cause__)
                self.assertNotIn(KEY, str(error))
                self.assertNotIn(KEY, traceback.format_exc())
            else:
                self.fail("Invalid response was accepted.")
        self.assertEqual(out.getvalue(), "")

    def test_query_format_transport_and_result(self):
        with patch.dict(os.environ, {"HTTPS_PROXY": "https://unused.proxy.invalid"}):
            result = ft.verify(USER, KEY, SHOW)
        self.assertEqual(result, {"username": USER, "project_id": "abcd", "project_name": SHOW})
        self.assertNotIn(KEY, repr(result))
        self.https.assert_called_once()
        args, kwargs = self.https.call_args
        self.assertEqual(args, ("defect.ftrackapp.com",))
        self.assertTrue(0 < kwargs["timeout"] <= 20)
        self.assertTrue(kwargs["context"].check_hostname)
        self.assertEqual(kwargs["context"].verify_mode, ssl.CERT_REQUIRED)
        self.assertIsNone(kwargs["context"].keylog_filename)
        self.conn.set_debuglevel.assert_called_once_with(0)
        self.conn.request.assert_called_once()
        method, path, body, headers = self.conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/api"))
        self.assertEqual(headers, {"Content-Type": "application/json", "Accept": "application/json",
                                   "ftrack-user": USER, "ftrack-api-key": KEY})
        self.assertNotIn(KEY.encode(), body)
        self.assertEqual(json.loads(body), [
            {"action": "query", "expression":
             'select username, is_active from User where username is "artist@example.invalid" limit 2'},
            {"action": "query", "expression":
             'select id, name, full_name from Project where (name is "my_show" or full_name is "my_show") limit 2'},
        ])
        self.conn.close.assert_called_once()

    def test_full_name_returns_short_name(self):
        result = ft.verify(USER, KEY, PROJECT["full_name"])
        self.assertEqual(result["project_name"], SHOW)
        self.assertIn(PROJECT["full_name"], json.loads(self.conn.request.call_args.args[2])[1]["expression"])

    def test_rejects_header_and_query_delimiters(self):
        for args in [
                ("", KEY, SHOW), (None, KEY, SHOW), (USER + "\r\nx: 5", KEY, SHOW),
                ('a" or id like "%', KEY, SHOW), ('user\\', KEY, SHOW),
                (USER, "", SHOW), (USER, KEY + "\n", SHOW), (USER, "bad key", SHOW),
                (USER, KEY, ""), (USER, KEY, None), (USER, KEY, 'Show" or name like "%'),
                (USER, KEY, "Test\\"), (USER, KEY, "\nBad")]:
            with self.subTest(args=args):
                self.rejects(args=args)
        self.https.assert_not_called()

    def test_redirects_and_http_failures(self):
        for code in (301, 302, 303, 307, 308, 400, 401, 403, 429, 500, 502):
            with self.subTest(status=code):
                self.response.status = code
                self.rejects({401: "username", 403: "permissions", 429: "Too many"}.get(code, ""))
        self.assertEqual(self.https.call_count, 11)
        self.assertEqual(self.conn.close.call_count, 11)
        self.response.read.assert_not_called()

    def test_ambiguous_inactive_and_wrong_user(self):
        for users in ([], [ARTIST, ARTIST], [dict(ARTIST, username="someone_else")]):
            self.reply(batch(users=users))
            self.rejects("username")
        self.reply(batch(users=[dict(ARTIST, is_active=False)]))
        self.rejects("inactive")
        self.reply(batch(users=[dict(ARTIST, is_active="yes")]))
        self.rejects("unexpected")

    def test_project_access_and_ambiguity(self):
        self.reply(batch(projects=[]))
        self.rejects("project was not found")
        self.reply(batch(projects=[PROJECT, dict(PROJECT, id="other")]))
        self.rejects("Multiple")
        self.reply(batch(projects=[dict(PROJECT, name="other")]))
        self.rejects("unexpected")

    def test_untrusted_responses(self):
        for data in ([], {}, None, {"exception": "AuthenticationError", "content": KEY},
                     {"exception": KEY, "content": KEY}, [{"exception": KEY}, {"data": [PROJECT]}],
                     batch(projects=[dict(PROJECT, id=None)]), batch(projects=[dict(PROJECT, id=" ")]),
                     batch(projects=[42]), batch(users=[None]), [1, 2]):
            self.reply(data)
            self.rejects()
        self.reply(batch())
        self.response.getheader.return_value = KEY
        self.rejects()
        for data in (b"[]" * 40000, b"bad\xfe", KEY.encode()):
            self.response.read.return_value = data
            self.rejects("unexpected")

    def test_socket_errors_do_not_escape(self):
        for error, expected in [(TimeoutError(KEY), "timed out"), (ssl.SSLError(KEY), "secure"),
                                (ConnectionError(KEY), "network"), (ValueError(KEY), "unexpected"),
                                (RuntimeError(KEY), "network")]:
            self.conn.request.side_effect = error
            self.rejects(expected)
        self.assertEqual(self.conn.close.call_count, 5)


if __name__ == "__main__":
    unittest.main()
