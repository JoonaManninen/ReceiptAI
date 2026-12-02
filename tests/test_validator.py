from unittest.mock import MagicMock, patch

import pytest

import core.currency as currency
import core.storage as storage
from core.extractor import extract_receipt_from_file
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


def test_currency_conversion_offline_rates(monkeypatch):
    monkeypatch.setattr(
        currency,
        "get_eur_rates",
        lambda: ({"EUR": 1.0, "CHF": 0.94, "USD": 1.09, "GBP": 0.84}, False),
    )

    assert currency.convert_amount(54.50, "CHF", "ORIGINAL") == 54.50
    assert currency.convert_amount(94.00, "CHF", "EUR") == 100.00
    assert currency.convert_amount(100.00, "EUR", "USD") == 109.00
    assert currency.convert_amount(None, "CHF", "EUR") is None


def test_clear_all_receipts_resets_db(isolated_db):
    receipt = Receipt(
        merchant_name="S-Market",
        receipt_date="2026-12-01",
        currency="EUR",
        category="Groceries",
        grand_total=19.90,
    )

    row_id = storage.save_receipt("hash123", "receipt.jpg", receipt)
    assert row_id == 1
    assert len(storage.list_receipts()) == 1

    deleted = storage.clear_all_receipts(isolated_db)
    assert deleted == 1
    assert storage.list_receipts() == []

    # Verify auto-increment ID resets back to 1
    new_id = storage.save_receipt("hash456", "receipt2.jpg", receipt)
    assert new_id == 1


def test_extractor_falls_back_on_primary_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    fake_img = tmp_path / "receipt.jpg"
    fake_img.write_bytes(b"fake-image-bytes")

    expected = Receipt(
        merchant_name="Alko",
        receipt_date="2026-12-01",
        currency="EUR",
        category="Dining",
        grand_total=24.80,
    )
    mock_response = MagicMock()
    mock_response.parsed = expected

    with patch("core.extractor.genai.Client") as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.models.generate_content.side_effect = [
            RuntimeError("503 Unavailable"),
            mock_response,
        ]

        result = extract_receipt_from_file(
            fake_img,
            models=["gemini-3.8-flash", "gemini-3.5-flash-lite"],
        )

    assert result.merchant_name == "Alko"
    assert mock_client.models.generate_content.call_count == 2