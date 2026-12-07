"""Data models for peppol-en16931-guard."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    """Finding severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class DocumentSyntax(StrEnum):
    """Supported XML invoice syntaxes."""

    UBL_INVOICE = "ubl_invoice"
    UBL_CREDIT_NOTE = "ubl_credit_note"
    CII = "cii"
    UNKNOWN = "unknown"


class ComplianceProfile(StrEnum):
    """Supported validation profiles."""

    AUTO = "auto"
    EN16931 = "en16931"
    PEPPOL = "peppol"
    MYINVOIS = "myinvois"


@dataclass(frozen=True, slots=True)
class PartyInfo:
    """Normalized seller or buyer party information."""

    name: str
    endpoint_id: str | None = None
    endpoint_scheme: str | None = None
    vat_id: str | None = None
    tin: str | None = None
    registration_id: str | None = None
    registration_scheme: str | None = None
    msic_code: str | None = None
    country_code: str | None = None


@dataclass(frozen=True, slots=True)
class TaxSubtotal:
    """Normalized VAT/tax subtotal."""

    category_code: str
    percent: float
    taxable_amount: float
    tax_amount: float


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    """Normalized invoice line item."""

    line_id: str
    quantity: float
    unit_price: float
    line_extension_amount: float
    currency: str | None = None
    tax_category: str | None = None
    tax_percent: float | None = None
    allowance_amount: float = 0.0
    charge_amount: float = 0.0
    classification_codes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PaymentMeans:
    """Normalized payment means information."""

    code: str | None = None
    iban: str | None = None
    bic: str | None = None


@dataclass(frozen=True, slots=True)
class MonetaryTotals:
    """Normalized document monetary totals (BG-22)."""

    line_extension_amount: float | None = None
    tax_exclusive_amount: float | None = None
    tax_inclusive_amount: float | None = None
    allowance_total_amount: float = 0.0
    charge_total_amount: float = 0.0
    prepaid_amount: float = 0.0
    payable_rounding_amount: float = 0.0
    payable_amount: float | None = None
    tax_total_amount: float | None = None


@dataclass(frozen=True, slots=True)
class InvoiceDocument:
    """Unified normalized invoice document parsed from UBL 2.1 or CII XML."""

    syntax: DocumentSyntax
    invoice_id: str | None
    issue_date: str | None
    type_code: str | None
    currency_code: str | None
    customization_id: str | None
    profile_id: str | None
    seller: PartyInfo | None
    buyer: PartyInfo | None
    lines: tuple[InvoiceLine, ...] = ()
    tax_subtotals: tuple[TaxSubtotal, ...] = ()
    payment_means: tuple[PaymentMeans, ...] = ()
    totals: MonetaryTotals = field(default_factory=MonetaryTotals)


@dataclass(frozen=True, slots=True)
class RuleFinding:
    """Single deterministic compliance rule finding."""

    rule_id: str
    severity: Severity
    message: str
    location: str = "document"
    business_term: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert finding to a JSON-serializable dictionary."""
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "location": self.location,
            "business_term": self.business_term,
        }


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Complete deterministic validation report with canonical SHA-256 receipt."""

    valid: bool
    profile: ComplianceProfile
    syntax: DocumentSyntax
    invoice_id: str | None
    findings: tuple[RuleFinding, ...]
    receipt_sha256: str
    rules_evaluated: tuple[str, ...]

    @property
    def error_count(self) -> int:
        """Count error-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        """Count warning-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a JSON-serializable dictionary."""
        return {
            "valid": self.valid,
            "profile": self.profile.value,
            "syntax": self.syntax.value,
            "invoice_id": self.invoice_id,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "rules_evaluated": list(self.rules_evaluated),
            "findings": [f.to_dict() for f in self.findings],
            "receipt_sha256": self.receipt_sha256,
        }
