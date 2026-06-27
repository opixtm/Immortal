import time
import requests
import threading
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

class TelegramBot:
    def __init__(self, token=TELEGRAM_BOT_TOKEN, chat_id=TELEGRAM_CHAT_ID):
        self.token = token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.offset = 0
        self.running = False
        
        # To avoid circular imports, we will pass a callback function from immortal_sniper.py
        # that handles the commands.
        self.command_handler = None 

    def send_message(self, text, chat_id=None, parse_mode="HTML", reply_markup=None):
        if not self.token:
            return False
        
        target_chat = chat_id if chat_id else self.chat_id
        if not target_chat:
            return False
            
        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": target_chat,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            res = requests.post(url, json=payload, timeout=10)
            if res.status_code != 200:
                print(f"[TELEGRAM] Send API Error: {res.status_code} - {res.text}")
            return res.status_code == 200
        except Exception as e:
            print(f"[TELEGRAM] Send Error: {e}")
            return False

    def _poll(self):
        print("[TELEGRAM] Polling thread started...")
        while self.running:
            try:
                url = f"{self.base_url}/getUpdates?offset={self.offset}&timeout=30"
                res = requests.get(url, timeout=40)
                if res.status_code == 200:
                    data = res.json()
                    for update in data.get("result", []):
                        self.offset = update["update_id"] + 1
                        
                        if "callback_query" in update:
                            cb = update["callback_query"]
                            cb_data = cb.get("data", "")
                            chat_id = cb.get("message", {}).get("chat", {}).get("id")
                            print(f"[TELEGRAM] Received callback_query: {cb_data} from {chat_id}")
                            try:
                                requests.post(f"{self.base_url}/answerCallbackQuery", json={"callback_query_id": cb["id"]}, timeout=5)
                            except: pass
                            
                            if self.command_handler and cb_data.startswith("/"):
                                parts = cb_data.split()
                                command = parts[0]
                                args = parts[1:]
                                response = self.command_handler(command, args)
                                if response:
                                    self.send_message(response, chat_id)
                            continue

                        msg = update.get("message") or update.get("channel_post") or {}
                        text = msg.get("text", "")
                        chat_id = msg.get("chat", {}).get("id")
                        
                        if text.startswith("/"):
                            # Parse command
                            parts = text.split()
                            command = parts[0].split("@")[0] # handle /sniper@BotName
                            args = parts[1:]
                            
                            print(f"[TELEGRAM] Received command: {command} {args} from {chat_id}")
                            
                            # Execute callback
                            if self.command_handler:
                                response = self.command_handler(command, args)
                                if response:
                                    self.send_message(response, chat_id)
                                    
            except Exception as e:
                time.sleep(5) # wait before retrying on network error
            
            time.sleep(1)

    def set_commands(self, commands):
        if not self.token:
            return False
        url = f"{self.base_url}/setMyCommands"
        payload = {"commands": commands}
        try:
            res = requests.post(url, json=payload, timeout=10)
            if res.status_code == 200:
                print("[TELEGRAM] Bot commands menu updated.")
                return True
            else:
                print(f"[TELEGRAM] Failed to set commands: {res.text}")
                return False
        except Exception as e:
            print(f"[TELEGRAM] Error setting commands: {e}")
            return False

    def start_polling(self, command_handler_fn):
        if not self.token:
            print("[TELEGRAM] No token configured, skipping bot initialization.")
            return
            
        # Register commands to Telegram Menu
        commands = [
            {"command": "hunt", "description": "Multi-TF Indicator Hunter (Toxic/Spring)"},
            {"command": "sniper", "description": "On-demand Omni Sniper Analysis"},
            {"command": "premove", "description": "Pre-Move Hunter Radar"}
        ]
        self.set_commands(commands)
            
        self.command_handler = command_handler_fn
        self.running = True
        t = threading.Thread(target=self._poll, daemon=True)
        t.start()

    def stop_polling(self):
        self.running = False


# Singleton instance
bot = TelegramBot()
