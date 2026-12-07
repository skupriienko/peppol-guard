"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for peppol-en16931-guard."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from .engine import (
    validate_bic,
    validate_iban,
    validate_invoice_xml,
    validate_myinvois_classification,
    validate_myinvois_msic,
    validate_myinvois_ssm,
    validate_myinvois_tin,
    validate_peppol_eas_scheme,
    verify_canonical_receipt,
)
from .license_guard import check_license_status
from .models import ComplianceProfile

MCP_PROTOCOL_VERSION = "2026-07-28"
SERVER_NAME = "peppol-en16931-guard-mcp"
SERVER_VERSION = "0.1.0"
MAX_PAYLOAD_BYTES = 4 * 1024 * 1024  # 4 MiB payload guard

TOOLS: list[dict[str, Any]] = [
    {
        "name": "validate_invoice_xml",
        "description": (
            "Validate a UBL 2.1 (Invoice/CreditNote) or UN/CEFACT CII (CrossIndustryInvoice) "
            "XML document against Peppol BIS Billing 3.0, EN 16931, or LHDN MyInvois rules."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "xml": {"type": "string", "description": "Raw XML invoice document"},
                "profile": {
                    "type": "string",
                    "enum": ["auto", "en16931", "peppol", "myinvois"],
                    "default": "auto",
                },
            },
            "required": ["xml"],
        },
    },
    {
        "name": "validate_myinvois_profile",
        "description": (
            "Validate LHDN MyInvois UBL 2.1 identifiers (TIN, SSM/BRN/NRIC, MSIC, classification)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tin": {"type": "string"},
                "registration_scheme": {"type": "string"},
                "registration_id": {"type": "string"},
                "msic": {"type": "string"},
                "classification": {"type": "string"},
            },
        },
    },
    {
        "name": "check_payment_identifiers",
        "description": "Validate ISO 13616 IBAN (mod-97), ISO 9362 BIC, and Peppol EAS schemeID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "iban": {"type": "string"},
                "bic": {"type": "string"},
                "scheme_id": {"type": "string"},
            },
        },
    },
    {
        "name": "verify_audit_receipt",
        "description": (
            "Recompute and verify the canonical SHA-256 audit receipt for an XML invoice."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "xml": {"type": "string"},
                "expected_sha256": {"type": "string"},
                "profile": {
                    "type": "string",
                    "enum": ["auto", "en16931", "peppol", "myinvois"],
                    "default": "auto",
                },
            },
            "required": ["xml", "expected_sha256"],
        },
    },
    {
        "name": "check_license_status",
        "description": "Check offline commercial/community license status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "license_key": {"type": "string"},
                "employees": {"type": "integer"},
                "arr_usd": {"type": "integer"},
            },
        },
    },
]


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text_response(data: dict[str, Any], is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}],
        "isError": is_error,
    }


def _dispatch_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "validate_invoice_xml":
        xml_text = arguments.get("xml")
        if not isinstance(xml_text, str) or not xml_text.strip():
            return _tool_text_response({"error": "Missing or empty 'xml' string"}, is_error=True)
        profile_raw = arguments.get("profile", "auto")
        if not isinstance(profile_raw, str):
            return _tool_text_response({"error": "'profile' must be a string"}, is_error=True)
        try:
            profile = ComplianceProfile(profile_raw)
        except ValueError:
            return _tool_text_response(
                {"error": f"Unsupported profile '{profile_raw}'"}, is_error=True
            )
        report = validate_invoice_xml(xml_text, profile=profile)
        return _tool_text_response(report.to_dict(), is_error=not report.valid)

    if name == "validate_myinvois_profile":
        out: dict[str, Any] = {}
        if isinstance(arguments.get("tin"), str):
            out["tin_valid"] = validate_myinvois_tin(arguments["tin"])
        if isinstance(arguments.get("registration_scheme"), str) and isinstance(
            arguments.get("registration_id"), str
        ):
            out["registration_valid"] = validate_myinvois_ssm(
                arguments["registration_scheme"], arguments["registration_id"]
            )
        if isinstance(arguments.get("msic"), str):
            out["msic_valid"] = validate_myinvois_msic(arguments["msic"])
        if isinstance(arguments.get("classification"), str):
            out["classification_valid"] = validate_myinvois_classification(
                arguments["classification"]
            )
        all_ok = bool(out) and all(bool(v) for v in out.values())
        out["valid"] = all_ok
        return _tool_text_response(out, is_error=not all_ok)

    if name == "check_payment_identifiers":
        out_ids: dict[str, Any] = {}
        if isinstance(arguments.get("iban"), str):
            out_ids["iban_valid"] = validate_iban(arguments["iban"])
        if isinstance(arguments.get("bic"), str):
            out_ids["bic_valid"] = validate_bic(arguments["bic"])
        if isinstance(arguments.get("scheme_id"), str):
            out_ids["scheme_id_valid"] = validate_peppol_eas_scheme(arguments["scheme_id"])
        all_ok = bool(out_ids) and all(bool(v) for v in out_ids.values())
        out_ids["valid"] = all_ok
        return _tool_text_response(out_ids, is_error=not all_ok)

    if name == "verify_audit_receipt":
        xml_text = arguments.get("xml")
        expected = arguments.get("expected_sha256")
        if not isinstance(xml_text, str) or not isinstance(expected, str):
            return _tool_text_response(
                {"error": "'xml' and 'expected_sha256' strings are required"}, is_error=True
            )
        profile_raw = arguments.get("profile", "auto")
        if not isinstance(profile_raw, str):
            return _tool_text_response({"error": "'profile' must be a string"}, is_error=True)
        matched = verify_canonical_receipt(xml_text, expected, profile=profile_raw)
        return _tool_text_response({"matched": matched, "expected_sha256": expected})

    if name == "check_license_status":
        lic_key = arguments.get("license_key")
        employees = arguments.get("employees")
        arr_usd = arguments.get("arr_usd")
        status = check_license_status(
            license_key=lic_key if isinstance(lic_key, str) else None,
            employees=employees if isinstance(employees, int) else None,
            arr_usd=arr_usd if isinstance(arr_usd, int) else None,
        )
        return _tool_text_response(status.to_dict(), is_error=not status.licensed)

    raise KeyError(name)


def handle_raw_line(raw_line: str) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request line with a 4 MiB payload guard."""
    encoded_len = len(raw_line.encode("utf-8"))
    if encoded_len > MAX_PAYLOAD_BYTES:
        return _jsonrpc_error(
            None,
            -32600,
            f"Payload exceeds 4 MiB limit ({encoded_len} bytes > {MAX_PAYLOAD_BYTES})",
        )
    try:
        req = json.loads(raw_line)
    except json.JSONDecodeError as exc:
        return _jsonrpc_error(None, -32700, f"Parse error: {exc}")

    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return _jsonrpc_error(None, -32600, "Invalid JSON-RPC 2.0 request")

    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") or {}
    if not isinstance(method, str):
        return _jsonrpc_error(req_id, -32600, "Missing method name")

    # Notifications have no 'id'
    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "params must be an object")
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid tool name or arguments")
        try:
            res = _dispatch_tool(tool_name, arguments)
            return _jsonrpc_result(req_id, res)
        except KeyError:
            return _jsonrpc_error(req_id, -32602, f"Unknown tool: {tool_name}")

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve_stdio(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Run blocking stdio JSON-RPC 2.0 loop."""
    in_stream = stdin or sys.stdin
    out_stream = stdout or sys.stdout
    for line in in_stream:
        stripped = line.strip()
        if not stripped:
            continue
        response = handle_raw_line(stripped)
        if response is not None:
            out_stream.write(json.dumps(response, separators=(",", ":")) + "\n")
            out_stream.flush()
    return 0


def main() -> int:
    """MCP server entrypoint."""
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
