"""test mail to the mock server inside the harness: deliver.py from subject [n]"""
import smtplib, sys
from email.message import EmailMessage
for i in range(int(sys.argv[3]) if len(sys.argv) > 3 else 1):
    m = EmailMessage(); m["From"] = sys.argv[1]; m["To"] = "alex@example.com"; m["Subject"] = sys.argv[2]; m["Message-ID"] = f"<{abs(hash((sys.argv[1], sys.argv[2], i)))}@test.example>"; m["Date"] = "Fri, 22 Dec 2000 10:00:00 -0500"; m.set_content("test\n")
    with smtplib.SMTP("127.0.0.1", 1025) as s: s.send_message(m)
