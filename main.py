import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
import json
import whois
import ioc_enrichment
import proxmox_metrics


load_dotenv()
TOKEN = os.getenv('bot_secret')
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def chunk_message(text: str, limit: int = 1990) -> list[str]:
    """
    Split a long string into chunks that fit within Discord's 2000-char limit.
    Each chunk is wrapped in a plain code block, so we budget 10 chars for the
    opening/closing triple-backticks and newlines (limit=1990 by default).
    Splits are made on newline boundaries where possible to keep table rows intact.
    """
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        # Try to split on the last newline within the limit
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks


# ---------------------------------------------------------------------------
# Existing commands
# ---------------------------------------------------------------------------
@bot.event
async def on_ready():
    print(f'{bot.user} has connected to Discord!')


@bot.command(name='hello')
async def hello(ctx):
    await ctx.send(f'Hello, {ctx.author.name}!')


@bot.command(name="vthash")
async def vtotal_enrich_hash(ctx, hash: str):
    await ctx.send(f"Scanning the following hash: {hash}")
    results = ioc_enrichment.enrich_hash(hash)
    formatted_json = json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)


@bot.command(name="vtdomain")
async def vtotal_enrich_domain(ctx, domain: str):
    await ctx.send(f"Scanning the following domain: {domain}")
    results = ioc_enrichment.enrich_domain(domain)
    formatted_json = json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)


@bot.command(name="vtipaddress")
async def vtotal_enrich_ipaddress(ctx, ip_address: str):
    await ctx.send(f"Scanning the following IP: {ip_address}")
    results = ioc_enrichment.enrich_ip_address(ip_address)
    formatted_json = json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)


@bot.command(name="whois")
async def whois_lookup(ctx, domain: str):
    await ctx.send(f"Looking up WHOIS for: {domain}")
    w = ioc_enrichment.whois_lookup(domain)
    formatted_json = json.dumps(w, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)


# ---------------------------------------------------------------------------
# Proxmox command
# ---------------------------------------------------------------------------
@bot.command(name="proxmox")
async def proxmox_report(ctx, section: str = "all"):
    """
    Pull a Proxmox VE metrics report and post it to Discord.

    Usage:
      !proxmox          – full report (nodes, updates, VMs, users)
      !proxmox nodes    – cluster node status only
      !proxmox updates  – pending package updates only
      !proxmox vms      – virtual machines & containers only
      !proxmox users    – PVE user accounts only
    """
    section = section.lower()
    valid = {"all", "nodes", "updates", "vms", "users"}
    if section not in valid:
        await ctx.send(f"Unknown section `{section}`. Choose from: `{'`, `'.join(sorted(valid))}`")
        return

    await ctx.send(f"⏳ Gathering Proxmox metrics (`{section}`) …")

    # Run blocking proxmoxer calls in a thread pool so the bot loop isn't blocked
    import asyncio
    loop = asyncio.get_event_loop()

    try:
        pve, nodes, updates, guests, users = await loop.run_in_executor(
            None, _fetch_all_metrics
        )
    except Exception as exc:
        await ctx.send(f"❌ Failed to collect metrics: `{exc}`")
        return

    # Build the requested section(s)
    sections = {
        "nodes":   lambda: proxmox_metrics._table(
            ["Node", "Status", "CPU%", "Memory (used / total)", "Uptime"],
            [[n["node"], n["status"], n["cpu_pct"],
              f"{n['mem_used']} / {n['mem_total']}", n["uptime"]] for n in nodes],
            title="CLUSTER NODES",
        ),
        "updates": lambda: proxmox_metrics._table(
            ["Node", "Pending Updates", "Packages (first 5)"],
            _update_rows(updates),
            title="PENDING PACKAGE UPDATES",
        ),
        "vms":     lambda: proxmox_metrics._table(
            ["VMID", "Name", "Type", "Node", "Status", "CPU%",
             "Memory (used / total)", "Disk", "Uptime"],
            [[g["vmid"], g["name"], g["type"], g["node"], g["status"],
              g["cpu_pct"], f"{g['mem_used']} / {g['mem_total']}",
              g["disk"], g["uptime"]] for g in guests],
            title="VIRTUAL MACHINES & CONTAINERS",
        ),
        "users":   lambda: proxmox_metrics._table(
            ["User ID", "Enabled", "Expiry", "Comment"],
            [[u["userid"], u["enabled"], u["expiry"], u["comment"]] for u in users],
            title="PVE USER ACCOUNTS",
        ),
    }

    order = ["nodes", "updates", "vms", "users"] if section == "all" else [section]
    full_report = "\n".join(sections[s]() for s in order)

    # Discord has a 2000-char message limit – send in chunks inside code blocks
    for chunk in chunk_message(full_report):
        await ctx.send(f"```\n{chunk}\n```")


def _fetch_all_metrics():
    """Synchronous helper – runs in an executor thread."""
    pve     = proxmox_metrics.connect()
    nodes   = proxmox_metrics.collect_nodes(pve)
    updates = proxmox_metrics.collect_updates(pve)
    guests  = proxmox_metrics.collect_guests(pve)
    users   = proxmox_metrics.collect_users(pve)
    return pve, nodes, updates, guests, users


def _update_rows(updates: dict) -> list:
    rows = []
    for node, info in updates.items():
        pkgs = ", ".join(info["packages"][:5])
        if len(info["packages"]) > 5:
            pkgs += f" … +{len(info['packages']) - 5} more"
        rows.append([node, str(info["count"]), pkgs or "—"])
    return rows


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
bot.run(TOKEN)