import os
import httpx
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def send_unknown_device_alert(devices: list[dict]) -> None:
    """Send a Discord webhook notification for newly discovered MACs."""
    if not devices:
        return

    if not WEBHOOK_URL:
        print("[WARN] DISCORD_WEBHOOK_URL not set in .env; skipping Discord alert.")
        return

    embeds = []
    for d in devices:
        embeds.append({
            "title": "New Unknown Device on LAN",
            "color": 15158332,  # Red
            "fields": [
                {"name": "IP Address", "value": f"`{d['ip']}`", "inline": True},
                {"name": "MAC Address", "value": f"`{d['mac']}`", "inline": True},
                {"name": "Vendor / Type", "value": d["vendor"], "inline": False},
            ],
        })

    # Discord allows up to 10 embeds per webhook message
    for i in range(0, len(embeds), 10):
        try:
            response = httpx.post(
                WEBHOOK_URL,
                json={"username": "LAN Watchdog", "embeds": embeds[i : i + 10]},
                timeout=10.0,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            print(f"[ERROR] Failed to send Discord alert: {exc}")