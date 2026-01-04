from dotenv import load_dotenv
import requests
import json
import os
import whois

load_dotenv()

VTAPI = os.getenv("virustotal_key")
headers=  {"x-apikey": VTAPI,  "accept": "application/json"}

def enrich_hash(file_hash):
    """
    params (str): string of a md5.sha-1, or SHA-256 file hash
    """
    url = f"https://www.virustotal.com/api/v3/files/{file_hash}"
    res = requests.get(url, headers=headers)
    if res.status_code == 200:
        data = res.json()
        attributes = data.get("data", {}).get("attributes", {})
        last_analysis = attributes.get("last_analysis_stats", {})
        meaningful_name = attributes.get("meaningful_name", "Unknown")
        mal_score = last_analysis.get("malicious", 0)
        sus_score = last_analysis.get("suspicious", 0)
        result = {
            "hash": file_hash,
            "name": meaningful_name,
            "malicious": mal_score,
            "suspicious": sus_score,
            "undetected": last_analysis.get("undetected", 0),
            "harmless": last_analysis.get("harmless", 0),
            "vt_link": f"https://www.virustotal.com/gui/file/{file_hash}",
        }
        return result
    elif res.status_code == 404:
        return  {" message": f"No results found for {file_hash}"}
    else:
        return "Error Occurred Unable to Enrich hash"

def enrich_domain(domain):
    url = f"https://www.virustotal.com/api/v3/domains/{domain}"
    res = requests.get(url, headers=headers)
    if res.status_code == 200:
        data = res.json()
        attributes = data.get("data", {}).get("attributes", {})
        last_analysis = attributes.get("last_analysis_stats", {})
        meaningful_name = attributes.get("meaningful_name", "Unknown")
        mal_score = last_analysis.get("malicious", 0)
        sus_score = last_analysis.get("suspicious", 0)
        result = {
            "domain": domain,
            "name": meaningful_name,
            "malicious": mal_score,
            "suspicious": sus_score,
            "undetected": last_analysis.get("undetected", 0),
            "harmless": last_analysis.get("harmless", 0),
            "vt_link": f"https://www.virustotal.com/gui/domain/{domain}",
        }
        return result
    elif res.status_code == 404:
        return {" message": f"No results found for {domain}"}
    else:
        return "Error Occurred Unable to Enrich Domain"

def enrich_ip_address(ip_address):
    url = f"https://www.virustotal.com/api/v3/ip_addresses/{ip_address}"
    res =  requests.get(url, headers=headers)
    if res.status_code == 200:
        data = res.json()
        attributes = data.get("data", {}).get("attributes", {})
        last_analysis = attributes.get("last_analysis_stats", {})
        meaningful_name = attributes.get("meaningful_name", "Unknown")
        mal_score = last_analysis.get("malicious", 0)
        sus_score = last_analysis.get("suspicious", 0)
        result = {
            "ip_address": ip_address,
            "name": meaningful_name,
            "malicious": mal_score,
            "suspicious": sus_score,
            "undetected": last_analysis.get("undetected", 0),
            "harmless": last_analysis.get("harmless", 0),
            "vt_link": f"https://www.virustotal.com/gui/ip-address/{ip_address}",
        }
        return result
    elif res.status_code == 404:
        return {" message": f"No results found for {ip_address}"}
    else:
        return "Error Occurred Unable to Enrich IP Address"
    
def whois_lookup(domain):
    try:
        w = whois.whois(domain)
        return json.loads(str(w))
    except Exception as e:
        return {"Error Unable to run whois command": str(e)}