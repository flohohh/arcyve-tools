<p align="center"><a href="https://arcyve.org"><img src="assets/header.png" alt="arcyve tools: small scripts for getting your own data and checking your copy. From arcyve.org" width="100%"></a></p>

When you download your data from an online service, something can be missing, and it is hard to see from the outside. These scripts find gaps, fill them where possible and show what is in your copy.

They come from the hands-on tests on **[arcyve.org](https://arcyve.org)**, where Florian downloads real data from real accounts and writes down what happened.

**[Scripts](#scripts)** · **[Getting started](#getting-started)** · **[Mistakes and changes](#mistakes-and-changes)** · **[License](#license)**

<table>
<tr>
<td width="33%" valign="top" align="center"><img src="assets/protect.svg" alt="" width="170"><br><b>Your archive stays as it is</b><br>The scripts only read it. New files go into a folder you choose, and nothing is overwritten.</td>
<td width="33%" valign="top" align="center"><img src="assets/get.svg" alt="" width="170"><br><b>Your data stays with you</b><br>Everything runs on your computer. If a script needs the internet, its page says what for.</td>
<td width="33%" valign="top" align="center"><img src="assets/readable.svg" alt="" width="170"><br><b>One readable file each</b><br>Python is all you need. You can read the whole script before you run it.</td>
</tr>
</table>

## Scripts

Sorted by the kind of data, like the services on arcyve.org.

### <img src="assets/email.svg" alt="" width="64" align="center"> Email

| Script | What it does | Works with | Tried on real data |
| --- | --- | --- | --- |
| **[HEY attachments](email/hey-attachments/)** | Adds large sent attachments to your HEY export: finds them, downloads them and saves complete copies of the messages | HEY | December 2026, Mac ([test report](https://arcyve.org/services/email/hey/)) |
| **[MBOX check](email/mbox-check/)** | Counts messages, attachments and replies, and looks for labels | Any MBOX file, for example from HEY or Gmail | December 2026, Mac, HEY export |

Automated tests with invented data run on Mac, Windows and Linux after every change.

## Getting started

1. **Install Python** 3.9 or newer, if you don't have it.

   | | How to get it | How to check |
   | --- | --- | --- |
   | **Mac** | Open Terminal and run the check. If Python is missing, macOS offers to install Apple's Command Line Developer Tools, which include it. | `python3 --version` |
   | **Windows** | Install it from [python.org](https://www.python.org/downloads/), then open PowerShell. | `py --version` |
   | **Linux** | It is usually there already. | `python3 --version` |

2. **Download the script.** Choose it in the list above, open the file ending in `.py` and select "Download raw file".
3. **Follow the page of the script.** The examples are written for Mac and Linux. On Windows, write `py` instead of `python3`.

## Mistakes and changes

If a script gives a wrong result, please open an issue and describe the problem without private data. An invented example is ideal. This is a spare-time project without technical support, so not every issue gets an answer.

The scripts are written with Claude, an AI model by Anthropic, and tried out by Florian.

## License

Use, change and share the scripts for free, at home or at work. Selling them, or a product or service that is mainly based on them, is not allowed. The [license](LICENSE) is MIT with the Commons Clause.

[arcyve.org](https://arcyve.org)
