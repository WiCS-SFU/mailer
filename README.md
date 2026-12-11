# WiCS Mailer

Send personalized emails from a Google Sheet. Templates use placeholders like `{organization}`; recipients live in a shared Sheet; preview is default until you add `--send`.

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
python3 mailer.py marketing
python3 mailer.py marketing --send
```

Always preview first. `--send` also asks you to type `Y` before anything goes out.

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
| `SENDER` / `REPLY_TO` | Same for every type |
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
- Column names lowercase; blank trailing rows ignored
- CCs are **not** in the Sheet — they come from `TYPES`

## Templates

Plain text in `templates/`. First line must be `Subject: ...`; the rest is the body.

```
Subject: WiCS x {organization}
Hi {organization} team,

We'd love to invite you...

Best,
SFU WiCS
```

`{placeholders}` match Sheet columns. Don't use literal `{` / `}` in the text.

## Tips

- Test with only your own address in the Sheet first
- Free Gmail ≈ 500 emails/day; the script waits 2s between sends
- Don't put your password in the code
- Don't rerun `--send` after a full success — it would mail everyone again. If a run stops early, the summary lists who was skipped

## Troubleshooting

| Error | Fix |
| --- | --- |
| `Template not found` / `Unknown type` | Run from the repo folder; name must match `templates/<name>.txt` and `TYPES` |
| Sheet download / access denied | Share as Anyone with the link → Viewer |
| `Tab '...' not found` | `TYPES[...]["tab"]` must match the Sheet tab name |
| Missing / blank columns | Header must include `email`, `organization` |
| `Login failed` | Use an app password, not your normal Gmail password |
