import smtplib
from getpass import getpass
from email.message import EmailMessage

sender_email = "bianca.fbcd@gmail.com"
recipient_email = "fbd1@sfu.ca"
reply_email = "fbd1@sfu.ca"
email_contents_file = "message.txt"

with open(email_contents_file) as fp:
    msg = EmailMessage()
    msg.set_content(fp.read())

msg["Subject"] = "Test email"
msg["From"] = sender_email
msg["To"] = recipient_email
msg["Reply-To"] = reply_email

# Send the message via Gmail servers
with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
    s.login(sender_email, getpass("Enter your email password: "))
    s.send_message(msg)

print("email sent!")