from typing import List, Dict, Any, Tuple
from signals.models import Signal, ScoringBreakdown, Document
from utils.constants import SEVERITY_KEYWORDS
from utils.logger import logger
import time

def classify_severity(score: int, sentence: str) -> str:
    """
    Classifies a signal's severity level (Low, Medium, High) based on
    the confidence score and presence of high-intensity words.
    """
    sentence_lower = sentence.lower()
    
    # Check for highly negative/critical keywords
    has_high_severity_word = any(word in sentence_lower for word in SEVERITY_KEYWORDS["high"])
    
    if score >= 75 or (score >= 60 and has_high_severity_word):
        return "High"
    elif score >= 45:
        return "Medium"
    else:
        return "Low"

def build_signal(
    doc: Document,
    competitor: str,
    category: str,
    score: int,
    breakdown: ScoringBreakdown,
    sentence: str
) -> Signal:
    """
    Constructs a validated Signal object from scoring outputs, mapping matched keywords,
    generating a plain-English explanation, and setting severity.
    """
    sentence_lower = sentence.lower()
    
    # Identify which specific negative keywords were matched in the sentence
    from utils.constants import PAIN_POINT_KEYWORDS
    matched_negatives = []
    for keyword in PAIN_POINT_KEYWORDS:
        if keyword in sentence_lower:
            matched_negatives.append(keyword)
            
    # The output format requires `matched_keywords` to include competitor and negative phrases
    matched_keywords = [competitor] + list(set(matched_negatives))
    
    severity = classify_severity(score, sentence)
    
    # Formulate a clean plain language explanation for why this was surfaced
    reason = (
        f"Detected competitor mention ({competitor}) with a '{category}' grievance "
        f"('{', '.join(matched_negatives)}') in {doc.platform}. Score details: {breakdown.explanation}"
    )
    
    # Format detected_at time
    # If the document has a valid timestamp we carry it over, else use current time
    detected_at = doc.created_at if doc.created_at else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    
    return Signal(
        company=competitor,
        signal_type="competitor_negative_feedback",
        source_url=doc.source_url,
        matched_keywords=matched_keywords,
        pain_point_category=category,
        signal_score=score,
        detected_at=detected_at,
        reason=reason,
        severity_level=severity,
        raw_text_snippet=sentence,
        source_platform=doc.platform,
        scoring_breakdown=breakdown
    )
