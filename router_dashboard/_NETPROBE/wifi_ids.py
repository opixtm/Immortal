#!/usr/bin/env python3
"""
Huawei Wi-Fi Intrusion Detection System (IDS)
Monitors the ONT via SSH and alerts when an unauthorized MAC address connects.
"""

import time
import re
import os
import sys

# Router Credentials
ROUTER_IP = "192.168.1.1"
SSH_USER = "Eproot"
SSH_PASS = "adminEp"

WHITELIST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "known_devices.txt")
known_macs = set()

def load_whitelist():
    if os.path.exists(WHITELIST_FILE):
        with open(WHITELIST_FILE, "r") as f:
            for line in f:
                mac = line.split('#')[0].strip().upper()
                if mac:
                    known_macs.add(mac)
        print(f"[*] Loaded {len(known_macs)} known devices from whitelist.")
    else:
        print("[*] No whitelist found. Running in LEARNING MODE for the first scan.")

def save_to_whitelist(mac, name="Unknown"):
    with open(WHITELIST_FILE, "a") as f:
        f.write(f"{mac} # {name}\n")
    known_macs.add(mac)

def execute_ssh_command(command_str):
    import pty
    import select
    
    master, slave = pty.openpty()
    ssh_cmd = ["ssh", "-o", "StrictHostKeyChecking=no", f"{SSH_USER}@{ROUTER_IP}"]
    
    pid = os.fork()
    if pid == 0:
        os.setsid()
        os.dup2(slave, 0)
        os.dup2(slave, 1)
        os.dup2(slave, 2)
        os.close(slave)
        os.close(master)
        os.execvp("ssh", ssh_cmd)
        sys.exit(1)
        
    os.close(slave)
    
    buffer = b""
    logged_in = False
    try:
        start_time = time.time()
        while time.time() - start_time < 8:
            r, w, x = select.select([master], [], [], 1)
            if not r: continue
            try:
                data = os.read(master, 1024)
                if not data: break
                buffer += data
                if b"login:" in buffer.lower():
                    os.write(master, f"{SSH_USER}\n".encode())
                    buffer = b""
                elif b"password:" in buffer.lower():
                    os.write(master, f"{SSH_PASS}\n".encode())
                    buffer = b""
                elif b"wap>" in buffer.lower():
                    logged_in = True
                    break
            except OSError:
                break
                
        if not logged_in:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
            return None
            
        os.write(master, f"{command_str}\n".encode())
        
        output_buffer = b""
        start_time = time.time()
        while time.time() - start_time < 5:
            r, w, x = select.select([master], [], [], 1)
            if not r: continue
            try:
                data = os.read(master, 1024)
                if not data: break
                output_buffer += data
                if b"WAP>" in output_buffer:
                    break
            except OSError:
                break
                
        os.write(master, b"logout\n")
        
        output_str = output_buffer.decode("utf-8", errors="ignore")
        clean_lines = [line for line in output_str.splitlines() if "WAP>" not in line and command_str not in line and "logout" not in line]
        return "\n".join(clean_lines).strip()
        
    except Exception as e:
        return None
    finally:
        try: os.close(master)
        except: pass
        try:
            os.kill(pid, 9)
            os.waitpid(pid, 0)
        except: pass

def get_active_clients():
    out = execute_ssh_command("display user device")
    if not out:
        return None
    
    clients = []
    ip_pattern = re.compile(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})")
    mac_pattern = re.compile(r"([0-9a-fA-F]{2}[:][0-9a-fA-F]{2}[:][0-9a-fA-F]{2}[:][0-9a-fA-F]{2}[:][0-9a-fA-F]{2}[:][0-9a-fA-F]{2})")
    
    for line in out.splitlines():
        ip_match = ip_pattern.search(line)
        mac_match = mac_pattern.search(line)
        if ip_match and mac_match:
            ip = ip_match.group(1)
            mac = mac_match.group(1).upper()
            line_parts = line.split()
            hostname = line_parts[0] if len(line_parts) > 0 and line_parts[0] != "--" else "Unknown"
            
            is_wifi = "SSID" in line or "WLAN" in line
            clients.append({'ip': ip, 'mac': mac, 'hostname': hostname, 'is_wifi': is_wifi})
            
    return clients

def run_ids():
    load_whitelist()
    is_learning = len(known_macs) == 0
    
    print("==================================================")
    print("🛡️ HUAWEI WI-FI INTRUSION DETECTION SYSTEM (IDS)")
    print("==================================================")
    print(f"[*] Router Target: {ROUTER_IP}")
    print("[*] Method: SSH Polling (Read-Only)")
    print("[*] Press Ctrl+C to exit monitoring.\n")
    
    while True:
        try:
            clients = get_active_clients()
            if clients is None:
                print("[!] Sedang mencoba reconnect ke router...")
                time.sleep(5)
                continue
                
            for c in clients:
                mac = c['mac']
                if mac not in known_macs:
                    if is_learning:
                        print(f"[+] Belajar jaringan: Menambahkan {mac} ({c['hostname']}) ke whitelist.")
                        save_to_whitelist(mac, c['hostname'])
                    else:
                        ts = time.strftime("%Y-%m-%d %H:%M:%S")
                        conn_type = "Wi-Fi SSID" if c['is_wifi'] else "Kabel LAN"
                        
                        # ALARM BUNYI (Terminal Bell)
                        sys.stdout.write('\a\a\a')
                        sys.stdout.flush()
                        
                        print(f"\n\033[91m[!!!] ROGUE DEVICE DETECTED [{ts}] [!!!]\033[0m")
                        print(f"    Perangkat tak dikenal menyusup via {conn_type}:")
                        print(f"    > MAC Address : {mac}")
                        print(f"    > IP Address  : {c['ip']}")
                        print(f"    > Hostname    : {c['hostname']}")
                        print(f"    -> Tindakan   : Buka router dashboard dan BLOCK IP {c['ip']} segera!\n")
                        
                        # Add to known to prevent spamming the console continuously for the same device
                        known_macs.add(mac)
                        
            if is_learning:
                is_learning = False
                print("\n[*] Proses belajar selesai! Sekarang memantau 24/7...")
                print("[*] Jika ada MAC baru yang connect, lo bakal dapet peringatan merah.\n")
                
            time.sleep(10) # Poll every 10 seconds
            
        except KeyboardInterrupt:
            print("\n[*] Mematikan IDS.")
            break
        except Exception as e:
            time.sleep(5)

if __name__ == "__main__":
    run_ids()
