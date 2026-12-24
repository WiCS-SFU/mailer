import argparse, csv, io, os, re, smtplib, sys, time
from getpass import getpass
from pathlib import Path
from email.message import EmailMessage
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from html import escape

SENDER = "bianca.fbcd@gmail.com"
REPLY_TO = "wics@sfu.ca"
RECIPIENTS_SHEET = (
    "https://docs.google.com/spreadsheets/d/"
    "126LdY14auA0qRkq4G7XvWIQqrREELTT6j-I-PN4Cogk/edit?usp=sharing"
)
# Each type has its own Sheet tab and CC list.
# SENDER and REPLY_TO above apply to every type.
TYPES = {
    "marketing": {
        "tab": "Marketing",
        "cc": [
            "fbd1@sfu.ca",
        ],
    },
}
REQUIRED_COLUMNS = ["email", "organization"]

WIDTH = 50

# ---------- Terminal formatting ----------
USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ

def style(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text

def bold(t): return style(t, "1")
def dim(t): return style(t, "2")
def green(t): return style(t, "32")
def red(t): return style(t, "31")
def yellow(t): return style(t, "33")
def cyan(t): return style(t, "36")


def success(msg): print(f"{green('✔')} {msg}")
def error(msg): print(f"{red('✘')} {msg}")
def warn(msg): print(f"{yellow('!')} {msg}")
def info(msg): print(f"{cyan('›')} {msg}")


def divider(label=""):
    start = f"━━━ {label} " if label else ""
    print(cyan(start + "━" * max(0, WIDTH - len(start))))


def fail(msg, details=()):
    """Print a clean error (with optional bullet list) and exit."""
    error(bold(msg))
    for d in details:
        print(f"    {red('•')} {d}")
    sys.exit(1)


# ---------- Loading templates ------------
def load_template(template):
    path = Path("templates", f"{template}.txt")

    if not path.exists():
        fail(f"Template not found: {path}")

    text = path.read_text()
    first_line, _, body = text.partition("\n")

    if not first_line.startswith("Subject:"):
        fail(f"{path} must start with 'Subject: [Insert your subject here]'")

    return first_line.removeprefix("Subject:").strip(), body.strip()

# ---------- Loading recipients -----------
SHEETS_ID_RE = re.compile(
    r"https?://docs\.google\.com/spreadsheets/d/([a-zA-Z0-9-_]+)"
)
# htmlview lists tabs as: items.push({name: "Marketing", ... gid: "0", ...})
SHEET_TAB_RE = re.compile(
    r'name:\s*"([^"]+)"[^}]*?\bgid:\s*"([^"]+)"',
    re.DOTALL,
)


def spreadsheet_id(url):
    match = SHEETS_ID_RE.match(url.strip())
    if not match:
        fail(f"Invalid Google Sheets URL: {url}")
    return match.group(1)


def http_get(url):
    req = Request(url, headers={"User-Agent": "WiCS-Mailer/1.0"})
    try:
        with urlopen(req, timeout=30) as resp:
            content_type = (resp.headers.get_content_type() or "").lower()
            raw = resp.read()
            return content_type, raw
    except HTTPError as e:
        if e.code in (401, 403):
            fail(
                "Couldn't download the Google Sheet (access denied).",
                ["Share the sheet as Anyone with the link → Viewer"],
            )
        fail(f"Couldn't download the Google Sheet (HTTP {e.code}).")
    except URLError as e:
        fail(f"Couldn't download the Google Sheet: {e.reason}", ["Check your internet connection."])
    except TimeoutError:
        fail("Timed out downloading the Google Sheet.", ["Check your internet connection and try again."])


def spreadsheet_meta(sheet_id):
    """Return (document_title, {tab_name: gid}) from the public htmlview page."""
    htmlview = f"https://docs.google.com/spreadsheets/d/{sheet_id}/htmlview"
    _, raw = http_get(htmlview)
    text = raw.decode("utf-8", errors="replace")

    title_match = re.search(r"<title>([^<]+)</title>", text)
    title = (title_match.group(1) if title_match else "").strip()
    title = re.sub(r"\s*-\s*Google\s+(?:Drive|Sheets)\s*$", "", title).strip()
    if not title:
        title = "Google Sheet"

    tabs = {name: gid for name, gid in SHEET_TAB_RE.findall(text)}
    if not tabs:
        fail(
            "Couldn't find any tabs in the Google Sheet.",
            [
                "Share the sheet as Anyone with the link → Viewer",
                "Open the link in a browser and confirm the tabs load",
            ],
        )
    return title, tabs


def resolve_tab_gid(sheet_id, tab_name):
    title, tabs = spreadsheet_meta(sheet_id)
    if tab_name in tabs:
        return title, tabs[tab_name]

    # Case-insensitive fallback
    lowered = {name.lower(): gid for name, gid in tabs.items()}
    if tab_name.lower() in lowered:
        return title, lowered[tab_name.lower()]

    available = ", ".join(sorted(tabs))
    fail(
        f"Tab '{tab_name}' not found in the Google Sheet.",
        [f"Available tabs: {available}", "Update TYPES in mailer.py"],
    )


def sheets_export_url(url, tab_name):
    """Build a CSV export URL for a named tab (resolved to gid)."""
    sheet_id = spreadsheet_id(url)
    title, gid = resolve_tab_gid(sheet_id, tab_name)
    export = (
        f"https://docs.google.com/spreadsheets/d/{sheet_id}/export"
        f"?format=csv&gid={gid}"
    )
    return title, export


def fetch_sheets_csv(url, tab_name):
    title, export = sheets_export_url(url, tab_name)
    info("Loading recipient emails...")
    content_type, raw = http_get(export)

    if "text/html" in content_type or raw.lstrip().startswith(b"<"):
        fail(
            "Google returned a web page instead of CSV.",
            ["Share the sheet as Anyone with the link → Viewer"],
        )

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        fail("Loaded file is not valid UTF-8 CSV.")

    if not text.strip():
        fail(f"Google Sheet tab '{tab_name}' download was empty.")

    success(f"Loaded recipients from '{title}' (Tab: '{tab_name}')")
    return text


def parse_recipients(text):
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        fail("Google Sheet has no header row.")

    # Normalize headers (trim whitespace / BOM leftovers)
    fieldnames = [(name or "").strip() for name in reader.fieldnames]
    reader.fieldnames = fieldnames

    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if missing:
        fail(f"Google Sheet is missing column(s): {', '.join(missing)}")

    rows = []
    problems = []
    for line_num, raw_row in enumerate(reader, start=2):  # line 1 is the header
        row = {(k or "").strip(): (v or "").strip() for k, v in raw_row.items()}

        # Skip fully blank rows (common trailing rows in Sheets exports)
        if not any(row.get(c) for c in REQUIRED_COLUMNS):
            continue

        for col in REQUIRED_COLUMNS:
            value = row.get(col, "")
            if not value:
                problems.append(f"Line {line_num}: '{col}' is blank")
            row[col] = value

        if row.get("email") and "@" not in row["email"]:
            problems.append(f"Line {line_num}: '{row['email']}' is not a valid email")

        # Leave other columns available for template placeholders
        rows.append(row)

    if problems:
        fail("Fix these in the Google Sheet first:", problems)
    if not rows:
        fail("Google Sheet has no recipient rows.")
    return rows


def type_config(type_name):
    cfg = TYPES.get(type_name)
    if not cfg:
        known = ", ".join(sorted(TYPES)) or "(none)"
        fail(
            f"Unknown type '{type_name}'.",
            [f"Known types: {known}", "Add it to TYPES in mailer.py"],
        )

    tab = (cfg.get("tab") or "").strip()
    if not tab:
        fail(f"Type '{type_name}' is missing a 'tab' in TYPES.")

    cc = []
    for addr in cfg.get("cc") or []:
        addr = str(addr).strip()
        if not addr:
            continue
        if "@" not in addr:
            fail(f"Type '{type_name}' has invalid CC address: '{addr}'")
        cc.append(addr)

    return {"tab": tab, "cc": cc}


def load_recipients(type_name):
    cfg = type_config(type_name)
    rows = parse_recipients(fetch_sheets_csv(RECIPIENTS_SHEET, cfg["tab"]))
    return rows, cfg

# ---------- Building email ---------------
def build_message(subject, body, row, line_num, cc=(), html_body=None):
    try:
        msg = EmailMessage()
        msg["Subject"] = subject.format(**row)
        msg["From"] = SENDER
        msg["To"] = row["email"]

        if cc:
            msg["Cc"] = ", ".join(cc)

        msg["Reply-To"] = REPLY_TO

        if html_body is not None:
            safe_row = {
                key: escape(value)
                for key, value in row.items()
            }

            rendered_html = re.sub(
                r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}",
                lambda match: safe_row[match.group(1)],
                html_body
            )

            msg.set_content(rendered_html, subtype="html")

        else:
            msg.set_content(body.format(**row))

        return msg

    except KeyError as e:
        name = e.args[0]
        fail(
            f"Template uses {{{name}}} but the Google Sheet "
            f"has no '{name}' column (line {line_num})."
        )
# --- Gmail connection & password entry ---
def connect_and_login():
    while True:
        password = getpass(f"{yellow('?')} Gmail app password (leave blank to cancel): ").strip()
        if not password:
            return None

        server = None
        try:
            info("Logging in...")
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
            server.login(SENDER, password)
            success("Logged in")
            return server
        except smtplib.SMTPAuthenticationError:
            error("Login failed. Use a Gmail app password, not your normal password.")
        except smtplib.SMTPServerDisconnected:
            error("Gmail closed the connection (usually a wrong password).")
        except (OSError, smtplib.SMTPException) as e:
            error(f"Couldn't connect: {e}")
            warn("Check your internet connection.")

        if server is not None:
            server.close()
        print(dim("  Try again, or leave the password blank to cancel.\n"))

# ---------- Preview emails ---------------
def print_preview(messages):
    if messages:
        html_part = messages[0].get_body(preferencelist=("html",))

        if html_part:
            Path("preview.html").write_text(
                html_part.get_content(),
                encoding="utf-8"
            )
            info("HTML preview saved to preview.html")

    for i, m in enumerate(messages, start=1):
        divider(f"Email {i} of {len(messages)}")
        print()
        print(f"{bold('To:')}      {m['To']}")
        if m.get("Cc"):
            print(f"{bold('Cc:')}      {m['Cc']}")
        print(f"{bold('Subject:')} {m['Subject']}\n")
        if m.get_content_type() == "text/html":
            info("HTML email — open preview.html to view")
        else:
            print(m.get_content().strip())
    print()
    divider()
    print()
    info(f"Preview only. Nothing was sent. Add {bold('--send')} to send {len(messages)} emails.")

# ---------- Mailer CLI program -----------
def main():
    parser = argparse.ArgumentParser(description="Send templated emails from a Google Sheet.")
    parser.add_argument("template", help="type/template name, e.g. marketing")
    parser.add_argument("--send", action="store_true", help="actually send (default is preview)")
    parser.add_argument(
        "--html",
        nargs="?",
        const="default",
        default=None,
        metavar="FILE",
        help="send an HTML template (optional filename)"
    )    
    args = parser.parse_args()

    subject, body = load_template(args.template)

    html_body = None

    if args.html:
        filename = (
            f"{args.template}.html"
            if args.html == "default"
            else args.html
        )

        html_path = Path("templates", filename)

        if not html_path.exists():
            fail(f"HTML template not found: {html_path}")

        html_body = html_path.read_text(encoding="utf-8")
    rows, cfg = load_recipients(args.template)

    # Build everything first so any problem is caught before anything is sent
    messages = [
        build_message(
            subject,
            body,
            row,
            i,
            cc=cfg["cc"],
            html_body=html_body
        )
        for i, row in enumerate(rows, start=2)
    ]

    print()
    print(bold("WiCS Mailer"))
    print(f"{dim('Type:')}       {args.template}")
    print(f"{dim('Recipients:')} Google Sheet / {cfg['tab']} ({len(messages)} emails)")
    print(f"{dim('Cc:')}         {', '.join(cfg['cc']) if cfg['cc'] else '(none)'}")
    print(f"{dim('From:')}       {SENDER}")
    print(f"{dim('Reply-To:')}   {REPLY_TO}\n")

    if not args.send:
        print_preview(messages)
        return

    confirm = input(f"{yellow('?')} Send {len(messages)} emails? Type 'Y' to continue: ")
    if confirm.strip().lower() not in ("y", "yes"):
        warn("Cancelled. No emails were sent.")
        return

    server = connect_and_login()
    if server is None:
        warn("Cancelled. No emails were sent.")
        return

    sent = 0
    failed = []  # (address, reason)
    total = len(messages)

    print()
    divider("Sending")
    print()

    with server:
        try:
            for i, m in enumerate(messages, start=1):
                tag = dim(f"[{i}/{total}]")
                try:
                    server.send_message(m)
                    sent += 1
                    print(f"{tag} {green('✔')} {m['To']}")
                except smtplib.SMTPServerDisconnected:
                    print(f"{tag} {red('✘')} {m['To']}")
                    error("Connection to Gmail was lost. Stopping.")
                    for rest in messages[i - 1:]:
                        failed.append((rest["To"], "not sent (connection lost)"))
                    break
                except smtplib.SMTPException as e:
                    print(f"{tag} {red('✘')} {m['To']}: {e}")
                    failed.append((m["To"], str(e)))
                time.sleep(2)
        except KeyboardInterrupt:
            print()
            warn("Stopped by user.")
            for rest in messages[sent + len(failed):]:
                failed.append((rest["To"], "not sent (stopped)"))

    print()
    divider("Summary")
    print()

    if sent:
        success(f"{sent} sent")
    if failed:
        error(f"{len(failed)} not sent:")
        for address, reason in failed:
            print(f"    {red('•')} {address} {dim('(' + reason + ')')}")
    else:
        success(bold("All emails sent!"))

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        warn("Cancelled.")