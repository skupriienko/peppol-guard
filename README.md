# peppol-en16931-guard

Deterministic compliance guard for **Peppol BIS Billing 3.0**, **EN 16931** (UBL 2.1 `Invoice` / `CreditNote` and UN/CEFACT CII `CrossIndustryInvoice`), and consolidated **LHDN MyInvois UBL 2.1** e-invoices.

Includes a zero-dependency Python 3.11+ engine, a `#![forbid(unsafe_code)]` Rust parity core, a CLI (`peppol-en16931-guard`), and an MCP 2026-07-28 stdio JSON-RPC 2.0 server (`peppol-en16931-guard-mcp`).

## Features

- **Zero Third-Party Runtime Dependencies**: Pure Python 3.11+ standard library; pure `std` Rust parity crate.
- **Dual XML Format Support**: UBL 2.1 (`Invoice`, `CreditNote`) and UN/CEFACT CII (`CrossIndustryInvoice`), with XXE / DOCTYPE rejection.
- **7 Deterministic Rule Families**:
  1. `EN16931-CARD-01`: Required BT/BG cardinality (`BT-1`, `BT-2`, `BT-3`, `BT-5`, `BT-24`, `BG-4`, `BG-7`, `BG-22`, `BG-25`).
  2. `EN16931-VAT-02`: VAT category codes (`S`, `Z`, `E`, `AE`, `K`, `G`, `O`, `L`, `M`), zero-rate rules, line net amounts, tax subtotals, and `LegalMonetaryTotal` arithmetic.
  3. `PEPPOL-ID-03`: ISO 13616 IBAN mod-97 checksum & country lengths, ISO 9362 BIC format, and Peppol EAS `EndpointID/@schemeID` validation.
  4. `MYINVOIS-04`: LHDN MyInvois UBL 2.1 checks for TIN, SSM/BRN/NRIC/Passport/Army IDs, 5-digit MSIC, 3-digit commodity classification, and MyInvois invoice type codes (`01`-`04`, `11`-`14`).
  5. `XML-SEC-05`: Safe XML parsing with DOCTYPE/ENTITY rejection.
  6. `AUDIT-SHA-06`: Deterministic canonical SHA-256 audit receipt generation and verification.
  7. `CURR-PREC-07`: ISO 4217 currency validation, line currency consistency, and non-negative unit price checks.
- **MCP 2026-07-28 Stdio Server**: 4 MiB payload guard, `initialize`, `ping`, `tools/list`, and `tools/call` with 5 domain tools.
- **Offline Commercial License Guard**: Free for organizations with `<200` employees and `<$10M` ARR; offline HMAC-SHA256 license key support for enterprise deployments.

## Quick Start

```bash
# Run CLI validation
PYTHONPATH=src python3 -m peppol_en16931_guard.cli validate invoice.xml --profile auto

# Run MCP server
PYTHONPATH=src python3 -m peppol_en16931_guard.mcp_server

# Run Rust tests
cargo test --manifest-path rust/Cargo.toml

# Run Python 5-tier test suite
PYTHONPATH=src pytest -W error
```

## License

Dual-licensed under Apache-2.0 (`LICENSE`) and Commercial Enterprise Terms (`LICENSE-COMMERCIAL.md`).
