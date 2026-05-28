import argparse
import sys
from typing import List, Optional
import uvicorn
from fastapi import FastAPI, Query, HTTPException

from signals.detector import GrievanceDetector
from signals.models import Signal, TrendSummary
from utils.logger import logger
from utils.constants import COMPETITORS

# Initialize FastAPI application
app = FastAPI(
    title="Competitor Grievance Signal Detector API",
    description="Surfaces public complaints about tech hiring/interviewing platforms.",
    version="1.0.0"
)

# Helper function to initialize detector with standard parameters
def get_detector(min_score: int = 40) -> GrievanceDetector:
    return GrievanceDetector(min_score=min_score)

@app.get("/")
def read_root():
    """
    Returns server status, monitored competitors, and API description.
    """
    return {
        "status": "online",
        "monitored_competitors": list(COMPETITORS.values()),
        "description": "Vikaas.ai Competitor Grievance Signal Detector. Scan for pain points on HackerRank, HireVue, Codility, etc.",
        "endpoints": {
            "GET /signals": "Retrieve all detected grievance signals with filters.",
            "GET /trends": "Retrieve aggregated sentiment metrics and volume by competitor.",
            "POST /trigger": "Manually trigger the background ingestion pipeline."
        }
    }

@app.get("/signals", response_model=List[Signal])
def get_signals(
    competitor: Optional[str] = Query(None, description="Filter signals by competitor name (case-insensitive)"),
    min_score: int = Query(40, description="Minimum confidence score threshold"),
    severity: Optional[str] = Query(None, description="Filter by severity (High, Medium, Low)")
):
    """
    Fetches detected signals from JSON storage, with optional filters.
    """
    detector = get_detector(min_score=min_score)
    signals = detector.storage.load_from_json()
    
    filtered_signals = []
    for sig in signals:
        if sig.signal_score < min_score:
            continue
        if competitor and sig.company.lower() != competitor.lower():
            continue
        if severity and sig.severity_level.lower() != severity.lower():
            continue
        filtered_signals.append(sig)
        
    return filtered_signals

@app.get("/trends")
def get_trends(min_score: int = Query(40, description="Minimum confidence score threshold")):
    """
    Returns aggregated metrics (signal counts, average scores, pain point frequencies) by competitor.
    """
    detector = get_detector(min_score=min_score)
    return detector.get_trends()

@app.post("/trigger", response_model=List[Signal])
def trigger_ingestion(
    source: str = Query("all", description="Data source to run ('all', 'reddit', 'rss', 'web', 'local')"),
    min_score: int = Query(40, description="Minimum confidence score threshold")
):
    """
    Triggers an on-demand scrape and parsing run on the specified data source.
    """
    try:
        detector = get_detector(min_score=min_score)
        signals = detector.run(source=source)
        return signals
    except Exception as e:
        logger.error(f"Failed to execute manual ingestion trigger: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def run_cli():
    """
    Defines CLI argument parser and executes CLI execution flows.
    """
    parser = argparse.ArgumentParser(
        description="Competitor Grievance Signal Detector - Vikaas.ai CLI tool"
    )
    
    # Run parameters
    parser.add_argument(
        "--source", 
        type=str, 
        default="all", 
        choices=["all", "reddit", "rss", "web", "local"],
        help="Specify the target data source to ingest."
    )
    parser.add_argument(
        "--min-score", 
        type=int, 
        default=40, 
        help="Minimum confidence score threshold (0-100) to log a signal."
    )
    parser.add_argument(
        "--competitor", 
        type=str, 
        default=None, 
        help="Filter the terminal print result to a single competitor."
    )
    
    # Export options
    parser.add_argument(
        "--format", 
        type=str, 
        default="json", 
        choices=["json", "csv", "sqlite"],
        help="Choose CLI primary output storage target."
    )
    parser.add_argument(
        "--csv-file", 
        type=str, 
        default="sample_output/signals.csv", 
        help="CSV filepath if csv format is selected."
    )
    
    # API Server option
    parser.add_argument(
        "--serve", 
        action="store_true", 
        help="Start the FastAPI service instead of running a one-off CLI scan."
    )
    parser.add_argument(
        "--port", 
        type=int, 
        default=8000, 
        help="Port number for the FastAPI server (default: 8000)."
    )

    args = parser.parse_args()

    # Serve path
    if args.serve:
        logger.info(f"Starting API server on http://localhost:{args.port}...")
        uvicorn.run("handler:app", host="127.0.0.1", port=args.port, reload=False)
        sys.exit(0)

    # CLI scan path
    detector = GrievanceDetector(min_score=args.min_score)
    csv_path = args.csv_file if args.format == "csv" else None
    
    signals = detector.run(source=args.source, csv_path=csv_path)
    
    # Filter and display in terminal
    filtered_signals = signals
    if args.competitor:
        filtered_signals = [s for s in signals if s.company.lower() == args.competitor.lower()]
        
    print("\n" + "="*80)
    print(f" DETECTED GRIEVANCE SIGNALS (Total: {len(filtered_signals)})")
    print("="*80)
    
    for sig in filtered_signals:
        print(f"\n[Score: {sig.signal_score}] [Severity: {sig.severity_level}] | Company: {sig.company}")
        print(f"Source: {sig.source_url} ({sig.source_platform})")
        print(f"Pain Point: {sig.pain_point_category.upper()}")
        print(f"Keywords: {', '.join(sig.matched_keywords)}")
        print(f"Context Window:\n\"{sig.context_window}\"")
        
        # Format score breakdown for terminal readability
        bd_parts = [f"{k.replace('_', ' ')}: {v:+d}" for k, v in sig.score_breakdown.items() if v != 0 and k != 'final_score']
        print(f"Score Breakdown: [Base Mention: 40, " + ", ".join(bd_parts) + f" => Final: {sig.signal_score}]")
        print(f"Reason: {sig.reason}")
        print("-" * 50)
        
    # Print the beautiful Pipeline Summary Dashboard
    print("\n" + "="*80)
    print(" PIPELINE SUMMARY")
    print("="*80)
    metrics = detector.last_run_metrics
    print(f"Documents processed:           {metrics['documents_processed']}")
    print(f"Competitor mentions:           {metrics['competitor_mentions']}")
    print(f"Candidate grievances:          {metrics['candidate_grievances']}")
    print(f"Final high-confidence signals: {metrics['high_confidence_signals']}")
    
    print("\nTop complained competitor:")
    if metrics['top_competitors']:
        for idx, (comp, count) in enumerate(metrics['top_competitors'][:3], 1):
            print(f"{idx}. {comp} ({count} signal{'s' if count > 1 else ''})")
    else:
        print("None detected")
        
    print("\nMost common pain point:")
    if metrics['top_pain_points']:
        for idx, (pain, count) in enumerate(metrics['top_pain_points'][:3], 1):
            formatted_pain = pain.replace("_", " ").title()
            print(f"{idx}. {formatted_pain} ({count} signal{'s' if count > 1 else ''})")
    else:
        print("None detected")
    print("="*80)
    
    print("\nIngestion pipeline scan completed successfully.")
    
if __name__ == "__main__":
    run_cli()
