import pytest
import core.storage as storage
from core.schemas import LineItem, Receipt
from core.validator import validate_receipt


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_receipts.db"
    monkeypatch.setattr(storage, "DB_PATH", test_db)
    storage.init_db()
    yield test_db


def test_validator_passes_when_math_matches():
    receipt = Receipt(
        merchant_name="K-Market",
        receipt_date="2026-12-01",
        currency="EUR",
        category="Groceries",
        subtotal_excl_vat=10.00,
        vat_total=1.40,
        grand_total=11.40,
        items=[
            LineItem(description="Milk", total_price=1.40),
            LineItem(description="Coffee", total_price=10.00),
        ],
    )
    res = validate_receipt(receipt)
    assert res.is_valid is True
    assert res.warnings == []


def test_validator_flags_mismatched_line_items():
    receipt = Receipt(
        merchant_name="Neste",
        receipt_date="2026-12-01",
        currency="EUR",
        category="Fuel",
        grand_total=65.00,
        items=[LineItem(description="95E10 Fuel", total_price=50.00)],
    )
    res = validate_receipt(receipt)
    assert res.is_valid is False
    assert "does not match grand total" in res.warnings[0]


def test_storage_deduplication_and_csv_export(tmp_path):
    sample_file = tmp_path / "receipt.jpg"
    sample_file.write_bytes(b"fake-image-bytes")

    file_hash = storage.compute_file_hash(sample_file)
    receipt = Receipt(
        merchant_name="Prisma",
        receipt_date="2026-12-01",
        currency="EUR",
        category="Groceries",
        grand_total=42.50,
    )

    row_id = storage.save_receipt(file_hash, "receipt.jpg", receipt)
    assert row_id == 1
    assert storage.get_by_hash(file_hash)["merchant_name"] == "Prisma"

    csv_path = storage.export_to_csv(tmp_path / "out.csv")
    content = csv_path.read_text(encoding="utf-8")
    assert "Prisma" in content
    assert "42.5" in content