# Antigravity Kit Architecture

> Comprehensive AI Agent Capability Expansion Toolkit

---

## 📋 Overview

Antigravity Kit is a modular system consisting of:

- **15 Specialist Agents** - Role-based AI personas
- **52 Skills** - Domain-specific knowledge modules
- **11 Workflows** - Slash command procedures
- **4 Scripts** - Master validation & session management
- **4 Rules** - Global architectural guidelines

---

## 🌍 Physical Domain Topology

The Immortal ecosystem operates across three strictly isolated domains. Agents must recognize these boundaries to prevent architectural contamination:

### 1. Developer Domain (Host: Mac IDE)
- **Role:** Control Plane, Code Generation & Knowledge Mapping.
- **Location:** Mac Local IDE (OpenCode / Cursor)
- **Agent Stack:** Antigravity (Primary) + Hermes (Orchestrator).
- **Control Interface:** OpenCode CLI (Port 30408) & Graphify Dashboard. This architecture document governs *this* specific domain. The agents here (orchestrator, project-planner, etc.) are code developers, NOT autonomous traders.

### 2. Orchestrator Domain (Hermes AgentOS)
- **Location:** Mac Local (Port 9119)
- **Control Plane:** Hermes Kanban Dashboard & `Hermes_Project/` configurations
- **Function:** Autonomous "Chief of Staff". Handles live task decomposition, multi-agent fan-out (max_concurrent_children), and operational routing. **Developer agents MUST NOT override Hermes OS state mechanisms without explicit permission.**

### 3. Production Domain (Immortal Sniper)
- **Location:** OpenWrt Router (192.168.1.100)
- **Control Plane:** PM2 (`ecosystem.config.js`)
- **Function:** Core trading engine, WS processing, Omni logger, and Forensics logic. Receives deployed code from the Developer Domain and API instructions from the Orchestrator Domain.

---

## 🏗️ Directory Structure

```plaintext
.agent/
├── ARCHITECTURE.md          # This file
├── agents/                  # 9 Specialist Agents
├── skills/                  # 42 Skills
├── workflows/               # 11 Slash Commands
├── rules/                   # Global Rules
└── scripts/                 # 4 Scripts (validation + session)
```

---

## 🤖 Agents (15)

Specialist AI personas for Immortal Sniper development.

| Agent                      | Focus                                      | Skills Used                                                  |
| -------------------------- | ------------------------------------------ | ------------------------------------------------------------ |
| `orchestrator`             | Multi-agent coordination                   | behavioral-modes, plan-writing, bash-linux                   |
| `project-planner`          | Discovery, task planning                   | brainstorming, plan-writing, app-builder                     |
| `frontend-specialist`      | Web UI/UX (Vanilla CSS)                    | frontend-design, clean-code, lint-and-validate               |
| `backend-specialist`       | OpenWrt API/Transport Architect            | python-patterns, api-patterns, database-design               |
| `python-pro`               | Low-level Python memory & Hermes API       | python-patterns, clean-code                                  |
| `security-auditor`         | Security compliance (OWASP 2025)           | vulnerability-scanner, red-team-tactics, api-patterns        |
| `debugger`                 | Root cause analysis & crash investigation  | systematic-debugging, clean-code                             |
| `performance-optimizer`    | Speed, Memory, Core Web Vitals             | performance-profiling, clean-code                            |
| `devops-openwrt`           | OpenWrt infra, PM2, log inspection         | bash-linux, os-scripting, linux-troubleshooting              |
| `documentation-writer`     | Manuals, docs, Changelogs                  | documentation-templates, clean-code                          |
| `quant-analyst`            | High-Frequency Crypto Forensics            | omni-quant-mechanics, technical-analysis, institutional-quant|
| `risk-manager`             | The Shield. Audits omni_engine.py          | quant-analyst, python-patterns, systematic-debugging         |
| `legal-compliance-officer` | Indonesian Law (Bappebti, UU ITE)          | pasal-indonesian-law, risk-manager                           |
| `sql-pro`                  | Advanced SQL optimization                  | (Various DB skills)                                          |
| `stoic-quant-coach`        | Psychological capability for trading stress| (Psychological framing)                                      |

---

## 🧩 Skills (52)

Modular knowledge domains that agents can load on-demand based on task context.

### Frontend & Design

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `frontend-design`       | UI/UX patterns, Glassmorphism, Responsive Block Layouts               |
| `clean-code`            | Pragmatic coding standards (Global Mandatory)                         |

### Backend & Core Engine

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `python-patterns`       | Python 3.x standards, Flask threading, Asyncio                        |
| `api-patterns`          | REST, SSE (Server-Sent Events), WebSocket integration                 |
| `database-design`       | SQLite (sniper_cache.db), WAL mode, Query optimization                |
| `server-management`     | OpenWrt/Linux hardening, PM2, logrotate, resource limits              |

### Quantitative & Trading

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `omni-quant-mechanics`  | Ehlers IIR Filters, StochRSI Forensics, Supreme Override              |
| `technical-analysis`    | Institutional Absorption, CVD Delta, Liquidity Fusion                 |
| `institutional-quant`   | Footprint Binning, Depth Pressure Analysis                            |
| `backtesting-frameworks`| Monte Carlo validation, Net Expectancy filtering                      |

### Operations & Planning

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `architecture`          | Immortal Sniper system design (Engine vs UI vs Scanner)               |
| `plan-writing`          | Task planning, implementation walkthroughs                            |
| `brainstorming`         | Socratic questioning, edge-case discovery                             |
| `changelog-automation`  | Handover documentation, RC tracking                                   |
| `deployment-procedures` | fast_deploy.sh, auto-backup protocols                                 |
| `intelligent-routing`   | Domain-specific agent selection                                       |

### Quality & Debugging

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `systematic-debugging`  | Root cause analysis, footprint restoration                            |
| `tdd-workflow`          | Red-Green-Refactor, AA Pattern                                        |
| `testing-patterns`      | Python Unit tests, Mocking trade APIs                                 |
| `webapp-testing`        | Playwright E2E, Mobile UI verification                                |
| `lint-and-validate`     | Flake8, CSS validation, Schema checks                                 |
| `code-review-checklist` | Security, Logic, and Performance audit rules                          |

### Utility & Environment

| Skill                   | Description                                                           |
| ----------------------- | --------------------------------------------------------------------- |
| `bash-linux`            | OpenWrt CLI, shell scripting, defensive patterns                      |
| `behavioral-modes`      | Plan/Edit/Ask mode definitions                                        |
| `documentation-templates`| Markdown formats for Plans, Reports, and Manuals                      |
| `vulnerability-scanner` | OWASP Top 10, dependency audit, secret detection                      |
| `performance-profiling` | Memory usage tracking, execution timing, CPU-bottleneck audit         |

---

## 🔄 Workflows (11)

Slash command procedures. Invoke with `/command`.

| Command          | Description              |
| ---------------- | ------------------------ |
| `/brainstorm`    | Socratic discovery       |
| `/ui-ux-pro-max` | Front-end aesthetic overhaul |
| `/preview`       | Local sandbox environment control |
| `/deploy`        | STB synchronization & `pm2 restart` |
| `/graphify`      | Generate semantic codebase knowledge graph |
| `/enhance`       | Improve existing code    |
| `/orchestrate`   | Multi-agent coordination |
| `/plan`          | Task breakdown           |
| `/status`        | Check project status     |
| `/test`          | Run tests                |
| `/ui-ux-pro-max` | Design with 50 styles    |

---

## 🎯 Skill Loading Protocol

```plaintext
User Request → Skill Description Match → Load SKILL.md
                                            ↓
                                    Read references/
                                            ↓
                                    Read scripts/
```

### Skill Structure

```plaintext
skill-name/
├── SKILL.md           # (Required) Metadata & instructions
├── scripts/           # (Optional) Python/Bash scripts
├── references/        # (Optional) Templates, docs
└── assets/            # (Optional) Images, logos
```

---

## 🔧 Scripts (4)

Master validation and utility scripts.

### Master Scripts

| Script               | Purpose                                 | When to Use              |
| -------------------- | --------------------------------------- | ------------------------ |
| `checklist.py`       | Priority-based validation (Core checks) | Development, pre-commit  |
| `verify_all.py`      | Comprehensive verification (All checks) | Pre-deployment, releases |
| `auto_preview.py`    | Auto-start dev server for previews      | Development              |
| `session_manager.py` | Session state and context management    | Multi-session work       |

---

## 📊 Statistics

| Metric              | Value                    |
| ------------------- | ------------------------ |
| **Total Agents**    | 15                       |
| **Total Skills**    | 52                       |
| **Total Workflows** | 11                       |
| **Total Rules**     | 4                        |
| **Total Scripts**   | 4 (master + utility)     |
| **Coverage**        | ~100% Immortal Sniper Stack   |

---

## 🔗 Quick Reference

| Need        | Agent                  | Skills                                     |
| ----------- | ---------------------- | ------------------------------------------ |
| Web UI      | `frontend-specialist`  | frontend-design, clean-code                |
| Engine      | `backend-specialist`   | python-patterns, api-patterns              |
| OpenWrt     | `devops-openwrt`       | os-scripting, linux-troubleshooting        |
| Core Logic  | `python-pro`           | python-patterns, clean-code                |
| Trading     | `quant-analyst`        | omni-quant-mechanics, technical-analysis   |
| Defense     | `risk-manager`         | systematic-debugging, quant-analyst        |
| Law & Regs  | `legal-compliance-officer` | pasal-indonesian-law                   |
| Security    | `security-auditor`     | vulnerability-scanner, red-team-tactics    |
| Debug       | `debugger`             | systematic-debugging, clean-code           |
| Plan        | `project-planner`      | brainstorming, plan-writing                |
| Performance | `performance-optimizer`| performance-profiling, clean-code          |
| Docs        | `documentation-writer` | documentation-templates, clean-code        |
