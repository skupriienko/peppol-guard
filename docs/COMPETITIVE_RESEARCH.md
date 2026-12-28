# Competitive Research — `peppol-guard`

## Executive Summary

Open-source **Peppol BIS Billing 3.0** and **EN 16931** validation is overwhelmingly Java-centric: **`phax/phive`** (paired with **`phax/phive-rules`**) is the de facto multi-format validation engine, **`itplr-kosit/validator`** is the German reference engine for XRechnung, and **`Oxalis`** / **`phax/phase4`** handle AS4 Access Point transport. Python teams traditionally lack a zero-dependency local CI gate and instead resort to hosting a JVM sidecar or sending sensitive invoice XML to commercial REST APIs (**`Storecove`**, **`B2Brouter`**, **`GoRoute`**). `peppol-guard` fills that lightweight pre-flight gap with zero Python runtime dependencies, a Pure Safe Rust parity core (`#![forbid(unsafe_code)]`), canonical SHA-256 receipts, and an MCP `2026-07-28` stdio server.

## Key Research Findings

1. **`phive` & `phive-rules` Lead Multi-Format JVM Validation:** Philip Helger's **PHIVE** (`https://github.com/phax/phive`) and companion rule repository **`phive-rules`** (`https://github.com/phax/phive-rules`) form the industry-standard Java validation stack for UBL, CII, Peppol BIS 3.0, EN 16931, and PINT. They power major portals such as ecosio and Peppol Practical, updating directly alongside OpenPeppol releases.
2. **KoSIT Validator (`itplr-kosit/validator`) Is the German XRechnung Reference:** Developed by Germany's Koordinierungsstelle für IT-Standards (`https://github.com/itplr-kosit/validator`), KoSIT runs compiled XSLT/Schematron (Saxon-backed) via CLI JAR, Java library, or local HTTP daemon. Passing KoSIT guarantees acceptance on German public procurement portals (ZRE / OZG-RE), at the cost of JDK and scenario-configuration management.
3. **Open-Source AS4 Transport (`Oxalis`, `phase4`, `Domibus`) Solves Delivery, Not Pre-Flight:** Open-source Peppol Access Point frameworks—**Oxalis**, **`phax/phase4`** (`https://github.com/phax/phase4`), and the European Commission's **Domibus**—handle SMP/SML lookups, PKI certificates, and AS4 message exchange (`https://peppol.org/`). They are transport layers rather than lightweight CI/CD invoice linters.
4. **LHDN MyInvois (Malaysia) Splits Clearance vs. Network Delivery:** Malaysia's e-invoicing regime combines direct API clearance to LHDN MyInvois (55+ business rules, TINs, SST, QR codes) with **MY PINT** over Peppol. Pre-validating syntax, identifiers, and arithmetic locally before hitting live clearance APIs prevents disruptive async rejection queues.
5. **Python Has No Official Native End-to-End Peppol Validator:** Python teams face a choice between manually compiling `.sch`/`.xsl` Schematron files with `lxml` (often sluggish on heavy rules), running a JVM container (`phive`/`KoSIT`), or calling commercial APIs (`Storecove`, `B2Brouter`, `GoRoute`) that introduce network latency, per-transaction fees, and third-party data processing.
6. **XML Security & Canonical Receipts Are Often Afterthoughts:** Generic XML parsers allow `<!DOCTYPE`/`<!ENTITY` declarations by default unless explicitly hardened against XXE. `peppol-guard` bakes `XML-SEC-05` pre-parse rejection and `AUDIT-SHA-06` canonical SHA-256 receipts directly into its offline pipeline.

## Competitor Profiles

### 1. `phax/phive` + `phax/phive-rules` (Open Source, Java)
- **URLs:** `https://github.com/phax/phive`, `https://github.com/phax/phive-rules`
- **Strengths:** Complete XSD + Schematron coverage for Peppol BIS 3.0, EN 16931, PINT, and national CIUS extensions; tracks every OpenPeppol release cycle.
- **Limitations vs `peppol-guard`:** Requires JVM/Maven runtime; no native Python package, Rust parity core, canonical SHA-256 receipt helper, or MCP `2026-07-28` stdio server.

### 2. KoSIT Validator (`itplr-kosit/validator`, Open Source, Java)
- **URL:** `https://github.com/itplr-kosit/validator`
- **Strengths:** Official German reference validator for XRechnung; Saxon-backed XSLT/Schematron execution via JAR or HTTP daemon.
- **Limitations vs `peppol-guard`:** Heavy JDK + scenario package setup; oriented toward German B2G rather than lightweight Python CI or LHDN MyInvois pre-flight.

### 3. `Oxalis` & `phax/phase4` (Open Source AS4 Transport)
- **URLs:** `https://github.com/phax/phase4`, `https://peppol.org/`
- **Strengths:** Production-grade Peppol AS4 transport, SMP/SML discovery, and PKI certificate handling.
- **Limitations vs `peppol-guard`:** Transport infrastructure, not a zero-dependency pre-flight XML/VAT/IBAN linter; requires formal Access Point accreditation (e.g., MDEC in Malaysia) to operate on live networks.

### 4. Commercial Peppol / MyInvois APIs (`Storecove`, `B2Brouter`, `GoRoute`)
- **URLs:** `https://www.b2brouter.net/`, `https://goroute.ai/`
- **Strengths:** Turnkey REST APIs handling EN 16931, MY PINT, and direct LHDN MyInvois clearance with maintained regulatory rule updates.
- **Limitations vs `peppol-guard`:** Per-transaction or subscription fees, network dependency, and third-party processing of invoice payloads.

## Multi-Dimensional Comparison Matrix

| Dimension | `peppol-guard` | `phax/phive` | `itplr-kosit/validator` | `phase4` / `Oxalis` | `B2Brouter` / `GoRoute` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Offline Zero-Dep Local CI** | Yes (Rust + Python) | No (JVM) | No (JDK/JAR) | No (AS4 server) | No (SaaS API) |
| **UBL 2.1 & CII Support** | Yes | Yes | Yes | Transport | Yes |
| **EN 16931 Cardinality & VAT** | Yes (7 families) | Yes (full) | Yes (full) | No | Yes |
| **IBAN mod-97 / BIC / EAS Check** | Yes (Rust parity) | Via rules | Via rules | No | Yes |
| **LHDN MyInvois Pre-Flight** | Yes (offline) | PINT rules | No | No | Yes (live API) |
| **Full Country CIUS Schematron** | No | Yes (`phive-rules`) | Yes (XRechnung) | No | Yes (managed) |
| **AS4 Access Point Transport** | No | No | No | Yes | Yes |
| **XXE / `DOCTYPE` Rejection** | Yes (`XML-SEC-05`) | Config | Yes | Config | Yes |
| **Canonical SHA-256 Receipt** | Yes (`AUDIT-SHA-06`) | Manual | Manual | Transport log | Vendor-locked |
| **MCP `2026-07-28` Stdio Server** | Yes (5 tools) | No | No | No | No |

## When Competitors Are Strictly Superior

- **Choose `phax/phive` + `phax/phive-rules`** when you need **100% exhaustive XSD + XSLT/Schematron execution** across every OpenPeppol release and country-specific CIUS extension inside a JVM backend.
- **Choose `itplr-kosit/validator`** when submitting German B2G **XRechnung** invoices where passing the official KoSIT reference validator is mandatory.
- **Choose `Oxalis`, `phax/phase4`, or `Domibus`** when building or self-hosting a full **AS4 / Peppol Access Point** gateway handling SMP/SML discovery and PKI certificates.
- **Choose `B2Brouter`, `Storecove`, or `GoRoute`** when you want turnkey commercial **Peppol + LHDN MyInvois** delivery, live TIN API validation, and managed regulatory updates over REST.

## Recommended Two-Stage Validation Pipeline

1. **Fast Local Pre-Flight (`peppol-guard`):** Run offline in developer machines, CI PRs, and AI-agent MCP loops to catch XXE, missing EN 16931 fields, VAT arithmetic errors, and bad IBAN/BIC/EAS codes instantly—sealing a canonical SHA-256 receipt.
2. **Authoritative Clearance & Delivery (`phive` / `KoSIT` / Access Point):** Pass pre-screened invoices to your JVM Schematron validator (`phive` / `KoSIT`) and AS4 Access Point (`phase4` / commercial AP) for final submission.

## Frequently Asked Questions

- **Does `peppol-guard` replace `phive` or `KoSIT`?** No. It is a zero-dependency pre-flight gate covering 7 deterministic rule families; use `phive` or `KoSIT` for exhaustive national CIUS Schematron compliance.
- **Why include a Pure Safe Rust parity core (`peppol_guard_core`)?** It compiles with `#![forbid(unsafe_code)]` and zero external crates, offering fast, memory-safe IBAN mod-97, BIC, EAS, VAT, MyInvois, and SHA-256 checks with exact parity to `engine.py`.
- **Is `peppol-guard` free for small teams?** Yes. Dual-licensed Apache-2.0 (`LICENSE`) and Commercial Enterprise Terms (`LICENSE-COMMERCIAL.md`), free for organizations with `<200` employees and `<$10M` ARR.

## Primary Sources

- `phax/phive`: https://github.com/phax/phive
- `phax/phive-rules`: https://github.com/phax/phive-rules
- `itplr-kosit/validator`: https://github.com/itplr-kosit/validator
- `phax/phase4`: https://github.com/phax/phase4
- OpenPeppol: https://peppol.org/
- B2Brouter: https://www.b2brouter.net/
- GoRoute: https://goroute.ai/

## Research Methodology

- Competitor capabilities and ecosystem positioning were verified via targeted web searches covering OpenPeppol, Philip Helger's `phive` stack, KoSIT, AS4 Access Points, and LHDN MyInvois integration models.
- All `peppol-guard` rule IDs (`EN16931-CARD-01`, `EN16931-VAT-02`, `PEPPOL-ID-03`, `MYINVOIS-04`, `XML-SEC-05`, `AUDIT-SHA-06`, `CURR-PREC-07`), module names (`engine.py`, `rust/src/lib.rs`, `cli.py`, `mcp_server.py`, `license_guard.py`), and licensing terms reflect the repository's `README.md`.
- Zero unverified benchmark figures or synthetic speedups are claimed in this document.

## Layer-by-Layer Positioning

| Layer | `peppol-guard` Role | Complementary External Tool |
| :--- | :--- | :--- |
| Pre-Flight CI & Agent Linting | 7 deterministic rule families + XXE guard + SHA-256 receipt | `peppol-guard-mcp` inside coding agents |
| Exhaustive Schematron / CIUS | Explicitly out of scope | `phax/phive` + `phax/phive-rules`, `itplr-kosit/validator` |
| AS4 Network Transport | Explicitly out of scope | `phax/phase4`, `Oxalis`, `Domibus` |
| Live Tax-Authority Clearance | Explicitly out of scope | Commercial MyInvois / Peppol APs (`B2Brouter`, `GoRoute`) |

## Related Documentation

- [README](../README.md)
- [Architecture](ARCHITECTURE.md)
- [Specification](spec.md)
- [Quickstart Example](../examples/01_quickstart.py)
- [License](../LICENSE)

## Additional Context: OpenPeppol Release Alignment

OpenPeppol publishes scheduled BIS Billing 3.0 and PINT rule updates each May and November. Teams running `peppol-guard` in CI should use it as a fast, zero-dependency **Stage-1 gate** checking XML security, EN 16931 cardinality, VAT arithmetic, IBAN/BIC/EAS identifiers, and canonical SHA-256 receipts, while pairing **Stage-2** exhaustive XSLT/Schematron checks against the latest `phax/phive-rules` or official KoSIT scenario bundle.

| Update Cycle | Stage-1 (`peppol-guard`) Action | Stage-2 (`phive` / `KoSIT`) Action |
| :--- | :--- | :--- |
| May / November OpenPeppol release | Verify 7 built-in rule families & Rust parity tests | Bump `phive-rules` / KoSIT scenario JAR |
| LHDN MyInvois SDK update | Validate offline TIN/tax arithmetic rules | Confirm live clearance against MyInvois sandbox |
| New country CIUS onboarding | Run `peppol-guard validate --profile auto` | Add country-specific Schematron artifact |

## Decision Summary

| Primary Need | Recommended Tool | Why |
| :--- | :--- | :--- |
| Zero-dependency local CI & MCP pre-flight | `peppol-guard` | Safe Rust + Python stdlib, XXE guard, SHA-256 receipt |
| Exhaustive multi-format JVM Schematron | `phax/phive` + `phax/phive-rules` | Tracks every OpenPeppol BIS 3.0 & PINT release |
| German B2G XRechnung reference gate | `itplr-kosit/validator` | Official KoSIT/Saxon validator |
| Self-hosted AS4 Access Point transport | `phax/phase4` / `Oxalis` / `Domibus` | SMP/SML discovery & PKI delivery |
| Managed REST Peppol + MyInvois API | `B2Brouter` / `Storecove` / `GoRoute` | Turnkey delivery & live TIN checks |

## Glossary of Standards

- **EN 16931:** European semantic data model standard for electronic invoicing.
- **Peppol BIS Billing 3.0:** OpenPeppol CIUS implementing EN 16931 over UBL 2.1 and UN/CEFACT CII.
- **MY PINT:** Malaysia Peppol International Invoice profile aligned with LHDN MyInvois.
- **AS4:** OASIS messaging protocol used for secure B2B delivery between Peppol Access Points.
- **EAS:** Electronic Address Scheme codes (e.g., `0088` for EAN/GS1) identifying Peppol participants.
- **XXE:** XML External Entity injection vulnerability prevented by `XML-SEC-05`.
