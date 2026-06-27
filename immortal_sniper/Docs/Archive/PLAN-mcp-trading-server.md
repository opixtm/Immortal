# PLAN: MCP Trading Server (Hermes Integration)

## 1. Project Overview
**Goal:** Build a Python-based MCP (Model Context Protocol) server running on the OpenWRT STB (CuanKONG). This server acts as a bridge, exposing the existing `immortal-sniper` and `immortal-logger` REST APIs as native tools for the Hermes AI Agent.
**Client Execution:** Hermes (on Mac) will connect to this server via standard SSH over `stdio` without requiring passwords.

## 2. Technical Stack
- **Language:** Python 3.12+ (matching current ecosystem)
- **Framework:** `mcp` library (FastMCP)
- **Deployment:** Deployed on OpenWRT at `/mnt/mmcblk2p4/immortal-sniper/mcp_server.py`
- **Transport:** Standard input/output (stdio) over SSH
- **Dependencies:** `mcp`, `requests`

## 3. Tool Scope (Based on Hermes's Discovery)
The MCP server will expose the following tools to Hermes:

### Watchlist & Core Engine (Port 5002)
- `get_watchlist()`: Fetches the active coin watchlist (GET `/api/sniper/watchlist`)
- `add_coin(symbol, label, decimals)`: Adds a new coin to the sniper DB (POST `/api/sniper/add_coin`)
- `remove_coin(symbol)`: Removes a coin from the radar (POST `/api/sniper/remove_coin`)
- `get_system_status()`: Retrieves engine health and capacity (GET `/api/system`)

### Forensics & Logging (Port 5003)
- `get_omni_logs(lines=50)`: Retrieves recent forensic logs (GET `/api/system/logs` or PM2 logs)
- `get_performance_metrics()`: Fetches PnL and trade metrics (GET `/api/omni/performance`)
- `get_forensic_data()`: Retrieves detailed tape/volume data (GET `/api/logs/data`)

## 4. Phase 2: Implementation Breakdown (Parallel Agents)

### 4.1 Backend Implementation (`backend-specialist`)
- Create `mcp_server.py` using `mcp.server.fastmcp`.
- Implement HTTP `requests` wrappers for all Port 5002 and 5003 endpoints.
- Ensure strict error handling (timeouts, API unreachable) to prevent Hermes from hanging.

### 4.2 Security & Deployment (`devops-engineer` & `security-auditor`)
- Verify OpenWRT Python environment constraints.
- Create deployment script update in `fast_deploy.sh` to sync the MCP script.
- Document the exact `claude_desktop_config.json` (or Hermes equivalent config) syntax for the Mac host:
  ```json
  "mcpServers": {
    "immortal_tools": {
      "command": "ssh",
      "args": ["root@192.168.1.100", "python3", "/mnt/mmcblk2p4/immortal-sniper/mcp_server.py"]
    }
  }
  ```

## 5. Verification Checklist
- [ ] `mcp_server.py` syntax is valid for OpenWRT's Python version.
- [ ] All required endpoints map correctly to the internal `127.0.0.1` interfaces.
- [ ] SSH execution works flawlessly without tty or password prompts.
- [ ] Hermes can natively call `get_watchlist()` via tool execution.
