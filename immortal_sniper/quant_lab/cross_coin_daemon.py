import time
import os
import subprocess
import sys

def job():
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Running Cross-Coin Forensics Analyzer...")
    try:
        # Run analyzer in a separate process to free memory completely after it's done
        # This prevents pandas memory fragmentation in a long-running daemon
        analyzer_script = os.path.join(os.path.dirname(__file__), "cross_coin_analyzer.py")
        subprocess.run([sys.executable, analyzer_script], check=True)
        print("Success. Syncing to OpenWrt...")
        
        # Build absolute path to data JSON
        json_path = os.path.join(os.path.dirname(__file__), "..", "data", "cross_coin_forensics.json")
        if os.path.exists(json_path):
            subprocess.run(["scp", json_path, "root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/data/"], check=False)
            print("Sync complete.")
    except Exception as e:
        print(f"Failed to run analyzer: {e}")

if __name__ == "__main__":
    print("Cross-Coin Daemon started. Running every 1 hour...")
    while True:
        job()
        time.sleep(3600)
