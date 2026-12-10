FROM python:3.12-slim

# iproute2 provides `ip` (scanner.get_network), iputils-ping provides `ping` (health.py),
# libpcap is required by scapy to compile its BPF filter on arping.
# Debian slim ships none of these. Debian 13 names the libpcap package libpcap0.8t64.
RUN apt-get update \
 && apt-get install -y --no-install-recommends iproute2 iputils-ping libpcap0.8t64 \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the OUI list into the image so vendor lookups work offline.
# The library writes to ~/.cache and won't create the directory itself.
RUN mkdir -p /root/.cache \
 && python -c "from mac_vendor_lookup import MacLookup; MacLookup().update_vendors()"

COPY app ./app
COPY templates ./templates
