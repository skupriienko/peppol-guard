# `peppol-guard`

![Version](https://img.shields.io/badge/version-0.1.1-blue)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Rust: Safe #![forbid(unsafe_code)]](https://img.shields.io/badge/rust-forbid(unsafe__code)-orange.svg)](rust/src/lib.rs)
[![MCP 2026-07-28](https://img.shields.io/badge/MCP-2026--07--28-purple.svg)](src/peppol_guard/mcp_server.py)

**Stop failing Peppol, EN 16931, and LHDN MyInvois gateways on silent XML, VAT, and IBAN errors.** `peppol-guard` catches missing business terms, broken VAT arithmetic, invalid IBAN/BIC/EAS schemes, and XXE payloads locally in CI before an invoice ever hits an Access Point.

---

## Pain-First Overview

E-invoicing Access Points and tax gateways (Peppol, EN 16931, LHDN MyInvois) reject malformed XML batches with terse, asynchronous errors—delaying cash collection and triggering compliance penalties. Most validators require heavy JVM/Schematron stacks or external SaaS APIs.

`peppol-guard` runs **deterministically with zero third-party Python runtime dependencies**, backed by a Pure Safe Rust (`#![forbid(unsafe_code)]`) parity core, a CLI (`peppol-guard`), and an MCP `2026-07-28` stdio server (`peppol-guard-mcp`).

---

## Verified Examples

### Quickstart Installation

```bash
pip install -e .
cargo test --manifest-path rust/Cargo.toml
```

### Python API (`examples/01_quickstart.py`)

```python
from peppol_guard import ComplianceProfile, validate_invoice_xml, verify_canonical_receipt

report = validate_invoice_xml(xml_text, profile=ComplianceProfile.AUTO)
print("Valid:", report.valid, "Findings:", len(report.findings))
print("Receipt verified:", verify_canonical_receipt(xml_text, report.receipt_sha256))
```

Run the verified quickstart script:

```bash
python examples/01_quickstart.py
```

### CLI & MCP `2026-07-28`

```bash
peppol-guard validate invoice.xml --profile auto --format json
peppol-guard verify-receipt invoice.xml <sha256_hex>
peppol-guard check-ids --iban DE89370400440532013000 --bic COBADEFFXXX --scheme 0088
peppol-guard license
peppol-guard-mcp
```

---

## Technical Architecture & Specialist Reference

| Component | Module | Capabilities |
| :--- | :--- | :--- |
| **XML & Rule Engine** | `engine.py` | UBL 2.1 (`Invoice`/`CreditNote`) & UN/CEFACT CII (`CrossIndustryInvoice`) parser with XXE/`DOCTYPE` rejection; 7 deterministic rule families (`EN16931-CARD-01`, `EN16931-VAT-02`, `PEPPOL-ID-03`, `MYINVOIS-04`, `XML-SEC-05`, `AUDIT-SHA-06`, `CURR-PREC-07`). |
| **Rust Parity Core** | `rust/src/lib.rs` | Pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates) `peppol_guard_core` implementing IBAN mod-97, BIC, EAS, VAT/arithmetic, MyInvois, and SHA-256 parity checks. |
| **CLI & MCP Server** | `cli.py`, `mcp_server.py` | 4-subcommand CLI (`peppol-guard`) and MCP `2026-07-28` stdio JSON-RPC 2.0 server (`peppol-guard-mcp`) with 4 MiB payload guard and 5 tools. |
| **License Guard** | `license_guard.py` | Offline HMAC-SHA256 license evaluation (free for `<200` employees and `<$10M` ARR). |

- [Specification](docs/spec.md)
- [Quickstart Example](examples/01_quickstart.py)

---

## When NOT to Use

Do **not** use `peppol-guard` as a standalone solution if:
1. You require **full XSD + XSLT/Schematron execution** against country-specific Peppol CIUS extensions beyond the 7 built-in deterministic rule families.
2. You need an **AS4 / Peppol Access Point transport client**—this package validates payloads and generates canonical audit receipts prior to transmission.
3. You rely on **live tax-authority API lookups** (e.g., real-time LHDN MyInvois TIN API queries); `peppol-guard` performs offline structural and checksum validation only.

---

## Licensing

Dual-licensed under Apache-2.0 ([LICENSE](LICENSE)) and Commercial Enterprise Terms ([LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)).

---

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
