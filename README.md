# LAN Watchdog

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Scapy](https://img.shields.io/badge/Scapy-Network_Scanner-2B5B84?style=flat-square)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=flat-square&logo=sqlite&logoColor=white)
![HTMX](https://img.shields.io/badge/HTMX-2.0-3366CC?style=flat-square)
![Discord](https://img.shields.io/badge/Discord-Alert_Bot-5865F2?style=flat-square&logo=discord&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux-FCC624?style=flat-square&logo=linux&logoColor=black)

A simple, self-hosted home Wi-Fi monitor built for Linux. **LAN Watchdog** keeps an eye on every phone, laptop, and smart device connected to your network, messages you on Discord if an unrecognized device joins, and helps you quickly see whether slow internet is caused by your home router or your internet provider.

![LAN Watchdog Dashboard](assets/dashboard.png)

---

## What it does

- **Finds every device on your Wi-Fi:** Automatically scans your home network every minute to detect connected devices, even phones and computers that normally hide from standard network checks.
- **Identifies brands and private phones:** Looks up the manufacturer of each device (such as Intel or Huawei) and detects when modern iPhones or Androids use randomized "private Wi-Fi" addresses.
- **Instant Discord alerts:** Sends a notification card straight to your Discord server the moment a brand-new, unknown device connects to your Wi-Fi.
- **Smart online/offline tracking:** Waits through three missed checks before marking a sleeping phone as offline, while keeping a clean timeline of when devices join or leave.
- **Easy web control panel:** Includes a dark-mode dashboard in your browser where you can view who is online, name your family's devices (like *"Mama's Phone"*), and mark them as trusted without reloading the page.
- **Daily briefing at 10pm:** One Discord summary with the online count, router/internet health, and any devices that still need a name — so you can review the house network before bed without opening the dashboard.
- **Wi-Fi vs. internet lag check:** Tests response time and dropped connections to both your home router and the outside internet every minute, so you can tell right away if lag is a local Wi-Fi issue or an ISP problem.

---

## How it works

```text
+-------------------------+   saves scan data    +-------------------------+
|    Background Scanner   | --------------------> |     Local Database      |
|  (Checks Wi-Fi & Ping)  |                        |    (lan_tracker.db)     |
+------------+-------------+                       +-------------+-----------+
             |                                                   ^
             | new unknown device                                | reads & saves labels
             v                                                   |
+-------------------------+                        +-------------------------+
|      Discord Alert      |                        |       Web Dashboard     |
|  (Sends Notification)   |                        |  (http://127.0.0.1:8000)|
+-------------------------+                        +-------------------------+
```

### Project folder layout

```text
lan-tracker/
├── app/
│   ├── __init__.py
│   ├── alerts.py            # Sends alert messages to your Discord channel
│   ├── db.py                # Saves device lists, connection logs, and speed checks
│   ├── health.py            # Tests response time to your router and the internet
│   ├── main.py               # Powers the web dashboard and save buttons
│   ├── scanner.py            # Scans the local network and identifies device brands
│   └── watchdog.py           # Runs the automatic 60-second background check loop
├── assets/                   # Dashboard screenshot used in this guide
├── templates/
│   ├── index.html            # Main dark-mode dashboard page
│   └── partials/
│       └── device_row.html   # Updates individual device rows when you click Save
├── Dockerfile                # Builds the app image
├── compose.yaml              # Runs the web + scanner services
├── .dockerignore
├── .env.example              # Documents the optional settings
├── .gitignore
└── requirements.txt
```

---

## Built with

| Part | Tool | What it does |
| :--- | :--- | :--- |
| **Network Scanner** | Python, Scapy | Discovers active devices on your local Wi-Fi and looks up their brands |
| **Connection Tester** | Linux `ping` | Measures delay (ms) and dropped packets to your router and the internet |
| **Storage** | SQLite | Stores your device names, trusted list, and activity history in one local file |
| **Web Dashboard** | FastAPI, Jinja2, HTMX | Runs the local browser interface with instant, no-reload updates |
| **Notifications** | `httpx`, `python-dotenv` | Delivers alert cards to Discord and keeps your webhook link private |
| **Packaging** | Docker, Compose | Runs the scanner and dashboard as two least-privilege containers |

---

## Setup and usage

### What you need

- A Linux computer connected to your home Wi-Fi
- Docker with the Compose plugin
- A Discord channel webhook link

### Installation

1. **Download the project:**

   ```bash
   git clone https://github.com/zelda19/lan-tracker.git
   cd lan-tracker
   ```

2. **Save your Discord webhook link** in a private `.env` file, and lock it so only your user account can read it:

   ```bash
   echo 'DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/your-id/your-token' > .env
   chmod 600 .env
   ```

   `.env.example` lists the optional settings: `LAN_TRACKER_INTERVAL_SECONDS`, `LAN_TRACKER_HOME_SUBNET`, `LAN_TRACKER_SUBNET`, `LAN_TRACKER_DB`.

### Run it

```bash
docker compose up -d --build
```

Open **`http://127.0.0.1:8000`**. Day-to-day commands:

```bash
docker compose logs -f scanner   # live scan output
docker compose ps                # both services should say Up
docker compose down              # stop, keeping your data
docker compose up -d --build     # rebuild after changing code
```

The stack is two containers from one image: `web` (dashboard) and `scanner` (ARP sweep + ping). Both use host networking so the scanner can see your real LAN; only the scanner is granted `NET_RAW`. Device history lives in the `lan_data` Docker volume, so `docker compose down` is safe and `docker compose down -v` is not.

By default the scanner skips any network that doesn't match `LAN_TRACKER_HOME_SUBNET`, so taking the laptop to a café or campus won't scan strangers' devices.

### Running without Docker (development)

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
sudo .venv/bin/python -m app.watchdog        # terminal 1
.venv/bin/uvicorn app.main:app --port 8000   # terminal 2
```

### Build notes learned the hard way

- Debian slim needs `iproute2`, `iputils-ping`, and `libpcap0.8t64` — scapy's ARP filter fails without libpcap.
- `mac-vendor-lookup` writes to `~/.cache`; the Dockerfile creates it and bakes the OUI list for offline use.
- `LAN_TRACKER_DB` must point into the writable volume (`/data/lan_tracker.db`); the image filesystem is read-only.

---

## Privacy and safety

- **Private to your computer:** The web dashboard only listens on `127.0.0.1` (localhost), meaning other people connected to your Wi-Fi cannot open or edit your dashboard.
- **Least privilege:** the containers drop all Linux capabilities; only the scanner is granted `NET_RAW` (needed for ARP). The dashboard cannot scan or open raw sockets.
- **Safe data handling:** All database queries and form inputs are safely sanitized to prevent tampering.
- **Secrets stay local:** Your `.env` file (containing your Discord webhook link) and local database files (`lan_tracker.db*`) are excluded from Git so private network details are never uploaded publicly.
