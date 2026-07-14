"""Email dispatching utility for account verification and password resets."""

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib

from src.web.config import settings

logger = logging.getLogger(__name__)


def _is_offline_smtp() -> bool:
    return settings.SMTP_HOST in ("localhost", "127.0.0.1", "") and not settings.SMTP_USER


def send_email(to_email: str, subject: str, html_content: str) -> bool:
    """Send an HTML email via SMTP.

    Local/dev: logs content when SMTP is offline and returns True.
    Production: returns False on failure (callers should log; flows may continue safely).
    """
    to_email = to_email.strip().lower()

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.SMTP_FROM
    message["To"] = to_email
    message.attach(MIMEText(html_content, "html"))

    try:
        if _is_offline_smtp():
            logger.info("=== OFFLINE SMTP MODE: EMAIL CONTENT ===")
            logger.info("To: %s", to_email)
            logger.info("Subject: %s", subject)
            logger.info("Content: %s", html_content)
            logger.info("=========================================")
            return True

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USER:
                try:
                    server.starttls()
                except Exception:
                    pass
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.SMTP_FROM, [to_email], message.as_string())
            logger.info("Email successfully dispatched to %s", to_email)
            return True

    except Exception as e:
        logger.error("Failed to deliver SMTP mail: %s", e)
        if settings.is_production:
            return False
        # Dev fail-safe: still log body so flows are testable without SMTP
        logger.info("=== SMTP FAIL SAFE LOGGING (dev) ===")
        logger.info("To: %s", to_email)
        logger.info("Subject: %s", subject)
        logger.info("Content: %s", html_content)
        logger.info("====================================")
        return True


def send_verification_email(
    email: str,
    token: str,
    base_url: str | None = None,
) -> bool:
    """Send account verification link pointing at the React SPA."""
    origin = (base_url or settings.FRONTEND_URL).rstrip("/")
    verify_link = f"{origin}/verify?token={token}"
    subject = "Verify your HackFlow Account"
    html_content = f"""
    <html>
        <body style="font-family: Arial, sans-serif; background-color: #0d1117; color: #c9d1d9; padding: 20px;">
            <div style="max-width: 600px; margin: 0 auto; background-color: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 30px;">
                <h2 style="color: #58a6ff; text-align: center;">Welcome to HackFlow!</h2>
                <p>Thank you for signing up. Please click the button below to verify your email address and activate your account:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{verify_link}" style="background-color: #1f6feb; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; font-weight: bold;">Verify Email Address</a>
                </div>
                <p style="font-size: 12px; color: #8b949e;">If the button above does not work, copy and paste this link into your browser:</p>
                <p style="font-size: 12px; color: #58a6ff; word-break: break-all;">{verify_link}</p>
                <hr style="border: 0; border-top: 1px solid #30363d; margin: 20px 0;">
                <p style="font-size: 11px; color: #8b949e; text-align: center;">If you did not request this, please ignore this email.</p>
            </div>
        </body>
    </html>
    """
    return send_email(email, subject, html_content)


def send_password_reset_email(
    email: str,
    token: str,
    base_url: str | None = None,
) -> bool:
    """Send password reset link pointing at the React SPA."""
    origin = (base_url or settings.FRONTEND_URL).rstrip("/")
    reset_link = f"{origin}/reset-password?token={token}"
    subject = "Reset your HackFlow Password"
    html_content = f"""
    <html>
        <body style="font-family: Arial, sans-serif; background-color: #0d1117; color: #c9d1d9; padding: 20px;">
            <div style="max-width: 600px; margin: 0 auto; background-color: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 30px;">
                <h2 style="color: #ff7b72; text-align: center;">Password Reset Request</h2>
                <p>We received a request to reset your password. Click the button below to set a new password:</p>
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{reset_link}" style="background-color: #da3633; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; font-weight: bold;">Reset Password</a>
                </div>
                <p style="font-size: 12px; color: #8b949e;">If the button above does not work, copy and paste this link into your browser:</p>
                <p style="font-size: 12px; color: #58a6ff; word-break: break-all;">{reset_link}</p>
                <hr style="border: 0; border-top: 1px solid #30363d; margin: 20px 0;">
                <p style="font-size: 11px; color: #8b949e; text-align: center;">If you did not request this password reset, please ignore this email. Your password will remain unchanged.</p>
            </div>
        </body>
    </html>
    """
    return send_email(email, subject, html_content)
