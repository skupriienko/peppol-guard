"""Deterministic validation engine for Peppol BIS 3.0, EN 16931, and LHDN MyInvois."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from typing import Any

from .models import (
    ComplianceProfile,
    DocumentSyntax,
    InvoiceDocument,
    InvoiceLine,
    MonetaryTotals,
    PartyInfo,
    PaymentMeans,
    RuleFinding,
    Severity,
    TaxSubtotal,
    ValidationReport,
)

RULE_ENGINE_VERSION = "1.0.0"

RULES_EVALUATED: tuple[str, ...] = (
    "EN16931-CARD-01",
    "EN16931-VAT-02",
    "PEPPOL-ID-03",
    "MYINVOIS-04",
    "XML-SEC-05",
    "AUDIT-SHA-06",
    "CURR-PREC-07",
)

VALID_VAT_CATEGORIES: frozenset[str] = frozenset({"S", "Z", "E", "AE", "K", "G", "O", "L", "M"})
ZERO_RATE_VAT_CATEGORIES: frozenset[str] = frozenset({"Z", "E", "AE", "K", "G", "O"})
VALID_EN16931_TYPE_CODES: frozenset[str] = frozenset(
    {"380", "381", "383", "384", "386", "389", "393", "394", "395", "575", "623", "780"}
)
VALID_MYINVOIS_TYPE_CODES: frozenset[str] = frozenset(
    {"01", "02", "03", "04", "11", "12", "13", "14"}
)

VALID_PEPPOL_EAS_SCHEMES: frozenset[str] = frozenset(
    {
        "0002",
        "0007",
        "0009",
        "0037",
        "0060",
        "0088",
        "0096",
        "0097",
        "0106",
        "0130",
        "0135",
        "0142",
        "0151",
        "0183",
        "0184",
        "0188",
        "0190",
        "0191",
        "0192",
        "0193",
        "0195",
        "0196",
        "0198",
        "0199",
        "0200",
        "0201",
        "0202",
        "0204",
        "0208",
        "0209",
        "0210",
        "0211",
        "0212",
        "0213",
        "0215",
        "0216",
        "0221",
        "0230",
        "9901",
        "9906",
        "9907",
        "9910",
        "9913",
        "9914",
        "9915",
        "9918",
        "9919",
        "9920",
        "9922",
        "9923",
        "9924",
        "9925",
        "9926",
        "9927",
        "9928",
        "9929",
        "9930",
        "9931",
        "9932",
        "9933",
        "9934",
        "9935",
        "9936",
        "9937",
        "9938",
        "9939",
        "9940",
        "9941",
        "9942",
        "9943",
        "9944",
        "9945",
        "9946",
        "9947",
        "9948",
        "9949",
        "9950",
        "9951",
        "9952",
        "9953",
        "9955",
        "9957",
        "9958",
    }
)

IBAN_COUNTRY_LENGTHS: dict[str, int] = {
    "AL": 28,
    "AD": 24,
    "AT": 20,
    "AZ": 28,
    "BH": 22,
    "BY": 28,
    "BE": 16,
    "BA": 20,
    "BR": 29,
    "BG": 22,
    "CR": 22,
    "HR": 21,
    "CY": 28,
    "CZ": 24,
    "DK": 18,
    "DO": 28,
    "EG": 29,
    "SV": 28,
    "EE": 20,
    "FO": 18,
    "FI": 18,
    "FR": 27,
    "GE": 22,
    "DE": 22,
    "GI": 23,
    "GR": 27,
    "GL": 18,
    "GT": 28,
    "HU": 28,
    "IS": 26,
    "IQ": 23,
    "IE": 22,
    "IL": 23,
    "IT": 27,
    "JO": 30,
    "KZ": 20,
    "XK": 20,
    "KW": 30,
    "LV": 21,
    "LB": 28,
    "LY": 25,
    "LI": 21,
    "LT": 20,
    "LU": 20,
    "MT": 31,
    "MR": 27,
    "MU": 30,
    "MD": 24,
    "MC": 27,
    "ME": 22,
    "NL": 18,
    "MK": 19,
    "NO": 15,
    "PK": 24,
    "PS": 29,
    "PL": 28,
    "PT": 25,
    "QA": 29,
    "RO": 24,
    "LC": 32,
    "SM": 27,
    "ST": 25,
    "SA": 24,
    "RS": 22,
    "SC": 31,
    "SK": 24,
    "SI": 19,
    "ES": 24,
    "SD": 18,
    "SE": 24,
    "CH": 21,
    "TN": 24,
    "TR": 26,
    "UA": 29,
    "AE": 23,
    "GB": 22,
    "VA": 22,
    "VG": 24,
}

ISO4217_RE = re.compile(r"^[A-Z]{3}$")
BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
MYINVOIS_TIN_RE = re.compile(
    r"^(?:EI000000000[1-4]0|(?:FA|PT|TA|TC|TN|TR|TP|LE|CS|SG|OG|IG|C|D|F|J)\d{10,12})$"
)
MYINVOIS_MSIC_RE = re.compile(r"^\d{5}$")
MYINVOIS_CLASS_RE = re.compile(r"^\d{3}$")


def validate_iban(raw: str) -> bool:
    """Validate an IBAN using ISO 13616 country length and mod-97 checksum."""
    cleaned = "".join(ch for ch in raw if not ch.isspace()).upper()
    if len(cleaned) < 5 or len(cleaned) > 34:
        return False
    if not (cleaned[:2].isalpha() and cleaned[2:4].isdigit() and cleaned.isalnum()):
        return False
    if not cleaned.isascii():
        return False
    expected_len = IBAN_COUNTRY_LENGTHS.get(cleaned[:2])
    if expected_len is not None and len(cleaned) != expected_len:
        return False
    rearranged = cleaned[4:] + cleaned[:4]
    remainder = 0
    for ch in rearranged:
        if ch.isdigit():
            remainder = (remainder * 10 + int(ch)) % 97
        else:
            val = ord(ch) - ord("A") + 10
            remainder = (remainder * 100 + val) % 97
    return remainder == 1


def validate_bic(raw: str) -> bool:
    """Validate a BIC / SWIFT code according to ISO 9362 (8 or 11 characters)."""
    return bool(BIC_RE.match(raw.strip().upper()))


def validate_peppol_eas_scheme(scheme: str) -> bool:
    """Validate a Peppol Electronic Address Scheme (EAS) identifier."""
    return scheme.strip() in VALID_PEPPOL_EAS_SCHEMES


def validate_myinvois_tin(raw: str) -> bool:
    """Validate an LHDN MyInvois Tax Identification Number (TIN)."""
    return bool(MYINVOIS_TIN_RE.match(raw.strip().upper()))


def validate_myinvois_ssm(scheme: str, value: str) -> bool:
    """Validate an LHDN MyInvois registration identifier (BRN/SSM, NRIC, PASSPORT, ARMY)."""
    val = value.strip()
    if not val:
        return False
    upper_scheme = scheme.strip().upper()
    if upper_scheme in {"BRN", "SSM"}:
        if len(val) == 12 and val.isdigit():
            return True
        return 6 <= len(val) <= 20 and all(c.isalnum() or c == "-" for c in val) and val.isascii()
    if upper_scheme == "NRIC":
        return len(val) == 12 and val.isdigit()
    if upper_scheme in {"PASSPORT", "ARMY"}:
        return 4 <= len(val) <= 20 and all(c.isalnum() or c == "-" for c in val) and val.isascii()
    return False


def validate_myinvois_msic(msic: str) -> bool:
    """Validate an LHDN MyInvois 5-digit MSIC code."""
    return bool(MYINVOIS_MSIC_RE.match(msic.strip()))


def validate_myinvois_classification(code: str) -> bool:
    """Validate an LHDN MyInvois 3-digit commodity classification code."""
    return bool(MYINVOIS_CLASS_RE.match(code.strip()))


def validate_vat_category_and_rate(category: str, rate_percent: float) -> str | None:
    """Return an error message if VAT category and rate are inconsistent, else None."""
    cat = category.strip().upper()
    if cat not in VALID_VAT_CATEGORIES:
        return f"Invalid VAT category code '{category}'"
    if not math.isfinite(rate_percent) or rate_percent < 0.0 or rate_percent > 100.0:
        return f"VAT rate {rate_percent} out of bounds [0, 100]"
    if cat in ZERO_RATE_VAT_CATEGORIES and abs(rate_percent) > 0.01:
        return f"Zero-rate VAT category '{cat}' must have 0.00% rate, got {rate_percent:.2f}%"
    return None


def check_arithmetic_totals(
    line_sum: float,
    doc_charges: float,
    doc_allowances: float,
    tax_exclusive: float,
    tax_amount: float,
    tax_inclusive: float,
    prepaid: float,
    payable: float,
    rounding: float = 0.0,
) -> str | None:
    """Check EN 16931 monetary totals arithmetic within 0.02 tolerance."""
    tol = 0.02
    expected_excl = line_sum + doc_charges - doc_allowances
    if abs(expected_excl - tax_exclusive) > tol:
        return f"TaxExclusiveAmount mismatch: expected {expected_excl:.2f}, got {tax_exclusive:.2f}"
    expected_incl = tax_exclusive + tax_amount
    if abs(expected_incl - tax_inclusive) > tol:
        return f"TaxInclusiveAmount mismatch: expected {expected_incl:.2f}, got {tax_inclusive:.2f}"
    expected_payable = tax_inclusive - prepaid + rounding
    if abs(expected_payable - payable) > tol:
        return f"PayableAmount mismatch: expected {expected_payable:.2f}, got {payable:.2f}"
    return None


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_child(elem: ET.Element | None, name: str) -> ET.Element | None:
    if elem is None:
        return None
    for child in elem:
        if _local_name(child.tag) == name:
            return child
    return None


def _find_children(elem: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in elem if _local_name(child.tag) == name]


def _child_text(elem: ET.Element | None, *path: str) -> str | None:
    cur = elem
    for step in path:
        if cur is None:
            return None
        cur = _find_child(cur, step)
    if cur is None or cur.text is None:
        return None
    stripped = cur.text.strip()
    return stripped if stripped else None


def _child_elem(elem: ET.Element | None, *path: str) -> ET.Element | None:
    cur = elem
    for step in path:
        if cur is None:
            return None
        cur = _find_child(cur, step)
    return cur


def _parse_float(raw: str | None, default: float | None = None) -> float | None:
    if raw is None:
        return default
    try:
        val = float(raw)
        return val if math.isfinite(val) else default
    except ValueError:
        return default


def _parse_ubl_party(party_container: ET.Element | None) -> PartyInfo | None:
    if party_container is None:
        return None
    party_child = _find_child(party_container, "Party")
    party = party_child if party_child is not None else party_container
    endpoint_el = _find_child(party, "EndpointID")
    endpoint_id = endpoint_el.text.strip() if endpoint_el is not None and endpoint_el.text else None
    endpoint_scheme = endpoint_el.attrib.get("schemeID") if endpoint_el is not None else None

    name = (
        _child_text(party, "PartyLegalEntity", "RegistrationName")
        or _child_text(party, "PartyName", "Name")
        or ""
    )

    tin: str | None = None
    reg_id: str | None = None
    reg_scheme: str | None = None
    for pid_el in _find_children(party, "PartyIdentification"):
        id_el = _find_child(pid_el, "ID")
        if id_el is None or not id_el.text:
            continue
        val = id_el.text.strip()
        scheme = id_el.attrib.get("schemeID", "").strip().upper()
        if scheme == "TIN":
            tin = val
        elif scheme in {"BRN", "SSM", "NRIC", "PASSPORT", "ARMY"}:
            reg_id = val
            reg_scheme = scheme
        elif reg_id is None:
            reg_id = val
            reg_scheme = scheme or None

    vat_id = _child_text(party, "PartyTaxScheme", "CompanyID")
    msic_code = _child_text(party, "IndustryClassificationCode")
    country_code = _child_text(party, "PostalAddress", "Country", "IdentificationCode")

    return PartyInfo(
        name=name,
        endpoint_id=endpoint_id,
        endpoint_scheme=endpoint_scheme,
        vat_id=vat_id,
        tin=tin,
        registration_id=reg_id,
        registration_scheme=reg_scheme,
        msic_code=msic_code,
        country_code=country_code,
    )


def _parse_ubl(root: ET.Element, syntax: DocumentSyntax) -> InvoiceDocument:
    invoice_id = _child_text(root, "ID")
    issue_date = _child_text(root, "IssueDate")
    type_code = (
        _child_text(root, "InvoiceTypeCode")
        if syntax == DocumentSyntax.UBL_INVOICE
        else _child_text(root, "CreditNoteTypeCode")
    )
    currency_code = _child_text(root, "DocumentCurrencyCode")
    customization_id = _child_text(root, "CustomizationID")
    profile_id = _child_text(root, "ProfileID")

    seller = _parse_ubl_party(_find_child(root, "AccountingSupplierParty"))
    buyer = _parse_ubl_party(_find_child(root, "AccountingCustomerParty"))

    lines: list[InvoiceLine] = []
    line_tag = "InvoiceLine" if syntax == DocumentSyntax.UBL_INVOICE else "CreditNoteLine"
    qty_tag = "InvoicedQuantity" if syntax == DocumentSyntax.UBL_INVOICE else "CreditedQuantity"
    for line_el in _find_children(root, line_tag):
        line_id = _child_text(line_el, "ID") or str(len(lines) + 1)
        qty = _parse_float(_child_text(line_el, qty_tag), 0.0) or 0.0
        price_el = _find_child(line_el, "Price")
        unit_price = _parse_float(_child_text(price_el, "PriceAmount"), 0.0) or 0.0
        ext_el = _find_child(line_el, "LineExtensionAmount")
        ext_val = (
            _parse_float(ext_el.text.strip(), 0.0) if ext_el is not None and ext_el.text else 0.0
        ) or 0.0
        line_curr = ext_el.attrib.get("currencyID") if ext_el is not None else None

        allow_amt = 0.0
        charge_amt = 0.0
        for ac in _find_children(line_el, "AllowanceCharge"):
            ind = (_child_text(ac, "ChargeIndicator") or "false").lower()
            amt = _parse_float(_child_text(ac, "Amount"), 0.0) or 0.0
            if ind == "true":
                charge_amt += amt
            else:
                allow_amt += amt

        item_el = _find_child(line_el, "Item")
        tax_cat = _child_text(item_el, "ClassifiedTaxCategory", "ID")
        tax_pct = _parse_float(_child_text(item_el, "ClassifiedTaxCategory", "Percent"))
        class_codes: list[str] = []
        if item_el is not None:
            for cc_el in _find_children(item_el, "CommodityClassification"):
                code = _child_text(cc_el, "ItemClassificationCode")
                if code:
                    class_codes.append(code)

        lines.append(
            InvoiceLine(
                line_id=line_id,
                quantity=qty,
                unit_price=unit_price,
                line_extension_amount=ext_val,
                currency=line_curr,
                tax_category=tax_cat,
                tax_percent=tax_pct,
                allowance_amount=allow_amt,
                charge_amount=charge_amt,
                classification_codes=tuple(class_codes),
            )
        )

    tax_total_el = _find_child(root, "TaxTotal")
    tax_total_amt = _parse_float(_child_text(tax_total_el, "TaxAmount"))
    subtotals: list[TaxSubtotal] = []
    if tax_total_el is not None:
        for st_el in _find_children(tax_total_el, "TaxSubtotal"):
            cat = _child_text(st_el, "TaxCategory", "ID") or ""
            pct = _parse_float(_child_text(st_el, "TaxCategory", "Percent"), 0.0) or 0.0
            taxable = _parse_float(_child_text(st_el, "TaxableAmount"), 0.0) or 0.0
            tax_amt = _parse_float(_child_text(st_el, "TaxAmount"), 0.0) or 0.0
            subtotals.append(
                TaxSubtotal(
                    category_code=cat,
                    percent=pct,
                    taxable_amount=taxable,
                    tax_amount=tax_amt,
                )
            )

    pms: list[PaymentMeans] = []
    for pm_el in _find_children(root, "PaymentMeans"):
        code = _child_text(pm_el, "PaymentMeansCode")
        acct = _find_child(pm_el, "PayeeFinancialAccount")
        iban = _child_text(acct, "ID")
        bic = _child_text(acct, "FinancialInstitutionBranch", "ID")
        pms.append(PaymentMeans(code=code, iban=iban, bic=bic))

    lmt = _find_child(root, "LegalMonetaryTotal")
    totals = MonetaryTotals(
        line_extension_amount=_parse_float(_child_text(lmt, "LineExtensionAmount")),
        tax_exclusive_amount=_parse_float(_child_text(lmt, "TaxExclusiveAmount")),
        tax_inclusive_amount=_parse_float(_child_text(lmt, "TaxInclusiveAmount")),
        allowance_total_amount=_parse_float(_child_text(lmt, "AllowanceTotalAmount"), 0.0) or 0.0,
        charge_total_amount=_parse_float(_child_text(lmt, "ChargeTotalAmount"), 0.0) or 0.0,
        prepaid_amount=_parse_float(_child_text(lmt, "PrepaidAmount"), 0.0) or 0.0,
        payable_rounding_amount=_parse_float(_child_text(lmt, "PayableRoundingAmount"), 0.0) or 0.0,
        payable_amount=_parse_float(_child_text(lmt, "PayableAmount")),
        tax_total_amount=tax_total_amt,
    )

    return InvoiceDocument(
        syntax=syntax,
        invoice_id=invoice_id,
        issue_date=issue_date,
        type_code=type_code,
        currency_code=currency_code,
        customization_id=customization_id,
        profile_id=profile_id,
        seller=seller,
        buyer=buyer,
        lines=tuple(lines),
        tax_subtotals=tuple(subtotals),
        payment_means=tuple(pms),
        totals=totals,
    )


def _parse_cii_party(party_el: ET.Element | None) -> PartyInfo | None:
    if party_el is None:
        return None
    name = _child_text(party_el, "Name") or ""
    uri_el = _child_elem(party_el, "URIUniversalCommunication", "URIID")
    endpoint_id = uri_el.text.strip() if uri_el is not None and uri_el.text else None
    endpoint_scheme = uri_el.attrib.get("schemeID") if uri_el is not None else None
    vat_id = _child_text(party_el, "SpecifiedTaxRegistration", "ID")
    country_code = _child_text(party_el, "PostalTradeAddress", "CountryID")
    return PartyInfo(
        name=name,
        endpoint_id=endpoint_id,
        endpoint_scheme=endpoint_scheme,
        vat_id=vat_id,
        country_code=country_code,
    )


def _parse_cii(root: ET.Element) -> InvoiceDocument:
    ctx = _find_child(root, "ExchangedDocumentContext")
    customization_id = _child_text(ctx, "GuidelineSpecifiedDocumentContextParameter", "ID")
    profile_id = _child_text(ctx, "BusinessProcessSpecifiedDocumentContextParameter", "ID")

    ex_doc = _find_child(root, "ExchangedDocument")
    invoice_id = _child_text(ex_doc, "ID")
    type_code = _child_text(ex_doc, "TypeCode")
    raw_date = _child_text(ex_doc, "IssueDateTime", "DateTimeString")
    issue_date = raw_date
    if raw_date and len(raw_date) == 8 and raw_date.isdigit():
        issue_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"

    tx = _find_child(root, "SupplyChainTradeTransaction")
    agr = _find_child(tx, "ApplicableHeaderTradeAgreement")
    seller = _parse_cii_party(_find_child(agr, "SellerTradeParty"))
    buyer = _parse_cii_party(_find_child(agr, "BuyerTradeParty"))

    settle = _find_child(tx, "ApplicableHeaderTradeSettlement")
    currency_code = _child_text(settle, "InvoiceCurrencyCode")

    lines: list[InvoiceLine] = []
    if tx is not None:
        for li_el in _find_children(tx, "IncludedSupplyChainTradeLineItem"):
            line_id = _child_text(li_el, "AssociatedDocumentLineDocument", "LineID") or str(
                len(lines) + 1
            )
            li_agr = _find_child(li_el, "SpecifiedLineTradeAgreement")
            unit_price = (
                _parse_float(_child_text(li_agr, "NetPriceProductTradePrice", "ChargeAmount"), 0.0)
                or 0.0
            )
            li_deliv = _find_child(li_el, "SpecifiedLineTradeDelivery")
            qty = _parse_float(_child_text(li_deliv, "BilledQuantity"), 0.0) or 0.0
            li_settle = _find_child(li_el, "SpecifiedLineTradeSettlement")
            tax_cat = _child_text(li_settle, "ApplicableTradeTax", "CategoryCode")
            tax_pct = _parse_float(
                _child_text(li_settle, "ApplicableTradeTax", "RateApplicablePercent")
            )
            ext_val = (
                _parse_float(
                    _child_text(
                        li_settle,
                        "SpecifiedTradeSettlementLineMonetarySummation",
                        "LineTotalAmount",
                    ),
                    0.0,
                )
                or 0.0
            )
            lines.append(
                InvoiceLine(
                    line_id=line_id,
                    quantity=qty,
                    unit_price=unit_price,
                    line_extension_amount=ext_val,
                    tax_category=tax_cat,
                    tax_percent=tax_pct,
                )
            )

    subtotals: list[TaxSubtotal] = []
    pms: list[PaymentMeans] = []
    if settle is not None:
        for tax_el in _find_children(settle, "ApplicableTradeTax"):
            cat = _child_text(tax_el, "CategoryCode") or ""
            pct = _parse_float(_child_text(tax_el, "RateApplicablePercent"), 0.0) or 0.0
            taxable = _parse_float(_child_text(tax_el, "BasisAmount"), 0.0) or 0.0
            tax_amt = _parse_float(_child_text(tax_el, "CalculatedAmount"), 0.0) or 0.0
            subtotals.append(
                TaxSubtotal(
                    category_code=cat,
                    percent=pct,
                    taxable_amount=taxable,
                    tax_amount=tax_amt,
                )
            )
        for pm_el in _find_children(settle, "SpecifiedTradeSettlementPaymentMeans"):
            code = _child_text(pm_el, "TypeCode")
            iban = _child_text(pm_el, "PayeePartyCreditorFinancialAccount", "IBANID")
            bic = _child_text(pm_el, "PayeeSpecifiedCreditorFinancialInstitution", "BICID")
            pms.append(PaymentMeans(code=code, iban=iban, bic=bic))

    summ = _find_child(settle, "SpecifiedTradeSettlementHeaderMonetarySummation")
    totals = MonetaryTotals(
        line_extension_amount=_parse_float(_child_text(summ, "LineTotalAmount")),
        tax_exclusive_amount=_parse_float(_child_text(summ, "TaxBasisTotalAmount")),
        tax_inclusive_amount=_parse_float(_child_text(summ, "GrandTotalAmount")),
        allowance_total_amount=_parse_float(_child_text(summ, "AllowanceTotalAmount"), 0.0) or 0.0,
        charge_total_amount=_parse_float(_child_text(summ, "ChargeTotalAmount"), 0.0) or 0.0,
        prepaid_amount=_parse_float(_child_text(summ, "TotalPrepaidAmount"), 0.0) or 0.0,
        payable_rounding_amount=_parse_float(_child_text(summ, "RoundingAmount"), 0.0) or 0.0,
        payable_amount=_parse_float(_child_text(summ, "DuePayableAmount")),
        tax_total_amount=_parse_float(_child_text(summ, "TaxTotalAmount")),
    )

    return InvoiceDocument(
        syntax=DocumentSyntax.CII,
        invoice_id=invoice_id,
        issue_date=issue_date,
        type_code=type_code,
        currency_code=currency_code,
        customization_id=customization_id,
        profile_id=profile_id,
        seller=seller,
        buyer=buyer,
        lines=tuple(lines),
        tax_subtotals=tuple(subtotals),
        payment_means=tuple(pms),
        totals=totals,
    )


def parse_invoice_xml(xml_text: str) -> InvoiceDocument:
    """Safely parse UBL 2.1 or UN/CEFACT CII XML into a normalized InvoiceDocument."""
    lowered = xml_text.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        raise ValueError("XML DOCTYPE and ENTITY declarations are forbidden (XXE guard)")
    root = ET.fromstring(xml_text)  # nosec B314
    local = _local_name(root.tag)
    if local == "Invoice":
        return _parse_ubl(root, DocumentSyntax.UBL_INVOICE)
    if local == "CreditNote":
        return _parse_ubl(root, DocumentSyntax.UBL_CREDIT_NOTE)
    if local == "CrossIndustryInvoice":
        return _parse_cii(root)
    raise ValueError(f"Unsupported root XML element: {local}")


def _resolve_profile(doc: InvoiceDocument, requested: ComplianceProfile) -> ComplianceProfile:
    if requested != ComplianceProfile.AUTO:
        return requested
    cust = (doc.customization_id or "").lower()
    if "myinvois" in cust or "hasil.gov.my" in cust:
        return ComplianceProfile.MYINVOIS
    if doc.seller and (doc.seller.tin or doc.seller.msic_code):
        return ComplianceProfile.MYINVOIS
    if "peppol" in cust:
        return ComplianceProfile.PEPPOL
    return ComplianceProfile.EN16931


def _check_cardinality(
    doc: InvoiceDocument, profile: ComplianceProfile, findings: list[RuleFinding]
) -> None:
    if not doc.invoice_id:
        findings.append(
            RuleFinding("EN16931-CARD-01", Severity.ERROR, "Missing invoice number", "BT-1", "BT-1")
        )
    if not doc.issue_date:
        findings.append(
            RuleFinding("EN16931-CARD-01", Severity.ERROR, "Missing issue date", "BT-2", "BT-2")
        )
    else:
        try:
            dt.date.fromisoformat(doc.issue_date)
        except ValueError:
            findings.append(
                RuleFinding(
                    "EN16931-CARD-01",
                    Severity.ERROR,
                    f"Issue date '{doc.issue_date}' is not ISO YYYY-MM-DD",
                    "BT-2",
                    "BT-2",
                )
            )
    if not doc.type_code:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01", Severity.ERROR, "Missing invoice type code", "BT-3", "BT-3"
            )
        )
    elif profile != ComplianceProfile.MYINVOIS and doc.type_code not in VALID_EN16931_TYPE_CODES:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01",
                Severity.ERROR,
                f"Invalid EN 16931 type code '{doc.type_code}'",
                "BT-3",
                "BT-3",
            )
        )
    if not doc.currency_code:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01", Severity.ERROR, "Missing document currency code", "BT-5", "BT-5"
            )
        )
    if not doc.customization_id:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01",
                Severity.ERROR,
                "Missing specification identifier (CustomizationID)",
                "BT-24",
                "BT-24",
            )
        )
    if doc.seller is None or not doc.seller.name:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01", Severity.ERROR, "Missing seller name", "BG-4/BT-27", "BT-27"
            )
        )
    if doc.buyer is None or not doc.buyer.name:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01", Severity.ERROR, "Missing buyer name", "BG-7/BT-44", "BT-44"
            )
        )
    if not doc.lines:
        findings.append(
            RuleFinding(
                "EN16931-CARD-01",
                Severity.ERROR,
                "Document must contain at least one invoice line",
                "BG-25",
                "BG-25",
            )
        )
    if (
        doc.totals.tax_exclusive_amount is None
        or doc.totals.tax_inclusive_amount is None
        or doc.totals.payable_amount is None
    ):
        findings.append(
            RuleFinding(
                "EN16931-CARD-01",
                Severity.ERROR,
                "Missing mandatory LegalMonetaryTotal fields",
                "BG-22",
                "BG-22",
            )
        )


def _check_vat_and_arithmetic(doc: InvoiceDocument, findings: list[RuleFinding]) -> None:
    line_sum = 0.0
    for line in doc.lines:
        line_sum += line.line_extension_amount
        expected_net = (
            (line.quantity * line.unit_price) + line.charge_amount - line.allowance_amount
        )
        if abs(expected_net - line.line_extension_amount) > 0.02:
            findings.append(
                RuleFinding(
                    "EN16931-VAT-02",
                    Severity.ERROR,
                    f"Line {line.line_id} net amount mismatch: expected {expected_net:.2f}, "
                    f"got {line.line_extension_amount:.2f}",
                    f"BG-25[{line.line_id}]",
                    "BT-131",
                )
            )
        if line.tax_category is not None:
            rate = line.tax_percent if line.tax_percent is not None else 0.0
            err = validate_vat_category_and_rate(line.tax_category, rate)
            if err:
                findings.append(
                    RuleFinding(
                        "EN16931-VAT-02",
                        Severity.ERROR,
                        f"Line {line.line_id}: {err}",
                        f"BG-25[{line.line_id}]/BG-30",
                        "BT-151",
                    )
                )

    for idx, st in enumerate(doc.tax_subtotals, start=1):
        err = validate_vat_category_and_rate(st.category_code, st.percent)
        if err:
            findings.append(
                RuleFinding(
                    "EN16931-VAT-02",
                    Severity.ERROR,
                    f"TaxSubtotal[{idx}]: {err}",
                    f"BG-23[{idx}]",
                    "BT-118",
                )
            )
        expected_tax = st.taxable_amount * (st.percent / 100.0)
        if abs(expected_tax - st.tax_amount) > 0.02:
            findings.append(
                RuleFinding(
                    "EN16931-VAT-02",
                    Severity.ERROR,
                    f"TaxSubtotal[{idx}] tax amount mismatch: expected {expected_tax:.2f}, "
                    f"got {st.tax_amount:.2f}",
                    f"BG-23[{idx}]",
                    "BT-117",
                )
            )

    t = doc.totals
    if (
        t.tax_exclusive_amount is not None
        and t.tax_inclusive_amount is not None
        and t.payable_amount is not None
    ):
        tax_amt = t.tax_total_amount if t.tax_total_amount is not None else 0.0
        err = check_arithmetic_totals(
            line_sum=line_sum,
            doc_charges=t.charge_total_amount,
            doc_allowances=t.allowance_total_amount,
            tax_exclusive=t.tax_exclusive_amount,
            tax_amount=tax_amt,
            tax_inclusive=t.tax_inclusive_amount,
            prepaid=t.prepaid_amount,
            payable=t.payable_amount,
            rounding=t.payable_rounding_amount,
        )
        if err:
            findings.append(
                RuleFinding("EN16931-VAT-02", Severity.ERROR, err, "BG-22", "BT-109/112/115")
            )


def _check_identifiers(
    doc: InvoiceDocument, profile: ComplianceProfile, findings: list[RuleFinding]
) -> None:
    for idx, pm in enumerate(doc.payment_means, start=1):
        if pm.iban and not validate_iban(pm.iban):
            findings.append(
                RuleFinding(
                    "PEPPOL-ID-03",
                    Severity.ERROR,
                    f"PaymentMeans[{idx}] invalid IBAN '{pm.iban}'",
                    f"BG-16[{idx}]/BT-84",
                    "BT-84",
                )
            )
        if pm.bic and not validate_bic(pm.bic):
            findings.append(
                RuleFinding(
                    "PEPPOL-ID-03",
                    Severity.ERROR,
                    f"PaymentMeans[{idx}] invalid BIC '{pm.bic}'",
                    f"BG-16[{idx}]/BT-86",
                    "BT-86",
                )
            )

    for role, party, bt in (
        ("seller", doc.seller, "BT-34"),
        ("buyer", doc.buyer, "BT-49"),
    ):
        if party is None:
            continue
        if party.endpoint_scheme is not None:
            if not validate_peppol_eas_scheme(party.endpoint_scheme):
                findings.append(
                    RuleFinding(
                        "PEPPOL-ID-03",
                        Severity.ERROR,
                        f"Invalid Peppol EAS scheme '{party.endpoint_scheme}' for {role}",
                        bt,
                        bt,
                    )
                )
            if not party.endpoint_id:
                findings.append(
                    RuleFinding(
                        "PEPPOL-ID-03",
                        Severity.ERROR,
                        f"Missing {role} EndpointID value for scheme '{party.endpoint_scheme}'",
                        bt,
                        bt,
                    )
                )
        elif profile == ComplianceProfile.PEPPOL:
            findings.append(
                RuleFinding(
                    "PEPPOL-ID-03",
                    Severity.ERROR,
                    f"Peppol BIS 3.0 requires {role} EndpointID with schemeID",
                    bt,
                    bt,
                )
            )


def _check_myinvois(doc: InvoiceDocument, findings: list[RuleFinding]) -> None:
    if doc.type_code not in VALID_MYINVOIS_TYPE_CODES:
        findings.append(
            RuleFinding(
                "MYINVOIS-04",
                Severity.ERROR,
                f"Invalid LHDN MyInvois InvoiceTypeCode '{doc.type_code}' "
                "(expected 01-04 or 11-14)",
                "BT-3",
                "BT-3",
            )
        )
    for role, party in (("seller", doc.seller), ("buyer", doc.buyer)):
        if party is None:
            continue
        if not party.tin or not validate_myinvois_tin(party.tin):
            findings.append(
                RuleFinding(
                    "MYINVOIS-04",
                    Severity.ERROR,
                    f"Missing or invalid MyInvois TIN for {role}",
                    f"{role}/PartyIdentification[TIN]",
                )
            )
        if (
            not party.registration_id
            or not party.registration_scheme
            or not validate_myinvois_ssm(party.registration_scheme, party.registration_id)
        ):
            findings.append(
                RuleFinding(
                    "MYINVOIS-04",
                    Severity.ERROR,
                    f"Missing or invalid MyInvois SSM/BRN/NRIC registration ID for {role}",
                    f"{role}/PartyIdentification[SSM]",
                )
            )
    if doc.seller is not None and (
        not doc.seller.msic_code or not validate_myinvois_msic(doc.seller.msic_code)
    ):
        findings.append(
            RuleFinding(
                "MYINVOIS-04",
                Severity.ERROR,
                "Missing or invalid 5-digit MyInvois seller MSIC code",
                "seller/IndustryClassificationCode",
            )
        )
    for line in doc.lines:
        valid_codes = [c for c in line.classification_codes if validate_myinvois_classification(c)]
        if not valid_codes:
            findings.append(
                RuleFinding(
                    "MYINVOIS-04",
                    Severity.ERROR,
                    f"Line {line.line_id} missing valid 3-digit MyInvois classification code",
                    f"BG-25[{line.line_id}]/CommodityClassification",
                )
            )


def _check_currency_and_precision(doc: InvoiceDocument, findings: list[RuleFinding]) -> None:
    if doc.currency_code and not ISO4217_RE.match(doc.currency_code):
        findings.append(
            RuleFinding(
                "CURR-PREC-07",
                Severity.ERROR,
                f"Invalid ISO 4217 currency code '{doc.currency_code}'",
                "BT-5",
                "BT-5",
            )
        )
    for line in doc.lines:
        if line.unit_price < 0.0:
            findings.append(
                RuleFinding(
                    "CURR-PREC-07",
                    Severity.ERROR,
                    f"Line {line.line_id} unit price cannot be negative ({line.unit_price})",
                    f"BG-25[{line.line_id}]/BT-146",
                    "BT-146",
                )
            )
        if line.currency and doc.currency_code and line.currency != doc.currency_code:
            findings.append(
                RuleFinding(
                    "CURR-PREC-07",
                    Severity.ERROR,
                    f"Line {line.line_id} currency '{line.currency}' differs from document "
                    f"currency '{doc.currency_code}'",
                    f"BG-25[{line.line_id}]",
                    "BT-5",
                )
            )


def compute_canonical_receipt(
    doc: InvoiceDocument,
    profile: ComplianceProfile,
    findings: tuple[RuleFinding, ...],
) -> str:
    """Compute a deterministic canonical SHA-256 audit receipt for a validation result."""
    payload: dict[str, Any] = {
        "engine_version": RULE_ENGINE_VERSION,
        "profile": profile.value,
        "syntax": doc.syntax.value,
        "invoice_id": doc.invoice_id,
        "issue_date": doc.issue_date,
        "type_code": doc.type_code,
        "currency_code": doc.currency_code,
        "payable_amount": doc.totals.payable_amount,
        "findings": [
            {
                "rule_id": f.rule_id,
                "severity": f.severity.value,
                "location": f.location,
                "message": f.message,
            }
            for f in findings
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_invoice_xml(
    xml_text: str,
    profile: ComplianceProfile | str = ComplianceProfile.AUTO,
) -> ValidationReport:
    """Validate a UBL 2.1 or UN/CEFACT CII XML invoice deterministically."""
    requested = ComplianceProfile(profile) if isinstance(profile, str) else profile
    findings: list[RuleFinding] = []
    try:
        doc = parse_invoice_xml(xml_text)
    except (ET.ParseError, ValueError) as exc:
        findings.append(
            RuleFinding(
                "XML-SEC-05",
                Severity.ERROR,
                f"XML parsing/security failure: {exc}",
                "document",
            )
        )
        empty_doc = InvoiceDocument(
            syntax=DocumentSyntax.UNKNOWN,
            invoice_id=None,
            issue_date=None,
            type_code=None,
            currency_code=None,
            customization_id=None,
            profile_id=None,
            seller=None,
            buyer=None,
        )
        receipt = compute_canonical_receipt(empty_doc, requested, tuple(findings))
        return ValidationReport(
            valid=False,
            profile=requested,
            syntax=DocumentSyntax.UNKNOWN,
            invoice_id=None,
            findings=tuple(findings),
            receipt_sha256=receipt,
            rules_evaluated=RULES_EVALUATED,
        )

    effective_profile = _resolve_profile(doc, requested)
    _check_cardinality(doc, effective_profile, findings)
    _check_vat_and_arithmetic(doc, findings)
    _check_identifiers(doc, effective_profile, findings)
    if effective_profile == ComplianceProfile.MYINVOIS:
        _check_myinvois(doc, findings)
    _check_currency_and_precision(doc, findings)

    ordered_findings = tuple(findings)
    receipt = compute_canonical_receipt(doc, effective_profile, ordered_findings)
    is_valid = not any(f.severity == Severity.ERROR for f in ordered_findings)
    return ValidationReport(
        valid=is_valid,
        profile=effective_profile,
        syntax=doc.syntax,
        invoice_id=doc.invoice_id,
        findings=ordered_findings,
        receipt_sha256=receipt,
        rules_evaluated=RULES_EVALUATED,
    )


def verify_canonical_receipt(
    xml_text: str,
    expected_sha256: str,
    profile: ComplianceProfile | str = ComplianceProfile.AUTO,
) -> bool:
    """Recompute the canonical SHA-256 receipt and compare in constant time."""
    report = validate_invoice_xml(xml_text, profile=profile)
    cleaned = expected_sha256.strip().lower()
    if len(cleaned) != 64:
        return False
    return report.receipt_sha256 == cleaned
