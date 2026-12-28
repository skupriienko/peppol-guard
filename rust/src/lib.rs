#![forbid(unsafe_code)]

//! Pure-std deterministic parity core for Peppol BIS Billing 3.0, EN 16931,
//! and LHDN MyInvois UBL 2.1 validation.

/// Valid EN 16931 / UNCL5305 VAT category codes.
pub const VALID_VAT_CATEGORIES: &[&str] = &["S", "Z", "E", "AE", "K", "G", "O", "L", "M"];

/// VAT category codes that strictly require a 0% tax rate under EN 16931.
pub const ZERO_RATE_VAT_CATEGORIES: &[&str] = &["Z", "E", "AE", "K", "G", "O"];

/// Subset of Peppol Electronic Address Scheme (EAS) codes.
pub const VALID_PEPPOL_EAS_SCHEMES: &[&str] = &[
    "0002", "0007", "0009", "0037", "0060", "0088", "0096", "0097", "0106", "0130",
    "0135", "0142", "0151", "0183", "0184", "0188", "0190", "0191", "0192", "0193",
    "0195", "0196", "0198", "0199", "0200", "0201", "0202", "0204", "0208", "0209",
    "0210", "0211", "0212", "0213", "0215", "0216", "0221", "0230",
    "9901", "9906", "9907", "9910", "9913", "9914", "9915", "9918", "9919", "9920",
    "9922", "9923", "9924", "9925", "9926", "9927", "9928", "9929", "9930", "9931",
    "9932", "9933", "9934", "9935", "9936", "9937", "9938", "9939", "9940", "9941",
    "9942", "9943", "9944", "9945", "9946", "9947", "9948", "9949", "9950", "9951",
    "9952", "9953", "9955", "9957", "9958",
];

/// ISO 13616 IBAN country lengths.
fn iban_country_length(cc: &str) -> Option<usize> {
    match cc {
        "AL" => Some(28), "AD" => Some(24), "AT" => Some(20), "AZ" => Some(28),
        "BH" => Some(22), "BY" => Some(28), "BE" => Some(16), "BA" => Some(20),
        "BR" => Some(29), "BG" => Some(22), "CR" => Some(22), "HR" => Some(21),
        "CY" => Some(28), "CZ" => Some(24), "DK" => Some(18), "DO" => Some(28),
        "EG" => Some(29), "SV" => Some(28), "EE" => Some(20), "FO" => Some(18),
        "FI" => Some(18), "FR" => Some(27), "GE" => Some(22), "DE" => Some(22),
        "GI" => Some(23), "GR" => Some(27), "GL" => Some(18), "GT" => Some(28),
        "HU" => Some(28), "IS" => Some(26), "IQ" => Some(23), "IE" => Some(22),
        "IL" => Some(23), "IT" => Some(27), "JO" => Some(30), "KZ" => Some(20),
        "XK" => Some(20), "KW" => Some(30), "LV" => Some(21), "LB" => Some(28),
        "LY" => Some(25), "LI" => Some(21), "LT" => Some(20), "LU" => Some(20),
        "MT" => Some(31), "MR" => Some(27), "MU" => Some(30), "MD" => Some(24),
        "MC" => Some(27), "ME" => Some(22), "NL" => Some(18), "MK" => Some(19),
        "NO" => Some(15), "PK" => Some(24), "PS" => Some(29), "PL" => Some(28),
        "PT" => Some(25), "QA" => Some(29), "RO" => Some(24), "LC" => Some(32),
        "SM" => Some(27), "ST" => Some(25), "SA" => Some(24), "RS" => Some(22),
        "SC" => Some(31), "SK" => Some(24), "SI" => Some(19), "ES" => Some(24),
        "SD" => Some(18), "SE" => Some(24), "CH" => Some(21), "TN" => Some(24),
        "TR" => Some(26), "UA" => Some(29), "AE" => Some(23), "GB" => Some(22),
        "VA" => Some(22), "VG" => Some(24),
        _ => None,
    }
}

/// Validate an IBAN using ISO 13616 country length and mod-97 checksum.
pub fn validate_iban(raw: &str) -> bool {
    let cleaned: String = raw.chars().filter(|c| !c.is_whitespace()).collect();
    let upper = cleaned.to_ascii_uppercase();
    if upper.len() < 5 || upper.len() > 34 {
        return false;
    }
    let bytes = upper.as_bytes();
    if !bytes[0].is_ascii_uppercase()
        || !bytes[1].is_ascii_uppercase()
        || !bytes[2].is_ascii_digit()
        || !bytes[3].is_ascii_digit()
    {
        return false;
    }
    if !upper.chars().all(|c| c.is_ascii_alphanumeric()) {
        return false;
    }
    if let Some(expected_len) = iban_country_length(&upper[0..2]) {
        if upper.len() != expected_len {
            return false;
        }
    }
    let rearranged = format!("{}{}", &upper[4..], &upper[0..4]);
    let mut remainder: u32 = 0;
    for ch in rearranged.chars() {
        if let Some(d) = ch.to_digit(10) {
            remainder = (remainder * 10 + d) % 97;
        } else if ch.is_ascii_uppercase() {
            let val = (ch as u32) - ('A' as u32) + 10;
            remainder = (remainder * 100 + val) % 97;
        } else {
            return false;
        }
    }
    remainder == 1
}

/// Validate a BIC / SWIFT code according to ISO 9362 (8 or 11 characters).
pub fn validate_bic(raw: &str) -> bool {
    let upper = raw.trim().to_ascii_uppercase();
    let len = upper.len();
    if len != 8 && len != 11 {
        return false;
    }
    let bytes = upper.as_bytes();
    bytes[0..6].iter().all(|b| b.is_ascii_uppercase())
        && bytes[6..len].iter().all(|b| b.is_ascii_alphanumeric())
}

/// Validate a Peppol EAS EndpointID scheme identifier.
pub fn validate_peppol_eas_scheme(scheme: &str) -> bool {
    VALID_PEPPOL_EAS_SCHEMES.contains(&scheme.trim())
}

/// Validate LHDN MyInvois Tax Identification Number (TIN).
pub fn validate_myinvois_tin(raw: &str) -> bool {
    let tin = raw.trim().to_ascii_uppercase();
    if matches!(
        tin.as_str(),
        "EI00000000010" | "EI00000000020" | "EI00000000030" | "EI00000000040"
    ) {
        return true;
    }
    let prefixes = [
        "FA", "PT", "TA", "TC", "TN", "TR", "TP", "LE", "CS", "SG", "OG", "IG",
        "C", "D", "F", "J",
    ];
    for prefix in prefixes {
        if let Some(rest) = tin.strip_prefix(prefix) {
            return (10..=12).contains(&rest.len()) && rest.chars().all(|c| c.is_ascii_digit());
        }
    }
    false
}

/// Validate LHDN MyInvois party registration identifier (BRN/SSM, NRIC, PASSPORT, ARMY).
pub fn validate_myinvois_ssm(scheme: &str, value: &str) -> bool {
    let val = value.trim();
    if val.is_empty() {
        return false;
    }
    match scheme.trim().to_ascii_uppercase().as_str() {
        "BRN" | "SSM" => {
            (val.len() == 12 && val.chars().all(|c| c.is_ascii_digit()))
                || (val.len() >= 6
                    && val.len() <= 20
                    && val.chars().all(|c| c.is_ascii_alphanumeric() || c == '-'))
        }
        "NRIC" => val.len() == 12 && val.chars().all(|c| c.is_ascii_digit()),
        "PASSPORT" | "ARMY" => {
            (4..=20).contains(&val.len()) && val.chars().all(|c| c.is_ascii_alphanumeric() || c == '-')
        }
        _ => false,
    }
}

/// Validate LHDN MyInvois 5-digit MSIC code.
pub fn validate_myinvois_msic(msic: &str) -> bool {
    let s = msic.trim();
    s.len() == 5 && s.chars().all(|c| c.is_ascii_digit())
}

/// Validate LHDN MyInvois 3-digit commodity classification code.
pub fn validate_myinvois_classification(code: &str) -> bool {
    let s = code.trim();
    s.len() == 3 && s.chars().all(|c| c.is_ascii_digit())
}

/// Validate VAT category code and rate consistency.
pub fn validate_vat_category_and_rate(category: &str, rate_percent: f64) -> Result<(), &'static str> {
    let cat = category.trim().to_ascii_uppercase();
    if !VALID_VAT_CATEGORIES.contains(&cat.as_str()) {
        return Err("Invalid VAT category code");
    }
    if rate_percent < 0.0 || rate_percent > 100.0 || !rate_percent.is_finite() {
        return Err("VAT rate out of bounds");
    }
    if ZERO_RATE_VAT_CATEGORIES.contains(&cat.as_str()) && rate_percent.abs() > 0.01 {
        return Err("Zero-rate VAT category must have 0.00% rate");
    }
    Ok(())
}

/// Validate EN 16931 document monetary totals arithmetic within 0.02 tolerance.
#[allow(clippy::too_many_arguments)]
pub fn check_arithmetic_totals(
    line_sum: f64,
    doc_charges: f64,
    doc_allowances: f64,
    tax_exclusive: f64,
    tax_amount: f64,
    tax_inclusive: f64,
    prepaid: f64,
    payable: f64,
) -> Result<(), &'static str> {
    let tol = 0.02;
    let expected_tax_excl = line_sum + doc_charges - doc_allowances;
    if (expected_tax_excl - tax_exclusive).abs() > tol {
        return Err("TaxExclusiveAmount mismatch");
    }
    let expected_tax_incl = tax_exclusive + tax_amount;
    if (expected_tax_incl - tax_inclusive).abs() > tol {
        return Err("TaxInclusiveAmount mismatch");
    }
    let expected_payable = tax_inclusive - prepaid;
    if (expected_payable - payable).abs() > tol {
        return Err("PayableAmount mismatch");
    }
    Ok(())
}

/// Pure-std FIPS 180-4 SHA-256 hex digest.
pub fn sha256_hex(data: &[u8]) -> String {
    const K: [u32; 64] = [
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
    ];
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];

    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut msg = data.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0x00);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([
                chunk[i * 4],
                chunk[i * 4 + 1],
                chunk[i * 4 + 2],
                chunk[i * 4 + 3],
            ]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }

        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut hh] = h;
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);

            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }

        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }

    let mut out = String::with_capacity(64);
    for word in h {
        use std::fmt::Write;
        let _ = write!(&mut out, "{word:08x}");
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_iban_valid_and_invalid() {
        assert!(validate_iban("DE89 3704 0044 0532 0130 00"));
        assert!(validate_iban("GB29NWBK60161331926819"));
        assert!(!validate_iban("DE89370400440532013001"));
        assert!(!validate_iban("DE893704"));
    }

    #[test]
    fn test_bic_and_peppol_eas() {
        assert!(validate_bic("COBADEFFXXX"));
        assert!(validate_bic("DEUTDEFF"));
        assert!(!validate_bic("BAD123"));
        assert!(validate_peppol_eas_scheme("0088"));
        assert!(validate_peppol_eas_scheme("9930"));
        assert!(!validate_peppol_eas_scheme("0000"));
    }

    #[test]
    fn test_myinvois_validators() {
        assert!(validate_myinvois_tin("C2584563202"));
        assert!(validate_myinvois_tin("IG12345678901"));
        assert!(validate_myinvois_tin("EI00000000010"));
        assert!(!validate_myinvois_tin("INVALID123"));
        assert!(validate_myinvois_ssm("BRN", "202001012345"));
        assert!(!validate_myinvois_ssm("NRIC", "1234"));
        assert!(validate_myinvois_msic("62010"));
        assert!(!validate_myinvois_msic("6201"));
        assert!(validate_myinvois_classification("022"));
        assert!(!validate_myinvois_classification("22"));
    }

    #[test]
    fn test_vat_and_arithmetic() {
        assert!(validate_vat_category_and_rate("S", 19.0).is_ok());
        assert!(validate_vat_category_and_rate("Z", 0.0).is_ok());
        assert!(validate_vat_category_and_rate("Z", 6.0).is_err());
        assert!(check_arithmetic_totals(100.0, 10.0, 5.0, 105.0, 19.95, 124.95, 0.0, 124.95).is_ok());
        assert!(check_arithmetic_totals(100.0, 0.0, 0.0, 99.0, 0.0, 99.0, 0.0, 99.0).is_err());
    }

    #[test]
    fn test_sha256_known_vector() {
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
}
