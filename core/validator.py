from dataclasses import dataclass
from core.schemas import Receipt


@dataclass
class ValidationResult:
    is_valid: bool
    warnings: list[str]


def validate_receipt(receipt: Receipt, tolerance: float = 0.05) -> ValidationResult:
    """
    Deterministic guardrail that checks whether extracted line items and VAT
    reconcile with the receipt's grand_total.
    """
    warnings: list[str] = []

    if receipt.grand_total <= 0:
        warnings.append(f"Grand total is non-positive ({receipt.grand_total}).")

    if receipt.items:
        items_sum = round(sum(item.total_price for item in receipt.items), 2)
        diff = abs(items_sum - receipt.grand_total)
        if diff > tolerance:
            warnings.append(
                f"Line items sum ({items_sum:.2f} {receipt.currency}) does not match "
                f"grand total ({receipt.grand_total:.2f} {receipt.currency}) [diff: {diff:.2f}]."
            )

    if receipt.subtotal_excl_vat is not None and receipt.vat_total is not None:
        calc_total = round(receipt.subtotal_excl_vat + receipt.vat_total, 2)
        diff = abs(calc_total - receipt.grand_total)
        if diff > tolerance:
            warnings.append(
                f"Subtotal ({receipt.subtotal_excl_vat:.2f}) + VAT ({receipt.vat_total:.2f}) = "
                f"{calc_total:.2f}, expected {receipt.grand_total:.2f}."
            )

    return ValidationResult(is_valid=len(warnings) == 0, warnings=warnings)