import os

import requests

# In the cloud, the token and chat ID come from GitHub "Secrets".
# On your own PC you can still paste them between the quotes.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "PASTE_YOUR_BOT_TOKEN_HERE")
CHAT_ID = os.environ.get("CHAT_ID", "PASTE_YOUR_CHAT_ID_HERE")


def send_telegram(text):
    """Send a text message to your Telegram chat. Returns True on success."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": text,
        "disable_web_page_preview": False,
    }
    try:
        response = requests.post(url, data=payload, timeout=20)
        if response.status_code == 200:
            return True
        print("Telegram error:", response.status_code, response.text)
    except Exception as error:
        print("Telegram error:", error)
    return False


if __name__ == "__main__":
    if send_telegram("Test message from ShoeFinder"):
        print("Message sent. Check Telegram.")
    else:
        print("Message NOT sent.")
