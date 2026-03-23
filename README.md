# Homelab Discord Bot

A Discord bot for homelab monitoring and security enrichment. Get live Proxmox VE metrics, VirusTotal lookups, and WHOIS queries directly from a Discord channel.

---

## Features

| Command | Description |
|---|---|
| `!proxmox` | Full Proxmox report (nodes, updates, VMs, users) |
| `!proxmox nodes` | Cluster node status, CPU, RAM, uptime |
| `!proxmox updates` | Pending apt package updates per node |
| `!proxmox vms` | All VMs & LXC containers with live metrics |
| `!proxmox users` | PVE user accounts |
| `!vthash <hash>` | VirusTotal hash enrichment |
| `!vtdomain <domain>` | VirusTotal domain enrichment |
| `!vtipaddress <ip>` | VirusTotal IP enrichment |
| `!whois <domain>` | WHOIS lookup |
| `!hello` | Sanity check / ping |

---

## Project Structure

```
homelab-bot/
├── bot.py                 # Discord bot & all commands
├── proxmox_metrics.py     # Proxmox VE API data collectors & renderers
├── ioc_enrichment.py      # VirusTotal & WHOIS helpers
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example           # Copy this to .env and fill in your values
└── .env                   # Your credentials (never commit this)
```

---

## Prerequisites

- Python 3.12+
- Docker & Docker Compose (for containerised deployment)
- A [Discord bot token](https://discord.com/developers/applications)
- A Proxmox VE 9.x node or cluster
- A VirusTotal API key (for `!vt*` commands)

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/youruser/homelab-bot.git
cd homelab-bot
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
# Discord
bot_secret=your_discord_bot_token_here

# Proxmox – API Token (recommended)
PVE_HOST=192.168.1.10
PVE_PORT=8006
PVE_TOKEN_ID=root@pam!mytoken
PVE_TOKEN_SECRET=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
PVE_VERIFY_SSL=false
```

#### Proxmox Authentication Options

**Option A — API Token (recommended)**
Create one in Proxmox under *Datacenter → Permissions → API Tokens*.
Grant the token the `PVEAuditor` role on `/` for read-only access.

```env
PVE_TOKEN_ID=root@pam!mytoken
PVE_TOKEN_SECRET=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

**Option B — Username / Password**

```env
PVE_USER=root@pam
PVE_PASS=yourpassword
```

---

## Running with Docker (recommended)

```bash
# Build and start
docker compose up -d

# View live logs
docker compose logs -f

# Rebuild after code changes
docker compose up -d --build

# Stop
docker compose down
```

The container uses `restart: unless-stopped`, so it will automatically recover from crashes and survive host reboots.

---

## Running Locally

```bash
pip install -r requirements.txt
python bot.py
```

---

## Running the Metrics Script Standalone

`proxmox_metrics.py` can be run independently of the bot, which is useful for testing your Proxmox credentials or scripting/cron-based reports.

```bash
# Table output (default)
python proxmox_metrics.py

# JSON output – pipe to jq or redirect to a file
PVE_OUTPUT=json python proxmox_metrics.py | jq .
PVE_OUTPUT=json python proxmox_metrics.py > report.json
```

---

## Environment Variable Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `bot_secret` | Yes | — | Discord bot token |
| `PVE_HOST` | Yes | — | Proxmox node hostname or IP |
| `PVE_PORT` | No | `8006` | Proxmox API port |
| `PVE_TOKEN_ID` | Option A | — | API token ID e.g. `root@pam!mytoken` |
| `PVE_TOKEN_SECRET` | Option A | — | API token secret UUID |
| `PVE_USER` | Option B | — | PVE username e.g. `root@pam` |
| `PVE_PASS` | Option B | — | PVE password |
| `PVE_VERIFY_SSL` | No | `false` | Set `true` if using a valid TLS cert |
| `PVE_OUTPUT` | No | `table` | `table` or `json` (standalone script only) |

---

## Dependencies

```
discord.py
python-dotenv
proxmoxer
requests
python-whois
```

Install with:

```bash
pip install -r requirements.txt
```

---

## Security Notes

- **Never commit `.env`** — add it to `.gitignore`.
- Use a **dedicated read-only API token** for Proxmox rather than `root@pam` credentials.
- The minimum required Proxmox permissions for the metrics script are: `VM.Monitor`, `VM.Audit`, `Datastore.Audit`, `Sys.Audit`.
