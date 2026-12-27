<a href="../../README.md"><img src="../../assets/header.png" alt="arcyve tools" width="420"></a>

# Checking an MBOX email archive

Many services hand over email as one large MBOX file, and it is hard to tell from the outside what is in it. `mbox_check.py` counts the messages, attachments and replies, so you can compare the numbers with your mailbox.

It prints numbers and the names of email headers. Addresses, subjects and texts are not shown, so the output is safe to share when you ask someone for help. The file name and your search texts stay on your screen only.

## How to use it

You need [Python](../../README.md#running-a-script) and an `.mbox` file.

```
python3 -I mbox_check.py archive.mbox
```

To include the messages you sent, add your address:

```
python3 -I mbox_check.py archive.mbox --me you@example.com
```

To find out whether labels or folders survived the export, search for the name of one:

```
python3 -I mbox_check.py archive.mbox --find "Summer holiday"
```

If the name only turns up in headers such as `subject` or `from`, the label itself is probably not in the export. In a Gmail export, labels are in the header `x-gmail-labels`.

## Reading the numbers

- **Messages:** some services count conversations instead of single messages. Then the archive has more.
- **Messages per year:** a year with far fewer messages than you expect is worth a closer look.
- **Replies with an earlier message in the archive:** a low share is normal for received mail, because newsletters and ticket systems often refer to messages you never got. For replies you sent yourself, the share should be high.
- **Attachments:** counts files marked as attachments. Pictures inside the text may not be included, so other programs can show a slightly higher number.

## Limits

The script shows what is in the file. It can't show what a service left out, so also look up a few messages by hand: an old one, one you sent, one with an attachment and a longer conversation.
