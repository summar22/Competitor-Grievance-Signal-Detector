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

def get_context_window(content: str, sentence: str, char_window: int = 45) -> str:
    """
    Extracts a focused text window around the matched grievance sentence.
    """
    if not content or not sentence:
        return f'"{sentence}"'
        
    idx = content.find(sentence)
    if idx == -1:
        idx = content.lower().find(sentence.lower())
        
    if idx == -1:
        return f'"{sentence}"'
        
    start_idx = max(0, idx - char_window)
    end_idx = min(len(content), idx + len(sentence) + char_window)
    
    context = content[start_idx:end_idx]
    
    prefix = "..." if start_idx > 0 else ""
    suffix = "..." if end_idx < len(content) else ""
    
    return f'{prefix}{context}{suffix}'

def build_signal(
    doc: Document,
    competitor: str,
    category: str,
    score: int,
    breakdown: ScoringBreakdown,
    sentence: str,
    pain_points: List[str] = None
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
    
    # Generate explicit integer score breakdown dict
    score_breakdown = {
        "competitor_detected": breakdown.base_score,
        "same_sentence_negative_phrase": breakdown.same_sentence_bonus,
        "token_window_bonus": breakdown.proximity_bonus,
        "ambiguity_penalty": -breakdown.ambiguity_penalty if breakdown.ambiguity_penalty > 0 else 0,
        "multiple_complaints_bonus": breakdown.multi_complaint_bonus,
        "certainty_bonus": breakdown.certainty_bonus,
        "negation_penalty": -breakdown.negation_penalty if breakdown.negation_penalty > 0 else 0,
        "non_target_penalty": -breakdown.non_target_penalty if breakdown.non_target_penalty > 0 else 0,
        "final_score": breakdown.final_score
    }
    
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
        scoring_breakdown=breakdown,
        pain_points=pain_points or [category],
        primary_pain_point=category,
        score_breakdown=score_breakdown,
        context_window=get_context_window(doc.content, sentence)
    )
