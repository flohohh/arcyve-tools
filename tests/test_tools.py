"""Tests with invented messages. Run: python3 -m unittest discover tests"""
import contextlib
import email
import email.message
import email.policy
import hashlib
import io
import os
import sys
import tempfile
import unittest
import urllib.error
from email.message import EmailMessage
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "email", "hey-attachments"), os.path.join(ROOT, "email", "mbox-check")]
import hey_attachments as hey  # noqa: E402
import mbox_check  # noqa: E402

LINK = "https://app.hey.com/rails/active_storage/email/blobs/"
ME = "me@hey.com"


def mail(n, sender=f"Me <{ME}>", body="hello", links=(), reply_to=None, attach=None, headers=()):
    m = EmailMessage()
    m["Subject"], m["From"], m["To"] = "Grüße", sender, "you@example.org"
    m["Date"] = f"Mon, 01 Jan 2024 10:00:{n:02d} +0000"
    m["Message-ID"] = f"<{n}@example.org>"
    if reply_to is not None:
        m["In-Reply-To"] = f"<{reply_to}@example.org>"
    for k, v in headers:
        m[k] = v
    m.set_content(body + "\n\nFrom here on, plain text\n" + "\n".join(links))
    if links:
        m.add_alternative("".join(f'<a href="{u.replace("&", "&amp;")}">x</a>' for u in links), subtype="html")
    if attach:
        m.add_attachment(attach, maintype="application", subtype="pdf", filename="old.pdf")
    return b"From x\n" + m.as_bytes() + b"\n"


class Reply(io.BytesIO):
    def __init__(self, data, kind="application/pdf", length=None):
        super().__init__(data)
        self.headers = email.message.Message()
        self.headers["Content-Type"] = kind
        self.headers["Content-Length"] = str(len(data) if length is None else length)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.box = os.path.join(self.dir, "a.mbox")
        self.out = os.path.join(self.dir, "out")

    def write(self, *mails):
        with open(self.box, "wb") as f:
            f.write(b"".join(mails))

    def digest(self):
        with open(self.box, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()


class HeyAttachments(Base):
    def run_tool(self, answer=None, *extra):
        opener = mock.Mock()
        opener.open.side_effect = lambda req, timeout: answer(req.full_url)
        text = io.StringIO()
        with mock.patch.object(hey, "OPENER", opener), mock.patch.object(hey.time, "sleep"), \
                mock.patch.object(sys, "argv", ["x", self.box, ME, self.out, *extra]), \
                contextlib.redirect_stdout(text):
            hey.main()
        return text.getvalue(), opener

    def saved(self):
        folder = os.path.join(self.out, "mails")
        result = []
        for n in sorted(os.listdir(folder)):
            with open(os.path.join(folder, n), "rb") as f:
                result.append(email.message_from_bytes(f.read(), policy=email.policy.default))
        return result

    def test_reports_only_without_download(self):
        self.write(mail(1, links=[LINK + "a/x.pdf"]))
        text, opener = self.run_tool()
        self.assertIn("files: 1", text)
        opener.open.assert_not_called()
        self.assertFalse(os.path.exists(self.out))

    def test_restores_and_leaves_archive_alone(self):
        self.write(mail(1, links=[LINK + "a/Gr%C3%B6%C3%9Fe%20a.pdf?x=1&y=2", LINK + "b/b.pdf"]),
                   mail(2), mail(3, links=[LINK + "c/b.pdf"], attach=b"old"),
                   mail(4, sender="other@example.org", links=[LINK + "d/d.pdf"]))
        before = self.digest()
        text, opener = self.run_tool(lambda u: Reply(u.encode()), "--download")
        self.assertIn("New copies: 2, failed downloads: 0", text)
        self.assertEqual(opener.open.call_count, 3)
        self.assertEqual(before, self.digest())
        first, second = self.saved()
        self.assertEqual((first["Subject"], first["Message-ID"]), ("Grüße", "<1@example.org>"))
        self.assertIn("From here on", first.get_body(("plain",)).get_content())
        files = {p.get_filename(): p.get_payload(decode=True) for p in first.iter_attachments()}
        self.assertEqual(files["Größe a.pdf"], (LINK + "a/Gr%C3%B6%C3%9Fe%20a.pdf?x=1&y=2").encode())
        self.assertEqual(files["b.pdf"], (LINK + "b/b.pdf").encode())
        files = {p.get_filename(): p.get_payload(decode=True) for p in second.iter_attachments()}
        self.assertEqual(files, {"old.pdf": b"old", "b.pdf": (LINK + "c/b.pdf").encode()})

    def test_same_name_twice_and_unsafe_names(self):
        self.write(mail(1, links=[LINK + "a/x.pdf", LINK + "b/x.pdf", LINK + "c/..%2F..%2Fevil%3A.pdf"]))
        self.run_tool(lambda u: Reply(u.encode()), "--download")
        folder = os.path.join(self.out, "attachments", "2024-01-01_100001")
        self.assertEqual(len(os.listdir(folder)), 3)
        self.assertEqual(sorted(os.listdir(self.dir)), ["a.mbox", "out"])

    def test_incomplete_or_wrong_download_is_retried(self):
        self.write(mail(1, links=[LINK + "a/x.pdf"]), mail(2, links=[LINK + "b/y.pdf"]))
        bad = lambda u: Reply(b"abc", length=99) if "/a/" in u else Reply(b"<html>", "text/html")  # noqa: E731
        text, _ = self.run_tool(bad, "--download")
        self.assertIn("New copies: 0, failed downloads: 2", text)
        self.assertFalse(os.path.exists(os.path.join(self.out, "mails")))
        text, _ = self.run_tool(lambda u: Reply(b"good"), "--download")
        self.assertIn("New copies: 2, failed downloads: 0", text)
        text, opener = self.run_tool(lambda u: Reply(b"other"), "--download")
        self.assertIn("New copies: 0, failed downloads: 0", text)
        opener.open.assert_not_called()

    def test_refuses_redirect_without_https(self):
        with self.assertRaises(urllib.error.URLError):
            hey.HttpsOnly().redirect_request(None, None, 302, "", {}, "http://example.org/x")


class MboxCheck(Base):
    def test_counts(self):
        self.write(mail(1, sender="a@example.org"), mail(2, reply_to=1),
                   mail(3, sender="a@example.org", reply_to=2, attach=b"x"),
                   mail(4, sender="a@example.org", reply_to=99, headers=[("X-Gmail-Labels", "Holiday")]),
                   mail(4, sender="a@example.org"))
        before = self.digest()
        r, names, years, hits = mbox_check.read(self.box, [ME], ["holiday", "nothing"])
        self.assertEqual(before, self.digest())
        self.assertEqual((r["messages"], r["duplicates"], r["attachments"]), (5, 1, 1))
        self.assertEqual((r["replies"], r["replies_linked"]), (3, 2))
        self.assertEqual((r["sent"], r["sent_replies_linked"], r["answers_to_sent"]), (1, 1, 1))
        self.assertEqual(dict(years), {2024: 5})
        self.assertEqual([dict(h) for h in hits], [{"x-gmail-labels": 1}, {}])

    def test_text_that_looks_like_a_separator(self):
        self.write(mail(1, body="x\n\nFrom me\nhttps://example.org/"), mail(2))
        self.assertEqual(mbox_check.read(self.box)[0]["messages"], 2)

    def test_windows_line_endings(self):
        self.write(mail(1).replace(b"\n", b"\r\n"), mail(2).replace(b"\n", b"\r\n"))
        self.assertEqual(mbox_check.read(self.box)[0]["messages"], 2)


if __name__ == "__main__":
    unittest.main()
