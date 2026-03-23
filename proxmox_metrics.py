#!/usr/bin/env python3
"""
proxmox_metrics.py
------------------
Homelab health metrics for Proxmox VE 9.x via the proxmoxer library.

Install dependencies
  pip install proxmoxer requests

Collected data
  • Cluster nodes  – online/offline, CPU%, RAM, uptime
  • Pending updates – apt packages available per node
  • VMs / LXC      – status, CPU%, RAM, disk, uptime for every guest
  • PVE users      – all accounts with realm, enabled flag, expiry, comment

Authentication (choose ONE)
  Option A – API Token (recommended)
      PVE_TOKEN_ID     e.g. "root@pam!mytoken"
      PVE_TOKEN_SECRET e.g. "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
  Option B – Username / password
      PVE_USER  e.g. "root@pam"
      PVE_PASS  e.g. "hunter2"

Required env vars
  PVE_HOST – hostname or IP of any cluster node  e.g. "192.168.1.10"
  PVE_PORT – default 8006

Optional
  PVE_VERIFY_SSL – "true" to verify TLS (default: false for self-signed certs)
  PVE_OUTPUT     – "table" (default) | "json"

Usage
  export PVE_HOST=192.168.1.10
  export PVE_TOKEN_ID="root@pam!metrics"
  export PVE_TOKEN_SECRET="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
  python proxmox_metrics.py

  # JSON output (great for piping to jq or logging)
  PVE_OUTPUT=json python proxmox_metrics.py | jq .
"""

import os
import sys
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

try:
    from proxmoxer import ProxmoxAPI
except ImportError:
    print(
        "ERROR: proxmoxer is not installed.\n"
        "Run:  pip install proxmoxer requests",
        file=sys.stderr,
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Configuration from environment
# ---------------------------------------------------------------------------
HOST        = os.getenv("PVE_HOST", "")
PORT        = int(os.getenv("PVE_PORT", "8006"))
TOKEN_ID    = os.getenv("PVE_TOKEN_ID", "")        # e.g. root@pam!mytoken
TOKEN_SEC   = os.getenv("PVE_TOKEN_SECRET", "")
PVE_USER    = os.getenv("PVE_USER", "")
PVE_PASS    = os.getenv("PVE_PASS", "")
VERIFY_SSL  = os.getenv("PVE_VERIFY_SSL", "false").lower() == "true"
OUTPUT_FMT  = os.getenv("PVE_OUTPUT", "table").lower()


# ---------------------------------------------------------------------------
# Connect via proxmoxer
# ---------------------------------------------------------------------------
def connect() -> ProxmoxAPI:
    """Return an authenticated ProxmoxAPI instance."""
    if not HOST:
        raise RuntimeError("PVE_HOST is not set.")

    common = dict(host=HOST, port=PORT, verify_ssl=VERIFY_SSL, backend="https")

    if TOKEN_ID and TOKEN_SEC:
        # API Token auth – stateless, no ticket expiry
        user, token_name = TOKEN_ID.split("!")
        return ProxmoxAPI(
            **common,
            user=user,
            token_name=token_name,
            token_value=TOKEN_SEC,
        )

    if PVE_USER and PVE_PASS:
        # Username + password ticket auth
        return ProxmoxAPI(**common, user=PVE_USER, password=PVE_PASS)

    raise RuntimeError(
        "No credentials found.\n"
        "Set PVE_TOKEN_ID + PVE_TOKEN_SECRET  or  PVE_USER + PVE_PASS."
    )


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------
def _bytes(n) -> str:
    if n is None:
        return "—"
    n = int(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"
        n /= 1024


def _uptime(seconds) -> str:
    if not seconds:
        return "—"
    td = timedelta(seconds=int(seconds))
    hours, rem = divmod(td.seconds, 3600)
    mins = rem // 60
    parts = []
    if td.days:  parts.append(f"{td.days}d")
    if hours:    parts.append(f"{hours}h")
    parts.append(f"{mins}m")
    return " ".join(parts)


def _pct(val, total) -> str:
    if not total:
        return "—"
    return f"{100 * val / total:.1f}%"


def _table(headers: list, rows: list, title: str = "") -> str:
    col_w = [len(h) for h in headers]
    str_rows = [[str(c) for c in row] for row in rows]
    for row in str_rows:
        for i, cell in enumerate(row):
            col_w[i] = max(col_w[i], len(cell))

    sep = "+" + "+".join("-" * (w + 2) for w in col_w) + "+"
    hdr = "|" + "|".join(f" {headers[i]:<{col_w[i]}} " for i in range(len(headers))) + "|"
    lines = []
    if title:
        width = sum(w + 3 for w in col_w) + 1
        lines += ["\n" + "=" * width, f"  {title}", "=" * width]
    lines += [sep, hdr, sep]
    for row in str_rows:
        lines.append("|" + "|".join(f" {row[i]:<{col_w[i]}} " for i in range(len(headers))) + "|")
    lines.append(sep)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Data collectors
# ---------------------------------------------------------------------------
def _node_list(pve: ProxmoxAPI) -> list:
    """Return a list of {node, status} dicts from cluster/resources."""
    return [
        {"node": r["node"], "status": r.get("status", "unknown")}
        for r in pve.cluster.resources.get(type="node")
    ]


def collect_nodes(pve: ProxmoxAPI) -> list:
    """Fetch all nodes with live status and resources.

    pve.nodes.get() only returns identity fields on single-node or some
    cluster configs, so we enumerate nodes from cluster/resources and then
    call /nodes/{node}/status for the full CPU / RAM / uptime payload.
    """
    nodes = []
    for n in _node_list(pve):
        name   = n["node"]
        status = n["status"]
        if status != "online":
            nodes.append({
                "node": name, "status": status,
                "cpu_pct": "—", "mem_used": "—",
                "mem_total": "—", "mem_pct": "—", "uptime": "—",
            })
            continue
        try:
            s = pve.nodes(name).status.get()
            cpu     = s.get("cpu", 0)          # 0-1 fraction of total capacity
            mem     = s.get("memory", {})
            uptime  = s.get("uptime", 0)
            nodes.append({
                "node":      name,
                "status":    status,
                "cpu_pct":   _pct(cpu, 1),
                "mem_used":  _bytes(mem.get("used")),
                "mem_total": _bytes(mem.get("total")),
                "mem_pct":   _pct(mem.get("used", 0), mem.get("total", 1)),
                "uptime":    _uptime(uptime),
            })
        except Exception as exc:
            nodes.append({
                "node": name, "status": f"error: {exc}",
                "cpu_pct": "—", "mem_used": "—",
                "mem_total": "—", "mem_pct": "—", "uptime": "—",
            })
    return nodes


def collect_updates(pve: ProxmoxAPI) -> dict:
    """Check pending apt packages on each online node."""
    updates = {}
    for n in _node_list(pve):
        name = n["node"]
        if n.get("status") != "online":
            updates[name] = {"count": "offline", "packages": []}
            continue
        try:
            pkgs = pve.nodes(name).apt.update.get()
            updates[name] = {
                "count":    len(pkgs),
                "packages": [p.get("Package", "?") for p in pkgs],
            }
        except Exception as exc:
            updates[name] = {"count": f"error: {exc}", "packages": []}
    return updates


def collect_guests(pve: ProxmoxAPI) -> list:
    """Collect every QEMU VM and LXC container across all nodes."""
    guests = []
    # cluster/resources gives us a single flat list – most reliable across migrations
    for r in pve.cluster.resources.get(type="vm"):
        guests.append({
            "vmid":      r.get("vmid"),
            "name":      r.get("name", "—"),
            "type":      r.get("type", "?").upper(),   # QEMU | LXC
            "node":      r.get("node", "?"),
            "status":    r.get("status", "?"),
            "cpu_pct":   f"{r.get('cpu', 0) * 100:.1f}%",
            "mem_used":  _bytes(r.get("mem")),
            "mem_total": _bytes(r.get("maxmem")),
            "mem_pct":   _pct(r.get("mem", 0), r.get("maxmem", 1)),
            "disk":      _bytes(r.get("disk")),
            "uptime":    _uptime(r.get("uptime")),
        })
    return sorted(guests, key=lambda x: (x["node"], x["vmid"]))


def collect_users(pve: ProxmoxAPI) -> list:
    """Fetch all PVE user accounts."""
    users = []
    for u in pve.access.users.get(full=1):
        exp = u.get("expire", 0)
        expiry = datetime.fromtimestamp(exp).strftime("%Y-%m-%d") if exp else "never"
        users.append({
            "userid":  u.get("userid", "?"),
            "enabled": "yes" if u.get("enable", 1) else "no",
            "expiry":  expiry,
            "comment": (u.get("comment") or "").strip()[:40],
        })
    return users


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------
def render_table(nodes, updates, guests, users) -> str:
    ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    out = [f"\nProxmox VE Metrics Report  |  Generated: {ts}  |  Host: {HOST}"]

    # Nodes
    rows = [[n["node"], n["status"], n["cpu_pct"],
             f"{n['mem_used']} / {n['mem_total']}", n["uptime"]]
            for n in nodes]
    out.append(_table(
        ["Node", "Status", "CPU%", "Memory (used / total)", "Uptime"],
        rows, title="CLUSTER NODES",
    ))

    # Pending updates
    update_rows = []
    for node, info in updates.items():
        pkgs = ", ".join(info["packages"][:5])
        if len(info["packages"]) > 5:
            pkgs += f" … +{len(info['packages']) - 5} more"
        update_rows.append([node, str(info["count"]), pkgs or "—"])
    out.append(_table(
        ["Node", "Pending Updates", "Packages (first 5)"],
        update_rows, title="PENDING PACKAGE UPDATES",
    ))

    # Guests
    vm_rows = [[g["vmid"], g["name"], g["type"], g["node"], g["status"],
                g["cpu_pct"], f"{g['mem_used']} / {g['mem_total']}",
                g["disk"], g["uptime"]]
               for g in guests]
    out.append(_table(
        ["VMID", "Name", "Type", "Node", "Status", "CPU%",
         "Memory (used / total)", "Disk", "Uptime"],
        vm_rows, title="VIRTUAL MACHINES & CONTAINERS",
    ))

    # Users
    user_rows = [[u["userid"], u["enabled"], u["expiry"], u["comment"]]
                 for u in users]
    out.append(_table(
        ["User ID", "Enabled", "Expiry", "Comment"],
        user_rows, title="PVE USER ACCOUNTS",
    ))

    return "\n".join(out) + "\n"


def render_json(nodes, updates, guests, users) -> str:
    return json.dumps({
        "generated": datetime.now().isoformat(),
        "host":    HOST,
        "nodes":   nodes,
        "pending_updates": updates,
        "guests":  guests,
        "users":   users,
    }, indent=2)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    try:
        pve = connect()
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    print("Connected – gathering metrics …", file=sys.stderr)

    try:
        nodes   = collect_nodes(pve)
        updates = collect_updates(pve)
        guests  = collect_guests(pve)
        users   = collect_users(pve)
    except Exception as exc:
        print(f"ERROR while collecting data: {exc}", file=sys.stderr)
        sys.exit(1)

    if OUTPUT_FMT == "json":
        print(render_json(nodes, updates, guests, users))
    else:
        print(render_table(nodes, updates, guests, users))


if __name__ == "__main__":
    main()