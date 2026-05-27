from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class Document(BaseModel):
    """
    Represents raw, ingested text data from external sources (Reddit, RSS, review pages).
    """
    source_url: str
    content: str
    title: Optional[str] = None
    author: Optional[str] = None
    created_at: str
    platform: str

class ScoringBreakdown(BaseModel):
    """
    Detailed transparent trace of how the confidence score was calculated.
    """
    base_score: int = 0
    same_sentence_bonus: int = 0
    proximity_bonus: int = 0
    multi_complaint_bonus: int = 0
    certainty_bonus: int = 0
    ambiguity_penalty: int = 0
    negation_penalty: int = 0
    non_target_penalty: int = 0
    final_score: int = 0
    explanation: str

class Signal(BaseModel):
    """
    The output signal schema matching the required output format.
    """
    company: str
    signal_type: str = "competitor_negative_feedback"
    source_url: str
    matched_keywords: List[str]
    pain_point_category: str
    signal_score: int
    detected_at: str
    reason: str
    
    # Extra metadata fields to make the intelligence tool rich
    severity_level: str = "Medium"
    raw_text_snippet: str
    source_platform: str
    scoring_breakdown: ScoringBreakdown
    
    # New advanced fields for production-grade capability
    pain_points: List[str] = Field(default_factory=list)
    primary_pain_point: str = ""
    score_breakdown: Dict[str, int] = Field(default_factory=dict)
    context_window: str = ""

class TrendSummary(BaseModel):
    """
    Aggregated stats by competitor for trend analysis.
    """
    competitor: str
    total_signals: int
    average_score: float
    pain_point_distribution: Dict[str, int]
    severity_distribution: Dict[str, int]
