"""
premove_ws.py - The Omni Way Pre-Move Scanner Data Layer
Manages a lightweight WebSocket multiplexer for the top 100 Binance Futures coins.
Only subscribes to @kline_15m to maintain memory-bounded deque buffers.
"""
import json
import time
import socket
import ssl
import struct
import threading
import os
import urllib.request
import asyncio
import aiohttp
import base64
from collections import deque

_FSTREAM_HOST = "fstream.binance.com"
_INIT_LIMIT = 100

class PremoveWS:
    def __init__(self):
        self.klines_data = {'15m': {}, '1h': {}}  # {tf: {symbol: deque(maxlen=100)}}
        self.last_update = {'15m': {}, '1h': {}}  # {tf: {symbol: ts}}
        self.top_coins = []    # list of symbols
        self.lock = threading.Lock()
        self.active = False
        self.thread = None
        self.ws_thread = None

    def _fetch_top_coins(self):
        """Fetch Top 100 by quoteVolume to determine assets for WS tracking."""
        try:
            url = 'https://fapi.binance.com/fapi/v1/ticker/24hr'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as r:
                data = json.loads(r.read().decode())
                
            # Filter valid USDT perps
            valid = []
            for t in data:
                sym = t['symbol']
                if not sym.endswith('USDT'): continue
                if any(x in sym for x in ['USDC', 'USDP', 'TUSD', 'FDUSD']): continue
                valid.append(t)
                
            valid.sort(key=lambda x: float(x.get('quoteVolume', 0)), reverse=True)
            self.top_coins = [x['symbol'] for x in valid] # Track ALL valid USDT perps (~350)
            
            # Init deques
            with self.lock:
                for sym in self.top_coins:
                    if sym not in self.klines_data['15m']:
                        self.klines_data['15m'][sym] = deque(maxlen=_INIT_LIMIT)
                    if sym not in self.klines_data['1h']:
                        self.klines_data['1h'][sym] = deque(maxlen=_INIT_LIMIT)
            return self.top_coins
        except Exception as e:
            print(f"[PremoveWS] Error fetching top coins: {e}")
            return []

    async def _warmup_symbol(self, session, symbol, tf):
        url = f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={tf}&limit={_INIT_LIMIT}"
        try:
            async with session.get(url, timeout=5) as response:
                data = await response.json()
                if data and isinstance(data, list):
                    with self.lock:
                        for k in data:
                            self.klines_data[tf][symbol].append([
                                int(k[0]), float(k[1]), float(k[2]),
                                float(k[3]), float(k[4]), float(k[5])
                            ])
                        self.last_update[tf][symbol] = time.time()
        except Exception as e:
            pass

    async def _warmup_all(self):
        async with aiohttp.ClientSession() as session:
            tasks = []
            for sym in self.top_coins:
                tasks.append(self._warmup_symbol(session, sym, '15m'))
                # tasks.append(self._warmup_symbol(session, sym, '1h')) # Disable 1h warmup for now to save startup time
                if len(tasks) >= 30:  # throttle concurrent reqs
                    await asyncio.gather(*tasks)
                    tasks = []
                    await asyncio.sleep(0.1)
            if tasks:
                await asyncio.gather(*tasks)

    def _ws_connect(self, path):
        sock = socket.create_connection((_FSTREAM_HOST, 443), timeout=15)
        ctx = ssl.create_default_context()
        ssock = ctx.wrap_socket(sock, server_hostname=_FSTREAM_HOST)
        key = base64.b64encode(os.urandom(16)).decode()
        hs = (f"GET {path} HTTP/1.1\r\nHost: {_FSTREAM_HOST}\r\n"
              "Upgrade: websocket\r\nConnection: Upgrade\r\n"
              f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        ssock.sendall(hs.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += ssock.recv(512)
        if b"101" not in resp:
            raise ConnectionError("WS handshake failed")
        ssock.settimeout(60)
        return ssock

    def _ws_recv_frame(self, ssock):
        def rx(n):
            buf = b""
            while len(buf) < n:
                chunk = ssock.recv(n - len(buf))
                if not chunk: raise ConnectionError("WS closed")
                buf += chunk
            return buf
        h = rx(2)
        op = h[0] & 0x0F
        pl = h[1] & 0x7F
        if pl == 126: pl = struct.unpack(">H", rx(2))[0]
        elif pl == 127: pl = struct.unpack(">Q", rx(8))[0]
        return op, rx(pl)

    def _ws_send_pong(self, ssock, data):
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        ssock.sendall(bytes([0x8A, 0x80 | len(data)]) + mask + masked)

    def _run_ws(self):
        # Track 15m for all ~350 coins. Max streams per connection is 1024, so this is safe.
        streams_list = [f"{s.lower()}@kline_15m" for s in self.top_coins]
        streams = '/'.join(streams_list)
        path = f"/stream?streams={streams}"
        
        while self.active:
            ssock = None
            try:
                ssock = self._ws_connect(path)
                print(f"[PremoveWS] Connected to {len(streams_list)} streams.")
                while self.active:
                    op, data = self._ws_recv_frame(ssock)
                    if op == 8: break
                    if op == 9:
                        self._ws_send_pong(ssock, data)
                        continue
                    if op != 1: continue
                    msg = json.loads(data.decode())
                    k_data = msg.get('data', {}).get('k')
                    if k_data:
                        sym = msg.get('data', {}).get('s')
                        stream_name = msg.get('stream', '')
                        tf = '15m' if '15m' in stream_name else '1h'
                        candle = [int(k_data['t']), float(k_data['o']), float(k_data['h']),
                                  float(k_data['l']), float(k_data['c']), float(k_data['v'])]
                        with self.lock:
                            cache = self.klines_data[tf].get(sym)
                            if cache is not None:
                                if len(cache) > 0 and cache[-1][0] == candle[0]:
                                    cache[-1] = candle # Update current candle
                                else:
                                    cache.append(candle) # Next candle
                                self.last_update[tf][sym] = time.time()
            except Exception as e:
                print(f"[PremoveWS] Error: {e}")
            finally:
                if ssock:
                    try: ssock.close()
                    except: pass
            time.sleep(5)

    def start(self):
        if self.active: return
        self.active = True
        
        def _boot():
            print("[PremoveWS] Booting Omni Data Layer...")
            self._fetch_top_coins()
            asyncio.run(self._warmup_all())
            print(f"[PremoveWS] Warmup complete for {len(self.top_coins)} symbols.")
            self.ws_thread = threading.Thread(target=self._run_ws, daemon=True)
            self.ws_thread.start()
            
        self.thread = threading.Thread(target=_boot, daemon=True)
        self.thread.start()

    def get_klines(self, symbol, tf='15m'):
        """Thread-safe getter for klines."""
        if tf not in self.klines_data: return []
        with self.lock:
            q = self.klines_data[tf].get(symbol)
            if q:
                return list(q)
            return []

# Singleton instance
pm_ws = PremoveWS()
