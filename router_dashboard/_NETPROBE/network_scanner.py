#!/usr/bin/env python3
"""
Advanced Home Network Mapper PRO
- ARP Discovery
- MAC Vendor resolution
- Hostname resolution (Reverse DNS)
- OS Fingerprinting (via ICMP TTL)
- Service Banner Grabbing (HTTP, SSH)
- UPnP / SSDP Discovery for Smart Devices
Run with: sudo python3 network_scanner.py [IP_RANGE]
"""

import sys
import time
import os
import socket
import concurrent.futures
from scapy.all import ARP, Ether, srp, sr1, IP, ICMP, conf
import logging
logging.getLogger("scapy.runtime").setLevel(logging.ERROR)

COMMON_PORTS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 53: "DNS",
    80: "HTTP", 443: "HTTPS", 445: "SMB", 548: "AFP",
    3306: "MySQL", 3389: "RDP", 5000: "UPnP/API",
    5001: "Alligator", 5002: "Sniper", 5003: "Logger",
    5004: "Gemini", 5055: "Router UI", 8000: "HTTP-Alt",
    8080: "HTTP-Alt", 8443: "HTTPS-Alt", 9000: "Portainer"
}

def ssdp_discovery():
    """Discover UPnP/SSDP devices to identify IoT/Smart TVs."""
    ssdp_info = {}
    msg = \
        'M-SEARCH * HTTP/1.1\r\n' \
        'HOST: 239.255.255.250:1900\r\n' \
        'MAN: "ssdp:discover"\r\n' \
        'MX: 2\r\n' \
        'ST: ssdp:all\r\n' \
        '\r\n'

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(2)
    try:
        sock.sendto(msg.encode('utf-8'), ('239.255.255.250', 1900))
        while True:
            try:
                data, addr = sock.recvfrom(65507)
                ip = addr[0]
                server = ""
                for line in data.decode('utf-8', errors='ignore').split('\r\n'):
                    if line.lower().startswith('server:'):
                        server = line.split(':', 1)[1].strip()
                if server and ip not in ssdp_info:
                    ssdp_info[ip] = server
            except socket.timeout:
                break
    except Exception:
        pass
    finally:
        sock.close()
    return ssdp_info

def get_os_by_ttl(ip):
    """Guess OS based on ICMP TTL."""
    try:
        pkt = IP(dst=ip)/ICMP()
        reply = sr1(pkt, timeout=0.5, verbose=0)
        if reply:
            ttl = reply.ttl
            if ttl <= 64:
                return "Linux/Mac/iOS"
            elif ttl <= 128:
                return "Windows"
            else:
                return "Router/Cisco"
    except Exception:
        pass
    return "Unknown"

def banner_grab(ip, port):
    """Grab banner or Server header from open ports."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        if sock.connect_ex((ip, port)) == 0:
            if port in [80, 8080, 5000, 5055]:
                sock.sendall(b"GET / HTTP/1.0\r\n\r\n")
                data = sock.recv(1024).decode('utf-8', errors='ignore')
                for line in data.split('\r\n'):
                    if line.lower().startswith('server:'):
                        return line.split(':', 1)[1].strip()
            elif port in [22, 21, 23]:
                data = sock.recv(1024).decode('utf-8', errors='ignore')
                if data:
                    return data.split('\n')[0].strip()
        sock.close()
    except Exception:
        pass
    return None

def scan_ports_and_banners(ip):
    open_ports = []
    banners = []
    for port, service in COMMON_PORTS.items():
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.15)
        result = sock.connect_ex((ip, port))
        if result == 0:
            open_ports.append(f"{port}({service})")
            banner = banner_grab(ip, port)
            if banner:
                banners.append(f"{port}:{banner[:20]}")
        sock.close()
    return open_ports, banners

def get_hostname(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except socket.herror:
        return ""

def get_vendor(mac):
    try:
        resolved = conf.manufdb._resolve_MAC(mac)
        if resolved and ":" in resolved and len(resolved) < 17:
            parts = resolved.split(':')
            if len(parts) > 1 and len(parts[0]) > 2:
                return parts[0]
        return "Unknown"
    except Exception:
        return "Unknown"

def analyze_host(ip, mac, ssdp_dict):
    hostname = get_hostname(ip)
    vendor = get_vendor(mac)
    os_guess = get_os_by_ttl(ip)
    open_ports, banners = scan_ports_and_banners(ip)
    
    # Enrichment
    ssdp_data = ssdp_dict.get(ip, "")
    
    # Device Type inference
    device_type = os_guess
    if "Windows" in os_guess:
        device_type = "PC (Windows)"
    elif "Apple" in vendor or "Mac" in os_guess:
        device_type = "Apple Device"
    if "TV" in ssdp_data or "Chromecast" in ssdp_data:
        device_type = "Smart TV / Cast"
    if vendor.lower() in ["huawei", "xiaomi", "oppo", "samsung"]:
        device_type = "Mobile/IoT"
        
    return {
        'ip': ip,
        'mac': mac,
        'hostname': hostname,
        'vendor': vendor,
        'device_type': device_type,
        'ssdp': ssdp_data,
        'open_ports': open_ports,
        'banners': banners
    }

def print_separator():
    print("-" * 145)

def scan_network(target_ip):
    print(f"[*] PRO MAPPER INITIALIZED - Target: {target_ip}")
    print(f"[*] Phase 1: SSDP/UPnP Broadcast (Hunting Smart Devices)...")
    ssdp_data = ssdp_discovery()
    
    print(f"[*] Phase 2: ARP Host Discovery...")
    arp = ARP(pdst=target_ip)
    ether = Ether(dst="ff:ff:ff:ff:ff:ff")
    start_time = time.time()
    
    result = srp(ether/arp, timeout=3, verbose=0)[0]
    clients = [{'ip': r.psrc, 'mac': r.hwsrc} for s, r in result]
        
    print(f"[*] Found {len(clients)} hosts online.")
    print(f"[*] Phase 3: Deep Scan (OS TTL, Banners, Ports) - This will take a few seconds...")
    
    mapped_clients = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(analyze_host, c['ip'], c['mac'], ssdp_data): c for c in clients}
        for future in concurrent.futures.as_completed(futures):
            try:
                mapped_clients.append(future.result())
            except Exception:
                pass
                
    duration = time.time() - start_time
    print(f"\n[*] Mapping completed in {duration:.2f} seconds.\n")
    
    # Sort numerically by IP
    mapped_clients = sorted(mapped_clients, key=lambda x: [int(i) for i in x['ip'].split('.')])
    
    print(f"{'IP ADDRESS':<15} | {'MAC ADDRESS':<17} | {'VENDOR':<12} | {'OS / TYPE':<15} | {'HOSTNAME / SSDP / BANNERS'}")
    print_separator()
    
    for c in mapped_clients:
        # Construct the intelligent details string
        details = []
        if c['hostname']: details.append(f"Host:{c['hostname']}")
        if c['ssdp']: details.append(f"UPnP:{c['ssdp'][:30]}")
        if c['open_ports']: details.append(f"Ports:[{','.join(c['open_ports'])}]")
        if c['banners']: details.append(f"Banner:[{','.join(c['banners'])}]")
        
        detail_str = " | ".join(details)
        if not detail_str: detail_str = "No extra info"
        
        vendor = c['vendor'][:12]
        device_type = c['device_type'][:15]
        print(f"{c['ip']:<15} | {c['mac']:<17} | {vendor:<12} | {device_type:<15} | {detail_str}")

if __name__ == "__main__":
    target = "192.168.1.0/24"
    if len(sys.argv) > 1:
        target = sys.argv[1]
        
    if os.geteuid() != 0:
        print("[!] ERROR: This script requires root privileges to send raw packets.")
        print("[!] Run with: sudo python3 network_scanner.py\n")
        sys.exit(1)
        
    try:
        scan_network(target)
    except KeyboardInterrupt:
        print("\n[!] Scan cancelled by user.")
        sys.exit(0)
