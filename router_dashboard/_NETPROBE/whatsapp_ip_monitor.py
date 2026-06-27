#!/usr/bin/env python3
"""
WhatsApp Call Peer IP Monitor
Captures STUN/TURN negotiation to reveal peer IPs during calls.
Run: sudo python3 whatsapp_ip_monitor.py
"""

from scapy.all import sniff, IP, UDP, Raw, conf
import socket
import struct
import sys

conf.use_pcap = True  # Faster on macOS/Linux

PEER_IPS = set()
META_ASNS = {"32934", "63293"}  # Meta/Whatsapp ASNs

def is_meta_ip(ip):
    try:
        # Quick heuristic: Meta IP ranges
        parts = list(map(int, ip.split('.')))
        return (parts[0] == 31 and parts[1] == 13) or \
               (parts[0] == 157 and parts[1] == 240) or \
               (parts[0] == 179 and parts[1] == 60)
    except:
        return False

def parse_stun_xor_address(data, offset, port_xor, ip_xor):
    """Extract XOR-MAPPED-ADDRESS from STUN response"""
    try:
        family = data[offset]
        if family != 0x01:  # IPv4
            return None
        port = struct.unpack(">H", data[offset+2:offset+4])[0] ^ port_xor
        ip_bytes = bytes([b ^ ip_xor[i % 4] for i, b in enumerate(data[offset+4:offset+8])])
        ip = socket.inet_ntoa(ip_bytes)
        return ip, port
    except:
        return None

def process_packet(pkt):
    if not (IP in pkt and UDP in pkt and Raw in pkt):
        return

    ip_src = pkt[IP].src
    ip_dst = pkt[IP].dst
    sport = pkt[UDP].sport
    dport = pkt[UDP].dport
    payload = bytes(pkt[Raw].load)

    # Skip Meta infrastructure IPs
    if is_meta_ip(ip_src) or is_meta_ip(ip_dst):
        return

    # STUN/TURN ports (3478, 5349) + WebRTC ephemeral range
    if dport not in (3478, 5349) and sport not in (3478, 5349):
        if not (10000 <= dport <= 65535 or 10000 <= sport <= 65535):
            return

    # STUN Magic Cookie (RFC 5389)
    if len(payload) >= 20 and payload[:2] in (b'\x00\x01', b'\x01\x01', b'\x00\x02', b'\x01\x02'):
        magic = payload[4:8]
        if magic == b'\x21\x12\xA4\x42':  # Standard STUN magic cookie
            tid = payload[8:20]
            port_xor = struct.unpack(">H", magic[:2])[0]
            ip_xor = struct.unpack(">I", magic)[0]

            # Scan for XOR-MAPPED-ADDRESS (0x0020) or MAPPED-ADDRESS (0x0001)
            for i in range(20, len(payload) - 8):
                attr_type = struct.unpack(">H", payload[i:i+2])[0]
                attr_len = struct.unpack(">H", payload[i+2:i+4])[0]
                if attr_type in (0x0001, 0x0020, 0x8020, 0x8021):  # MAPPED / XOR-MAPPED
                    result = parse_stun_xor_address(payload, i+4, port_xor, ip_xor)
                    if result:
                        peer_ip, peer_port = result
                        if peer_ip not in PEER_IPS and not peer_ip.startswith(('10.', '192.168.', '172.16.', '127.')):
                            PEER_IPS.add(peer_ip)
                            print(f"\n[PEER FOUND] {peer_ip}:{peer_port}")
                            print(f"  Via: {ip_src}:{sport} -> {ip_dst}:{dport}")
                            print(f"  STUN Type: {'Response' if payload[1] & 0x10 else 'Request'}")
                            print("-" * 50)

def main():
    print("WhatsApp Call Peer IP Monitor")
    print("=" * 50)
    print("Waiting for call... (initiate/receive a WhatsApp call)")
    print("Press Ctrl+C to stop\n")

    try:
        sniff(
            filter="udp and (port 3478 or port 5349 or portrange 10000-65535)",
            prn=process_packet,
            store=0
        )
    except KeyboardInterrupt:
        print(f"\n\nSession ended. Unique peer IPs found: {len(PEER_IPS)}")
        for ip in sorted(PEER_IPS):
            print(f"  {ip}")
    except PermissionError:
        print("Error: Requires root (sudo) for raw socket access")
        sys.exit(1)

if __name__ == "__main__":
    main()