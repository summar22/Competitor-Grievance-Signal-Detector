import json
import csv
import sqlite3
from typing import List, Dict, Any
from pathlib import Path
from signals.models import Signal, ScoringBreakdown
from utils.logger import logger

class SignalStorage:
    """
    Handles storage operations for signals: saving to structured JSON,
    populating a local SQLite database, and exporting to CSV.
    """
    def __init__(self, json_path: str = "sample_output/signals.json", sqlite_path: str = "signals.db"):
        self.json_path = Path(json_path)
        self.sqlite_path = Path(sqlite_path)
        
        # Create output folders if they do not exist
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self):
        """
        Initializes the SQLite database table structure if it doesn't exist.
        """
        try:
            conn = sqlite3.connect(str(self.sqlite_path))
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company TEXT NOT NULL,
                    signal_type TEXT NOT NULL,
                    source_url TEXT,
                    matched_keywords TEXT,
                    pain_point_category TEXT NOT NULL,
                    signal_score INTEGER NOT NULL,
                    detected_at TEXT NOT NULL,
                    reason TEXT,
                    severity_level TEXT,
                    raw_text_snippet TEXT,
                    source_platform TEXT,
                    UNIQUE(company, pain_point_category, source_url, raw_text_snippet)
                )
            """)
            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"Failed to initialize SQLite database: {e}")

    def save_to_json(self, signals: List[Signal], overwrite: bool = False):
        """
        Saves a list of Signal models to a JSON file.
        If overwrite is False, merges and appends new signals without duplicating.
        """
        existing_signals = []
        if self.json_path.exists() and not overwrite:
            try:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Convert raw dicts back to Signal objects to validate/deduplicate
                    existing_signals = [Signal.model_validate(item) for item in data]
            except Exception as e:
                logger.warning(f"Failed to load existing JSON file for merging: {e}")
                
        # Merge signals and deduplicate using unique fingerprint
        # Fingerprint: (company, pain_point_category, source_url, raw_text_snippet)
        merged = {
            (s.company, s.pain_point_category, s.source_url, s.raw_text_snippet): s
            for s in (existing_signals + signals)
        }
        
        signals_to_save = list(merged.values())
        
        try:
            # Sort by signal score descending for utility
            signals_to_save.sort(key=lambda s: s.signal_score, reverse=True)
            
            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump([s.model_dump() for s in signals_to_save], f, indent=2, ensure_ascii=False)
            logger.info(f"Saved {len(signals_to_save)} signals to JSON: {self.json_path}")
        except Exception as e:
            logger.error(f"Failed to save signals to JSON: {e}")

    def save_to_sqlite(self, signals: List[Signal]) -> int:
        """
        Inserts signals into the SQLite database, ignoring duplicate records.
        Returns the count of successfully inserted records.
        """
        inserted_count = 0
        try:
            conn = sqlite3.connect(str(self.sqlite_path))
            cursor = conn.cursor()
            
            for s in signals:
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO signals (
                            company, signal_type, source_url, matched_keywords, 
                            pain_point_category, signal_score, detected_at, reason, 
                            severity_level, raw_text_snippet, source_platform
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        s.company,
                        s.signal_type,
                        s.source_url,
                        ",".join(s.matched_keywords),
                        s.pain_point_category,
                        s.signal_score,
                        s.detected_at,
                        s.reason,
                        s.severity_level,
                        s.raw_text_snippet,
                        s.source_platform
                    ))
                    if cursor.rowcount > 0:
                        inserted_count += 1
                except sqlite3.Error as e:
                    logger.debug(f"DB insert ignore error: {e}")
                    
            conn.commit()
            conn.close()
            logger.info(f"Inserted {inserted_count} new signals into SQLite: {self.sqlite_path}")
        except sqlite3.Error as e:
            logger.error(f"SQLite database error: {e}")
            
        return inserted_count

    def export_to_csv(self, filepath: str, signals: List[Signal]):
        """
        Exports a list of signals to a CSV file.
        """
        csv_path = Path(filepath)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Company", "Signal Type", "Source URL", "Matched Keywords",
                    "Pain Point Category", "Signal Score", "Detected At",
                    "Severity", "Snippet", "Platform", "Explanation"
                ])
                for s in signals:
                    writer.writerow([
                        s.company,
                        s.signal_type,
                        s.source_url,
                        ";".join(s.matched_keywords),
                        s.pain_point_category,
                        s.signal_score,
                        s.detected_at,
                        s.severity_level,
                        s.raw_text_snippet,
                        s.source_platform,
                        s.scoring_breakdown.explanation
                    ])
            logger.info(f"Exported signals to CSV: {csv_path}")
        except Exception as e:
            logger.error(f"Failed to export signals to CSV: {e}")

    def load_from_json(self) -> List[Signal]:
        """
        Loads and returns signals from the JSON file.
        """
        if not self.json_path.exists():
            return []
        try:
            with open(self.json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return [Signal.model_validate(item) for item in data]
        except Exception as e:
            logger.error(f"Failed to load signals from JSON: {e}")
            return []

    def get_sqlite_signals(self) -> List[Dict[str, Any]]:
        """
        Fetches all raw signal records from the SQLite database as dictionaries.
        """
        records = []
        try:
            conn = sqlite3.connect(str(self.sqlite_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM signals ORDER BY signal_score DESC")
            for row in cursor.fetchall():
                records.append(dict(row))
            conn.close()
        except sqlite3.Error as e:
            logger.error(f"Failed to query SQLite signals: {e}")
        return records
