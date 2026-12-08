# `peppol-guard` Specification

## 1. Scope & Supported Standards

`peppol-guard` provides deterministic pre-submission XML compliance verification for:
- **EN 16931** (UBL 2.1 `Invoice` / `CreditNote` and UN/CEFACT CII `CrossIndustryInvoice`)
- **Peppol BIS Billing 3.0** (`urn:fdc:peppol.eu:2017:poacc:billing:3.0`)
- **LHDN MyInvois UBL 2.1** (Malaysian e-Invoicing TIN, SSM/BRN/NRIC/Passport/Army ID, 5-digit MSIC, 3-digit commodity classification, and invoice type codes `01`–`04`, `11`–`14`)

## 2. Deterministic Rule Families

| Rule ID | Domain | Checks |
| :--- | :--- | :--- |
| `EN16931-CARD-01` | Cardinality | Required BT/BG fields (`BT-1`, `BT-2`, `BT-3`, `BT-5`, `BT-24`, `BG-4`, `BG-7`, `BG-22`, `BG-25`). |
| `EN16931-VAT-02` | VAT & Arithmetic | VAT category codes (`S`, `Z`, `E`, `AE`, `K`, `G`, `O`, `L`, `M`), zero-rate rules, line net amounts, tax subtotals, and `LegalMonetaryTotal` arithmetic. |
| `PEPPOL-ID-03` | Identifiers | ISO 13616 IBAN mod-97 checksum & country lengths, ISO 9362 BIC format, Peppol EAS `EndpointID/@schemeID`. |
| `MYINVOIS-04` | MyInvois | TIN, SSM/BRN/NRIC/Passport/Army IDs, 5-digit MSIC, 3-digit commodity classification, MyInvois type codes. |
| `XML-SEC-05` | XML Security | Safe XML parsing with strict `DOCTYPE` / `ENTITY` (XXE) rejection. |
| `AUDIT-SHA-06` | Auditability | Deterministic canonical SHA-256 audit receipt generation and verification (`compute_canonical_receipt`, `verify_canonical_receipt`). |
| `CURR-PREC-07` | Currency | ISO 4217 currency validation, line currency consistency, and non-negative unit price checks. |

## 3. Safe Rust Parity Core (`rust/src/lib.rs`)

- Crate `peppol_guard_core` enforces `#![forbid(unsafe_code)]` with zero external crates.
- Implements parity checks for IBAN mod-97, BIC, Peppol EAS schemes, VAT/arithmetic, MyInvois validators, and SHA-256.

## 4. CLI & MCP `2026-07-28`

- **CLI (`peppol-guard`):** `validate`, `verify-receipt`, `check-ids`, `license`.
- **MCP (`peppol-guard-mcp`):** Stdio JSON-RPC 2.0 server with a `4 MiB` (`MAX_PAYLOAD_BYTES`) frame guard, `initialize`, `ping`, `tools/list`, and `tools/call` across 5 tools.
