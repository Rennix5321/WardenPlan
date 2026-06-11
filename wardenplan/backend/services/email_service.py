"""
Email Service — отправка писем подтверждения и приглашений
ГОСТ Р ИСО/МЭК 27001-2012, A.18
"""
import os
import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger("wanderplan.email")

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
EMAIL_FROM    = os.getenv("EMAIL_FROM", "noreply@wanderplan.ru")
SMTP_HOST     = os.getenv("SMTP_HOST", "")
SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER     = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")


async def send_verification_email(to_email: str, user_name: str, token: str) -> bool:
    verify_url = f"{FRONTEND_URL}/verify-email?token={token}"
    subject = "WanderPlan — Подтвердите ваш email"

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;color:#1a1410;">
      <h2 style="color:#c4714a;font-size:28px;margin-bottom:8px;">WanderPlan ✈️</h2>
      <p>Здравствуйте, <strong>{user_name}</strong>!</p>
      <p>Для подтверждения вашего email нажмите кнопку ниже:</p>
      <p style="margin:28px 0;">
        <a href="{verify_url}"
           style="background:#c4714a;color:#fff;padding:14px 28px;border-radius:8px;
                  text-decoration:none;font-weight:600;font-size:15px;">
          Подтвердить email
        </a>
      </p>
      <p style="color:#999;font-size:13px;">Ссылка действительна 24 часа.</p>
      <p style="color:#999;font-size:13px;">Если вы не регистрировались — просто проигнорируйте это письмо.</p>
      <hr style="border:none;border-top:1px solid #eee;margin:24px 0;">
      <p style="color:#ccc;font-size:12px;">WanderPlan — планировщик путешествий</p>
    </body></html>
    """

    text_body = f"Здравствуйте, {user_name}!\n\nПодтвердите email: {verify_url}\n\nСсылка действительна 24 часа."

    if not SMTP_USER or not SMTP_PASSWORD:
        logger.info(f"[EMAIL DEV] To: {to_email} | Subject: {subject}")
        logger.info(f"[EMAIL DEV] Verify URL: {verify_url}")
        logger.warning("SMTP_USER или SMTP_PASSWORD не заданы — письмо не отправлено")
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_FROM
        msg["To"]      = to_email
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html",  "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(EMAIL_FROM, [to_email], msg.as_string())

        logger.info(f"Verification email sent to {to_email}")
        return True

    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        return False


async def send_invitation_email(
    to_email: str, trip_name: str, inviter_name: str, role: str, trip_id: str
) -> bool:
    accept_url = f"{FRONTEND_URL}/trips/{trip_id}"
    role_text  = "редактора маршрута" if role == "organizer" else "участника"
    subject    = f"WanderPlan — Вас пригласили в поездку «{trip_name}»"

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;">
      <h2 style="color:#c4714a;">WanderPlan ✈️</h2>
      <p><strong>{inviter_name}</strong> приглашает вас в поездку <strong>«{trip_name}»</strong>
         в роли {role_text}.</p>
      <p style="margin:24px 0;">
        <a href="{accept_url}"
           style="background:#c4714a;color:#fff;padding:12px 24px;border-radius:8px;text-decoration:none;">
          Открыть поездку
        </a>
      </p>
    </body></html>
    """

    if not SMTP_USER or not SMTP_PASSWORD:
        logger.info(f"[EMAIL DEV] Invitation to: {to_email} | Trip: {trip_name}")
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_FROM
        msg["To"]      = to_email
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(EMAIL_FROM, [to_email], msg.as_string())

        logger.info(f"Invitation email sent to {to_email}")
        return True

    except Exception as e:
        logger.error(f"Failed to send invitation to {to_email}: {e}")
        return False
