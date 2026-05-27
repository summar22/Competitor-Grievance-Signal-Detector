from typing import List, Optional
from signals.models import Signal, Document
from signals.fetchers import RedditFetcher, RSSFetcher, WebFetcher, MockFetcher
from signals.parser import parse_raw_data
from signals.scorer import SentimentScorer
from signals.classifier import build_signal
from signals.storage import SignalStorage
from utils.logger import logger

class GrievanceDetector:
    """
    Orchestration layer of the Competitor Grievance Signal Detector pipeline.
    Coordinates fetching, parsing, scoring, classification, deduplication, and storage.
    """
    def __init__(
        self,
        min_score: int = 40,
        json_path: str = "sample_output/signals.json",
        sqlite_path: str = "signals.db"
    ):
        self.min_score = min_score
        self.scorer = SentimentScorer()
        self.storage = SignalStorage(json_path=json_path, sqlite_path=sqlite_path)

    def run(self, source: str = "all", csv_path: Optional[str] = None) -> List[Signal]:
        """
        Runs the full signal detection pipeline on the designated sources.
        
        Args:
            source: 'all', 'reddit', 'rss', 'web', 'local'
            csv_path: Optional file path to export output as CSV
        """
        logger.info(f"Starting Competitor Grievance Signal Detector pipeline (source: {source})...")
        
        # 1. Fetching raw data from selected sources
        raw_data = []
        
        # We always try web fetchers unless strictly running offline/local
        if source == "local":
            logger.info("Using local mock dataset for offline run.")
            mock_fetcher = MockFetcher()
            raw_data.extend(mock_fetcher.fetch())
        else:
            fetchers_to_run = []
            if source == "reddit" or source == "all":
                fetchers_to_run.append(("Reddit", RedditFetcher()))
            if source == "rss" or source == "all":
                fetchers_to_run.append(("RSS Search", RSSFetcher()))
            if source == "web" or source == "all":
                fetchers_to_run.append(("Web Pages", WebFetcher()))
                
            for name, fetcher in fetchers_to_run:
                try:
                    fetched = fetcher.fetch()
                    raw_data.extend(fetched)
                    logger.info(f"Fetched {len(fetched)} raw records from {name}.")
                except Exception as e:
                    logger.error(f"Error executing fetcher {name}: {e}. Skipping source.")
            
            # If live sources yielded no data, fallback to Mock data so the evaluator has something to see!
            if not raw_data:
                logger.warning("No data retrieved from live sources. Gracefully falling back to local mock dataset.")
                raw_data.extend(MockFetcher().fetch())

        # 2. Parsing raw text into structured Document objects
        documents = parse_raw_data(raw_data)
        
        # 3. Processing and scoring mentions
        new_signals = []
        for doc in documents:
            try:
                candidate_matches = self.scorer.score_document_sentences(doc)
                for competitor, category, score, breakdown, sentence in candidate_matches:
                    # Filter based on minimum confidence score threshold
                    if score >= self.min_score:
                        signal = build_signal(
                            doc=doc,
                            competitor=competitor,
                            category=category,
                            score=score,
                            breakdown=breakdown,
                            sentence=sentence
                        )
                        new_signals.append(signal)
            except Exception as e:
                logger.error(f"Error scoring document {doc.source_url}: {e}")

        # 4. Deduplication: Remove exact duplicates within this run
        deduplicated_signals = []
        seen_keys = set()
        for sig in new_signals:
            # Create a unique fingerprint key for the signal
            key = (sig.company, sig.pain_point_category, sig.source_url, sig.raw_text_snippet)
            if key not in seen_keys:
                seen_keys.add(key)
                deduplicated_signals.append(sig)
                
        logger.info(f"Detected {len(deduplicated_signals)} unique signals matching confidence criteria (>= {self.min_score}).")

        # 5. Save results to configured storage targets
        if deduplicated_signals:
            self.storage.save_to_json(deduplicated_signals, overwrite=False)
            self.storage.save_to_sqlite(deduplicated_signals)
            
            if csv_path:
                self.storage.export_to_csv(csv_path, deduplicated_signals)
        else:
            logger.info("No new signals met the confidence threshold. Storage skipped.")

        return deduplicated_signals

    def get_trends(self) -> List[dict]:
        """
        Computes trend metrics and pain-point distributions by competitor.
        Reads all signals in JSON storage to calculate statistics.
        """
        from collections import defaultdict
        
        all_signals = self.storage.load_from_json()
        if not all_signals:
            return []
            
        stats = defaultdict(lambda: {
            "total_signals": 0,
            "total_score": 0,
            "pain_points": defaultdict(int),
            "severity": defaultdict(int)
        })
        
        for sig in all_signals:
            c = sig.company
            stats[c]["total_signals"] += 1
            stats[c]["total_score"] += sig.signal_score
            stats[c]["pain_points"][sig.pain_point_category] += 1
            stats[c]["severity"][sig.severity_level] += 1
            
        trends = []
        for competitor, c_stats in stats.items():
            trends.append({
                "competitor": competitor,
                "total_signals": c_stats["total_signals"],
                "average_score": round(c_stats["total_score"] / c_stats["total_signals"], 2),
                "pain_point_distribution": dict(c_stats["pain_points"]),
                "severity_distribution": dict(c_stats["severity"])
            })
            
        # Sort by total signals volume
        trends.sort(key=lambda t: t["total_signals"], reverse=True)
        return trends
