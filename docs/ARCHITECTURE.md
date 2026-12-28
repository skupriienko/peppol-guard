# Architecture — `peppol-guard`

`peppol-guard` is a deterministic offline pre-flight validator for **Peppol BIS Billing 3.0**, **EN 16931**, and **LHDN MyInvois** e-invoices. It ships with **zero third-party Python runtime dependencies**, a **Pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates)** parity core (`peppol_guard_core`), a 4-subcommand CLI (`peppol-guard`), and an MCP `2026-07-28` stdio JSON-RPC 2.0 server (`peppol-guard-mcp`) with a 4 MiB payload guard and 5 tools.

## Dual-Plane Validation Pipeline

```text
  UBL 2.1 (Invoice/CreditNote) or UN/CEFACT CII (CrossIndustryInvoice) XML
                                    |
                                    v
  +-------------------------------------------------------------------+
  |  XML Security Gate (XML-SEC-05)                                   |
  |  Reject <!DOCTYPE / <!ENTITY / XXE payloads before parsing        |
  +-------------------------------------------------------------------+
                                    |
                                    v
  +-------------------------------------------------------------------+
  |  engine.py (7 Deterministic Rule Families)                        |
  |  EN16931-CARD-01 | EN16931-VAT-02 | PEPPOL-ID-03 | MYINVOIS-04    |
  |  XML-SEC-05      | AUDIT-SHA-06   | CURR-PREC-07                  |
  +----------------------------------+--------------------------------+
                                     |
                   +-----------------+-----------------+
                   |                                   |
                   v                                   v
  +--------------------------------+  +--------------------------------+
  |  rust/src/lib.rs               |  |  Python 3.11+ Stdlib Engine    |
  |  peppol_guard_core             |  |  1:1 deterministic parity      |
  |  IBAN mod-97, BIC, EAS, VAT,   |  |  validate_invoice_xml()        |
  |  MyInvois, SHA-256 (0 unsafe)  |  |  verify_canonical_receipt()    |
  +--------------------------------+  +--------------------------------+
                                     |
                                     v
  +-------------------------------------------------------------------+
  |  Canonical Audit Receipt (SHA-256) + Findings JSON / Exit Code    |
  |  cli.py (4 subcommands) | mcp_server.py (5 tools, 4 MiB guard)    |
  +-------------------------------------------------------------------+
```

## Module Breakdown (`src/peppol_guard/` & `rust/`)

| Component | Module / Path | Responsibility |
| :--- | :--- | :--- |
| XML & Rule Engine | `engine.py` | UBL 2.1 (`Invoice`/`CreditNote`) & UN/CEFACT CII (`CrossIndustryInvoice`) parser with XXE/`DOCTYPE` rejection and 7 deterministic rule families |
| Rust Parity Core | `rust/src/lib.rs` | Pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates) `peppol_guard_core` implementing IBAN mod-97, BIC, EAS, VAT/arithmetic, MyInvois, and SHA-256 parity checks |
| CLI | `cli.py` | 4-subcommand CLI (`validate`, `verify-receipt`, `check-ids`, `license`) |
| MCP Server | `mcp_server.py` | MCP `2026-07-28` stdio JSON-RPC 2.0 server (`peppol-guard-mcp`) with 4 MiB payload guard and 5 tools |
| License Guard | `license_guard.py` | Offline HMAC-SHA256 license evaluation (free for `<200` employees and `<$10M` ARR) |

## The 7 Deterministic Rule Families

1. **`EN16931-CARD-01`:** Cardinality and presence of required EN 16931 business terms across `Invoice`, `CreditNote`, and `CrossIndustryInvoice`.
2. **`EN16931-VAT-02`:** VAT breakdown and line-item arithmetic consistency.
3. **`PEPPOL-ID-03`:** IBAN mod-97, BIC, and Peppol Electronic Address Scheme (`EAS`, e.g., `0088`) format and checksum verification.
4. **`MYINVOIS-04`:** LHDN MyInvois profile validation checks.
5. **`XML-SEC-05`:** Pre-parse rejection of `<!DOCTYPE`, `<!ENTITY`, and XXE payloads.
6. **`AUDIT-SHA-06`:** Canonical SHA-256 audit receipt generation and verification (`verify_canonical_receipt()`).
7. **`CURR-PREC-07`:** Currency precision and rounding consistency checks.

## Failure Modes & Effects Analysis (AIAG-VDA FMEA)

| ID | Failure Mode | Effect | S | O | D | AP | Mitigation |
| :--- | :--- | :--- | :-: | :-: | :-: | :-: | :--- |
| PG-01 | XXE / entity-expansion XML payload | Local file read or DoS | 10 | 2 | 2 | High | `XML-SEC-05` rejects `DOCTYPE`/`ENTITY` before parsing |
| PG-02 | Broken VAT arithmetic / rounding drift | Asynchronous Access Point rejection | 8 | 5 | 2 | High | `EN16931-VAT-02` & `CURR-PREC-07` deterministic checks |
| PG-03 | Invalid IBAN mod-97, BIC, or EAS code | Failed Peppol routing | 8 | 4 | 2 | High | `PEPPOL-ID-03` validated in both Python & Safe Rust |
| PG-04 | Missing required EN 16931 business term | Delayed cash collection / penalty | 8 | 5 | 2 | High | `EN16931-CARD-01` cardinality enforcement |
| PG-05 | Oversized MCP stdio frame (`> 4 MiB`) | Memory spike in host agent | 7 | 3 | 2 | Med | `mcp_server.py` enforces hard `4 MiB` frame guard |
| PG-06 | Tampered XML after validation | Receipt verification fails | 9 | 2 | 2 | High | `AUDIT-SHA-06` `verify_canonical_receipt()` SHA-256 check |
| PG-07 | Unsupported national CIUS Schematron rule | False pass on country-specific extension | 7 | 4 | 3 | Med | Document explicit boundary; pair with `phive` / `KoSIT` |

## Rust–Python Parity Contract

- Both `engine.py` and `rust/src/lib.rs` (`peppol_guard_core`) implement identical deterministic validation semantics for IBAN mod-97, BIC, EAS, VAT arithmetic, MyInvois checks, and SHA-256 receipt digests.
- `rust/src/lib.rs` enforces `#![forbid(unsafe_code)]` with zero external crates, eliminating supply-chain bloat in compiled builds.

## Operational Runbook

```bash
# Install editable Python package and test Rust parity core
pip install -e .
cargo test --manifest-path rust/Cargo.toml

# Validate a UBL 2.1 or CII invoice locally
peppol-guard validate invoice.xml --profile auto --format json

# Verify canonical SHA-256 receipt
peppol-guard verify-receipt invoice.xml <sha256_hex>

# Validate IBAN, BIC, and Peppol EAS identifier
peppol-guard check-ids --iban DE89370400440532013000 --bic COBADEFFXXX --scheme 0088

# Run bundled quickstart
python examples/01_quickstart.py
```

## Explicit Architectural Non-Goals

- **Not a Full XSLT/Schematron Engine:** Does not execute arbitrary country-specific XSLT/Schematron bundles beyond the 7 built-in deterministic rule families.
- **Not an AS4 / Peppol Access Point Client:** Validates payloads and seals audit receipts prior to transmission; use `Oxalis` or `phase4` for AS4 transport.
- **Not a Live Tax-Authority Lookup Client:** Performs offline checks only; does not query live LHDN MyInvois TIN APIs.

## Licensing & Governance

Dual-licensed under Apache-2.0 (`LICENSE`) and Commercial Enterprise Terms (`LICENSE-COMMERCIAL.md`). Offline HMAC-SHA256 license checks via `license_guard.py` (free for `<200` employees and `<$10M` ARR).

## Related Documentation

- [README](../README.md)
- [Specification](spec.md)
- [Competitive Research](COMPETITIVE_RESEARCH.md)
- [Quickstart Example](../examples/01_quickstart.py)
