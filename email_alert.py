import json
import os
import secrets
import smtplib
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

# Load optional .env file from project root without extra dependencies
def _load_dotenv(path=".env"):
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except Exception:
        pass


_load_dotenv()


def _search_mapping_for_secret(mapping, target_upper: str):
    """Find a secret key case-insensitively at top level or one nested TOML section deep."""
    try:
        for k, v in mapping.items():
            if str(k).strip().upper() == target_upper and not hasattr(v, "items"):
                val = str(v).strip()
                if val:
                    return val
        for _, v in mapping.items():
            if hasattr(v, "items"):
                found = _search_mapping_for_secret(v, target_upper)
                if found:
                    return found
    except Exception:
        pass
    return ""


def _get_secret(key: str, default: str = "") -> str:
    """Read dynamically from environment / .env first, then Streamlit Cloud st.secrets."""
    val = os.getenv(key)
    if val is not None and val.strip() != "":
        return val.strip()
    try:
        import streamlit as st
        found = _search_mapping_for_secret(st.secrets, key.strip().upper())
        if found:
            return found
    except Exception:
        pass
    return default


def _list_secret_keys():
    """Return ONLY secret key names (never values) for safe troubleshooting."""
    keys = []
    for env_k in ("EMAIL_WEBHOOK_URL", "BREVO_API_KEY", "RESEND_API_KEY", "SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD"):
        if os.getenv(env_k):
            keys.append(f"env:{env_k}")
    try:
        import streamlit as st
        for k, v in st.secrets.items():
            if hasattr(v, "items"):
                for sub_k in v.keys():
                    keys.append(f"secrets:{k}.{sub_k}")
            else:
                keys.append(f"secrets:{k}")
    except Exception:
        pass
    return keys


SMTP_PRESETS = {
    "Gmail": {"host": "smtp.gmail.com", "port": 587},
    "Brevo": {"host": "smtp-relay.brevo.com", "port": 587},
    "Outlook / Hotmail": {"host": "smtp.office365.com", "port": 587},
    "Yahoo": {"host": "smtp.mail.yahoo.com", "port": 587},
    "Custom SMTP": {"host": "", "port": 587},
}

# SMTP configuration (loaded from .env, environment variables, or Streamlit Cloud secrets)
SMTP_HOST = _get_secret("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(_get_secret("SMTP_PORT", "587") or 587)
SMTP_USERNAME = _get_secret("SMTP_USERNAME", "")
SMTP_PASSWORD = _get_secret("SMTP_PASSWORD", "")
SENDER_EMAIL = _get_secret("SENDER_EMAIL", "")

SMTP_CONFIGURED_VIA_ENV = bool(SMTP_HOST and SMTP_USERNAME and SMTP_PASSWORD)

ALERT_CONFIG_FILE = "alert_config.json"
ALERT_LOGS_FILE = "alert_logs.json"


def get_or_create_ntfy_topic():
    """Return a persisted random ntfy.sh topic so the user can subscribe once."""
    if os.path.exists(ALERT_CONFIG_FILE):
        try:
            with open(ALERT_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                if cfg.get("ntfy_topic"):
                    return cfg["ntfy_topic"]
        except Exception:
            pass

    topic = f"stock-alert-{secrets.token_hex(6)}"
    save_ntfy_topic(topic)
    return topic


def save_ntfy_topic(topic: str):
    cfg = {}
    if os.path.exists(ALERT_CONFIG_FILE):
        try:
            with open(ALERT_CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
    cfg["ntfy_topic"] = topic.strip()
    with open(ALERT_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def log_alert(channel: str, target: str, subject: str, message: str, success: bool, details=None):
    """Append alert attempt to a local JSON log file."""
    logs = []
    if os.path.exists(ALERT_LOGS_FILE):
        try:
            with open(ALERT_LOGS_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except Exception:
            logs = []

    logs.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "channel": channel,
        "target": target,
        "subject": subject,
        "message": message,
        "success": success,
        "details": details,
    })

    # Keep the latest 100 entries
    logs = logs[-100:]
    with open(ALERT_LOGS_FILE, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2)


def load_alert_logs():
    if not os.path.exists(ALERT_LOGS_FILE):
        return []
    try:
        with open(ALERT_LOGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def send_email_alert(to_email, subject, message, smtp_config=None):
    cfg = smtp_config or {}
    host = (cfg.get("host") or SMTP_HOST).strip()
    port = int(cfg.get("port") or SMTP_PORT)
    username = (cfg.get("username") or SMTP_USERNAME).strip()
    password = (cfg.get("password") or SMTP_PASSWORD).strip()
    sender = (cfg.get("sender_email") or username or SENDER_EMAIL).strip()

    if not to_email or not host or not username or not password:
        resp = {"error": "Recipient email, SMTP host, username, and password/app password are required."}
        log_alert("email", to_email, subject, message, False, resp)
        return False, resp

    try:
        msg = MIMEMultipart()
        msg["From"] = sender
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(message, "plain", "utf-8"))

        if port == 465:
            server = smtplib.SMTP_SSL(host, port, timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
            server.ehlo()
            server.starttls()
            server.ehlo()

        server.login(username, password)
        server.send_message(msg)
        server.quit()

        resp = {"status": "email_sent", "host": host, "port": port, "from": sender, "to": to_email}
        log_alert("email", to_email, subject, message, True, resp)
        return True, resp

    except smtplib.SMTPAuthenticationError as e:
        hint = (
            "For Gmail, enable 2-Step Verification and use a 16-character Google App Password "
            "(not your normal login password)."
            if "gmail" in host.lower()
            else "Check your SMTP username and API/SMTP key (regenerate it if expired)."
        )
        resp = {"error": f"SMTP authentication failed ({e.smtp_code}): {e.smtp_error.decode(errors='ignore')}", "hint": hint, "host": host}
        log_alert("email", to_email, subject, message, False, resp)
        return False, resp
    except Exception as e:
        resp = {"error": str(e), "host": host, "port": port}
        log_alert("email", to_email, subject, message, False, resp)
        return False, resp


def send_ntfy_alert(topic: str, subject: str, message: str, server: str = "https://ntfy.sh"):
    """Send a free push notification via ntfy.sh (no signup or API key required)."""
    topic = (topic or "").strip()
    if not topic:
        resp = {"error": "ntfy topic is required."}
        log_alert("ntfy", topic, subject, message, False, resp)
        return False, resp

    url = f"{server.rstrip('/')}/{topic}"
    safe_title = subject.encode("ascii", errors="ignore").decode("ascii").strip() or "Stock Price Alert"

    try:
        r = requests.post(
            url,
            data=message.encode("utf-8"),
            headers={
                "Title": safe_title,
                "Priority": "high",
                "Tags": "chart_with_upwards_trend",
            },
            timeout=10,
        )
        if 200 <= r.status_code < 300:
            resp = {"status": "ntfy_sent", "url": url, "http_status": r.status_code}
            log_alert("ntfy", topic, subject, message, True, resp)
            return True, resp

        resp = {"error": f"HTTP {r.status_code}", "body": r.text[:200], "url": url}
        log_alert("ntfy", topic, subject, message, False, resp)
        return False, resp

    except Exception as e:
        resp = {"error": str(e), "url": url}
        log_alert("ntfy", topic, subject, message, False, resp)
        return False, resp


def send_discord_alert(webhook_url: str, subject: str, message: str):
    """Send an alert message to a Discord channel via webhook URL."""
    webhook_url = (webhook_url or "").strip()
    if not webhook_url:
        resp = {"error": "Discord webhook URL is required."}
        log_alert("discord", "", subject, message, False, resp)
        return False, resp

    try:
        r = requests.post(
            webhook_url,
            json={"content": f"**{subject}**\n{message}"},
            timeout=10,
        )
        if 200 <= r.status_code < 300:
            resp = {"status": "discord_sent", "http_status": r.status_code}
            log_alert("discord", "discord_webhook", subject, message, True, resp)
            return True, resp

        resp = {"error": f"HTTP {r.status_code}", "body": r.text[:200]}
        log_alert("discord", "discord_webhook", subject, message, False, resp)
        return False, resp

    except Exception as e:
        resp = {"error": str(e)}
        log_alert("discord", "discord_webhook", subject, message, False, resp)
        return False, resp


def send_telegram_alert(bot_token: str, chat_id: str, subject: str, message: str):
    """Send an alert message via Telegram Bot API."""
    bot_token = (bot_token or "").strip()
    chat_id = (chat_id or "").strip()
    if not bot_token or not chat_id:
        resp = {"error": "Telegram bot token and chat ID are required."}
        log_alert("telegram", chat_id, subject, message, False, resp)
        return False, resp

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        r = requests.post(
            url,
            json={"chat_id": chat_id, "text": f"{subject}\n\n{message}"},
            timeout=10,
        )
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code == 200 and data.get("ok"):
            resp = {"status": "telegram_sent", "chat_id": chat_id}
            log_alert("telegram", chat_id, subject, message, True, resp)
            return True, resp

        resp = {"error": data.get("description", f"HTTP {r.status_code}")}
        log_alert("telegram", chat_id, subject, message, False, resp)
        return False, resp

    except Exception as e:
        resp = {"error": str(e)}
        log_alert("telegram", chat_id, subject, message, False, resp)
        return False, resp


# Optional passwordless / API email secrets (env, .env, or Streamlit Cloud secrets)
EMAIL_WEBHOOK_URL = _get_secret("EMAIL_WEBHOOK_URL", "").strip()
BREVO_API_KEY = _get_secret("BREVO_API_KEY", "").strip()
RESEND_API_KEY = _get_secret("RESEND_API_KEY", "").strip()


def send_local_alert(subject: str, message: str):
    """Log the alert locally without sending over the network."""
    resp = {"status": "logged_locally"}
    log_alert("local", "in_app", subject, message, True, resp)
    return True, resp


def get_email_backend_status():
    """Return (is_configured, provider_label) dynamically from env / .env / st.secrets."""
    if _get_secret("EMAIL_WEBHOOK_URL"):
        return True, "Google Apps Script"
    if _get_secret("BREVO_API_KEY"):
        return True, "Brevo API"
    if _get_secret("RESEND_API_KEY"):
        return True, "Resend API"
    smtp_host = _get_secret("SMTP_HOST")
    smtp_user = _get_secret("SMTP_USERNAME")
    smtp_pass = _get_secret("SMTP_PASSWORD")
    if smtp_host and smtp_user and smtp_pass:
        return True, f"SMTP ({smtp_host})"
    return False, "Not configured"


def send_auto_email(to_email: str, subject: str, message: str):
    """
    Send real email to any user using the single server-side provider set in .env or st.secrets.
    Evaluated dynamically on every call so Streamlit Cloud secret updates take effect immediately.
    """
    to_email = (to_email or "").strip()
    if not to_email:
        return False, {"error": "Recipient email is required."}

    webhook_url = _get_secret("EMAIL_WEBHOOK_URL")
    if webhook_url:
        return send_apps_script_email(webhook_url, to_email, subject, message)

    brevo_key = _get_secret("BREVO_API_KEY")
    if brevo_key:
        sender = _get_secret("SENDER_EMAIL")
        return send_brevo_api_email(brevo_key, sender, to_email, subject, message)

    resend_key = _get_secret("RESEND_API_KEY")
    if resend_key:
        sender = _get_secret("SENDER_EMAIL", "onboarding@resend.dev")
        return send_resend_api_email(resend_key, sender, to_email, subject, message)

    smtp_host = _get_secret("SMTP_HOST")
    smtp_user = _get_secret("SMTP_USERNAME")
    smtp_pass = _get_secret("SMTP_PASSWORD")
    if smtp_host and smtp_user and smtp_pass:
        return send_email_alert(
            to_email,
            subject,
            message,
            smtp_config={
                "host": smtp_host,
                "port": int(_get_secret("SMTP_PORT", "587") or 587),
                "username": smtp_user,
                "password": smtp_pass,
                "sender_email": _get_secret("SENDER_EMAIL", smtp_user),
            },
        )

    resp = {
        "error": "Email sending is not configured on the server yet.",
        "owner_setup": "Add EMAIL_WEBHOOK_URL in Streamlit Cloud Secrets (Manage app -> Settings -> Secrets) or .env.",
        "detected_secret_keys": _list_secret_keys(),
    }
    log_alert("email_auto", to_email, subject, message, False, resp)
    return False, resp


def send_apps_script_email(webhook_url: str, to_email: str, subject: str, message: str):
    """Send real email via a deployed Google Apps Script Web App (no App Password needed)."""
    url = (webhook_url or EMAIL_WEBHOOK_URL).strip()
    if not url or not to_email:
        resp = {"error": "Google Apps Script Web App URL and recipient email are required."}
        log_alert("apps_script_email", to_email, subject, message, False, resp)
        return False, resp

    try:
        r = requests.post(
            url,
            json={"to": to_email.strip(), "subject": subject, "message": message},
            allow_redirects=True,
            timeout=15,
        )
        if 200 <= r.status_code < 300:
            resp = {"status": "email_sent_via_apps_script", "to": to_email.strip(), "http_status": r.status_code}
            log_alert("apps_script_email", to_email.strip(), subject, message, True, resp)
            return True, resp

        resp = {"error": f"HTTP {r.status_code}", "body": r.text[:250]}
        log_alert("apps_script_email", to_email.strip(), subject, message, False, resp)
        return False, resp
    except Exception as e:
        resp = {"error": str(e)}
        log_alert("apps_script_email", to_email.strip(), subject, message, False, resp)
        return False, resp


def send_brevo_api_email(api_key: str, sender_email: str, to_email: str, subject: str, message: str):
    """Send real email via Brevo REST API (uses API key instead of SMTP/Google App Password)."""
    key = (api_key or BREVO_API_KEY).strip()
    sender = (sender_email or SENDER_EMAIL).strip()
    if not key or not sender or not to_email:
        resp = {"error": "Brevo API key, verified sender email, and recipient email are required."}
        log_alert("brevo_api", to_email, subject, message, False, resp)
        return False, resp

    try:
        r = requests.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": key, "Content-Type": "application/json", "Accept": "application/json"},
            json={
                "sender": {"email": sender},
                "to": [{"email": to_email.strip()}],
                "subject": subject,
                "textContent": message,
            },
            timeout=15,
        )
        if 200 <= r.status_code < 300:
            resp = {"status": "email_sent_via_brevo_api", "to": to_email.strip(), "http_status": r.status_code}
            log_alert("brevo_api", to_email.strip(), subject, message, True, resp)
            return True, resp

        resp = {"error": f"HTTP {r.status_code}", "body": r.text[:250]}
        log_alert("brevo_api", to_email.strip(), subject, message, False, resp)
        return False, resp
    except Exception as e:
        resp = {"error": str(e)}
        log_alert("brevo_api", to_email.strip(), subject, message, False, resp)
        return False, resp


def send_resend_api_email(api_key: str, sender_email: str, to_email: str, subject: str, message: str):
    """Send real email via Resend REST API (uses API key instead of SMTP/Google App Password)."""
    key = (api_key or RESEND_API_KEY).strip()
    sender = (sender_email or "onboarding@resend.dev").strip()
    if not key or not to_email:
        resp = {"error": "Resend API key and recipient email are required."}
        log_alert("resend_api", to_email, subject, message, False, resp)
        return False, resp

    try:
        r = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "from": sender,
                "to": [to_email.strip()],
                "subject": subject,
                "text": message,
            },
            timeout=15,
        )
        if 200 <= r.status_code < 300:
            resp = {"status": "email_sent_via_resend_api", "to": to_email.strip(), "http_status": r.status_code}
            log_alert("resend_api", to_email.strip(), subject, message, True, resp)
            return True, resp

        resp = {"error": f"HTTP {r.status_code}", "body": r.text[:250]}
        log_alert("resend_api", to_email.strip(), subject, message, False, resp)
        return False, resp
    except Exception as e:
        resp = {"error": str(e)}
        log_alert("resend_api", to_email.strip(), subject, message, False, resp)
        return False, resp
