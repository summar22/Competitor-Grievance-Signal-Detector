from typing import List, Dict, Any, Tuple
from signals.models import ScoringBreakdown, Document
from utils.constants import SCORING_WEIGHTS, PROXIMITY_WINDOW_SIZE, PAIN_POINT_KEYWORDS, SEVERITY_KEYWORDS
from utils.text_utils import segment_sentences, tokenize
from utils.keyword_utils import find_competitor_mentions, find_negative_phrases, is_negated
from utils.logger import logger

class SentimentScorer:
    """
    Evaluates raw text documents to detect competitor negative sentiment signals,
    calculating a 0-100 confidence score based on token distance, negation, and syntax context.
    """
    def __init__(self, weights: Dict[str, int] = None):
        self.weights = weights or SCORING_WEIGHTS

    def score_document_sentences(self, doc: Document) -> List[Tuple[str, str, int, ScoringBreakdown, str, List[str]]]:
        """
        Segments the document into sentences and scores each candidate pair of
        (Competitor, Negative Phrase).
        Returns a list of tuples: (competitor_name, primary_pain_point, final_score, scoring_breakdown, matching_sentence, pain_points)
        """
        candidate_signals = []
        sentences = segment_sentences(doc.content)
        
        for sentence in sentences:
            tokens = tokenize(sentence)
            if not tokens:
                continue
                
            competitors = find_competitor_mentions(tokens)
            if not competitors:
                continue
                
            negatives = find_negative_phrases(sentence, tokens)
            if not negatives:
                continue
                
            # Evaluate each competitor mention in the sentence
            for comp in competitors:
                comp_idx = comp["token_index"]
                comp_name = comp["original_name"]
                comp_neg_scores = []
                
                # Evaluate against each negative phrase in the sentence
                for neg in negatives:
                    neg_category = neg["category"]
                    neg_phrase = neg["phrase"]
                    start_neg_idx = neg["start_token_idx"]
                    end_neg_idx = neg["end_token_idx"]
                    
                    # 1. Base Score for competitor mention
                    base_score = self.weights["base_mention"]
                    reason_parts = ["Competitor detected in text (+40)"]
                    
                    # 2. Same sentence match bonus
                    same_sentence_bonus = self.weights["same_sentence_match"]
                    reason_parts.append("Negative phrase in the same sentence (+20)")
                    
                    # 3 & 5. Token Proximity & Ambiguity / Grammatical Target check
                    proximity_bonus = 0
                    ambiguity_penalty = 0
                    non_target_penalty = 0
                    
                    if len(competitors) > 1:
                        # Find the closest competitor to this negative phrase
                        closest_comp = None
                        min_comp_dist = 9999
                        for other_comp in competitors:
                            dist = min(abs(other_comp["token_index"] - start_neg_idx), abs(other_comp["token_index"] - end_neg_idx))
                            if dist < min_comp_dist:
                                min_comp_dist = dist
                                closest_comp = other_comp["original_name"]
                                
                        # If this competitor is NOT the closest one to the negative phrase,
                        # it is likely the negative phrase refers to another competitor.
                        # Apply non-target penalty and DO NOT award proximity bonus.
                        if closest_comp != comp_name:
                            non_target_penalty = self.weights["not_grammatical_target_penalty"]
                            reason_parts.append(f"Negativity targets another competitor ({closest_comp}) closer to the phrase (-{non_target_penalty})")
                        else:
                            # If it is the closest but multiple competitors are mentioned,
                            # there is still inherent ambiguity. Apply ambiguity penalty.
                            ambiguity_penalty = self.weights["ambiguity_penalty"]
                            reason_parts.append("Multiple competitors mentioned in sentence, causing ambiguity (-15)")
                            
                            # Award proximity bonus if close
                            distance = min(abs(comp_idx - start_neg_idx), abs(comp_idx - end_neg_idx))
                            if distance <= PROXIMITY_WINDOW_SIZE:
                                proximity_bonus = self.weights["proximity_window_match"]
                                reason_parts.append(f"Negative phrase is within token window of size {PROXIMITY_WINDOW_SIZE} (+15)")
                    else:
                        # Single competitor, award proximity bonus if close
                        distance = min(abs(comp_idx - start_neg_idx), abs(comp_idx - end_neg_idx))
                        if distance <= PROXIMITY_WINDOW_SIZE:
                            proximity_bonus = self.weights["proximity_window_match"]
                            reason_parts.append(f"Negative phrase is within token window of size {PROXIMITY_WINDOW_SIZE} (+15)")
                            
                    # 4. Negation check
                    negation_penalty = 0
                    negated, neg_word = is_negated(tokens, start_neg_idx)
                    if negated:
                        negation_penalty = self.weights["negation_penalty"]
                        reason_parts.append(f"Negation word '{neg_word}' found within 3 tokens of negative phrase (-30)")
                        
                    # 6. Multiple distinct complaints in the same sentence
                    # (more than 1 negative phrase mapped)
                    multi_complaint_bonus = 0
                    if len(negatives) > 1 and non_target_penalty == 0:
                        multi_complaint_bonus = self.weights["multiple_complaints"]
                        reason_parts.append("Multiple complaints detected in sentence (+10)")
                        
                    # 7. Pain Point Certainty
                    # Phrases that are multi-word are generally much more specific and high-certainty
                    certainty_bonus = 0
                    # If this is not the grammatical target, we do NOT award the certainty bonus for this competitor.
                    if non_target_penalty == 0:
                        is_specific = len(neg_phrase.split()) > 1 or neg_phrase in [
                            "inaccurate scoring", "recruiter bottleneck", "false negatives", 
                            "bad candidate experience", "terrible support"
                        ]
                        if is_specific:
                            certainty_bonus = self.weights["pain_point_certainty"]
                            reason_parts.append(f"High-certainty complaint keyword '{neg_phrase}' (+10)")
                            
                    # Calculate final score
                    final_score = (
                        base_score +
                        same_sentence_bonus +
                        proximity_bonus +
                        multi_complaint_bonus +
                        certainty_bonus -
                        negation_penalty -
                        ambiguity_penalty -
                        non_target_penalty
                    )
                    
                    # Ensure score is strictly bounded [0, 100]
                    final_score = max(0, min(100, final_score))
                    
                    explanation = ". ".join(reason_parts) + "."
                    
                    breakdown = ScoringBreakdown(
                        base_score=base_score,
                        same_sentence_bonus=same_sentence_bonus,
                        proximity_bonus=proximity_bonus,
                        multi_complaint_bonus=multi_complaint_bonus,
                        certainty_bonus=certainty_bonus,
                        ambiguity_penalty=ambiguity_penalty,
                        negation_penalty=negation_penalty,
                        non_target_penalty=non_target_penalty,
                        final_score=final_score,
                        explanation=explanation
                    )
                    
                    # Store as candidate: (phrase_category, score, distance_to_phrase, breakdown, phrase)
                    dist_to_phrase = min(abs(comp_idx - start_neg_idx), abs(comp_idx - end_neg_idx))
                    comp_neg_scores.append((neg_category, final_score, dist_to_phrase, breakdown, neg_phrase))
                
                # Group and return the highest scoring negative phrase's details
                if comp_neg_scores:
                    # Sort by score descending, then by distance to phrase ascending (tie-breaker)
                    comp_neg_scores.sort(key=lambda x: (x[1], -x[2]), reverse=True)
                    best_cat, highest_score, _, best_breakdown, best_phrase = comp_neg_scores[0]
                    
                    # Get unique list of pain point categories detected for this competitor
                    pain_points = list(dict.fromkeys([item[0] for item in comp_neg_scores]))
                    
                    candidate_signals.append((
                        comp_name,
                        best_cat,
                        highest_score,
                        best_breakdown,
                        sentence,
                        pain_points
                    ))
                    
        return candidate_signals
