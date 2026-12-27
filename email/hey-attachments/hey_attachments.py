#!/usr/bin/env python3
"""Bring back attachments that a HEY email export replaced with links.

Usage:
  python3 -I hey_attachments.py EXPORT.mbox you@hey.com OUTPUT_FOLDER
  python3 -I hey_attachments.py EXPORT.mbox you@hey.com OUTPUT_FOLDER --download

When the attachments of a message you sent are too large, HEY's MBOX export
holds links to app.hey.com instead of the files. Without --download this
program only reports what is missing. With --download it fetches those files and
writes a copy of each affected message with the real attachments inside.

  OUTPUT_FOLDER/attachments/<date>/   the downloaded files
  OUTPUT_FOLDER/mails/<date>.eml      the complete copies

What it does not do: it never changes the MBOX file, never overwrites a file,
sends no login or cookies, and contacts HEY only for the links found in your own
messages. Downloads follow HEY's redirect to its file storage, HTTPS only.
"""
import email
import email.encoders
import email.message
import email.policy
import email.utils
import html
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import unquote, urlsplit

HEADER = re.compile(rb"^(?!https?:)[!-9;-~]+:", re.I)
LINK = re.compile(r"https://app\.hey\.com/rails/active_storage/email/blobs/[^\s\"'<>)\]]+")


class HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise urllib.error.URLError("redirect without HTTPS refused")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(HttpsOnly)


def raw_messages(path, own):
    """Yield raw messages whose From header contains the given address."""
    buf, keep, in_head, field = [], False, True, b""
    blank, pending, started = True, None, False
    with open(path, "rb") as f:
        for line in f:
            if pending is not None:
                if HEADER.match(line):
                    if started and keep:
                        yield b"".join(buf)
                    buf, keep, in_head, field, started = [], False, True, b"", True
                elif started and (in_head or keep):
                    buf.append(pending)
                pending = None
            if blank and line.startswith(b"From "):
                pending, blank = line, False
                continue
            blank = not line.strip()
            if not started:
                continue
            if in_head:
                if line[:1] not in b" \t":
                    field = line.split(b":", 1)[0].lower()
                if field == b"from" and own in line.lower():
                    keep = True
                if blank:
                    in_head = False
                    if not keep:
                        buf = []
            if in_head or keep:
                buf.append(line)
    if started and keep:
        yield b"".join(buf)


def linked_files(msg):
    """Unique (file name, url) pairs of files linked on HEY, in order."""
    found, names = {}, set()
    for part in msg.walk():
        if part.get_content_maintype() != "text" or part.get_filename():
            continue
        data = (part.get_payload(decode=True) or b"").decode(part.get_content_charset() or "utf-8", "replace")
        for url in LINK.findall(html.unescape(data)):
            bits = urlsplit(url).path.rstrip("/").split("/")
            blob, name = bits[-2:]
            if blob in found or blob == "blobs":
                continue
            name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", unquote(name)).strip(". ") or "file"
            stem, ext = os.path.splitext(name)
            n = 2
            while name.casefold() in names:
                name, n = f"{stem} ({n}){ext}", n + 1
            names.add(name.casefold())
            found[blob] = (name, url)
    return list(found.values())


def download(url, target):
    """Fetch one file. Only a complete download gets its final name."""
    part = target + ".part"
    try:
        with OPENER.open(urllib.request.Request(url, headers={"User-Agent": "hey-attachments"}), timeout=60) as r:
            expected = r.headers.get("Content-Length")
            kind = r.headers.get_content_type()
            if kind == "text/html" and not target.lower().endswith((".html", ".htm")):
                raise OSError("got a web page instead of the file")
            size = 0
            with open(part, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
                    size += len(chunk)
        if expected is not None and int(expected) != size:
            raise OSError(f"incomplete: {size} of {expected} bytes")
        os.rename(part, target)
        return size
    finally:
        if os.path.exists(part):
            os.remove(part)


def restored(msg, files):
    """Copy of the message with unchanged headers and text plus the files as attachments."""
    if msg.get_content_type() == "multipart/mixed":
        outer = msg
    else:
        inner, outer = email.message.Message(), email.message.Message()
        for k, v in msg.items():
            low = k.lower()
            if low.startswith("content-"):
                inner[k] = v
            elif low != "mime-version":
                outer[k] = v
        inner.set_payload(msg.get_payload())
        inner.preamble, inner.epilogue = msg.preamble, msg.epilogue
        outer["MIME-Version"] = "1.0"
        outer["Content-Type"] = "multipart/mixed"
        outer.attach(inner)
    outer["X-Archive-Note"] = "Copy with attachments restored from HEY links; original is in the MBOX export"
    for path in files:
        kind, enc = mimetypes.guess_type(path)
        main, sub = (kind if kind and not enc else "application/octet-stream").split("/")
        part = email.message.Message()
        part["Content-Type"] = f"{main}/{sub}"
        name = os.path.basename(path)
        part.add_header("Content-Disposition", "attachment",
                        filename=name if name.isascii() else ("utf-8", "", name))
        with open(path, "rb") as f:
            part.set_payload(f.read())
        email.encoders.encode_base64(part)
        outer.attach(part)
    return outer.as_bytes(policy=email.policy.compat32.clone(mangle_from_=False))


def stamp_of(msg, used):
    try:
        base = email.utils.parsedate_to_datetime(msg["Date"]).strftime("%Y-%m-%d_%H%M%S")
    except Exception:
        base = "no-date"
    stamp, n = base, 2
    while stamp in used:
        stamp, n = f"{base}_{n}", n + 1
    used.add(stamp)
    return stamp


def main():
    args = [a for a in sys.argv[1:] if a != "--download"]
    fetch = "--download" in sys.argv
    if len(args) != 3 or any(a.startswith("--") for a in args):
        sys.exit(__doc__)
    path, own, out = args[0], args[1].lower().encode(), args[2]
    used, affected, files, failed, written = set(), 0, 0, 0, 0
    for raw in raw_messages(path, own):
        msg = email.message_from_bytes(raw, policy=email.policy.compat32)
        links = linked_files(msg)
        if not links:
            continue
        affected += 1
        files += len(links)
        stamp = stamp_of(msg, used)
        print(f"{stamp}: {len(links)} linked file(s)")
        if not fetch:
            continue
        folder = os.path.join(out, "attachments", stamp)
        os.makedirs(folder, exist_ok=True)
        paths, bad = [], 0
        for name, url in links:
            target = os.path.join(folder, name)
            if not os.path.exists(target):
                try:
                    download(url, target)
                    time.sleep(0.3)
                except (OSError, ValueError) as e:
                    bad += 1
                    print(f"  failed: {name} ({e})")
                    continue
            paths.append(target)
        failed += bad
        if bad:
            print("  copy not written, run the program again to retry")
            continue
        data = restored(msg, paths)
        inside = [p.get_payload(decode=True) for p in email.message_from_bytes(data).walk()
                  if p.get_content_disposition() == "attachment"][-len(paths):]
        for p, got in zip(paths, inside):
            with open(p, "rb") as f:
                if f.read() != got:
                    sys.exit(f"Check failed for {p}. The copy was not written.")
        os.makedirs(os.path.join(out, "mails"), exist_ok=True)
        try:
            with open(os.path.join(out, "mails", stamp + ".eml"), "xb") as f:
                f.write(data)
            written += 1
            print("  complete copy written and checked")
        except FileExistsError:
            print("  copy exists already, left as it is")
    print(f"\nMessages with linked files: {affected}, files: {files}")
    if fetch:
        print(f"New copies: {written}, failed downloads: {failed}")
    elif affected:
        print("Nothing was downloaded. Add --download to fetch the files.")


if __name__ == "__main__":
    main()
