import argparse, csv, os, smtplib, sys, time
from getpass import getpass
from pathlib import Path
from email.message import EmailMessage

SENDER = "bianca.fbcd@gmail.com"
REPLY_TO = "wics@sfu.ca"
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
def load_recipients(path):
    if not Path(path).exists():
        fail(f"Recipients file not found: {path}", ["Include the .csv extension"])

    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            fail(f"{path} is missing column(s): {', '.join(missing)}")
        rows = list(reader)

    problems = []
    for line_num, row in enumerate(rows, start=2):  # line 1 is the header
        for col in REQUIRED_COLUMNS:
            value = (row[col] or "").strip()
            if not value:
                problems.append(f"Line {line_num}: '{col}' is blank")
            row[col] = value
        if row["email"] and "@" not in row["email"]:
            problems.append(f"Line {line_num}: '{row['email']}' is not a valid email")
    if problems:
        fail("Fix these in the CSV first:", problems)
    return rows

# ---------- Building email ---------------
def build_message(subject, body, row, line_num):
    try:
        msg = EmailMessage()
        msg["Subject"] = subject.format(**row)
        msg["From"] = SENDER
        msg["To"] = row["email"]
        msg["Reply-To"] = REPLY_TO
        msg.set_content(body.format(**row))
        return msg
    except KeyError as e:
        name = e.args[0]
        fail(f"Template uses {{{name}}} but the CSV has no '{name}' column (line {line_num}).")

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
    for i, m in enumerate(messages, start=1):
        divider(f"Email {i} of {len(messages)}")
        print()
        print(f"{bold('To:')}      {m['To']}")
        print(f"{bold('Subject:')} {m['Subject']}\n")
        print(m.get_content().strip())
        print()
    divider()
    print()
    info(f"Preview only. Nothing was sent. Add {bold('--send')} to send {len(messages)} emails.")

# ---------- Mailer CLI program -----------
def main():
    parser = argparse.ArgumentParser(description="Send templated emails from a CSV.")
    parser.add_argument("template", help="template name, e.g. sponsor_intro")
    parser.add_argument("recipients", help="CSV file with email,organization columns")
    parser.add_argument("--send", action="store_true", help="actually send (default is preview)")
    args = parser.parse_args()

    subject, body = load_template(args.template)
    rows = load_recipients(args.recipients)

    # Build everything first so any problem is caught before anything is sent
    messages = [
        build_message(subject, body, row, i) for i, row in enumerate(rows, start=2)
    ]

    print()
    print(bold("WiCS Mailer"))
    print(f"{dim('Template:')}   {args.template}")
    print(f"{dim('Recipients:')} {args.recipients} ({len(messages)} emails)")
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

try:
    main()
except KeyboardInterrupt:
    print()
    warn("Cancelled.")