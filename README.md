# WiCS Mailer

A small command-line tool for sending personalized emails to a list of recipients. You write an email template with placeholders like `{organization}`, keep recipients in a shared Google Sheet, and the script fills in the blanks and sends one email per person.

It uses only Python's standard library, so there is nothing to install.

## Features

- One email per recipient (never CC), personalized with placeholders
- Reusable email templates stored as plain text files
- Preview mode by default, so nothing is sent until you add `--send`
- Checks everything before sending: missing columns, blank cells, invalid emails, and unknown placeholders are all caught up front
- Confirmation prompt before sending
- Re-prompts for your password if login fails
- Keeps going if a single email fails, and lists anything that wasn't sent at the end
- Colored, readable terminal output

## Requirements

- Python 3.9 or newer (check with `python3 --version`)
- A Gmail account with an app password (see below)

## Setup

### 1. Get the files

Put `mailer.py` in a folder, and create a `templates` folder next to it:

```
mailer/
├── mailer.py
└── templates/
    └── marketing.txt
```

The folder must be named exactly `templates`.

### 2. Set the sender, reply-to, and recipients sheet

Open `mailer.py` and edit these lines near the top:

```python
SENDER = "your.address@gmail.com"
REPLY_TO = "wics@sfu.ca"
RECIPIENTS_SHEET = "https://docs.google.com/spreadsheets/d/.../edit?usp=sharing"
```

- `SENDER` is the Gmail account the emails are sent through.
- `REPLY_TO` is where replies go when someone hits Reply. It can be a different address from the sender.
- `RECIPIENTS_SHEET` is the Google Sheet the script always downloads for the recipient list. Keep it shared as **Anyone with the link → Viewer**.

### 3. Create a Gmail app password

The script cannot use your normal Gmail password. You need an app password instead:

1. Turn on 2-Step Verification for your Google account at https://myaccount.google.com/security
2. Go to https://myaccount.google.com/apppasswords
3. Enter a name (for example, "python mailer") and click **Create**
4. Copy the 16-character code Google shows you

You will paste this code when the script asks for your password. It is never saved to a file.

> **Why Gmail and not an SFU email?** SFU's email login does not allow scripts to sign in with a username and password over SMTP, so sending directly from an `@sfu.ca` account fails. Sending through Gmail with `Reply-To` set to the WiCS address is the workaround. Emails will show your Gmail address as the sender.

## Usage

Run the script from inside the `mailer` folder:

```
python3 mailer.py <template>           # preview only
python3 mailer.py <template> --send    # actually send
```

- `<template>` is the template filename without `.txt`
- Recipients always come from the hardcoded `RECIPIENTS_SHEET` Google Sheet

Example:

```
python3 mailer.py marketing
python3 mailer.py marketing --send
```

**Always run the preview first.** It shows every email exactly as it will be sent. Sending only happens with `--send`, and the script asks you to type `Y` before it does anything.

## The recipients Google Sheet

Edit the shared Google Sheet linked in `RECIPIENTS_SHEET`. One row per recipient. The first row must be the header, with exactly these column names (lowercase):

```
email,organization
hello@acme.com,Acme Corp
team@globex.com,Globex
```

Rules:

- Both columns are required, and no cell can be blank
- The `email` value must contain an `@`
- Column names are case-sensitive
- Keep the sheet shared as **Anyone with the link → Viewer** so the script can download it
- If the URL includes `gid=...`, that tab is used; otherwise the first tab (`gid=0`) is used

## Templates

A template is a `.txt` file in the `templates` folder. The **first line must start with `Subject:`**. Everything after that line is the email body.

`templates/sponsor_intro.txt`:

```
Subject: WiCS x {organization}
Hi {organization} team,

We'd love to invite you to sponsor our upcoming hackathon...

Best,
SFU Women in Computing Science
```

Anything in curly braces is replaced with the matching value from that recipient's row. Right now the available placeholders are `{email}` and `{organization}`. They work in both the subject and the body.

To use a template, give its filename without `.txt`. For example, `templates/marketing.txt` is used with `python3 mailer.py marketing`.

Note: because curly braces mean "placeholder", a template can't contain a literal `{` or `}`.

## Troubleshooting

| Problem | Likely cause and fix |
| --- | --- |
| `Template not found` | The template name is wrong, or you're not in the `mailer` folder. Run `pwd` and `ls templates`. |
| `Couldn't download the Google Sheet` / `access denied` / `web page instead of CSV` | Share the sheet as Anyone with the link → Viewer. Check `RECIPIENTS_SHEET` in `mailer.py`. |
| `is missing column(s)` | The Sheet header must be exactly `email,organization`. |
| `'organization' is blank` | A cell in that line of the Sheet is empty. Fill it in. |
| `Template uses {name} but the CSV has no 'name' column` | The template has a placeholder with no matching Sheet column. Fix the template or add the column. |
| `Login failed` | You used your normal Gmail password. Use an app password (see Setup, step 3). |
| `Gmail closed the connection` | Usually a wrong password. Try the app password again, or check your internet connection. |
| `IndentationError` | Spaces and tabs got mixed when pasting code. Use 4 spaces for indentation, not the Tab key. |

## Good practices

- **Preview first, every time.** Read the emails before sending.
- **Test on yourself.** Put only your own email in the Sheet and send that first.
- **Mind the limits.** Free Gmail accounts can send roughly 500 emails per day. The script waits 2 seconds between emails to avoid being flagged.
- **Keep contact lists controlled.** The Sheet is link-shared for download; only give edit access to people who should change the list.
- **Never put your password in the code.** The script asks for it each time on purpose.
- **Don't rerun a finished send.** The script doesn't remember who has already been emailed, so running `--send` twice sends everything twice. If a send was interrupted, the summary lists who didn't get an email. Leave only those people in the Sheet (or a temporary tab) and send again.

## Ideas for later

- HTML templates and attachments