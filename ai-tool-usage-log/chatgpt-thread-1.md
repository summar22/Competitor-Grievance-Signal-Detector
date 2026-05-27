# AI Chat Thread Log: Competitor Grievance Signal Detector Design

This log documents the interactive prompt engineering and design process behind building the Competitor Grievance Signal Detector for Vikaas.ai.

## Session 1: Architecture & NLP Strategy
**User Prompt:**
> Build a production-quality Python project called “Competitor Grievance Signal Detector”. It must scan Reddit JSON endpoints, RSS, review pages, and identify competitor mentions, negative sentiment, pain-point categories, and assign a confidence score. Must run locally without cloud, paid APIs, or runtime LLM calls.

**System Design Choices:**
1. **Pipeline Architecture**: Standard ingestion pipeline consisting of:
   * **Fetchers**: Decoupled modules for different sources (Reddit JSON, RSS Search XML, general HTML, fallback Mock dataset).
   * **Parser**: Normalization, HTML stripping, unescaping, date formatting.
   * **Scorer**: Point-based proximity scoring engine with negation & target context filters.
   * **Classifier**: Severity assessment and pain-point categorization.
   * **Storage**: JSON appending, CSV exporting, and SQLite database storage.
   * **Handler**: Dual-purpose CLI runner and FastAPI server wrapper.

2. **Why Rule-Based NLP Instead of LLMs/Heavy ML**:
   * **No Runtime AI Cost**: Standard LLM APIs (OpenAI, Anthropic) require api keys, internet access, and cost money per token.
   * **Deterministic Confidence Scores**: Rules like "+40 for mention," "+20 for sentence alignment," "-30 for negation" are fully auditable, explainable, and debuggable. Deep learning models act as black boxes.
   * **Ultra-Fast & Offline-Friendly**: Runs in milliseconds on standard CPU hardware without downloading multi-gigabyte PyTorch weights.

## Session 2: Refining the Scorer Logic
**User Prompt:**
> Sentiment detection without an AI model is noisy. A negative phrase next to a competitor name is not always a complaint about that competitor. How can we make the scoring logic sophisticated?

**Scoring Heuristics Developed:**
* **Negation Checking**: Backtrack from a matched negative keyword up to 3 tokens. If a word like "not", "never", "no" is found, apply a `-30` penalty.
* **Competitor Proximity**: Calculate absolute token distance. Add `+15` if the negative keyword is within `PROXIMITY_WINDOW_SIZE` (6 tokens) of the competitor.
* **Ambiguity Handling**: If multiple competitors are mentioned in the same sentence:
  * Map the negative keyword to the *closest* competitor by token distance.
  * If the competitor is the closest one, still apply a `-15` ambiguity penalty.
  * If the competitor is *not* the closest one, apply a `-20` non-target penalty (indicating the complaint refers to another platform).

## Session 3: Storage & Entrypoints
**User Prompt:**
> I want the final output to feel like a real internal intelligence tool, not a tutorial project.

**Actions Taken:**
* Integrated a SQLite database store option (`signals.db`) with unique constraints to prevent duplicating signal data across multiple cron/CLI runs.
* Implemented trend aggregation endpoints `/trends` summarizing total counts, average confidence, pain point distributions, and severity counts by competitor.
* Packaged `handler.py` with FastAPI uvicorn support (`--serve`) and argparse CLI parameters.
