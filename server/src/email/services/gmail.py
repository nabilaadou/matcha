import asyncio
import smtplib
import ssl
from email.headerregistry import Address
from email.message import EmailMessage
from typing import Annotated

from fastapi import Depends

from src.core.settings import Settings, get_settings


class GmailService:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self.settings = settings

    @staticmethod
    def _send_via_gmail(message: EmailMessage, username: str, app_password: str) -> None:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(username, app_password)
            smtp.send_message(message)

    async def send_email(self, recipient: str, subject: str, body: str) -> None:
        username = self.settings.gmail_smtp_username
        app_password = self.settings.gmail_smtp_app_password
        if username is None or app_password is None:
            raise ValueError("Gmail SMTP credentials are not configured")

        message = EmailMessage()
        message["From"] = Address(display_name="Matcha", addr_spec=username)
        message["To"] = Address(addr_spec=recipient)
        message["Subject"] = subject
        message.set_content(body)

        await asyncio.to_thread(
            self._send_via_gmail,
            message,
            username,
            app_password.get_secret_value(),
        )

    async def send_verification_email(self, recipient: str, verification_url: str) -> None:
        await self.send_email(
            recipient,
            "Verify your Matcha email address",
            "Verify your email address to finish setting up your Matcha account:\n\n"
            f"{verification_url}\n\n"
            "If you did not create a Matcha account, you can ignore this email.",
        )

    async def send_password_reset_email(self, recipient: str, reset_url: str) -> None:
        await self.send_email(
            recipient,
            "Reset your Matcha password",
            f"Use this link to reset your Matcha password:\n\n{reset_url}\n\n"
            "If you did not request a password reset, you can ignore this email.",
        )
