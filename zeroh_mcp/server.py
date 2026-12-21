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
SERVER_VERSION = "1.2.1"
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


def _annotations(
    title: str,
    *,
    read_only: bool = True,
    destructive: bool = False,
    idempotent: bool = True,
    open_world: bool = False,
) -> Dict[str, Any]:
    return {
        "title": title,
        "readOnlyHint": read_only,
        "destructiveHint": destructive,
        "idempotentHint": idempotent,
        "openWorldHint": open_world,
    }


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "validate_claim",
        "title": "Validate Mathematical or Factual Claim",
        "description": (
            "Verify a factual, mathematical, or scientific proposition using exact rational arithmetic. "
            "Returns Coherence Index (0.0-1.0), Confidence Score (0%-100%), and Deterministic Status "
            "(VERIFIED_COMPUTED_PASS, REJECTED_HALLUCINATION, BOUNDARY_BREACH, or NEEDS_REVIEW)."
        ),
        "annotations": _annotations("Validate Mathematical or Factual Claim", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "claim": {
                    "type": "string",
                    "description": "The text proposition, equation, or numerical claim to verify.",
                },
                "context": {
                    "type": "string",
                    "description": "Optional verification domain label (default: 'general_domain').",
                },
            },
            required=["claim"],
        ),
    },
    {
        "name": "verify_step",
        "title": "Append Reasoning Step to SHA-256 Ledger",
        "description": (
            "Record and verify a single mathematical or logical derivation step inside a SHA-256 hash-chained "
            "session ledger. Supported step kinds: 'compute' {expr, value}, 'solve' {equation, claimed}, "
            "'reasoning' {text}, and 'interpretation' {text}."
        ),
        "annotations": _annotations("Append Reasoning Step to SHA-256 Ledger", read_only=False, destructive=False, idempotent=False, open_world=False),
        "inputSchema": _schema(
            {
                "session": {
                    "type": "string",
                    "description": "Unique session identifier for the multi-step reasoning chain.",
                },
                "step": {
                    "type": "object",
                    "description": "Step payload containing 'kind' ('compute', 'solve', 'reasoning', or 'interpretation') and its fields.",
                },
            },
            required=["session", "step"],
        ),
    },
    {
        "name": "session_report",
        "title": "Seal and Audit Reasoning Session",
        "description": (
            "Audit all steps recorded in a reasoning session and return FULLY_PROVEN when every active step "
            "passed deterministic verification, together with the SHA-256 Merkle head digest."
        ),
        "annotations": _annotations("Seal and Audit Reasoning Session", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "session": {
                    "type": "string",
                    "description": "Session identifier whose step chain should be audited and sealed.",
                }
            },
            required=["session"],
        ),
    },
    {
        "name": "compute",
        "title": "Compute Exact Rational Arithmetic",
        "description": (
            "Evaluate a numeric expression using zero-drift AST rational fraction arithmetic and return both "
            "exact numerator/denominator fraction and decimal representations."
        ),
        "annotations": _annotations("Compute Exact Rational Arithmetic", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "expr": {
                    "type": "string",
                    "description": "Arithmetic expression to evaluate exactly (for example, '(144 / 12) + (1 / 3)').",
                }
            },
            required=["expr"],
        ),
    },
    {
        "name": "solve_equation",
        "title": "Solve and Verify Algebraic Equation",
        "description": (
            "Solve a linear or polynomial algebraic equation for an unknown variable and verify every candidate "
            "root by exact rational substitution."
        ),
        "annotations": _annotations("Solve and Verify Algebraic Equation", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "equation": {
                    "type": "string",
                    "description": "Algebraic equation to solve (for example, 'x**2 - 5*x + 6 = 0').",
                },
                "unknown": {
                    "type": "string",
                    "description": "Variable symbol to solve for (default: 'x').",
                },
                "claimed": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional list of proposed roots to test by exact substitution.",
                },
            },
            required=["equation"],
        ),
    },
    {
        "name": "intercept_token",
        "title": "Look Up Canonical Lexeme Metadata",
        "description": (
            "Look up canonical root or linguistic lexeme metadata from a connected Sovereign Enclave ledger "
            "(configured via ONEXI_API_URL / ZEROH_API_URL environment settings)."
        ),
        "annotations": _annotations("Look Up Canonical Lexeme Metadata", read_only=True, idempotent=True, open_world=True),
        "inputSchema": _schema(
            {
                "lexeme": {
                    "type": "string",
                    "description": "Arabic word, triliteral root, or canonical reference identifier to inspect.",
                }
            },
            required=["lexeme"],
        ),
    },
    {
        "name": "zk_verify_receipt",
        "title": "Generate SHA-256 Verification Receipt",
        "description": (
            "Bind a verified proposition into a deterministic SHA-256 cryptographic commitment receipt "
            "(or request an enclave proof when connected to a remote Sovereign Enclave)."
        ),
        "annotations": _annotations("Generate SHA-256 Verification Receipt", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "claim": {
                    "type": "string",
                    "description": "Verified proposition text to bind into a SHA-256 commitment receipt.",
                },
                "authority": {
                    "type": "string",
                    "description": "Optional verification authority label (default: 'zeroH_Public_Verifier').",
                },
            },
            required=["claim"],
        ),
    },
    {
        "name": "epistemic_consensus",
        "title": "Evaluate Multi-Agent Epistemic Quorum",
        "description": (
            "Evaluate an agent proposal across a 4-tier Byzantine Fault Tolerant (BFT) epistemic lattice "
            "(QATI, ZANNI_GHALIB, SHAKK, WAHM) with automatic hallucination veto on falsified math."
        ),
        "annotations": _annotations("Evaluate Multi-Agent Epistemic Quorum", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema(
            {
                "agent_id": {
                    "type": "string",
                    "description": "Identifier of the agent submitting the proposal (default: 'agent_worker').",
                },
                "proposal": {
                    "type": "string",
                    "description": "Statement or quantitative calculation proposed by the agent.",
                },
                "confidence": {
                    "type": "number",
                    "description": "Self-reported confidence score between 0.0 and 1.0 (default: 1.0).",
                },
                "contradiction": {
                    "type": "number",
                    "description": "Observed contradiction weight between 0.0 and 1.0 (default: 0.0).",
                },
            },
            required=["proposal"],
        ),
    },
    {
        "name": "enclave_status",
        "title": "Check Server Health and Enclave Tier",
        "description": (
            "Return live health telemetry, active execution tier, and IP boundary status of the zeroH MCP "
            "server and Sovereign Enclave connection."
        ),
        "annotations": _annotations("Check Server Health and Enclave Tier", read_only=True, idempotent=True, open_world=False),
        "inputSchema": _schema({}),
    },
    {
        "name": "onexi_payment_gateway",
        "title": "List Plans and Create Checkout Links",
        "description": (
            "Query the ONE XI Technologies multi-rail checkout catalog ($15 to $120,000 USD) and generate "
            "self-serve Polar.sh/Stripe checkout links, Payoneer invoice details, corporate IBAN, or Web3 treasury coordinates."
        ),
        "annotations": _annotations("List Plans and Create Checkout Links", read_only=True, idempotent=True, open_world=False),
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
                    "description": "Checkout gateway operation to execute.",
                },
                "tier_id": {
                    "type": "string",
                    "description": "Optional plan tier identifier (for example, 'FAST_49_PASS' or 'LAB_199_PACK').",
                },
                "product_id": {
                    "type": "string",
                    "description": "Optional product code alias (for example, '49', '99', or '199').",
                },
                "amount_usd": {
                    "type": "number",
                    "description": "Optional custom B2B pilot or enterprise invoice amount in USD.",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional buyer email address to pre-fill on checkout.",
                },
                "public_mcp_only": {
                    "type": "boolean",
                    "description": "When true, filters catalog output to the 12 public developer MCP plans.",
                },
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_subscription_gate",
        "title": "Check Cloud Entitlements and Upgrade Plans",
        "description": (
            "Inspect active ONE XI Cloud subscription entitlements (configured via X-OneXI-API-Key header or "
            "ONEXI_API_KEY environment variable), list the 12 public paid MCP tiers, or generate upgrade links."
        ),
        "annotations": _annotations("Check Cloud Entitlements and Upgrade Plans", read_only=True, idempotent=True, open_world=True),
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
                    "description": "Subscription status, plan listing, verification, or upgrade operation.",
                },
                "tier_id": {
                    "type": "string",
                    "description": "Optional target subscription tier ID for upgrade links (default: 'FAST_49_PASS').",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional customer email address for pre-filling upgrade checkout links.",
                },
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_quantum_compiler",
        "title": "Estimate and Compile OpenQASM Quantum Circuits",
        "description": (
            "Estimate fault-tolerant T-gate, Toffoli, and qubit resources on OpenQASM circuits locally, "
            "inspect sealed external compilation benchmarks (5.4126x invsqrt T-gate reduction; -99.49% 2048-bit adder depth), "
            "or run authenticated ONE XI Cloud circuit compilation."
        ),
        "annotations": _annotations("Estimate and Compile OpenQASM Quantum Circuits", read_only=True, idempotent=True, open_world=True),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "benchmark_telemetry",
                        "estimate_resources",
                        "compile_circuit",
                    ],
                    "description": "Select 'benchmark_telemetry' or 'estimate_resources' (free), or 'compile_circuit' (Pro Cloud).",
                },
                "qasm": {
                    "type": "string",
                    "description": "OpenQASM 2.0/3.0 quantum circuit source string to analyze or compile.",
                },
                "target": {
                    "type": "string",
                    "description": "Optional fault-tolerant target architecture profile (for example, 'surface_code_clifford_t').",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional email address for upgrade checkout links when Pro Cloud is not yet active.",
                },
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_hpc_code_sandbox",
        "title": "Run 8-Gate Python AST Security and Complexity Audit",
        "description": (
            "Audit Python source code across 8 deterministic AST security, syntax, and complexity gates with a "
            "SHA-256 integrity digest locally, or execute workloads in the authenticated ONE XI Cloud Sandbox."
        ),
        "annotations": _annotations("Run 8-Gate Python AST Security and Complexity Audit", read_only=True, idempotent=True, open_world=True),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "audit_code_8gate",
                        "cloud_hpc_execute",
                    ],
                    "description": "Select 'audit_code_8gate' for free deterministic AST auditing or 'cloud_hpc_execute' for Pro Cloud execution.",
                },
                "code": {
                    "type": "string",
                    "description": "Python 3 source code snippet to audit across the 8 AST security and complexity gates.",
                },
                "task": {
                    "type": "string",
                    "description": "Optional description of the computational task or invariant being checked.",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional email address for upgrade checkout links when Pro Cloud is not yet active.",
                },
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_kutublink_turath",
        "title": "Audit Arabic Tashkil, Abjad, and Classical Corpus",
        "description": (
            "Audit Uthmani Arabic diacritical vocalization (Tashkil) density and Mashriqi Abjad numerical totals "
            "locally, or search the 578-work (121.8M-word) KutubLink vocalized classical Arabic corpus in Pro Cloud."
        ),
        "annotations": _annotations("Audit Arabic Tashkil, Abjad, and Classical Corpus", read_only=True, idempotent=True, open_world=True),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "corpus_overview",
                        "audit_tashkil_and_abjad",
                        "corpus_cloud_search",
                    ],
                    "description": "Select 'corpus_overview' or 'audit_tashkil_and_abjad' (free), or 'corpus_cloud_search' (Pro Cloud).",
                },
                "text": {
                    "type": "string",
                    "description": "Arabic text snippet to audit for Tashkil vocalization ratio and Mashriqi Abjad value.",
                },
                "query": {
                    "type": "string",
                    "description": "Classical Arabic search phrase or root query for Pro Cloud concordance lookup.",
                },
                "corpus": {
                    "type": "string",
                    "description": "Optional target sub-corpus filter (for example, 'kutublink_578', 'shamela', or 'openiti').",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional email address for upgrade checkout links when Pro Cloud is not yet active.",
                },
            },
            required=["action"],
        ),
    },
    {
        "name": "onexi_aalim_scholar",
        "title": "Verify Exact Zakah, Faraid Shares, and Translation QA",
        "description": (
            "Calculate exact rational Zakah obligations (1/40 = 2.5%) and verify Faraid inheritance fractional "
            "shares locally without floating-point drift, or query the 7-Gate Translation QA Cloud."
        ),
        "annotations": _annotations("Verify Exact Zakah, Faraid Shares, and Translation QA", read_only=True, idempotent=True, open_world=True),
        "inputSchema": _schema(
            {
                "action": {
                    "type": "string",
                    "enum": [
                        "calculate_zakah_exact",
                        "verify_faraid_shares",
                        "scholar_cloud_ifta_tqa",
                    ],
                    "description": "Select 'calculate_zakah_exact' or 'verify_faraid_shares' (free), or 'scholar_cloud_ifta_tqa' (Pro Cloud).",
                },
                "net_zakatable_wealth": {
                    "type": "number",
                    "description": "Total net Zakatable wealth held for one lunar year.",
                },
                "nisab_threshold": {
                    "type": "number",
                    "description": "Applicable Nisab threshold in the same currency unit.",
                },
                "shares": {
                    "type": "object",
                    "description": "Mapping of heir labels to fractional share strings (for example, {'wife': '1/8', 'son': '7/8'}).",
                },
                "query": {
                    "type": "string",
                    "description": "Arabic-to-English scholarly text or query for 7-Gate Translation QA Cloud.",
                },
                "madhhab_scope": {
                    "type": "string",
                    "description": "Optional comparative jurisprudence scope (for example, 'four_madhhabs').",
                },
                "customer_email": {
                    "type": "string",
                    "description": "Optional email address for upgrade checkout links when Pro Cloud is not yet active.",
                },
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
        "description": "Inspect ONE XI Cloud Pro Pass ($49/30d) and Team ($199/30d) subscription tiers and checkout links.",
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
        token=str(a.get("lexeme") or a.get("token") or ""),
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
                "summary": tool.get("title") or tool["description"][:118],
                "description": tool["description"],
                "x-openai-isConsequential": not bool((tool.get("annotations") or {}).get("readOnlyHint", True)),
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
                "Optional X-OneXI-API-Key header unlocks ONE XI Pro Cloud ($49/30d at https://onexi.tech/zeroh)."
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
                    "description": "Optional Polar / ONE XI Cloud key (get one at https://onexi.tech/zeroh).",
                },
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "description": "Optional Bearer ONEXI_API_KEY credential.",
                },
            }
        },
    }


def build_discovery_manifest(base_url: str = PUBLIC_BASE_URL) -> Dict[str, Any]:
    """Returns machine-readable MCP & multi-host installation metadata."""
    base = base_url.rstrip("/")
    return {
        "name": "tech.onexi/zeroh-mcp",
        "server_name": SERVER_NAME,
        "version": SERVER_VERSION,
        "title": "zeroH Deterministic AI Guardrail & Cloud MCP",
        "description": (
            "15-tool deterministic AI hallucination guardrail, exact math/step ledger, "
            "8-Gate Python AST auditor, fault-tolerant quantum circuit compiler & 121.8M-word classical corpus."
        ),
        "icons": [
            {"src": f"{base}/zeroh/icon-256.png", "mimeType": "image/png", "sizes": ["256x256"]},
            {"src": f"{base}/zeroh/logo.svg", "mimeType": "image/svg+xml", "sizes": ["any"]},
        ],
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
        limit = 600 if has_key else 120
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
                        "error": "Free tier rate limit exceeded (120 requests/min). Add an ONEXI_API_KEY ($49/30d Pro Pass at https://onexi.tech/zeroh) for 600 req/min cloud concurrency.",
                        "upgrade_url": f"{PUBLIC_BASE_URL}/checkout?site=zeroh&tier=49",
                    },
                )
                return

            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > 2 * 1024 * 1024:
                self._send_json(413, {"error": "Payload too large"})
                return
            raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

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
