
import sqlite3
from pathlib import Path


class LeadDB:
    """Manage processed lead IDs using SQLite."""

    def __init__(self, db_path):
        db_path = Path(db_path)

        db_path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(db_path)

        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_leads (
                lead_id TEXT PRIMARY KEY
            )
            """
        )

        self.conn.commit()

    def is_seen(self, lead_id):
        """Check whether a lead has already been processed."""

        cur = self.conn.execute(
            "SELECT 1 FROM seen_leads WHERE lead_id = ?",
            (lead_id,)
        )

        return cur.fetchone() is not None

    def mark_seen(self, lead_id):
        """Save a lead ID to prevent future duplicate processing."""

        self.conn.execute(
            "INSERT OR IGNORE INTO seen_leads (lead_id) VALUES (?)",
            (lead_id,)
        )

        self.conn.commit()
