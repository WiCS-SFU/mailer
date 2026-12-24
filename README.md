# WiCS Mailer

Send personalized plain-text or HTML emails from a Google Sheet. Templates use placeholders like `{organization}`; recipients live in a shared Sheet; preview is default until you add `--send`.

Stdlib only — nothing to `pip install`. Needs Python 3.9+ and a Gmail app password.

## Quick start

```bash
git clone https://github.com/WiCS-SFU/mailer.git
cd mailer
```

1. In `mailer.py`, set your Gmail as `SENDER` (and adjust `TYPES` / CCs if needed).
2. Create a [Gmail app password](https://myaccount.google.com/apppasswords) (2-Step Verification must be on). Use this when the script asks — not your normal password.
3. Preview, then send:

```bash
# Plain text
python3 mailer.py marketing
python3 mailer.py marketing --send

# HTML
python3 mailer.py marketing --html
python3 mailer.py marketing --html --send

# Custom HTML template
python3 mailer.py marketing --html invitation.html
python3 mailer.py marketing --html invitation.html --send
```

Always preview first. `--send` also asks you to type `Y` before anything goes out.

HTML previews are saved to `preview.html` and show the first recipient's personalized email. Open the file in your browser or run the following command on macOS:

```bash
open preview.html
```

> SFU email can't be used for SMTP login, so we send via Gmail and set `REPLY_TO` to `wics@sfu.ca`. Recipients still see your Gmail as From.

## Config (`mailer.py`)

```python
SENDER = "your.address@gmail.com"
REPLY_TO = "wics@sfu.ca"
RECIPIENTS_SHEET = "https://docs.google.com/spreadsheets/d/.../edit?usp=sharing"
TYPES = {
    "marketing": {
        "tab": "Marketing",
        "cc": ["ops@example.com"],
    },
}
```

| Setting | Meaning |
| --- | --- |
| `SENDER` | Gmail address used to send emails |
| `REPLY_TO` | Address where recipients' replies will go |
| `RECIPIENTS_SHEET` | Shared spreadsheet (Anyone with the link → Viewer) |
| `TYPES` | Per type: Sheet tab + CC list applied to every email of that type |

Add a type: new Sheet tab + `templates/<name>.txt` + entry in `TYPES`.

## Recipients (Google Sheet)

Header row required:

```
email,organization
hello@acme.com,Acme Corp
```

- `email` and `organization` required (no blanks); emails need `@`
- Required column names lowercase; blank trailing rows ignored
- Additional columns can be used as placeholders
- CCs are **not** in the Sheet — they come from `TYPES`

## Templates

### Plain text

Create `templates/<name>.txt`. First line must be `Subject: ...`; the rest is the body.

```
Subject: WiCS x {organization}
Hi {organization} team,

We'd love to invite you...

Best,
SFU WiCS
```

`{placeholders}` match column names in the Google Sheet and are automatically replaced with each recipient's information.

### HTML

To send a designed email, save your email as an `.html` file and place it in the `templates/` folder.

You can keep multiple email designs in this folder and choose which one to send without changing any code.

For example:

```
templates/
├── marketing.txt
├── marketing.html
├── invitation.html
└── sponsorship.html
```

To use a specific design, enter its filename in the command:

```bash
# Preview the invitation email
python3 mailer.py marketing --html invitation.html

# Send the invitation email
python3 mailer.py marketing --html invitation.html --send
```

To switch designs, simply replace `invitation.html` in the command with the filename of your preferred design.

If no filename is specified, `marketing.html` is used by default.

Before sending:

- Update the subject line in `marketing.txt`.
- Use placeholders like `{organization}` in your HTML wherever you want personalized content.
- Open `preview.html` in your browser to check how the email looks.

All designs use the same Marketing recipient list and CC settings. Only the selected HTML body is sent; the plain-text body is ignored.

## Tips

- Test with only your own address in the Sheet first
- Gmail has daily sending limits; the script waits 2s between sends
- Don't put your password in the code
- Don't commit `preview.html`
- Only share recipient spreadsheets publicly if authorized
- Don't rerun `--send` after a full success — it would mail everyone again. If a run stops early, the summary lists who was skipped or failed

## Troubleshooting

| Error | Fix |
| --- | --- |
| `Template not found` / `Unknown type` | Run from the repo folder; name must match `templates/<name>.txt` and `TYPES` |
| `HTML template not found` | Check the HTML filename in `templates/` |
| Sheet download / access denied | Share as Anyone with the link → Viewer, if authorized |
| `Tab '...' not found` | `TYPES[...]["tab"]` must match the Sheet tab name |
| Missing / blank columns | Header must include `email`, `organization` |
| Missing placeholder | Make sure the corresponding column exists in the Sheet |
| `Login failed` | Use an app password, not your normal Gmail password |