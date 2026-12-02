import csv
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

# Ensure project root is on sys.path when launched via `streamlit run adapters/web_ui.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
from dotenv import load_dotenv

from core.currency import TARGET_CURRENCIES, convert_amount, get_eur_rates
from core.extractor import extract_receipt_from_file
from core.storage import (
    clear_all_receipts,
    get_by_hash,
    init_db,
    list_receipts,
    save_receipt,
)
from core.validator import validate_receipt

load_dotenv()
init_db()

st.set_page_config(
    page_title="ReceiptAI — Expense Extractor",
    page_icon="🧾",
    layout="wide",
)

st.title("🧾 ReceiptAI — Structured Receipt & Invoice Extractor")
st.caption("Upload a receipt photo or PDF to extract structured line items, validate totals, and export expenses.")

# --- Sidebar: Currency, Upload & Database Management ---
with st.sidebar:
    st.header("Display Settings")
    target_currency = st.selectbox(
        "Convert All Receipts To",
        options=list(TARGET_CURRENCIES.keys()),
        format_func=lambda code: TARGET_CURRENCIES[code],
        index=0,  # Defaults to EUR (€)
        help="Converts all receipt totals, charts, and CSV exports into one currency.",
    )
    if target_currency != "ORIGINAL":
        _, is_live = get_eur_rates()
        st.caption(f"Rates: {'Live ECB rates' if is_live else 'Offline fallback rates'}")

    st.divider()
    st.header("Scan New Document")
    uploaded_file = st.file_uploader(
        "Choose a receipt image or PDF",
        type=["jpg", "jpeg", "png", "webp", "pdf"],
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        if uploaded_file.type.startswith("image/"):
            st.image(file_bytes, caption=uploaded_file.name, use_container_width=True)

        if st.button("Extract & Save", type="primary", use_container_width=True):
            existing = get_by_hash(file_hash)
            if existing:
                st.info(
                    f"Already scanned (ID #{existing['id']}): "
                    f"**{existing['merchant_name']}** ({existing['receipt_date']}) — "
                    f"**{existing['grand_total']:.2f} {existing['currency']}**"
                )
            else:
                suffix = Path(uploaded_file.name).suffix or ".jpg"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(file_bytes)
                    tmp_path = Path(tmp.name)

                try:
                    with st.spinner("Extracting with Gemini Vision..."):
                        receipt = extract_receipt_from_file(tmp_path)
                        check = validate_receipt(receipt)

                        row_id = save_receipt(
                            file_hash=file_hash,
                            source_file=uploaded_file.name,
                            receipt=receipt,
                            needs_review=not check.is_valid,
                        )

                    st.success(f"Saved Receipt #{row_id}: **{receipt.merchant_name}**")
                    if check.warnings:
                        for w in check.warnings:
                            st.warning(f"Math Check Warning: {w}")
                except Exception as exc:
                    st.error(f"Extraction failed: {exc}")
                finally:
                    tmp_path.unlink(missing_ok=True)

    st.divider()
    with st.expander("Database Management"):
        confirm_clear = st.checkbox("Confirm delete all receipts")
        if st.button(
            "🗑️ Clear Database",
            disabled=not confirm_clear,
            use_container_width=True,
        ):
            deleted = clear_all_receipts()
            st.success(f"Deleted {deleted} receipt(s).")
            st.rerun()

# --- Main Dashboard ---
receipts = list_receipts()

if not receipts:
    st.info("No receipts saved yet. Upload a receipt or invoice from the sidebar to get started.")
    st.stop()

# Apply currency conversion for display & export
converted_receipts = []
for r in receipts:
    disp_curr = r["currency"] if target_currency == "ORIGINAL" else target_currency
    conv_total = convert_amount(r["grand_total"], r["currency"], disp_curr)
    conv_vat = convert_amount(r["vat_total"], r["currency"], disp_curr)
    conv_sub = convert_amount(r["subtotal_excl_vat"], r["currency"], disp_curr)
    converted_receipts.append(
        {
            **r,
            "display_currency": disp_curr,
            "display_total": conv_total,
            "display_vat": conv_vat,
            "display_subtotal": conv_sub,
        }
    )

# Top Metrics
total_count = len(converted_receipts)
review_count = sum(1 for r in converted_receipts if r["needs_review"])
currencies = sorted({r["display_currency"] for r in converted_receipts})

col1, col2, col3 = st.columns(3)
col1.metric("Total Receipts", total_count)
col2.metric("Needs Review", review_count)
if len(currencies) == 1:
    total_spend = sum(r["display_total"] for r in converted_receipts)
    col3.metric(f"Total Spend ({currencies[0]})", f"{total_spend:,.2f}")
else:
    col3.metric("Currencies (Mixed)", ", ".join(currencies))

st.divider()

# Category Breakdown + CSV Export
left_col, right_col = st.columns([2, 1])

with left_col:
    label_suffix = f" ({currencies[0]})" if len(currencies) == 1 else ""
    st.subheader(f"Spending by Category{label_suffix}")
    category_totals: dict[str, float] = {}
    for r in converted_receipts:
        cat = r["category"]
        category_totals[cat] = round(category_totals.get(cat, 0.0) + r["display_total"], 2)
    st.bar_chart(category_totals)

with right_col:
    st.subheader("Export Data")
    export_label = TARGET_CURRENCIES[target_currency]
    st.write(f"Download all receipts in **{export_label}** as a CSV spreadsheet.")

    csv_buf = io.StringIO()
    fields = [
        "id",
        "receipt_date",
        "merchant_name",
        "category",
        "subtotal",
        "vat",
        "total",
        "currency",
        "original_total",
        "original_currency",
        "needs_review",
        "source_file",
    ]
    writer = csv.DictWriter(csv_buf, fieldnames=fields)
    writer.writeheader()
    for r in converted_receipts:
        writer.writerow(
            {
                "id": r["id"],
                "receipt_date": r["receipt_date"],
                "merchant_name": r["merchant_name"],
                "category": r["category"],
                "subtotal": r["display_subtotal"],
                "vat": r["display_vat"],
                "total": r["display_total"],
                "currency": r["display_currency"],
                "original_total": r["grand_total"],
                "original_currency": r["currency"],
                "needs_review": r["needs_review"],
                "source_file": r["source_file"],
            }
        )

    file_tag = target_currency.lower()
    st.download_button(
        label=f"⬇️ Download expenses_{file_tag}.csv",
        data=csv_buf.getvalue(),
        file_name=f"expenses_{file_tag}.csv",
        mime="text/csv",
        use_container_width=True,
    )

st.divider()

# Saved Receipts Table
st.subheader("Saved Receipts")
display_rows = []
for r in converted_receipts:
    total_str = f"{r['display_total']:.2f} {r['display_currency']}"
    if r["display_currency"] != r["currency"]:
        total_str += f" ({r['grand_total']:.2f} {r['currency']})"

    display_rows.append(
        {
            "ID": r["id"],
            "Date": r["receipt_date"],
            "Merchant": r["merchant_name"],
            "Category": r["category"],
            "VAT": f"{r['display_vat']:.2f}" if r["display_vat"] is not None else "-",
            "Total": total_str,
            "Status": "⚠️ Review" if r["needs_review"] else "✅ OK",
            "File": r["source_file"],
        }
    )
st.dataframe(display_rows, use_container_width=True, hide_index=True)

# Line-Item Inspector
st.subheader("Inspect Line Items")
receipt_options = {
    f"#{r['id']} — {r['merchant_name']} ({r['receipt_date']}) — {r['display_total']:.2f} {r['display_currency']}": r
    for r in converted_receipts
}
selected_label = st.selectbox("Select a receipt to inspect:", list(receipt_options.keys()))
selected_receipt = receipt_options[selected_label]
parsed_payload = json.loads(selected_receipt["raw_json"])
items = parsed_payload.get("items", [])

if items:
    disp_curr = selected_receipt["display_currency"]
    orig_curr = selected_receipt["currency"]
    converted_items = [
        {
            "Description": item["description"],
            "Qty": item.get("quantity", 1.0),
            f"Unit Price ({disp_curr})": convert_amount(item.get("unit_price"), orig_curr, disp_curr),
            f"Total ({disp_curr})": convert_amount(item.get("total_price"), orig_curr, disp_curr),
            "VAT %": item.get("vat_rate_percent"),
        }
        for item in items
    ]
    st.dataframe(converted_items, use_container_width=True, hide_index=True)
else:
    st.caption("No individual line items extracted for this receipt.")