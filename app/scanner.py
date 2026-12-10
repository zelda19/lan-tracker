import re
import subprocess
import scapy.all as scapy
from mac_vendor_lookup import MacLookup

mac_lookup = MacLookup()


def get_network() -> tuple[str, str]:
    """Detect the active /24 subnet and default gateway from the routing table."""
    try:
        route = subprocess.run(
            ["ip", "-4", "route", "get", "1.1.1.1"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        raise RuntimeError("No IPv4 default route; connect to a network and retry.")

    src = re.search(r"\bsrc (\d+\.\d+\.\d+\.\d+)", route)
    if not src:
        raise RuntimeError(f"Could not find a local address in: {route.strip()!r}")

    via = re.search(r"\bvia (\d+\.\d+\.\d+\.\d+)", route)
    subnet = ".".join(src.group(1).split(".")[:3]) + ".0/24"
    return subnet, (via.group(1) if via else src.group(1))


def resolve_vendor(mac: str) -> str:
    """Look up the hardware manufacturer or flag randomized phone MACs."""
    if int(mac.split(":")[0], 16) & 2:
        return "Randomized MAC (Mobile/Private)"
    try:
        return mac_lookup.lookup(mac)
    except Exception:
        return "Unknown Vendor"


def scan_network(subnet: str | None = None) -> list[dict]:
    """Run an ARP sweep and return all active devices as dicts."""
    target = subnet or get_network()[0]
    answered, _ = scapy.arping(target, timeout=2, verbose=0)

    devices = []
    for _, received in answered:
        mac = received.hwsrc.lower()
        devices.append({
            "ip": received.psrc,
            "mac": mac,
            "vendor": resolve_vendor(mac),
        })

    return sorted(devices, key=lambda d: tuple(int(p) for p in d["ip"].split(".")))


if __name__ == "__main__":
    for device in scan_network():
        print(f"{device['ip']:<16} {device['mac']:<20} {device['vendor']}")