#!/usr/bin/env python3
"""Check an MBOX email archive without showing anything private.

Usage:
  python3 -I mbox_check.py ARCHIVE.mbox
  python3 -I mbox_check.py ARCHIVE.mbox --me you@example.com
  python3 -I mbox_check.py ARCHIVE.mbox --find "Name of a label"

--me    also count sent messages and check whether replies find their
        earlier messages. Can be given more than once.
--find  look for a text in the headers only, for example the name of a label,
        and report which header holds it. Can be given more than once.

The file is only read. Nothing is written and nothing goes over the network.
The output holds numbers and header names, no addresses, subjects or texts.
"""
import argparse
import collections
import email.header
import email.utils
import os
import re

HEADER = re.compile(rb"^(?!https?:)[!-9;-~]+:", re.I)
MSGID = re.compile(r"<[^<>\s]+>")
ATTACHMENT = re.compile(rb"^content-disposition:\s*attachment", re.I)
ORDER = re.compile(r"label|folder|mailbox|collection|workflow|keyword|categor", re.I)


def messages(path):
    """Yield (header lines, number of attachments, size) for each message."""
    head, attachments, size = [], 0, 0
    in_head, started, blank, pending = True, False, True, None
    with open(path, "rb") as f:
        for line in f:
            if pending is not None:
                if HEADER.match(line):  # a real separator is followed by a header
                    if started:
                        yield head, attachments, size
                    head, attachments, size = [], 0, 0
                    in_head = started = True
                else:
                    size += len(pending)
                pending = None
            if blank and line.startswith(b"From "):
                pending, blank = line, False
                continue
            blank = not line.strip()
            if not started:
                continue
            size += len(line)
            if in_head:
                if blank:
                    in_head = False
                elif line[:1] in b" \t" and head:
                    head[-1] += line
                else:
                    head.append(line)
            if ATTACHMENT.match(line):
                attachments += 1
    if started:
        yield head, attachments, size


def decode(raw):
    text = re.sub(r"\r?\n\s+", " ", raw.decode("utf-8", "replace")).strip()
    try:
        return str(email.header.make_header(email.header.decode_header(text)))
    except Exception:
        return text


def read(path, me=(), find=()):
    """Collect all numbers in one pass."""
    me = {a.lower() for a in me}
    r = collections.Counter()
    names, years, ids = collections.Counter(), collections.Counter(), collections.Counter()
    hits = [collections.Counter() for _ in find]
    replies, sent_ids = [], set()
    for head, att, size in messages(path):
        fields = collections.defaultdict(list)
        for raw in head:
            name, _, value = raw.partition(b":")
            fields[name.decode("ascii", "replace").lower()].append(decode(value))
        names.update(fields.keys())
        r["messages"] += 1
        r["attachments"] += att
        r["with_attachment"] += att > 0
        r["largest"] = max(r["largest"], size)
        try:
            years[email.utils.parsedate_to_datetime(fields["date"][0]).year] += 1
        except Exception:
            r["no_date"] += 1
        found = MSGID.findall(" ".join(fields.get("message-id", [])))
        senders = {a.lower() for _, a in email.utils.getaddresses(fields.get("from", []))}
        mine = bool(senders & me)
        r["sent"] += mine
        if found:
            ids[found[0]] += 1
            if mine:
                sent_ids.add(found[0])
        else:
            r["no_id"] += 1
        parents = MSGID.findall(" ".join(fields.get("in-reply-to", []) + fields.get("references", [])))
        if parents:
            replies.append((parents, mine))
        for n, text in enumerate(find):
            for name, values in fields.items():
                if any(text.lower() in v.lower() for v in values):
                    hits[n][name] += 1
    r["duplicates"] = sum(n - 1 for n in ids.values())
    r["replies"] = len(replies)
    r["replies_linked"] = sum(any(p in ids for p in ps) for ps, _ in replies)
    r["sent_replies"] = sum(m for _, m in replies)
    r["sent_replies_linked"] = sum(m and any(p in ids for p in ps) for ps, m in replies)
    r["answers_to_sent"] = sum(not m and any(p in sent_ids for p in ps) for ps, m in replies)
    return r, names, years, hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archive")
    ap.add_argument("--me", action="append", default=[], metavar="ADDRESS")
    ap.add_argument("--find", action="append", default=[], metavar="TEXT")
    a = ap.parse_args()
    r, names, years, hits = read(a.archive, a.me, a.find)
    if not r["messages"]:
        ap.exit(1, "No messages found. Is this an MBOX file?\n")

    def row(label, value):
        print(f"{label + ':':<44}{value}")

    row("File size", f"{os.path.getsize(a.archive) / 1e6:.1f} MB")
    row("Messages", r["messages"])
    row("Messages per year", ", ".join(f"{y}: {n}" for y, n in sorted(years.items())))
    row("Without a readable date", r["no_date"])
    row("Repeated message IDs", r["duplicates"])
    row("Without a message ID", r["no_id"])
    row("Messages with attachments", r["with_attachment"])
    row("Attachments", r["attachments"])
    row("Largest message", f"{r['largest'] / 1e6:.1f} MB")
    row("Replies", r["replies"])
    row("  with an earlier message in the archive", r["replies_linked"])
    if a.me:
        row("Sent messages", r["sent"])
        row("Sent replies", r["sent_replies"])
        row("  with an earlier message in the archive", r["sent_replies_linked"])
        row("Received answers to a sent message", r["answers_to_sent"])
    print("\nHeaders that may hold labels or folders (messages):")
    order = [(n, c) for n, c in names.most_common() if ORDER.search(n)]
    for name, count in order:
        print(f"  {name}: {count}")
    if not order:
        print("  none")
    for n, counter in enumerate(hits, 1):
        print(f"\nSearch text {n} found in these headers (messages):")
        for name, count in counter.most_common():
            print(f"  {name}: {count}")
        if not counter:
            print("  none")


if __name__ == "__main__":
    main()
