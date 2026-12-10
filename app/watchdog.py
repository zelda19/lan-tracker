import time
from datetime import datetime
from app.alerts import send_unknown_device_alert
from app.db import process_scan, save_health_check
from app.health import ping_host
from app.scanner import get_network, scan_network

SCAN_INTERVAL = 60  # seconds
EXTERNAL_IP = "1.1.1.1"


def run_watchdog() -> None:
    try:
        subnet, gateway = get_network()
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        return

    print(f"Starting LAN Watchdog on {subnet} via {gateway} (interval: {SCAN_INTERVAL}s)")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            try:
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
            except Exception as exc:
                print(f"[ERROR] scan cycle failed: {exc}")

            time.sleep(SCAN_INTERVAL)
    except KeyboardInterrupt:
        print("\nWatchdog stopped cleanly.")


if __name__ == "__main__":
    run_watchdog()
