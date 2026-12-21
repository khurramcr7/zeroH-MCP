# ONE XI™ & zeroH MCP — Deterministic AI Verification, Quantum Compiler & Corpus Suite (`zeroh-mcp` v1.2.1)

[![Protocol: MCP 2025-03-26 & 2024-11-05](https://img.shields.io/badge/MCP-Streamable_HTTP_%7C_SSE_%7C_Stdio-blue.svg)](https://onexi.tech/mcp)
[![mcptry verified](https://mcptry.com/badge/tech.onexi/zeroh-mcp.svg)](https://mcptry.com/servers/tech.onexi/zeroh-mcp)
[![ChatGPT Actions: OpenAPI 3.1](https://img.shields.io/badge/ChatGPT_Actions-OpenAPI_3.1_Live-10a37f.svg)](https://onexi.tech/zeroh/openapi.json)
[![Antigravity Plugin: v1.2.0](https://img.shields.io/badge/Antigravity_IDE-Native_Plugin_ZIP-34d399.svg)](https://onexi.tech/zeroh/onexi-zeroh-mcp-antigravity-plugin.zip)
[![khurramcr7/zeroH-MCP MCP server](https://glama.ai/mcp/servers/khurramcr7/zeroH-MCP/badges/score.svg)](https://glama.ai/mcp/servers/khurramcr7/zeroH-MCP)
[![License: MIT Client](https://img.shields.io/badge/License-MIT_Client-green.svg)](./LICENSE)

Eliminate LLM arithmetic drift, unverified reasoning chains, and code hallucinations across **Google Antigravity IDE**, **Claude (Desktop, Code & Web Connectors)**, **ChatGPT (Custom GPT Actions, Connectors & Responses API)**, **Cursor**, **VS Code / GitHub Copilot**, **Windsurf**, and **Cline** — either via **zero-install Remote HTTPS (`https://onexi.tech/mcp`)** or **zero-dependency local `uvx`/Python**, with 1-click Polar/Stripe upgrade to **ONE XI™ Pro Cloud** (`https://onexi.tech/zeroh`).

---

## 15-Second Install Across Every AI Host

### 1. Google Antigravity IDE (Full Plugin Bundle: MCP + Skill + Rule)
* **Windows (PowerShell 1-Liner):**
  ```powershell
  irm https://onexi.tech/zeroh/install-antigravity.ps1 | iex
  ```
* **macOS / Linux (1-Liner):**
  ```bash
  curl -fsSL https://onexi.tech/zeroh/install-antigravity.sh | sh
  ```
* **Direct Plugin Bundle Download:** [`onexi-zeroh-mcp-antigravity-plugin.zip`](https://onexi.tech/zeroh/onexi-zeroh-mcp-antigravity-plugin.zip) (extract into `~/.gemini/config/plugins/`).

### 2. Claude (Claude Code CLI, Claude Desktop & Claude Web Connectors)
* **Claude Code CLI (Zero Python/uv install required):**
  ```bash
  claude mcp add --transport http zeroh-mcp https://onexi.tech/mcp
  ```
  *(With Paid Cloud Key: `claude mcp add --transport http zeroh-mcp https://onexi.tech/mcp --header "X-OneXI-API-Key: YOUR_KEY"`)*
* **Claude Web / Desktop Custom Connector URL:** `https://onexi.tech/mcp`
* **Claude Desktop Local Offline (`claude_desktop_config.json`):**
  ```json
  {
    "mcpServers": {
      "zeroh-mcp": {
        "command": "uvx",
        "args": ["--from", "git+https://github.com/khurramcr7/zeroH-MCP.git", "zeroh-mcp"],
        "env": { "ONEXI_API_URL": "https://onexi.tech/api", "ONEXI_API_KEY": "" }
      }
    }
  }
  ```

### 3. ChatGPT (Custom GPT Actions, ChatGPT Connectors & OpenAI Responses API)
* **ChatGPT Custom GPT Actions (1-Click Schema Import):**
  1. Open **Explore GPTs → Create → Configure → Actions → Create new action**.
  2. Click **Import from URL** and paste:
     ```text
     https://onexi.tech/zeroh/openapi.json
     ```
  3. *(Optional Pro Cloud)* Set **Authentication → API Key → Custom Header `X-OneXI-API-Key`** with your Polar license key from [`onexi.tech/zeroh`](https://onexi.tech/zeroh#pricing).
* **ChatGPT Developer Mode / Remote MCP Connector URL:** `https://onexi.tech/mcp`
* **OpenAI Responses API (`mcp` tool):**
  ```python
  from openai import OpenAI
  client = OpenAI()
  resp = client.responses.create(
      model="gpt-5",
      tools=[{
          "type": "mcp",
          "server_label": "zeroh",
          "server_url": "https://onexi.tech/mcp",
          "require_approval": "never",
      }],
      input="Verify with zeroH whether 1,250 * 14 = 17,550 and return the SHA-256 receipt."
  )
  ```

### 4. Cursor & VS Code / GitHub Copilot & Windsurf
* **Cursor 1-Click Deep Link:** `cursor://anysphere.cursor-mcp/install?name=zeroh-mcp&config=eyJ1cmwiOiJodHRwczovL29uZXhpLnRlY2gvbWNwIn0%3D` (or click **Add to Cursor** on [`https://onexi.tech/zeroh`](https://onexi.tech/zeroh))
* **Cursor `.cursor/mcp.json` (Zero-Install Remote HTTP):**
  ```json
  {
    "mcpServers": {
      "zeroh-mcp": {
        "url": "https://onexi.tech/mcp",
        "headers": { "X-OneXI-API-Key": "" }
      }
    }
  }
  ```
* **VS Code / Copilot 1-Click Deep Link:** `vscode:mcp/install?%7B%22name%22%3A%22zeroh-mcp%22%2C%22type%22%3A%22http%22%2C%22url%22%3A%22https%3A//onexi.tech/mcp%22%7D`

---

## Free vs. Pro Cloud Plans (Instant Polar.sh / Stripe License Key Delivery)

| Tier | Price | What Runs Immediately | Get Access |
| :--- | :--- | :--- | :--- |
| **Free Open-Boundary (Local & Remote `/mcp`)** | **`$0` Forever** | Exact rational math (`compute`, `validate_claim`), algebraic root verification (`solve_equation`), SHA-256 step ledger (`verify_step`, `session_report`), BFT quorum (`epistemic_consensus`), local 8-Gate Python AST security audit, local OpenQASM gate estimation, Uthmānī *Tashkīl* check & exact *Zakāh*/*Farāʾiḍ* audit. | Connect `https://onexi.tech/mcp` or run via `uvx` |
| **3-Skill Standalone Guardrail Bundle** | **`$29`** (`$19` w/ `LAUNCH19`) | Downloadable pure-Python stdlib `SKILL.md` pack (zeroH + 8-Gate AST + JSON Contract Guardrail). | [**Buy Pack (`$29` / `$19`)**](https://buy.polar.sh/polar_cl_FYXoYZ5Pd2dqeJjKu9e56xcC1Smxm3C27VOIv10qTdL) |
| **ONE XI Cloud — Pro Pass** (`FAST_49_PASS`) | **`$49 / 30d`** | Full remote cloud execution for **8-Gate HPC Code Sandbox**, **Aalim AI & Wārith 7-Gate Translation QA**, `600 req/min` Remote MCP concurrency & **Developer Cloud API** (`ONEXI_API_KEY`). | [**Activate Pro Pass (`$49`)**](https://buy.polar.sh/polar_cl_yiaY2QaaJrj4WuWm1bpQWOIPNDogghaLT2A0o0JczDW) |
| **24h Agent Audit & Quantum Compute Pack** (`FAST_99_AUDIT`) | **`$99`** | Done-for-you AI agent hallucination audit + **ONE XI™ Quantum Circuit Compression** (`5.4126x` `invsqrt` T-gate reduction; `-99.49%` 2048-bit Toffoli depth reduction). | [**Book Audit / Pack (`$99`)**](https://buy.polar.sh/polar_cl_Gz9p54IMeHEHkhJIbopPTKCX6LtlT3CI9isWR4PruOa) |
| **ONE XI Cloud — Team 5-Seat** (`LAB_199_PACK`) | **`$199 / 30d`** | 5-seat engineering team & AI agency license across **HPC Cloud Sandbox**, **Quantum Compiler**, CI/CD batch webhooks & **KutubLink / Wārith APIs**. | [**Activate Team Plan (`$199`)**](https://buy.polar.sh/polar_cl_2rGWKtRrTpFyrMjKTRwRSv9Cb8F4FZmvW322i16kIwX) |
| **Unlimited Dept / Enterprise VPC** (`BOOK_499_WAQF` / `CHIRAL_PRO_4950`) | **`$499/mo` – `$4,950/yr`** | 25-seat department concurrency or annual enterprise full-stack SDK & air-gapped VPC license. | [**View Enterprise Tiers**](https://onexi.tech/zeroh#pricing) |

---

## All 15 Deterministic MCP Tools

| Tool Name | Category | Description |
| :--- | :--- | :--- |
| `validate_claim` | **zeroH Guardrail (Free)** | Intercepts factual, mathematical, or scientific claims (`VERIFIED_COMPUTED_PASS` vs `REJECTED_HALLUCINATION`). |
| `compute` | **zeroH Guardrail (Free)** | Exact rational fraction (`numerator/denominator`) and decimal evaluation with zero floating-point drift. |
| `solve_equation` | **zeroH Guardrail (Free)** | Solves algebraic equations and verifies every candidate root by exact substitution. |
| `verify_step` | **zeroH Guardrail (Free)** | Logs each mathematical or logical step into a tamper-evident SHA-256 session hash chain. |
| `session_report` | **zeroH Guardrail (Free)** | Issues a `FULLY_PROVEN` cryptographic seal only when every active step in the chain is verified. |
| `epistemic_consensus` | **zeroH BFT Quorum (Free)** | Evaluates multi-agent proposals across a 4-tier epistemic lattice (`QATI`, `ZANNI_GHALIB`, `SHAKK`, `WAHM`). |
| `zk_verify_receipt` | **zeroH Enclave** | Generates a SHA-256 commitment receipt over a verified claim. |
| `intercept_token` | **zeroH Enclave** | Queries the remote Sovereign Enclave ledger for canonical root/token metadata. |
| `enclave_status` | **zeroH Enclave (Free)** | Reports server health, active tier, and `SOVEREIGN_VAULTED_SAFE` IP boundary status. |
| `onexi_subscription_gate` | **Paid Subscription Gate** | Verifies `ONEXI_API_KEY`, displays active tier, and generates 1-click Polar upgrade links. |
| `onexi_quantum_compiler` | **ONE XI Quantum Suite** | Local OpenQASM gate estimation + paid cloud fault-tolerant compilation (`5.4126x` `invsqrt` T-gate reduction; `-99.49%` 2048-bit Toffoli depth reduction; Merkle Root `e8c2800b...`). |
| `onexi_hpc_code_sandbox` | **ONE XI Cloud Sandbox** | Local 8-Gate Python AST audit + paid cloud HPC sandbox execution (`$49/mo` / `$199/mo`). |
| `onexi_kutublink_turath` | **KutubLink & Aalim Books** | Local Uthmānī *Tashkīl* & Abjad audit + paid cloud concordance across `578` vocalized classical works (`121.8M` words), `8,598` Shamela books & `14,107` OpenITI texts. |
| `onexi_aalim_scholar` | **Aalim AI & Wārith.io** | Local exact rational *Zakāh* ($2.5\%$) and *Farāʾiḍ* inheritance check + paid 7-Gate Translation QA Cloud. |
| `onexi_payment_gateway` | **Multi-Rail Checkout** | Generates instant Polar.sh + Stripe 3D-Secure checkouts, Payoneer B2B invoices, Meezan Corporate IBAN instructions, Pakistan Book COD (`Rs. 4,400`), and Web3 USDT/USDC coordinates. |

---

## Security & Zero-Leakage Audit

```bash
python scripts/security_audit_no_leaks.py
pytest -v
```

See [`SECURITY_AND_IP_BOUNDARY.md`](./SECURITY_AND_IP_BOUNDARY.md) for the Dual-Tier Split-Enclave specification.
