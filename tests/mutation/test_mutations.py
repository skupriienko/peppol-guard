"""Mutation tests verifying each deterministic rule catches targeted faults."""

from __future__ import annotations

from peppol_en16931_guard.engine import validate_invoice_xml
from peppol_en16931_guard.models import ComplianceProfile
from tests.unit.test_rules import VALID_MYINVOIS_UBL, VALID_PEPPOL_UBL


def test_mutation_missing_invoice_id_triggers_card_01() -> None:
    mutated = VALID_PEPPOL_UBL.replace("<cbc:ID>INV-2026-001</cbc:ID>", "")
    report = validate_invoice_xml(mutated)
    assert report.valid is False
    assert any(
        f.rule_id == "EN16931-CARD-01" and f.business_term == "BT-1"
        for f in report.findings
    )


def test_mutation_zero_rate_category_with_tax_triggers_vat_02() -> None:
    mutated = VALID_PEPPOL_UBL.replace("<cbc:ID>S</cbc:ID>", "<cbc:ID>Z</cbc:ID>")
    report = validate_invoice_xml(mutated)
    assert report.valid is False
    assert any(f.rule_id == "EN16931-VAT-02" for f in report.findings)


def test_mutation_payable_mismatch_triggers_vat_02() -> None:
    mutated = VALID_PEPPOL_UBL.replace(
        '<cbc:PayableAmount currencyID="EUR">119.00</cbc:PayableAmount>',
        '<cbc:PayableAmount currencyID="EUR">999.00</cbc:PayableAmount>',
    )
    report = validate_invoice_xml(mutated)
    assert report.valid is False
    assert any(f.rule_id == "EN16931-VAT-02" for f in report.findings)


def test_mutation_bad_iban_and_eas_scheme_trigger_id_03() -> None:
    mutated = VALID_PEPPOL_UBL.replace("DE89370400440532013000", "DE89370400440532013099")
    mutated = mutated.replace('schemeID="0088"', 'schemeID="0000"')
    report = validate_invoice_xml(mutated)
    assert report.valid is False
    id_findings = [f for f in report.findings if f.rule_id == "PEPPOL-ID-03"]
    assert len(id_findings) >= 2


def test_mutation_myinvois_tin_msic_classification_trigger_myinvois_04() -> None:
    mutated = VALID_MYINVOIS_UBL.replace("C2584563202", "BADTIN")
    mutated = mutated.replace("62010", "620")
    mutated = mutated.replace(
        "<cbc:ItemClassificationCode>022</cbc:ItemClassificationCode>",
        "<cbc:ItemClassificationCode>XX</cbc:ItemClassificationCode>",
    )
    report = validate_invoice_xml(mutated, profile=ComplianceProfile.MYINVOIS)
    assert report.valid is False
    my_findings = [f for f in report.findings if f.rule_id == "MYINVOIS-04"]
    assert len(my_findings) >= 3


def test_mutation_negative_unit_price_triggers_curr_prec_07() -> None:
    mutated = VALID_PEPPOL_UBL.replace(
        '<cbc:PriceAmount currencyID="EUR">50.00</cbc:PriceAmount>',
        '<cbc:PriceAmount currencyID="EUR">-50.00</cbc:PriceAmount>',
    )
    report = validate_invoice_xml(mutated)
    assert report.valid is False
    assert any(f.rule_id == "CURR-PREC-07" for f in report.findings)
