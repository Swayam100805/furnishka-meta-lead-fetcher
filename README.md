# Furnishka Meta Lead Fetcher

A Python-based CLI application that fetches Facebook/Meta Lead Ads data, normalizes nested JSON records, validates contact information, and exports new leads to JSON or CSV files.

The application uses SQLite to track previously processed leads and prevent duplicate exports across repeated executions.

## Features

- **Meta Graph API Integration:** Fetch leads from a specified Meta Lead Form.
- **Data Normalization:** Convert nested Meta API responses into a structured format.
- **SQLite Persistence:** Track processed lead IDs to prevent duplicates.
- **Data Validation:** Reject leads without an ID or without both email and phone.
- **Pagination:** Retrieve leads across multiple API pages.
- **Retry Mechanism:** Retry transient API failures, including HTTP 429 and 5xx responses.
- **Offline Mode:** Test the application using the provided sample JSON without Meta credentials.
- **Multiple Export Formats:** Export valid new leads to JSON or CSV.
- **Rejected Lead Reporting:** Save invalid records and their rejection reasons to a separate CSV file.
- **Logging:** Display execution details, warnings, and errors.

## Project Structure

```text
tech_assignment/
│
├── data/
│   ├── meta_leads_sample.json
│   └── seen_leads.db              # Generated automatically
│
├── src/
│   ├── __init__.py
│   ├── fetcher.py
│   └── utils/
│       ├── __init__.py
│       └── db.py
│
├── .env.sample
├── .gitignore
├── requirements.txt
└── README.md
```

Generated output files are created in the project root.

## Requirements

- Python 3.8 or later
- pip
- Meta Developer account and Lead Ads access for live API execution

SQLite is included with Python and does not require a separate installation.

## Installation

Clone the repository:

```bash
git clone <your-repository-url>
cd tech_assignment
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Environment Configuration

Create a `.env` file in the project root using `.env.sample` as a reference.

```dotenv
META_APP_ID=your_app_id_here
META_APP_SECRET=your_app_secret_here
META_ACCESS_TOKEN=your_access_token_here
LEAD_FORM_ID=your_lead_form_id_here
```

The current implementation requires `META_ACCESS_TOKEN` and `LEAD_FORM_ID` for live API execution.

Keep your actual `.env` file private. Never commit access tokens or application secrets to GitHub.

## Running the Application

### 1. Offline Mode

Offline mode uses the sample data in `data/meta_leads_sample.json`. It does not require Meta credentials or an active API connection.

Run with JSON output:

```bash
python -m src.fetcher --offline --output json
```

Run with CSV output:

```bash
python -m src.fetcher --offline --output csv
```

### 2. Live API Mode

Configure valid Meta credentials in `.env`, then run:

```bash
python -m src.fetcher --output json
```

For CSV output:

```bash
python -m src.fetcher --output csv
```

### 3