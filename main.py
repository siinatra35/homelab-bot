import os
import discord
from discord.ext import commands
from dotenv import load_dotenv
import json
import whois
import ioc_enrichment



load_dotenv()
TOKEN = os.getenv('bot_secret')
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print(f'{bot.user} has connected to Discord!')

@bot.command(name='hello')
async def hello(ctx):
    await ctx.send(f'Hello, {ctx.author.name}!')

@bot.command(name="vthash")
async def vtotal_enrich_hash(ctx, hash:str):
    await ctx.send(f"Scanning the following hash: {hash}")
    results =  ioc_enrichment.enrich_hash(hash)
    formatted_json =  json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)

@bot.command(name="vtdomain")
async def vtotal_enrich_domain(ctx, domain:str):
    await ctx.send(f"Scanning the following hash: {domain}")
    results =  ioc_enrichment.enrich_domain(domain)
    formatted_json =  json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)

@bot.command(name="vtipaddress")
async def vtotal_enrich_ipaddress(ctx, ip_address:str):
    await ctx.send(f"Scanning the following hash: {ip_address}")
    results =  ioc_enrichment.enrich_ip_address(ip_address)
    formatted_json =  json.dumps(results, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)

@bot.command(name="whois")
async def whois_lookup(ctx, domain:str):
    await ctx.send(f"Looking up WHOIS for: {domain}")
    w = ioc_enrichment.whois_lookup(domain)
    formatted_json = json.dumps(w, indent=4)
    message = f"```json\n{formatted_json}\n```"
    await ctx.send(message)

bot.run(TOKEN)