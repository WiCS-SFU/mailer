import argparse, csv, smtplib, sys, time
from getpass import getpass
from pathlib import Path
from email.message import EmailMessage

SENDER = "bianca.fbcd@gmail.com"
REPLY_TO = "wics@sfu.ca"
REQUIRED_COLUMNS = ["email", "organization"]

# Load template
def load_template(template):
    path = Path("templates", f"{template}.txt")

    if not path.exists():
        sys.exit(f"Template not found: {path}")

    text = path.read_text()
    first_line, _, body = text.partition("\n")

    if not first_line.startswith("Subject:"):
        sys.exit(f"{path} must start with 'Subject: [Insert your subject here]'")

    return first_line.removeprefix("Subject:").strip(), body.strip()

# Load recipients
def load_recipients(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"{path} is missing column(s): {', '.join(missing)}")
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
        sys.exit("Fix these in the CSV first:\n  " + "\n  ".join(problems))
    return rows

# Build the email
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
        sys.exit(
            f"Template uses {{{e.args[0]}}} but the CSV has no '{e.args[0]}' column "
            f"(line {line_num})."
        )

# Connect to Gmail, re-prompting for the password until it works
def connect_and_login():
    while True:
        password = getpass("Gmail app password (leave blank to cancel): ").strip()
        if not password:
            return None

        server = None
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
            server.login(SENDER, password)
            return server
        except smtplib.SMTPAuthenticationError:
            print("Login failed. Use a Gmail *app password*, not your normal password.")
        except smtplib.SMTPServerDisconnected:
            print("Gmail closed the connection (usually a wrong password).")
        except (OSError, smtplib.SMTPException) as e:
            print(f"Couldn't connect: {e}\nCheck your internet connection.")

        if server is not None:
            server.close()
        print("Try again, or leave the password blank to cancel.\n")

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

    if not args.send:
        for m in messages:
            print(f"To: {m['To']}\nSubject: {m['Subject']}\n\n{m.get_content()}\n{'-' * 40}\n")
        print(f"Preview only. Add --send to send {len(messages)} emails.")
        return

    confirm = input(f"Send {len(messages)} emails? Type 'Y' to continue: ")
    if confirm.strip().lower() != "y":
        sys.exit("Cancelled.")

    server = connect_and_login()
    if server is None:
        print("Cancelled. No emails were sent.")
        return

    sent = 0
    failed = []  # (address, reason)

    with server:
        try:
            for i, m in enumerate(messages):
                try:
                    server.send_message(m)
                    sent += 1
                    print(f"Sent to {m['To']}")
                except smtplib.SMTPServerDisconnected:
                    print("Connection to Gmail was lost. Stopping.")
                    for rest in messages[i:]:
                        failed.append((rest["To"], "not sent (connection lost)"))
                    break
                except smtplib.SMTPException as e:
                    print(f"FAILED to send to {m['To']}: {e}")
                    failed.append((m["To"], str(e)))
                time.sleep(2)
        except KeyboardInterrupt:
            print("\nStopped by user.")
            for rest in messages[sent + len(failed):]:
                failed.append((rest["To"], "not sent (stopped)"))

    print(f"\nDone. {sent} sent, {len(failed)} not sent.")
    if failed:
        print("These were NOT sent:")
        for address, reason in failed:
            print(f"  {address}: {reason}")

try:
    main()
except KeyboardInterrupt:
    print("\nCancelled.")