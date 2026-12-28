"""Fuzz tests for XML parser security and MCP payload robustness."""

from __future__ import annotations

import random
import string

from peppol_guard.engine import validate_invoice_xml
from peppol_guard.mcp_server import MAX_PAYLOAD_BYTES, handle_raw_line


def test_fuzz_xxe_and_doctype_rejected() -> None:
    xxe_payloads = [
        '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><Invoice/>',
        "<!doctype invoice><Invoice/>",
        '<?xml version="1.0"?><!ENTITY test "abc"><Invoice/>',
    ]
    for payload in xxe_payloads:
        report = validate_invoice_xml(payload)
        assert report.valid is False
        assert any(f.rule_id == "XML-SEC-05" for f in report.findings)


def test_fuzz_malformed_random_xml_never_crashes() -> None:
    rng = random.Random(999111)
    alphabet = string.ascii_letters + string.digits + "<>/=\"' \n\t"
    for _ in range(40):
        length = rng.randint(0, 200)
        blob = "".join(rng.choice(alphabet) for _ in range(length))
        report = validate_invoice_xml(blob)
        assert report.valid is False
        assert len(report.receipt_sha256) == 64


def test_fuzz_mcp_oversized_payload_guard() -> None:
    oversized = (
        '{"jsonrpc":"2.0","id":1,"method":"ping","params":{"pad":"'
        + ("A" * (MAX_PAYLOAD_BYTES + 64))
        + '"}}'
    )
    resp = handle_raw_line(oversized)
    assert resp is not None
    assert "error" in resp
    assert resp["error"]["code"] == -32600
