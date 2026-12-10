import os
import time
from datetime import datetime
from app.alerts import send_morning_brief, send_unknown_device_alert
from app.db import get_all_devices, get_latest_health, process_scan, save_health_check
from app.health import ping_host
from app.scanner import get_network, scan_network

SCAN_INTERVAL = int(os.getenv("LAN_TRACKER_INTERVAL_SECONDS") or 60)
EXTERNAL_IP = os.getenv("LAN_TRACKER_EXTERNAL_IP") or "1.1.1.1"
# Empty means "scan whatever network I'm on". Set it to avoid scanning
# (and alerting about) strangers' devices on a café or campus LAN.
HOME_SUBNET = os.getenv("LAN_TRACKER_HOME_SUBNET") or ""
SUBNET_OVERRIDE = os.getenv("LAN_TRACKER_SUBNET") or ""
BRIEF_TIME = os.getenv("LAN_TRACKER_BRIEF_TIME") or "22:00"  # HH:MM, local time
_brief_sent_on: str | None = None


def run_watchdog() -> None:
    print(f"Starting LAN Watchdog (interval: {SCAN_INTERVAL}s, home: {HOME_SUBNET or 'any'})")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            started = time.monotonic()
            try:
                # Re-detect every cycle: a laptop moves between networks.
                subnet, gateway = get_network()
                if SUBNET_OVERRIDE:
                    subnet = SUBNET_OVERRIDE
                if HOME_SUBNET and subnet != HOME_SUBNET:
                    print(f"[SKIP] {subnet} is not home ({HOME_SUBNET}); not scanning.")
                else:
                    _cycle(subnet, gateway)
            except RuntimeError as exc:
                print(f"[ERROR] {exc}")
            except Exception as exc:
                print(f"[ERROR] scan cycle failed: {exc}")

            _maybe_brief()

            # Subtract the work time so the cadence stays at SCAN_INTERVAL.
            time.sleep(max(0, SCAN_INTERVAL - (time.monotonic() - started)))
    except KeyboardInterrupt:
        print("\nWatchdog stopped cleanly.")


def _maybe_brief() -> None:
    """Send one daily summary at or after BRIEF_TIME.

    shortcut: the "already sent" flag is in memory, so restarting the container
    after BRIEF_TIME sends one extra brief that day.
    """
    global _brief_sent_on
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    if _brief_sent_on == today or now.strftime("%H:%M") < BRIEF_TIME:
        return
    send_morning_brief(get_all_devices(), get_latest_health())
    _brief_sent_on = today


def _cycle(subnet: str, gateway: str) -> None:
    timestamp = datetime.now().strftime("%H:%M:%S")
    scanned = scan_network(subnet)
    new_unknowns = process_scan(scanned)

    gw = ping_host(gateway)
    inet = ping_host(EXTERNAL_IP)
    save_health_check(gateway, "Gateway", gw["latency_ms"], gw["packet_loss"])
    save_health_check(EXTERNAL_IP, "Internet", inet["latency_ms"], inet["packet_loss"])

    gw_str = f"{gw['latency_ms']}ms" if gw["latency_ms"] is not None else "DOWN"
    inet_str = f"{inet['latency_ms']}ms" if inet["latency_ms"] is not None else "DOWN"

    print(
        f"[{timestamp}] Devices: {len(scanned)} | Unknowns: {len(new_unknowns)} | "
        f"Router: {gw_str} ({gw['packet_loss']:.0f}% loss) | "
        f"Internet: {inet_str} ({inet['packet_loss']:.0f}% loss)"
    )

    if new_unknowns:
        for d in new_unknowns:
            print(f"  -> ALERT: {d['ip']} ({d['mac']}) - {d['vendor']}")
        send_unknown_device_alert(new_unknowns)


if __name__ == "__main__":
    run_watchdog()
