import os
import sqlite3
from datetime import datetime
from pathlib import Path
from app.scanner import scan_network

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("LAN_TRACKER_DB") or BASE_DIR / "lan_tracker.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the devices, events, and health_checks tables if they don't exist."""
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                mac TEXT PRIMARY KEY,
                ip TEXT NOT NULL,
                vendor TEXT,
                label TEXT,
                is_known INTEGER DEFAULT 0,
                is_online INTEGER DEFAULT 1,
                missed_scans INTEGER DEFAULT 0,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mac TEXT NOT NULL,
                ip TEXT,
                event_type TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS health_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target TEXT NOT NULL,
                label TEXT NOT NULL,
                latency_ms REAL,
                packet_loss REAL NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)


def process_scan(scanned_devices: list[dict]) -> list[dict]:
    """
    Sync scan results with SQLite.
    Returns a list of newly discovered unknown devices for alerting.
    """
    init_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    seen_macs = {d["mac"] for d in scanned_devices}
    new_unknowns = []

    with get_connection() as conn:
        for device in scanned_devices:
            mac = device["mac"]
            ip = device["ip"]
            vendor = device["vendor"]

            row = conn.execute(
                "SELECT mac, is_known, is_online FROM devices WHERE mac = ?", (mac,)
            ).fetchone()

            if row is None:
                conn.execute(
                    """
                    INSERT INTO devices (mac, ip, vendor, is_known, is_online, missed_scans, first_seen, last_seen)
                    VALUES (?, ?, ?, 0, 1, 0, ?, ?)
                    """,
                    (mac, ip, vendor, now, now),
                )
                conn.execute(
                    "INSERT INTO events (mac, ip, event_type, timestamp) VALUES (?, ?, 'NEW_UNKNOWN', ?)",
                    (mac, ip, now),
                )
                new_unknowns.append(device)
            else:
                if row["is_online"] == 0:
                    conn.execute(
                        "INSERT INTO events (mac, ip, event_type, timestamp) VALUES (?, ?, 'CONNECTED', ?)",
                        (mac, ip, now),
                    )
                conn.execute(
                    """
                    UPDATE devices
                    SET ip = ?, vendor = ?, is_online = 1, missed_scans = 0, last_seen = ?
                    WHERE mac = ?
                    """,
                    (ip, vendor, now, mac),
                )

        online_rows = conn.execute(
            "SELECT mac, ip, missed_scans FROM devices WHERE is_online = 1"
        ).fetchall()

        for row in online_rows:
            if row["mac"] not in seen_macs:
                misses = row["missed_scans"] + 1
                if misses >= 3:
                    conn.execute(
                        "UPDATE devices SET is_online = 0, missed_scans = ? WHERE mac = ?",
                        (misses, row["mac"]),
                    )
                    conn.execute(
                        "INSERT INTO events (mac, ip, event_type, timestamp) VALUES (?, ?, 'DISCONNECTED', ?)",
                        (row["mac"], row["ip"], now),
                    )
                else:
                    conn.execute(
                        "UPDATE devices SET missed_scans = ? WHERE mac = ?",
                        (misses, row["mac"]),
                    )

    return new_unknowns


def get_all_devices() -> list[dict]:
    """Fetch all tracked devices ordered by online status and last seen."""
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM devices ORDER BY is_online DESC, last_seen DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def get_device(mac: str) -> dict | None:
    """Fetch a single device by MAC address."""
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM devices WHERE mac = ?", (mac,)).fetchone()
    return dict(row) if row else None


def update_device(mac: str, label: str, is_known: bool) -> dict | None:
    """Update a device's custom label and trusted status."""
    init_db()
    clean_label = label.strip() or None
    with get_connection() as conn:
        conn.execute(
            "UPDATE devices SET label = ?, is_known = ? WHERE mac = ?",
            (clean_label, int(is_known), mac),
        )
    return get_device(mac)


def get_recent_events(limit: int = 20) -> list[dict]:
    """Fetch recent connection events joined with device labels."""
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT e.*, d.label, d.vendor
            FROM events e
            LEFT JOIN devices d ON e.mac = d.mac
            ORDER BY e.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def save_health_check(
    target: str, label: str, latency_ms: float | None, packet_loss: float
) -> None:
    """Save a gateway or external ping result and prune older entries."""
    init_db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO health_checks (target, label, latency_ms, packet_loss, timestamp)
            VALUES (?, ?, ?, ?, ?)
            """,
            (target, label, latency_ms, packet_loss, now),
        )
        conn.execute(
            """
            DELETE FROM health_checks
            WHERE id NOT IN (SELECT id FROM health_checks ORDER BY id DESC LIMIT 500)
            """
        )


def get_latest_health() -> dict[str, dict]:
    """Return the latest ping check for Gateway and Internet."""
    init_db()
    results = {}
    with get_connection() as conn:
        for label in ("Gateway", "Internet"):
            row = conn.execute(
                "SELECT * FROM health_checks WHERE label = ? ORDER BY id DESC LIMIT 1",
                (label,),
            ).fetchone()
            if row:
                results[label] = dict(row)
    return results


if __name__ == "__main__":
    results = scan_network()
    new_devices = process_scan(results)

    print(f"Newly detected unknown devices: {len(new_devices)}")
    for d in new_devices:
        print(f"  [ALERT] {d['ip']} | {d['mac']} | {d['vendor']}")

    print("\nAll stored devices in SQLite:")
    for d in get_all_devices():
        status = "ONLINE" if d["is_online"] else "OFFLINE"
        name = d["label"] or "Unlabeled"
        print(f"  [{status}] {d['ip']:<16} {d['mac']:<20} {name} ({d['vendor']})")