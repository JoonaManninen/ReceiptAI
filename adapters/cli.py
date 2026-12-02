import sys
from pathlib import Path
from dotenv import load_dotenv

from core.extractor import extract_receipt_from_file
from core.storage import (
    compute_file_hash,
    export_to_csv,
    get_by_hash,
    init_db,
    list_receipts,
    save_receipt,
)
from core.validator import validate_receipt


def cmd_scan(file_path: str) -> None:
    path = Path(file_path)
    file_hash = compute_file_hash(path)

    existing = get_by_hash(file_hash)
    if existing:
        print(
            f"Already scanned (ID #{existing['id']}): "
            f"{existing['merchant_name']} on {existing['receipt_date']} "
            f"— {existing['grand_total']:.2f} {existing['currency']}"
        )
        return

    print(f"Scanning {path.name} with Gemini Vision...")
    receipt = extract_receipt_from_file(path)
    check = validate_receipt(receipt)

    row_id = save_receipt(
        file_hash=file_hash,
        source_file=path.name,
        receipt=receipt,
        needs_review=not check.is_valid,
    )

    print(f"\nSaved Receipt #{row_id}:")
    print(f"  Merchant : {receipt.merchant_name}")
    print(f"  Date     : {receipt.receipt_date}")
    print(f"  Category : {receipt.category}")
    print(f"  Total    : {receipt.grand_total:.2f} {receipt.currency}")
    print(f"  Items    : {len(receipt.items)}")

    if check.warnings:
        print("\nWarnings (flagged for review):")
        for w in check.warnings:
            print(f"  - {w}")


def cmd_list() -> None:
    rows = list_receipts()
    if not rows:
        print("No receipts saved yet.")
        return

    for r in rows:
        flag = " [REVIEW]" if r["needs_review"] else ""
        print(
            f"#{r['id']} | {r['receipt_date']} | {r['merchant_name']:<20} | "
            f"{r['category']:<16} | {r['grand_total']:>7.2f} {r['currency']}{flag}"
        )


def cmd_export(out_file: str = "expenses.csv") -> None:
    out = export_to_csv(out_file)
    print(f"Exported expenses to {out.resolve()}")


def main() -> None:
    load_dotenv()
    init_db()

    if len(sys.argv) < 2:
        print("Usage:")
        print("  uv run python -m adapters.cli scan <path/to/receipt.jpg|pdf>")
        print("  uv run python -m adapters.cli list")
        print("  uv run python -m adapters.cli export [expenses.csv]")
        return

    command = sys.argv[1].lower()
    if command == "scan" and len(sys.argv) >= 3:
        cmd_scan(sys.argv[2])
    elif command == "list":
        cmd_list()
    elif command == "export":
        out = sys.argv[2] if len(sys.argv) >= 3 else "expenses.csv"
        cmd_export(out)
    else:
        print(f"Unknown command or missing arguments: {' '.join(sys.argv[1:])}")


if __name__ == "__main__":
    main()