# Changelog

All notable changes to `peppol-guard` are documented in this file.

## [0.1.2] - 2026-12-12

### Changed
- Standardized CI matrix, packaging floors, 5-tier smoke tests, and release hygiene.

## [0.1.1] - 2026-12-08

### Changed
- Renamed package and repository from `peppol-en16931-guard` (`peppol_en16931_guard`) to `peppol-guard` (`peppol_guard`), including CLI/MCP entrypoints (`peppol-guard`, `peppol-guard-mcp`) and Rust crate (`peppol_guard_core`).
- Added `docs/spec.md` and `examples/01_quickstart.py`.
- Updated `README.md` with pain-first framing, verified examples, technical architecture reference, and maintainer metadata.
- Patch-bumped version to `0.1.1`.

## [0.1.0] - 2026-12-07

### Added
- Initial release with EN 16931 (UBL 2.1 / CII), Peppol BIS Billing 3.0, and LHDN MyInvois UBL 2.1 validation, `#![forbid(unsafe_code)]` Rust parity core, CLI, and MCP `2026-07-28` stdio server.
