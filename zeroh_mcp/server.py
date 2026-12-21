# -*- coding: utf-8 -*-
"""
zeroH MCP Server — Universal Multi-Host Model Context Protocol & OpenAPI Server
===============================================================================
Supports:
  - Google Antigravity IDE (Stdio Plugin & Streamable HTTP)
  - Anthropic Claude (Claude Desktop, Claude Code CLI & Remote HTTPS Connectors)
  - OpenAI ChatGPT (Remote MCP Connectors, OpenAI Responses API & Custom GPT OpenAPI 3.1 Actions)
  - Cursor, VS Code / GitHub Copilot, Windsurf, Cline, Zed & Python SDK

Run via Stdio (default for local IDE plugins):
    python -m zeroh_mcp.server
    zeroh-mcp

Run via Multi-Transport HTTP (Streamable HTTP /mcp + SSE /mcp/sse + OpenAPI /zeroh/openapi.json):
    python -m zeroh_mcp.server --http --host 127.0.0.1 --port 8098
"""

from __future__ import annotations

import json
import queue
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from .enclave_bridge import SovereignEnclaveBridge
from .payment_gateway import handle_onexi_payment_gateway, load_checkout_html
from .subscriptions import (
    handle_onexi_aalim_scholar,
    handle_onexi_hpc_code_sandbox,
    handle_onexi_kutublink_turath,
    handle_onexi_quantum_compiler,
    handle_onexi_subscription_gate,
)

if sys.platform == "win32":
    try:
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

SERVER_NAME = "zeroh-mcp"
SERVER_VERSION = "1.2.0"
PROTOCOL_VERSION = "2024-11-05"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
PUBLIC_BASE_URL = "https://onexi.tech"

_BRIDGE = SovereignEnclaveBridge()


def _schema(properties: Dict[str, Any], required: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(required or []),
    }


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "validate_claim",
        "description": (
            "Intercept and validate a factual, mathematical, or scientific claim before presenting it. "
            "Returns Coherence Index (0.0-1.0), Confidence Score (0%-100%), and Deterministic Status "
            "(VERIFIED_COMPUTED_PASS, REJECTED_HALLUCINATION, BOUNDARY_BREACH, or NEEDS_REVIEW)."
        ),
        "inputSchema": _schema(
            {
                "claim": {
                    "type": "string",
                    "description": "The text proposition, calculation, or claim to validate.",
                },
                "context": {
                    "type": "string",
                    "description": "Validation domain or context (default: 'general_domain').",
                },
            },
            required=["claim"],
        ),
    },
    {
        "name": "verify_step",
        "description": (
            "Submit a single reasoning or mathematical step to the tamper-evident SHA-256 session ledger "
            "before stating it. Supported step kinds: 'compute' {expr, value}, 'solve' {equation, claimed: {x: val}}, "
            "'reasoning' {text}, 'interpretation' {text}."
        ),
        "inputSchema": _schema(
            {
                "session": {
                    "type": "string",
                    "description": "Session identifier for the multi-step reasoning chain.",
                },
                "step": {
                    "type": "object",
                    "description": "Step object containing 'kind' and kind-specific parameters.",
                },
            },
            required=["session", "step"],
        ),
    },
    {
        "name": "session_report",
        "description": (
            "Seal and audit all steps submitted in a reasoning session. Returns FULLY_PROVEN only if "
            "every active step was deterministically proven, along with the SHA-256 Merkle head hash."
        ),
        "inputSchema": _schema(
            {
                "session": {
                    "type": "string",
                    "description": "Session identifier to seal and report.",
                }
            },
            required=["session"],
        ),
    },
    {
        "name": "compute",
        "description": (
            "Compute the exact rational fraction and decimal value of a numeric expression using "
            "zero-drift AST rational arithmetic."
        ),
        "inputSchema": _schema(
            {
                "expr": {
                    "type": "string",
                    "description": "Mathematical expression to evaluate (e.g., '(144 / 12) + 7').",
                }
            },
            required=["expr"],
        ),
    },
    {
        "name": "solve_equation",
        "description": (
            "Solve an algebraic equation and verify every solution by exact substitution."
        ),
        "inputSchema": _schema(
            {
                "equation": {
                    "type": "string",
                    "description": "Algebraic equation (e.g., 'x**2 - 5*x + 6 = 0').",
                },
                "unknown": {
                    "type": "string",
                    "description": "Variable symbol to solve for (default: 'x').",
                },
                "claimed": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional list of claimed solutions to check by substitution.",
                },
            },
            required=["equation"],
        ),
    },
    {
        "name": "intercept_token",
        "description": (
            "Query the Sovereign Enclave canonical ledger for a token or root reference. "
            "Requires an authenticated Sovereign Enclave connection (ZEROH_API_URL)."
        ),
        "inputSchema": _schema(
            {
                "token": {
                    "type": "string",
                    "description": "Token or reference identifier to look up in the Sovereign Enclave.",
                }
            },
            required=["token"],
        ),
    },
    {
        "name": "zk_verify_receipt",
        "description": (
            "Generate a cryptographic commitment receipt over a verified claim (or request an R1CS proof "
            "from a connected Sovereign Enclave)."
        ),
        "inputSchema": _schema(
            {
                "claim": {
                    "type": "string",
                    "description": "Claim text to bind into a cryptographic verification receipt.",
                },
                "authority": {
                    "type": "string",
                    "description": "Verification authority label (default: 'zeroH_Public_Verifier').",
                },
            },
            required=["claim"],
        ),
    },
    {
        "name": "epistemic_consensus",
        "description": (
            "Byzantine Fault Tolerant (BFT) Multi-Agent Epistemic Consensus Gate. Evaluates agent proposals "
            "across the 4-tier epistemic lattice (QATI, ZANNI_GHALIB, SHAKK, WAHM) with automatic hallucination veto."
        ),
        "inputSchema": _schema(
            {
                "agent_id": {
                    "type": "string",
                    "description": "Identifier of the proposing agent.",
                },
                "proposal": {
                    "type": "string",
                    "description": "Proposed statement or calculation to evaluate.",
                },
                "confidence": {
                    "type": "number",
                    "description": "Reported confidence score in [0.0, 1.0].",
                },
                "contradiction": {
                    "type": "number",
                    "description": "Measured contradiction evidence in [0.0, 1.0].",
                },
            },
            required=["proposal"],
        ),
    },
    {
        "name": "enclave_status",
        "description": (
            "Check the health, execution tier, and IP protection status of the zeroH MCP server and "
            "Sovereign Enclave bridge."
        ),
        "inputSchema": _schema({}),
    },
    {
        "name": "onexi_payment_gateway",
        "description": (
            "ONE XI Technologies by Aalimbooks International — Sovereign Multi-Rail Payment Gateway & Unified Checkout MCP: "
            "Manages all 16 Polar.sh + Stripe 3D-Secure global checkout links ($15 to $120,000 USD), "
            "Payoneer Global Treasury, Meezan Bank Corporate IBAN (PK40MEZN0008310104515858), "
            "Web3 USDT/USDC Treasury, and renders the unified Inter Tight Starfield ONE XI Checkout HTML."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "gateway_status",
                        "list_checkout_catalog",
                        "create_checkout_session",
                        "render_checkout_html",
                    ],
                },
                "tier_id": {"type": "string"},
                "product_id": {"type": "string"},
                "amount_usd": {"type": "number"},
                "customer_email": {"type": "string"},
                "public_mcp_only": {"type": "boolean"},
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_subscription_gate",
        "description": (
            "ONE XI™ Paid Subscription, License Key & Entitlement Manager MCP (onexi.tech): "
            "Verifies ONE XI & Polar.sh subscription keys (ONEXI_API_KEY / ONEXI_LICENSE_KEY), lists public "
            "paid subscription MCP plans ($15 to $25,000 USD; Bio tiers kept in payment gateway only), "
            "and generates 1-click Polar.sh/Stripe, Payoneer, Meezan IBAN, and Web3 USDT checkout sessions."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "subscription_status",
                        "list_public_subscription_plans",
                        "verify_license_key",
                        "upgrade_subscription",
                    ],
                },
                "license_key": {"type": "string"},
                "tier_id": {"type": "string"},
                "customer_email": {"type": "string"},
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_quantum_compiler",
        "description": (
            "ONE XI™ Quantum Suite — Fault-Tolerant Quantum Circuit Compilation & Resource Estimator Paid MCP (onexi.tech): "
            "100% Black-Box protected (Merkle Root e8c2800b1f74c93cbc2546293f76caa550867559e5f46992843da9fce6c66ea2: "
            "5.4126x T-gate reduction on invsqrt, -91.34% 64-bit adder Toffoli depth, -99.49% 2048-bit adder Toffoli depth, "
            "-60.17% QROM Toffoli reduction). Provides OpenQASM resource estimation and paid cloud compilation."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "benchmark_telemetry",
                        "estimate_resources",
                        "compile_circuit",
                    ],
                },
                "qasm": {"type": "string"},
                "target": {"type": "string"},
                "license_key": {"type": "string"},
                "customer_email": {"type": "string"},
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_hpc_code_sandbox",
        "description": (
            "ONE XI™ 8-Gate Executable Code & HPC Verification Cloud Paid MCP (onexi.tech): "
            "Performs 8-Gate deterministic Python AST complexity, security, and SHA-256 code-seal auditing "
            "and routes authenticated paid subscription workloads ($49/mo Pro, $199/mo Team, $499/mo Unlimited) "
            "to the ONE XI Cloud Sandbox."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "audit_code_8gate",
                        "cloud_hpc_execute",
                    ],
                },
                "code": {"type": "string"},
                "task": {"type": "string"},
                "license_key": {"type": "string"},
                "customer_email": {"type": "string"},
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_kutublink_turath",
        "description": (
            "KutubLink™ & Aalim Books Classical Corpus & Heritage Concordance Paid MCP (kutublink.com | islamicheritagepress.com/aalimbooks): "
            "Audits Uthmani Tashkil vocalization fidelity and classical Hisab al-Jummal (Abjad) values, and connects "
            "paid subscribers ($15, $29, $150, $499, $1,500/yr) to the 578-work (121,843,480-word) vocalized Arabic corpus cloud."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "corpus_overview",
                        "audit_tashkil_and_abjad",
                        "corpus_cloud_search",
                    ],
                },
                "text": {"type": "string"},
                "query": {"type": "string"},
                "corpus": {"type": "string"},
                "license_key": {"type": "string"},
                "customer_email": {"type": "string"},
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_aalim_scholar",
        "description": (
            "ONE XI™ Aalim AI & Warith.io Scholarly Verification Paid MCP (warith.io | onexi.tech): "
            "Computes exact rational Zakah obligations (1/40 = 2.5%), verifies exact rational Fara'id inheritance "
            "share distributions, and routes paid subscription queries ($49/mo, $199/mo, $499/mo) to the 7-Gate TQA & Scholarly Cloud."
        ),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "calculate_zakah_exact",
                        "verify_faraid_shares",
                        "scholar_cloud_ifta_tqa",
                    ],
                },
                "net_zakatable_wealth": {
                    "type": "number",
                    "description": "Total net Zakatable wealth above Nisab.",
                },
                "nisab_threshold": {
                    "type": "number",
                    "description": "Nisab threshold in the same currency.",
                },
                "shares": {"type": "object"},
                "query": {"type": "string"},
                "madhhab_scope": {"type": "string"},
                "license_key": {"type": "string"},
                "customer_email": {"type": "string"},
            },
            required=["action"],
        ),
    },
]

PROMPTS: List[Dict[str, Any]] = [
    {
        "name": "zeroh-verify-claim",
        "description": "Verify a mathematical, financial, or scientific claim with zeroH and return a SHA-256 receipt.",
        "arguments": [
            {"name": "claim", "description": "Claim or calculation to verify.", "required": True}
        ],
    },
    {
        "name": "zeroh-8gate-code-audit",
        "description": "Run an 8-Gate deterministic Python AST security and complexity audit.",
        "arguments": [
            {"name": "code", "description": "Python source code to audit.", "required": True}
        ],
    },
    {
        "name": "zeroh-upgrade-pro",
        "description": "Inspect ONE XI Cloud Pro Pass ($49/mo) and Team ($199/mo) subscription tiers and checkout links.",
        "arguments": [],
    },
]

HANDLERS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "validate_claim": lambda a: _BRIDGE.validate_claim(
        claim=str(a.get("claim", "")),
        context=str(a.get("context", "general_domain")),
    ),
    "verify_step": lambda a: _BRIDGE.verify_step(
        session=str(a.get("session", "default")),
        step=dict(a.get("step") or {}),
    ),
    "session_report": lambda a: _BRIDGE.session_report(
        session=str(a.get("session", "default")),
    ),
    "compute": lambda a: _BRIDGE.compute(
        expr=str(a.get("expr", "")),
    ),
    "solve_equation": lambda a: _BRIDGE.solve_equation(
        equation=str(a.get("equation", "")),
        unknown=str(a.get("unknown", "x")),
        claimed=a.get("claimed"),
    ),
    "intercept_token": lambda a: _BRIDGE.intercept_token(
        token=str(a.get("token", "")),
    ),
    "zk_verify_receipt": lambda a: _BRIDGE.zk_verify_receipt(
        claim=str(a.get("claim", "")),
        authority=str(a.get("authority", "zeroH_Public_Verifier")),
    ),
    "epistemic_consensus": lambda a: _BRIDGE.epistemic_consensus(
        agent_id=str(a.get("agent_id", "agent_worker")),
        proposal=str(a.get("proposal", "")),
        confidence=float(a.get("confidence", 1.0)),
        contradiction=float(a.get("contradiction", 0.0)),
    ),
    "enclave_status": lambda _a: _BRIDGE.enclave_status(),
    "onexi_payment_gateway": lambda a: handle_onexi_payment_gateway(a),
    "onexi_subscription_gate": lambda a: handle_onexi_subscription_gate(a),
    "onexi_quantum_compiler": lambda a: handle_onexi_quantum_compiler(a),
    "onexi_hpc_code_sandbox": lambda a: handle_onexi_hpc_code_sandbox(a),
    "onexi_kutublink_turath": lambda a: handle_onexi_kutublink_turath(a),
    "onexi_aalim_scholar": lambda a: handle_onexi_aalim_scholar(a),
}

OPENAPI_TOOL_NAMES = (
    "validate_claim",
    "compute",
    "solve_equation",
    "verify_step",
    "session_report",
    "epistemic_consensus",
    "onexi_hpc_code_sandbox",
    "onexi_quantum_compiler",
    "onexi_kutublink_turath",
    "onexi_subscription_gate",
)


def build_openapi_spec(base_url: str = PUBLIC_BASE_URL) -> Dict[str, Any]:
    """Builds a ChatGPT Custom GPT Actions-compatible OpenAPI 3.1.0 schema."""
    tool_map = {t["name"]: t for t in TOOLS}
    paths: Dict[str, Any] = {}
    for name in OPENAPI_TOOL_NAMES:
        tool = tool_map[name]
        op_id = "".join(part.capitalize() if idx else part for idx, part in enumerate(name.split("_")))
        paths[f"/api/zeroh/{name}"] = {
            "post": {
                "operationId": op_id,
                "summary": tool["description"][:118],
                "description": tool["description"],
                "x-openai-isConsequential": False,
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": tool["inputSchema"],
                        }
                    },
                },
                "responses": {
                    "200": {
                        "description": "Deterministic zeroH verification receipt or ONE XI Cloud response.",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "additionalProperties": True,
                                }
                            }
                        },
                    }
                },
            }
        }
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "zeroH by ONE XI — Deterministic AI Hallucination Guardrail & Cloud API",
            "version": SERVER_VERSION,
            "description": (
                "Intercept LLM arithmetic drift, unverified claims, and insecure Python ASTs with "
                "exact rational verification and SHA-256 tamper-evident step receipts. "
                "Optional X-OneXI-API-Key header unlocks ONE XI Pro Cloud ($49/mo at https://onexi.tech/zeroh)."
            ),
            "contact": {
                "name": "ONE XI Technologies Commercial Desk",
                "url": f"{base_url}/zeroh",
                "email": "sales@onexi.tech",
            },
        },
        "servers": [{"url": base_url.rstrip("/")}],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "ApiKeyAuth": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-OneXI-API-Key",
                    "description": "Optional Polar / ONE XI Cloud license key (get one at https://onexi.tech/zeroh).",
                },
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "description": "Optional Bearer ONEXI_API_KEY token.",
                },
            }
        },
    }


def build_discovery_manifest(base_url: str = PUBLIC_BASE_URL) -> Dict[str, Any]:
    """Returns machine-readable MCP & multi-host installation metadata."""
    base = base_url.rstrip("/")
    return {
        "name": "io.github.khurramcr7/zeroh-mcp",
        "server_name": SERVER_NAME,
        "version": SERVER_VERSION,
        "title": "ONE XI & zeroH Deterministic AI Guardrail MCP",
        "description": (
            "15-tool deterministic AI hallucination guardrail, exact math/step ledger, "
            "8-Gate Python AST auditor, fault-tolerant quantum circuit compiler & 121.8M-word classical corpus."
        ),
        "homepage": f"{base}/zeroh",
        "repository": "https://github.com/khurramcr7/zeroH-MCP",
        "transports": {
            "streamable_http": f"{base}/mcp",
            "sse": f"{base}/mcp/sse",
            "chatgpt_openapi_actions": f"{base}/zeroh/openapi.json",
            "stdio_uvx": "uvx --from git+https://github.com/khurramcr7/zeroH-MCP.git zeroh-mcp",
        },
        "installers": {
            "antigravity_plugin_zip": f"{base}/zeroh/onexi-zeroh-mcp-antigravity-plugin.zip",
            "antigravity_windows_ps1": f"irm {base}/zeroh/install-antigravity.ps1 | iex",
            "antigravity_unix_sh": f"curl -fsSL {base}/zeroh/install-antigravity.sh | sh",
            "claude_code_cli": f"claude mcp add --transport http zeroh-mcp {base}/mcp",
            "chatgpt_custom_gpt_schema": f"{base}/zeroh/openapi.json",
        },
        "pricing_url": f"{base}/zeroh#pricing",
        "tools_count": len(TOOLS),
    }


def _wrap_text_content(payload: Any) -> Dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            }
        ]
    }


def handle_mcp_request(
    req: Dict[str, Any],
    default_api_key: str = "",
) -> Optional[Dict[str, Any]]:
    """Processes a single JSON-RPC 2.0 MCP request."""
    method = req.get("method")
    msg_id = req.get("id")

    if method in ("notifications/initialized", "notifications/cancelled") or msg_id is None:
        return None

    if method == "initialize":
        params = req.get("params") or {}
        requested_proto = str(params.get("protocolVersion") or "")
        negotiated_proto = requested_proto if requested_proto in SUPPORTED_PROTOCOLS else PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": negotiated_proto,
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
                "capabilities": {
                    "tools": {"listChanged": False},
                    "prompts": {"listChanged": False},
                    "resources": {"listChanged": False},
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"tools": TOOLS},
        }

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"resources": []},
        }

    if method == "resources/templates/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"resourceTemplates": []},
        }

    if method == "prompts/list":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"prompts": PROMPTS},
        }

    if method == "prompts/get":
        params = req.get("params") or {}
        pname = str(params.get("name") or "")
        pargs = dict(params.get("arguments") or {})
        if pname == "zeroh-verify-claim":
            text = f"Call validate_claim on this proposition and present the deterministic SHA-256 verdict: {pargs.get('claim', '')}"
        elif pname == "zeroh-8gate-code-audit":
            text = f"Call onexi_hpc_code_sandbox with action='audit_code_8gate' on this Python snippet:\n{pargs.get('code', '')}"
        else:
            text = "Call onexi_subscription_gate with action='list_public_subscription_plans' and show the Polar/Stripe upgrade links."
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "description": pname or "zeroH prompt",
                "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
            },
        }

    if method == "tools/call":
        params = req.get("params") or {}
        tool_name = params.get("name")
        arguments = dict(params.get("arguments") or {})
        if default_api_key and not arguments.get("license_key") and not arguments.get("api_key"):
            arguments["license_key"] = default_api_key
        if tool_name not in HANDLERS:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {
                    "code": -32602,
                    "message": f"Unknown tool: '{tool_name}'",
                },
            }
        try:
            res = HANDLERS[tool_name](arguments)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": _wrap_text_content(res),
            }
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {
            "code": -32601,
            "message": f"Method not found: '{method}'",
        },
    }


def serve_stdio() -> None:
    """Runs the MCP JSON-RPC 2.0 loop over standard input/output."""
    for line in sys.stdin:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            req = json.loads(stripped)
            resp = handle_mcp_request(req)
        except json.JSONDecodeError as exc:
            resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def serve_http(host: str = "127.0.0.1", port: int = 8090) -> None:
    """Runs a multi-transport HTTP server (Streamable HTTP /mcp, SSE /mcp/sse, OpenAPI 3.1 /zeroh/openapi.json)."""
    sse_sessions: Dict[str, "queue.Queue[Optional[str]]"] = {}
    sse_lock = threading.Lock()
    rate_buckets: Dict[str, List[float]] = {}
    rate_lock = threading.Lock()

    def _check_rate_limit(client_ip: str, has_key: bool) -> bool:
        now = time.time()
        limit = 600 if has_key else 90
        with rate_lock:
            hits = [t for t in rate_buckets.get(client_ip, []) if now - t < 60.0]
            if len(hits) >= limit:
                rate_buckets[client_ip] = hits
                return False
            hits.append(now)
            rate_buckets[client_ip] = hits
            if len(rate_buckets) > 4096:
                stale = [k for k, v in rate_buckets.items() if not v or now - v[-1] > 120.0]
                for k in stale:
                    rate_buckets.pop(k, None)
            return True

    class MCPHTTPHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _client_ip(self) -> str:
            xff = self.headers.get("X-Forwarded-For", "")
            if xff:
                return xff.split(",")[0].strip()
            return self.client_address[0] if self.client_address else "unknown"

        def _extract_api_key(self, query_params: Dict[str, List[str]]) -> str:
            key = (self.headers.get("X-OneXI-API-Key") or "").strip()
            if not key:
                auth = (self.headers.get("Authorization") or "").strip()
                if auth.lower().startswith("bearer "):
                    key = auth[7:].strip()
            if not key and "api_key" in query_params and query_params["api_key"]:
                key = query_params["api_key"][0].strip()
            return key

        def _send_cors_headers(self, session_id: str = "") -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, Authorization, X-OneXI-API-Key, Mcp-Session-Id, Last-Event-ID, Accept",
            )
            self.send_header("Access-Control-Expose-Headers", "Mcp-Session-Id")
            if session_id:
                self.send_header("Mcp-Session-Id", session_id)

        def _send_json(self, code: int, payload: Any, session_id: str = "") -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._send_cors_headers(session_id=session_id)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_DELETE(self) -> None:
            sid = (self.headers.get("Mcp-Session-Id") or "").strip()
            if sid:
                with sse_lock:
                    q = sse_sessions.pop(sid, None)
                if q:
                    q.put(None)
            self.send_response(204)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _handle_sse_stream(self, query_params: Dict[str, List[str]]) -> None:
            sid = uuid.uuid4().hex
            msg_queue: "queue.Queue[Optional[str]]" = queue.Queue()
            with sse_lock:
                sse_sessions[sid] = msg_queue

            api_key = self._extract_api_key(query_params)
            endpoint_path = f"/mcp/messages?session_id={sid}"
            if api_key:
                endpoint_path += f"&api_key={urllib.parse.quote(api_key)}"

            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self._send_cors_headers(session_id=sid)
            self.end_headers()

            try:
                init_frame = f"event: endpoint\ndata: {endpoint_path}\n\n".encode("utf-8")
                self.wfile.write(init_frame)
                self.wfile.flush()
                while True:
                    try:
                        msg = msg_queue.get(timeout=15.0)
                        if msg is None:
                            break
                        frame = f"event: message\ndata: {msg}\n\n".encode("utf-8")
                        self.wfile.write(frame)
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with sse_lock:
                    sse_sessions.pop(sid, None)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            clean_path = parsed.path.rstrip("/") or "/"
            query_params = parse_qs(parsed.query)
            accept = (self.headers.get("Accept") or "").lower()

            if clean_path in ("/mcp/sse", "/sse") or (clean_path == "/mcp" and "text/event-stream" in accept):
                self._handle_sse_stream(query_params)
                return

            if clean_path in ("/checkout", "/pricing", "/book-checkout", "/checkout/payoneer", "/checkout/mizan", "/checkout/portal"):
                html = load_checkout_html().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store, must-revalidate")
                self._send_cors_headers()
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            if clean_path in ("/zeroh/openapi.json", "/openapi.json", "/api/zeroh/openapi.json"):
                self._send_json(200, build_openapi_spec(PUBLIC_BASE_URL))
                return

            if clean_path in ("/.well-known/mcp.json", "/mcp/info", "/mcp"):
                self._send_json(200, build_discovery_manifest(PUBLIC_BASE_URL))
                return

            if clean_path in ("/", "/health", "/api/zeroh/health"):
                status = _BRIDGE.enclave_status()
                status["remote_mcp_endpoint"] = f"{PUBLIC_BASE_URL}/mcp"
                status["chatgpt_openapi_url"] = f"{PUBLIC_BASE_URL}/zeroh/openapi.json"
                status["server_version"] = SERVER_VERSION
                self._send_json(200, status)
                return

            self._send_json(404, {"error": "Not found", "mcp_endpoint": f"{PUBLIC_BASE_URL}/mcp"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            clean_path = parsed.path.rstrip("/") or "/"
            query_params = parse_qs(parsed.query)
            api_key = self._extract_api_key(query_params)

            if not _check_rate_limit(self._client_ip(), bool(api_key)):
                self._send_json(
                    429,
                    {
                        "error": "Free tier rate limit exceeded (90 requests/min). Add an ONEXI_API_KEY ($49/mo Pro Pass at https://onexi.tech/zeroh) for 600 req/min cloud concurrency.",
                        "upgrade_url": f"{PUBLIC_BASE_URL}/checkout?site=zeroh&tier=49",
                    },
                )
                return

            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > 2 * 1024 * 1024:
                self._send_json(413, {"error": "Payload too large"})
                return
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

            # 1. Direct REST / ChatGPT Custom GPT Action call: POST /api/zeroh/<tool_name>
            if clean_path.startswith("/api/zeroh/"):
                tool_name = clean_path[len("/api/zeroh/"):].strip("/")
                if tool_name not in HANDLERS:
                    self._send_json(404, {"error": f"Unknown zeroH action '{tool_name}'"})
                    return
                try:
                    arguments = json.loads(raw) if raw.strip() else {}
                    if not isinstance(arguments, dict):
                        arguments = {}
                    if api_key and not arguments.get("license_key") and not arguments.get("api_key"):
                        arguments["license_key"] = api_key
                    res = HANDLERS[tool_name](arguments)
                    self._send_json(200, res)
                except Exception as exc:
                    self._send_json(400, {"error": f"{type(exc).__name__}: {exc}"})
                return

            # 2. Legacy SSE message endpoint: POST /mcp/messages?session_id=...
            if clean_path in ("/mcp/messages", "/messages"):
                sid = (query_params.get("session_id") or [""])[0].strip()
                with sse_lock:
                    q = sse_sessions.get(sid)
                if q is None:
                    self._send_json(404, {"error": "Unknown or expired SSE session_id"})
                    return
                try:
                    payload = json.loads(raw)
                    if isinstance(payload, list):
                        for item in payload:
                            resp = handle_mcp_request(item, default_api_key=api_key)
                            if resp is not None:
                                q.put(json.dumps(resp, ensure_ascii=False, default=str))
                    else:
                        resp = handle_mcp_request(payload, default_api_key=api_key)
                        if resp is not None:
                            q.put(json.dumps(resp, ensure_ascii=False, default=str))
                except Exception as exc:
                    err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
                    q.put(json.dumps(err))
                self.send_response(202)
                self._send_cors_headers(session_id=sid)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            # 3. Streamable HTTP MCP JSON-RPC 2.0: POST /mcp or POST /
            if clean_path in ("/mcp", "/"):
                sid = (self.headers.get("Mcp-Session-Id") or "").strip() or uuid.uuid4().hex
                try:
                    payload = json.loads(raw)
                    if isinstance(payload, list):
                        responses = [
                            r for item in payload
                            if (r := handle_mcp_request(item, default_api_key=api_key)) is not None
                        ]
                        if not responses:
                            self.send_response(202)
                            self._send_cors_headers(session_id=sid)
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                        self._send_json(200, responses, session_id=sid)
                        return
                    resp = handle_mcp_request(payload, default_api_key=api_key)
                    if resp is None:
                        self.send_response(202)
                        self._send_cors_headers(session_id=sid)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    self._send_json(200, resp, session_id=sid)
                except Exception as exc:
                    self._send_json(
                        400,
                        {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}},
                        session_id=sid,
                    )
                return

            self._send_json(404, {"error": f"Unknown endpoint '{clean_path}'"})

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer((host, port), MCPHTTPHandler)
    print(f"zeroH MCP v{SERVER_VERSION} Multi-Transport Server listening on http://{host}:{port}", file=sys.stderr)
    server.serve_forever()


def main() -> None:
    if "--http" in sys.argv:
        host = "127.0.0.1"
        port = 8090
        if "--host" in sys.argv:
            idx = sys.argv.index("--host")
            if idx + 1 < len(sys.argv):
                host = sys.argv[idx + 1]
        if "--port" in sys.argv:
            idx = sys.argv.index("--port")
            if idx + 1 < len(sys.argv):
                port = int(sys.argv[idx + 1])
        serve_http(host=host, port=port)
    else:
        serve_stdio()


if __name__ == "__main__":
    main()
