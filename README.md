# 🧾 ReceiptAI — Structured Receipt & Invoice Extractor

ReceiptAI is a local-first Python tool that extracts structured financial data from receipt photos and PDF invoices using Google's **Gemini Vision API**, validates line-item math deterministically, deduplicates files via SHA-256 hashing, and unifies multi-currency expenses into **EUR (€)**, **USD ($)**, or **GBP (£)**.

Built with a decoupled **Core + Adapters** architecture, the exact same extraction, validation, and SQLite storage engine powers both a fast command-line interface and an interactive Streamlit web dashboard.

---

## ✨ Key Features

- **Multimodal Structured Extraction:** Uses Gemini Vision with Pydantic schemas to extract merchant details, dates, categories, VAT totals, grand totals, and individual line items from `.jpg`, `.png`, `.webp`, and `.pdf` files.
- **Resilient API Fallback:** Automatically falls back across configured Gemini models if a primary model encounters rate limits or transient outages.
- **Deterministic Math Verification:** Cross-checks extracted line items and VAT against the reported grand total, automatically flagging discrepancies (`Needs Review`) without trusting LLM arithmetic blindly.
- **SHA-256 Deduplication:** Computes a cryptographic hash of every uploaded file before calling the API, preventing duplicate entries and unnecessary API spend.
- **Unified Multi-Currency Reporting:** Converts expenses from major currencies (CHF, SEK, NOK, DKK, CAD, AUD, JPY, etc.) into **EUR (€)**, **USD ($)**, or **GBP (£)** using live ECB exchange rates via the Frankfurter API—with built-in offline fallback rates.
- **Dual Interfaces (CLI + Web UI):** Scan and export from your terminal or use the Streamlit dashboard for visual category breakdowns, line-item inspection, one-click CSV exports, and database resets.

---

## 🏗️ Project Architecture

```text
ReceiptAI/
├── core/                   # Interface-agnostic business logic
│   ├── schemas.py          # Pydantic data models (Receipt, LineItem)
│   ├── extractor.py        # Gemini Vision API client & model fallback loop
│   ├── validator.py        # Deterministic math & VAT verification guardrails
│   ├── currency.py         # Live ECB & offline fallback currency conversion
│   └── storage.py          # SQLite persistence, SHA-256 deduplication & CSV export
├── adapters/               # Thin user interfaces calling core/
│   ├── cli.py              # Command-line interface (scan, list, export)
│   └── web_ui.py           # Streamlit visual dashboard & uploader
├── tests/                  # Offline unit test suite (pytest)
│   └── test_validator.py   # Tests for math validation, storage, currency & fallbacks
├── .env.example            # Environment variable template
└── pyproject.toml          # Project dependencies (managed via uv)
```

---

## 🚀 Quickstart

### 1. Prerequisites
- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) package manager
- A [Google Gemini API key](https://aistudio.google.com/)

### 2. Installation

```bash
git clone https://github.com/<your-username>/ReceiptAI.git
cd ReceiptAI
uv sync
```

### 3. Configure Environment Variables

Copy the example environment file and add your Gemini API key:

```bash
cp .env.example .env
```

Edit `.env`:
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

---

## 💻 Usage

### Option A: Streamlit Web Dashboard (Recommended)

Launch the interactive browser UI:

```bash
uv run streamlit run adapters/web_ui.py
```

From the dashboard (`http://localhost:8501`), you can:
1. Choose your unified display currency (**EUR (€)**, **USD ($)**, **GBP (£)**, or **Original**).
2. Drag and drop receipt images or PDFs in the sidebar to extract and save them.
3. Inspect spending by category, review flagged math warnings, view individual line items, and download unified CSV reports.

### Option B: Command-Line Interface (CLI)

Scan a receipt or invoice directly from your terminal:

```bash
uv run python -m adapters.cli scan path/to/receipt.jpg
```

List all saved receipts:

```bash
uv run python -m adapters.cli list
```

Export all stored receipts to CSV:

```bash
uv run python -m adapters.cli export expenses.csv
```

---

## 🧪 Running Tests

All unit tests run 100% offline using isolated temporary SQLite databases and mocked API responses (no API credits required):

```bash
uv run pytest -v
```

---

## 🛠️ Tech Stack

- **AI / Extraction:** Google GenAI SDK (`google-genai`), Gemini Vision
- **Data Validation:** Pydantic v2
- **Web Interface:** Streamlit
- **Storage:** SQLite3
- **Currency Rates:** Frankfurter API (European Central Bank rates)
- **Tooling & Testing:** `uv`, `pytest`