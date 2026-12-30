import asyncio
import hashlib
import json
import sys
import tempfile
import time
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import app as application
import create_teacher


async def request(method, path, *, query=None, body=None, cookie=None):
    headers = []
    if body is not None:
        headers.append((b"content-type", b"application/json"))
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": urlencode(query or {}).encode(),
        "root_path": "",
        "headers": headers,
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 12345),
    }
    messages = []
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": json.dumps(body).encode() if body is not None else b"", "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await application.app(scope, receive, send)
    start = next(message for message in messages if message["type"] == "http.response.start")
    data = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return start["status"], dict(start["headers"]), json.loads(data)


class TeacherAuthTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.original_path = application.TEACHERS_FILE
        application.TEACHERS_FILE = Path(self.directory.name) / "teachers.json"
        salt = b"0123456789abcdef"
        password_hash = hashlib.pbkdf2_hmac("sha256", b"test-password", salt, 600_000)
        application.TEACHERS_FILE.write_text(
            json.dumps({"teacher": {"salt": salt.hex(), "password_hash": password_hash.hex()}}),
            encoding="utf-8",
        )
        application.sessions.clear()
        self.participants = application.activities["Chess Club"]["participants"][:]

    def tearDown(self):
        application.TEACHERS_FILE = self.original_path
        application.activities["Chess Club"]["participants"][:] = self.participants
        application.sessions.clear()
        self.directory.cleanup()

    def send(self, method, path, **kwargs):
        return asyncio.run(request(method, path, **kwargs))

    def login(self):
        status, headers, body = self.send("POST", "/auth/login", body={"username": "teacher", "password": "test-password"})
        self.assertEqual(status, 200)
        self.assertEqual(body["username"], "teacher")
        cookie = SimpleCookie()
        cookie.load(headers[b"set-cookie"].decode())
        self.assertTrue(cookie["teacher_session"]["httponly"])
        self.assertEqual(cookie["teacher_session"]["samesite"], "strict")
        return f"teacher_session={cookie['teacher_session'].value}"

    def test_public_read_and_signup_but_removal_requires_login(self):
        self.assertEqual(self.send("GET", "/activities")[0], 200)
        query = {"email": "new@example.com"}
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query)[0], 200)
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query)[0], 400)
        self.assertEqual(self.send("DELETE", "/activities/Chess Club/unregister", query=query)[0], 401)
        query = {"email": self.participants[0]}
        self.assertEqual(self.send("DELETE", "/activities/Chess Club/unregister", query=query)[0], 401)
        self.assertEqual(application.activities["Chess Club"]["participants"], self.participants + ["new@example.com"])

    def test_login_signup_unregister_and_logout(self):
        cookie = self.login()
        status, _, body = self.send("GET", "/auth/session", cookie=cookie)
        self.assertEqual(status, 200)
        self.assertEqual(body, {"authenticated": True, "username": "teacher"})
        query = {"email": "new@example.com"}
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query, cookie=cookie)[0], 200)
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query, cookie=cookie)[0], 400)
        self.assertEqual(self.send("DELETE", "/activities/Chess Club/unregister", query=query, cookie=cookie)[0], 200)
        self.assertEqual(self.send("POST", "/auth/logout", cookie=cookie)[0], 200)
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query, cookie=cookie)[0], 200)
        self.assertEqual(self.send("DELETE", "/activities/Chess Club/unregister", query=query, cookie=cookie)[0], 401)

    def test_invalid_credentials_and_expired_session(self):
        self.assertEqual(self.send("POST", "/auth/login", body={"username": "teacher", "password": "wrong"})[0], 401)
        cookie = self.login()
        token = cookie.split("=", 1)[1]
        application.sessions[token] = (time.monotonic() - 1, "teacher")
        self.assertEqual(self.send("GET", "/auth/session", cookie=cookie)[0], 401)

    def test_missing_credential_file_fails_closed(self):
        application.TEACHERS_FILE.unlink()
        self.assertEqual(self.send("POST", "/auth/login", body={"username": "teacher", "password": "test-password"})[0], 503)
        query = {"email": "new@example.com"}
        self.assertEqual(self.send("POST", "/activities/Chess Club/signup", query=query)[0], 200)
        self.assertEqual(self.send("DELETE", "/activities/Chess Club/unregister", query=query)[0], 401)

    def test_account_provisioning_creates_usable_hashed_credentials(self):
        application.TEACHERS_FILE.unlink()
        with patch.object(create_teacher, "__file__", str(Path(self.directory.name) / "create_teacher.py")), \
             patch("builtins.input", return_value="new-teacher"), \
             patch("getpass.getpass", side_effect=["new-password", "new-password"]):
            create_teacher.main()
        self.assertNotIn("new-password", application.TEACHERS_FILE.read_text(encoding="utf-8"))
        self.assertEqual(self.send("POST", "/auth/login", body={"username": "new-teacher", "password": "new-password"})[0], 200)


if __name__ == "__main__":
    unittest.main()
