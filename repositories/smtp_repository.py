from email.message import EmailMessage
import aiosmtplib


class SMTPRepository:
    def __init__(self, host: str, port: int, user: str, password: str):
        self._host = host
        self._port = port
        self._user = user
        self._password = password

    async def send_email(self, to_email: str, subject: str, html_body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self._user
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(html_body, subtype="html")

        smtp = aiosmtplib.SMTP(hostname=self._host, port=self._port, start_tls=True)
        await smtp.connect()
        await smtp.login(self._user, self._password)
        await smtp.send_message(msg)
        await smtp.quit()
