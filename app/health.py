import os
import re
import subprocess


def ping_host(host: str, count: int = 3) -> dict:
    """Ping a host and return packet loss (%) and average latency (ms)."""
    try:
        result = subprocess.run(
            ["ping", "-c", str(count), "-W", "1", host],
            capture_output=True,
            text=True,
            timeout=10,
            env={**os.environ, "LC_ALL": "C"},
        )
        output = result.stdout

        loss_match = re.search(r"(\d+(?:\.\d+)?)% packet loss", output)
        packet_loss = float(loss_match.group(1)) if loss_match else 100.0

        rtt_match = re.search(r"rtt min/avg/max/mdev = [\d.]+/([\d.]+)/", output)
        avg_ms = float(rtt_match.group(1)) if rtt_match else None

        return {
            "host": host,
            "packet_loss": packet_loss,
            "latency_ms": avg_ms,
        }
    except Exception:
        return {
            "host": host,
            "packet_loss": 100.0,
            "latency_ms": None,
        }


