# Commercial License — peppol-en16931-guard

## Dual-Licensing Summary

`peppol-en16931-guard` is available under two licensing models:

1. **Community / Small-Organization Tier (Free)**
   - Available at no charge under the Apache License 2.0 for individuals, open-source projects,
     and organizations with **fewer than 200 employees AND less than $10M USD annual recurring
     revenue (ARR)**.

2. **Enterprise Commercial License (Offline HMAC License Key)**
   - Organizations with **200 or more employees OR $10M USD or more ARR** must obtain a
     commercial license key.
   - Enterprise licenses use an **offline HMAC-SHA256 signed license key** verified locally
     without any network call-home or telemetry.
   - Key format: `PEPPOL-ENT-V1.<base64url_payload>.<hmac_sha256_hex>`
   - Set via environment variable `PEPPOL_EN16931_GUARD_LICENSE_KEY` or `--license-key` CLI flag,
     or stored at `~/.config/peppol-en16931-guard/license.key`.

## Offline Verification Guarantees

- Zero network requests, zero phone-home, zero telemetry.
- Deterministic offline HMAC-SHA256 verification via `license_guard.py`.
- Contact: licensing@tokqor.example
