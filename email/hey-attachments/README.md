<a href="../../README.md"><img src="../../assets/header.png" alt="arcyve tools" width="420"></a>

# Attachments missing from a HEY email export

HEY exports all your email as one MBOX file. When the attachments of a message you **sent** are too large, the export holds links to HEY instead of the files. The links still work today, but the files themselves are not in your archive.

`hey_attachments.py` finds these messages, downloads the files and writes a complete copy of each message.

## Results from the hands-on test

Florian ran the script on a HEY export with 55,025 messages on 27 December 2026:

- 2 of 1,016 sent messages were affected, with 24 files in total.
- HEY's export page says that sent attachments bigger than 20 MB are left out. In one message the largest of 20 files was 5.1 MB, but together they came to 21.2 MB, and none of the 20 was in the export. So the limit seems to apply to the message as a whole.
- In the other message one file had 23 MB. The three small ones next to it were missing as well.
- The links open without signing in to HEY, which is how the people you write to can open them. Anyone who has such a link can download the file.

## How to use it

You need your HEY export (an `.mbox` file) and [Python](../../README.md#running-a-script).

**1. See whether anything is missing.** This step downloads nothing.

```
python3 -I hey_attachments.py HEY-emails.mbox you@hey.com HEY-Attachments
```

Replace the first name with your export file and the address with your own. On a Mac you can drag the file into the Terminal window instead of typing its name. If you also send from other addresses, run it once for each, with a separate output folder.

**2. Download the files and write the copies.**

```
python3 -I hey_attachments.py HEY-emails.mbox you@hey.com HEY-Attachments --download
```

You then have:

```
HEY-Attachments/
  attachments/2026-01-15_093000/   the files, one folder per message
  mails/2026-01-15_093000.eml      the message with its attachments
```

If a download fails, run the same line again. Files that are already there are kept.

**3. Look at the result.** Open an `.eml` file in a mail program and check the attachments. Then store the folder next to your export.

## How it works

1. It reads the MBOX file message by message and keeps those with your address in the From line.
2. In their text it looks for links that begin with `https://app.hey.com/rails/active_storage/email/blobs/`.
3. With `--download` it fetches each file over HTTPS. It sends no login and no cookies. HEY redirects to its file storage, and the script follows only if that is HTTPS too. A web page instead of a file, or an incomplete file, counts as failed.
4. It copies the message, adds the files as normal attachments and compares them byte by byte with the downloads. The headers and the text stay the same, including the old links. One extra header, `X-Archive-Note`, marks the copy.

The copy goes into a new `.eml` file. The original message in the MBOX file does not change.

## Limits

- It covers messages you sent. If someone else sends you large files from HEY, those can be links as well, and the script does not collect them.
- It depends on HEY's links working. If HEY changes them or you no longer have an account, downloads may fail, so it makes sense to run it soon after the export.
- A digital signature on the original message may not verify in the copy, because the copy has more content.
