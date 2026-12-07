"""Integration tests for CLI, MCP 2026-07-28 stdio server, and offline license guard."""

from __future__ import annotations

import datetime as dt
import io
import json
from pathlib import Path

from peppol_en16931_guard.cli import main as cli_main
from peppol_en16931_guard.engine import validate_invoice_xml
from peppol_en16931_guard.license_guard import check_license_status, create_license_key
from peppol_en16931_guard.mcp_server import MCP_PROTOCOL_VERSION, serve_stdio
from tests.unit.test_rules import VALID_PEPPOL_UBL


def test_integration_cli_validate_and_verify_receipt(tmp_path: Path, capsys: object) -> None:
    xml_file = tmp_path / "invoice.xml"
    xml_file.write_text(VALID_PEPPOL_UBL, encoding="utf-8")

    rc = cli_main(["validate", str(xml_file), "--profile", "auto", "--format", "json"])
    assert rc == 0

    report = validate_invoice_xml(VALID_PEPPOL_UBL)
    rc_rec = cli_main(["verify-receipt", str(xml_file), report.receipt_sha256])
    assert rc_rec == 0

    rc_ids = cli_main(["check-ids", "--iban", "DE89370400440532013000", "--scheme", "0088"])
    assert rc_ids == 0


def test_integration_mcp_stdio_2026_07_28() -> None:
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": MCP_PROTOCOL_VERSION},
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "validate_invoice_xml",
                "arguments": {"xml": VALID_PEPPOL_UBL, "profile": "auto"},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "check_payment_identifiers",
                "arguments": {"iban": "DE89370400440532013000", "bic": "COBADEFFXXX"},
            },
        },
    ]
    stdin_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout_buf = io.StringIO()
    rc = serve_stdio(stdin=stdin_buf, stdout=stdout_buf)
    assert rc == 0

    lines = [json.loads(line) for line in stdout_buf.getvalue().splitlines() if line.strip()]
    assert len(lines) == 5  # notification produces no response
    assert lines[0]["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert lines[1]["result"] == {}
    assert len(lines[2]["result"]["tools"]) >= 4
    val_payload = json.loads(lines[3]["result"]["content"][0]["text"])
    assert val_payload["valid"] is True
    ids_payload = json.loads(lines[4]["result"]["content"][0]["text"])
    assert ids_payload["valid"] is True


def test_integration_offline_hmac_license_guard(tmp_path: Path) -> None:
    # Community tier (<200 employees & <$10M ARR)
    comm = check_license_status(employees=50, arr_usd=2_000_000, license_path=tmp_path / "none.key")
    assert comm.licensed is True
    assert comm.tier == "community"

    # Enterprise required (>=200 employees or >=$10M ARR without key)
    req_ent = check_license_status(
        employees=250, arr_usd=2_000_000, license_path=tmp_path / "none.key"
    )
    assert req_ent.licensed is False
    assert req_ent.tier == "enterprise_required"

    # Valid offline HMAC enterprise key
    key = create_license_key("Acme Corp", "2028-12-31", seats=500)
    lic_file = tmp_path / "license.key"
    lic_file.write_text(key, encoding="utf-8")
    ent = check_license_status(
        license_path=lic_file, employees=500, arr_usd=50_000_000, today=dt.date(2026, 6, 1)
    )
    assert ent.licensed is True
    assert ent.tier == "enterprise"
    assert ent.organization == "Acme Corp"

    # Tampered key rejected
    tampered = key[:-1] + ("0" if key[-1] != "0" else "1")
    bad = check_license_status(license_key=tampered)
    assert bad.licensed is False
    assert bad.tier == "invalid"
