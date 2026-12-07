---
name: peppol-en16931-guard
description: Deterministic Peppol BIS Billing 3.0, EN 16931 (UBL 2.1 / CII), and LHDN MyInvois UBL 2.1 XML compliance guard with MCP server and Rust core parity.
---

# peppol-en16931-guard

Validate UBL 2.1 (`Invoice`, `CreditNote`) and UN/CEFACT CII (`CrossIndustryInvoice`) XML documents against EN 16931, Peppol BIS Billing 3.0, and LHDN MyInvois UBL 2.1 rules with zero runtime dependencies.

## CLI Usage

```bash
# Validate a UBL 2.1 or CII XML invoice
peppol-en16931-guard validate invoice.xml --profile auto --format json

# Validate against LHDN MyInvois UBL 2.1 profile
peppol-en16931-guard validate myinvois.xml --profile myinvois

# Verify a canonical SHA-256 audit receipt
peppol-en16931-guard verify-receipt invoice.xml <sha256_hex>

# Check IBAN, BIC, or Peppol EndpointID scheme
peppol-en16931-guard check-ids --iban DE89370400440532013000 --bic COBADEFFXXX --scheme 0088

# Start MCP stdio JSON-RPC 2.0 server (protocol 2026-07-28)
peppol-en16931-guard-mcp
```

## Deterministic Rules

1. `EN16931-CARD-01`: Required BT/BG cardinality (`BT-1`, `BT-2`, `BT-3`, `BT-5`, `BT-24`, `BG-4`, `BG-7`, `BG-22`, `BG-25`).
2. `EN16931-VAT-02`: VAT category codes (`S`, `Z`, `E`, `AE`, `K`, `G`, `O`, `L`, `M`), zero-rate enforcement, line & document totals arithmetic.
3. `PEPPOL-ID-03`: ISO 13616 IBAN mod-97, ISO 9362 BIC, and Peppol EAS `EndpointID/@schemeID` validation.
4. `MYINVOIS-04`: LHDN MyInvois TIN, SSM/BRN, 5-digit MSIC, 3-digit classification, and document type (`01`-`04`, `11`-`14`).
5. `XML-SEC-05`: XXE/DOCTYPE rejection and UBL 2.1 / CII schema structure guard.
6. `AUDIT-SHA-06`: Deterministic canonical SHA-256 audit receipt generation and verification.
7. `CURR-PREC-07`: ISO 4217 currency consistency and non-negative unit price checks.

## MCP Tools (`2026-07-28`)

- `validate_invoice_xml`: Validate UBL 2.1 or CII XML against EN 16931 / Peppol / MyInvois.
- `validate_myinvois_profile`: Run LHDN MyInvois TIN, SSM, MSIC, and classification checks.
- `check_payment_identifiers`: Validate IBAN (mod-97), BIC (ISO 9362), and Peppol EAS schemeID.
- `verify_audit_receipt`: Recompute and verify canonical SHA-256 receipt for an XML invoice.
- `check_license_status`: Inspect offline commercial/community license status.
