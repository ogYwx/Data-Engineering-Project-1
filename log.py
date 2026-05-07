# log.py
import requests
from datetime import datetime

WEBHOOK_URL = "https://discord.com/api/webhooks/1501514714314707054/4PkIduKciblXlDZ0pjYzTUvzfVeOssAS_SY14BZ1LwUxb2jyfOwVv5uZzfL6rfslO6ZQ"

def send_webhook(message):
    try:
        requests.post(WEBHOOK_URL, json={"content": message})
    except Exception as e:
        print(f"Webhook error: {e}")

def log_start(script_name):
    msg = f"🚀 **{script_name} gestart** op `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`"
    print(msg)
    send_webhook(msg)

def log_success(script_name, extra=""):
    msg = f"✅ **{script_name} voltooid** op `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`"
    if extra:
        msg += f" — {extra}"
    print(msg)
    send_webhook(msg)

def log_error(script_name, error):
    msg = f"❌ **{script_name} gefaald**: `{error}`"
    print(msg)
    send_webhook(msg)

def log_info(message):
    msg = f"ℹ️ {message}"
    print(msg)
    send_webhook(msg)
