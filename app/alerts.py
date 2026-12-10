import os
import httpx
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def _post(embeds: list[dict]) -> None:
    """Post embeds to Discord, 10 per message (Discord's limit)."""
    if not WEBHOOK_URL:
        print("[WARN] DISCORD_WEBHOOK_URL not set in .env; skipping Discord alert.")
        return

    for i in range(0, len(embeds), 10):
        try:
            response = httpx.post(
                WEBHOOK_URL,
                json={"username": "LAN Watchdog", "embeds": embeds[i : i + 10]},
                timeout=10.0,
            )
            response.raise_for_status()
            print(f"[OK] Discord alert sent ({len(embeds[i:i + 10])} embed(s)).")
        except httpx.HTTPError as exc:
            print(f"[ERROR] Failed to send Discord alert: {exc}")


def send_unknown_device_alert(devices: list[dict]) -> None:
    """Send a Discord webhook notification for newly discovered MACs."""
    if not devices:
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

    _post(embeds)


def send_morning_brief(devices: list[dict], health: dict[str, dict]) -> None:
    """Post one daily summary so the project stays visible without opening the dashboard."""
    online = sum(1 for d in devices if d["is_online"])
    unnamed = [d for d in devices if not d["label"]]

    def fmt(row: dict | None) -> str:
        if not row or row["latency_ms"] is None:
            return "DOWN"
        return f"{row['latency_ms']:.0f} ms ({row['packet_loss']:.0f}% loss)"

    lines = [
        f"**{online}** online · **{len(devices)}** tracked",
        f"Unknown / unnamed: **{len(unnamed)}**",
        f"Router: {fmt(health.get('Gateway'))}",
        f"Internet: {fmt(health.get('Internet'))}",
    ]
    if unnamed:
        lines.append(
            "Needs a name:\n"
            + "\n".join(
                f"`{d['mac']}` — {d['vendor'] or 'Unknown Vendor'}" for d in unnamed[:5]
            )
        )

    _post([{
        "title": "LAN Watchdog — daily brief",
        "color": 3447003,  # Blue
        "description": "\n".join(lines),
    }])
