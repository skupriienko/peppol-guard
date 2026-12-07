"""Property-based invariant tests using deterministic PRNG."""

from __future__ import annotations

import random

from peppol_en16931_guard.engine import (
    check_arithmetic_totals,
    validate_iban,
    validate_invoice_xml,
    validate_vat_category_and_rate,
)
from tests.unit.test_rules import VALID_PEPPOL_UBL


def test_property_receipt_determinism() -> None:
    first = validate_invoice_xml(VALID_PEPPOL_UBL)
    for _ in range(10):
        nxt = validate_invoice_xml(VALID_PEPPOL_UBL)
        assert nxt.receipt_sha256 == first.receipt_sha256
        assert nxt.findings == first.findings


def test_property_arithmetic_scaling_invariant() -> None:
    rng = random.Random(20260728)
    for _ in range(50):
        line_sum = round(rng.uniform(10.0, 50000.0), 2)
        charges = round(rng.uniform(0.0, 500.0), 2)
        allowances = round(rng.uniform(0.0, 100.0), 2)
        tax_excl = round(line_sum + charges - allowances, 2)
        rate = rng.choice([0.0, 6.0, 8.0, 19.0, 21.0])
        tax_amt = round(tax_excl * (rate / 100.0), 2)
        tax_incl = round(tax_excl + tax_amt, 2)
        prepaid = round(rng.uniform(0.0, tax_incl), 2)
        payable = round(tax_incl - prepaid, 2)
        assert (
            check_arithmetic_totals(
                line_sum, charges, allowances, tax_excl, tax_amt, tax_incl, prepaid, payable
            )
            is None
        )


def test_property_single_digit_iban_corruption_detected() -> None:
    valid_ibans = [
        "DE89370400440532013000",
        "GB29NWBK60161331926819",
        "FR1420041010050500013M02606",
    ]
    for iban in valid_ibans:
        assert validate_iban(iban) is True
        for idx in range(2, len(iban)):
            if iban[idx].isdigit():
                new_digit = str((int(iban[idx]) + 1) % 10)
                mutated = iban[:idx] + new_digit + iban[idx + 1 :]
                assert validate_iban(mutated) is False


def test_property_zero_rate_vat_categories_reject_nonzero() -> None:
    for cat in ("Z", "E", "AE", "K", "G", "O"):
        assert validate_vat_category_and_rate(cat, 0.0) is None
        assert validate_vat_category_and_rate(cat, 0.5) is not None
