
#!/usr/bin/env python3

import os
import json
import csv
import argparse
import logging
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

from src.utils.db import LeadDB


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_FILE = BASE_DIR / "data" / "meta_leads_sample.json"
DB_FILE = BASE_DIR / "data" / "seen_leads.db"


def fetch_leads(access_token, form_id, since=None):
    """Fetch leads from Meta Graph API with pagination and retries."""

    url = f"https://graph.facebook.com/v27.0/{form_id}/leads"

    params = {
        "access_token": access_token,
        "fields": "field_data,created_time,id"
    }

    if since:
        params["since"] = since

    all_leads = []

    while url:
        response = None

        for attempt in range(3):
            try:
                response = requests.get(
                    url,
                    params=params,
                    timeout=30
                )

            except requests.RequestException:
                if attempt == 2:
                    raise

                wait = 2 ** attempt
                logging.warning(
                    "Network error. Retrying in %s seconds.",
                    wait
                )
                time.sleep(wait)
                continue

            # Retry rate-limit and server errors
            if (
                response.status_code == 429
                or 500 <= response.status_code < 600
            ):
                if attempt < 2:
                    wait = 2 ** attempt
                    logging.warning(
                        "Temporary API error (%s). "
                        "Retrying in %s seconds.",
                        response.status_code,
                        wait
                    )
                    time.sleep(wait)
                    continue

            # Raise permanent HTTP errors immediately
            response.raise_for_status()
            break

        data = response.json()

        if "error" in data:
            raise RuntimeError(
                f"Meta API error: {data['error']}"
            )

        all_leads.extend(data.get("data", []))

        # Fetch the next page, if available
        url = data.get("paging", {}).get("next")
        params = None

    return all_leads


def load_offline_leads():
    """Load sample leads from the provided JSON file."""

    logging.info("Running in offline mode.")

    with open(SAMPLE_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    return data.get("data", [])


def normalize_lead(raw):
    """Convert Meta's nested JSON structure into a flat dictionary."""

    lead = {
        "lead_id": raw.get("id"),
        "created_time": raw.get("created_time"),
        "full_name": None,
        "email": None,
        "phone": None
    }

    for field in raw.get("field_data", []):
        name = field.get("name")
        values = field.get("values") or []

        if name and values:
            lead[name] = values[0]

    return lead


def validate_lead(lead):
    """Check whether a lead has an ID and usable contact information."""

    if not lead.get("lead_id"):
        return False, "Missing lead ID"

    if not lead.get("email") and not lead.get("phone"):
        return False, "Missing both email and phone"

    if lead.get("email"):
        lead["email"] = lead["email"].strip().lower()

    return True, None


def save_output(leads, output_format):
    """Write new leads to JSON or CSV."""

    if output_format == "json":
        output_file = BASE_DIR / "new_leads.json"

        with open(output_file, "w", encoding="utf-8") as file:
            json.dump(leads, file, indent=2)

    else:
        output_file = BASE_DIR / "new_leads.csv"

        fieldnames = [
            "lead_id",
            "created_time",
            "full_name",
            "email",
            "phone"
        ]

        with open(
            output_file, "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames
            )
            writer.writeheader()
            writer.writerows(leads)

    logging.info("Output saved to %s", output_file)


def save_rejected(rejected_leads):
    """Save invalid leads and their rejection reasons."""

    output_file = BASE_DIR / "rejected_leads.csv"

    fieldnames = [
        "lead_id",
        "created_time",
        "full_name",
        "email",
        "phone",
        "rejection_reason"
    ]

    with open(
        output_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
            extrasaction="ignore"
        )

        writer.writeheader()
        writer.writerows(rejected_leads)

    logging.info(
        "Rejected records saved to %s",
        output_file
    )


def main():

    load_dotenv(BASE_DIR / ".env")

    parser = argparse.ArgumentParser(
        description="Fetch Meta Lead Ads data"
    )

    parser.add_argument(
        "--since",
        help="Fetch leads after timestamp"
    )

    parser.add_argument(
        "--output",
        choices=["json", "csv"],
        default="json"
    )

    parser.add_argument(
        "--offline",
        action="store_true",
        help="Use the provided sample JSON instead of Meta API"
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    # Select data source
    if args.offline:
        raw_leads = load_offline_leads()

    else:
        access_token = os.getenv("META_ACCESS_TOKEN")
        form_id = os.getenv("LEAD_FORM_ID")

        if not access_token or not form_id:
            parser.error(
                "META_ACCESS_TOKEN and LEAD_FORM_ID are required "
                "unless --offline is used."
            )

        raw_leads = fetch_leads(
            access_token,
            form_id,
            args.since
        )

    logging.info("Fetched %s raw leads", len(raw_leads))

    db = LeadDB(str(DB_FILE))

    new_leads = []
    rejected_leads = []
    duplicates_skipped = 0

    try:
        for raw in raw_leads:

            lead = normalize_lead(raw)

            # Validate each lead
            valid, reason = validate_lead(lead)

            if not valid:
                logging.warning(
                    "Rejected lead %s: %s",
                    lead.get("lead_id"),
                    reason
                )

                rejected_leads.append({
                    **lead,
                    "rejection_reason": reason
                })

                continue

            # Check whether lead was already processed
            if db.is_seen(lead["lead_id"]):
                logging.info(
                    "Duplicate lead skipped: %s",
                    lead["lead_id"]
                )

                duplicates_skipped += 1
                continue

            new_leads.append(lead)

        # Export first. Mark leads as seen only after successful export.
        save_output(new_leads, args.output)

        save_rejected(rejected_leads)

        for lead in new_leads:
            db.mark_seen(lead["lead_id"])

    finally:
        db.conn.close()

    # Final summary
    print("\n========== FETCH SUMMARY ==========")
    print(f"Total fetched: {len(raw_leads)}")
    print(f"New leads: {len(new_leads)}")
    print(f"Rejected leads: {len(rejected_leads)}")
    print(f"Duplicates skipped: {duplicates_skipped}")
    print("===================================")


if __name__ == "__main__":
    main()
