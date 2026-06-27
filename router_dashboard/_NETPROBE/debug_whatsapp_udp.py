#!/usr/bin/env python3
"""
Diagnostic: Detect ALL active WhatsApp calls via UDP flow rate
Filtered to only show active media streams (Call in Progress)
Run during active call: sudo python3 debug_whatsapp_udp.py
"""

import time
from scapy.all import sniff, IP, UDP, Raw, conf
conf.use_pcap = True

seen = {}

def process(pkt):
    if not (IP in pkt and UDP in pkt):
        return
    
    key = (pkt[IP].src, pkt[UDP].sport, pkt[IP].dst, pkt[UDP].dport)
    rev_key = (pkt[IP].dst, pkt[UDP].dport, pkt[IP].src, pkt[UDP].sport)
    
    now = time.time()
    
    if key not in seen and rev_key not in seen:
        seen[key] = {
            "count": 0, 
            "bytes": 0, 
            "payload_sample": None,
            "first_seen": now,
            "last_seen": now
        }
    
    k = key if key in seen else rev_key
    seen[k]["count"] += 1
    seen[k]["bytes"] += len(pkt)
    seen[k]["last_seen"] = now
    
    if Raw in pkt and seen[k]["payload_sample"] is None:
        seen[k]["payload_sample"] = bytes(pkt[Raw].load)[:32].hex()

    # Only print live summary periodically to avoid console flood
    if sum(v["count"] for v in seen.values()) % 20 == 0:
        active_calls = []
        for (sip, sp, dip, dp), v in seen.items():
            # Filter condition for "Call in Progress":
            # 1. Packet count > 50 (sufficient data)
            # 2. Packets per second > 15 but < 150 (VoIP typically 50 pps; >150 is usually streaming/download)
            # 3. Active in the last 2 seconds
            is_active = (now - v["last_seen"]) < 2.0
            is_high_volume = v["count"] > 50
            
            d = v["last_seen"] - v["first_seen"]
            v_pps = v["count"] / d if d > 0 else 0
            is_call_rate = 15.0 < v_pps < 150.0
            
            # Ignore multicast/broadcast (e.g. SSDP, mDNS)
            if dip.startswith("224.") or dip.startswith("239.") or dip.endswith(".255"):
                continue
            if sip.startswith("224.") or sip.startswith("239.") or sip.endswith(".255"):
                continue
                
            if is_active and is_high_volume and is_call_rate:
                active_calls.append(((sip, sp, dip, dp), v, v_pps))
                
        if active_calls:
            ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
            print("\033[H\033[2J", end="")  # Clear screen
            print(f"[*] WHATSAPP CALL IN PROGRESS DETECTED [*] - {ts}")
            print(f"{'SRC IP':<18} {'SPORT':>5} {'DST IP':<18} {'DPORT':>5} {'PKTS/s':>8} {'TOTAL PKTS':>10} {'BYTES':>10}")
            print("-" * 95)
            for (sip, sp, dip, dp), v, v_pps in sorted(active_calls, key=lambda x: -x[2]):
                print(f"{sip:<18} {sp:>5} {dip:<18} {dp:>5} {v_pps:>8.1f} {v['count']:>10} {v['bytes']:>10}")

try:
    print("Capturing UDP to detect active calls... (Ctrl+C to stop)")
    sniff(filter="udp", prn=process, store=0)
except KeyboardInterrupt:
    print("\n\nSession ended.")
