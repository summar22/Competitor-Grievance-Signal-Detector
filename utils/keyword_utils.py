import re
from typing import List, Dict, Any, Tuple
from utils.constants import COMPETITORS, PAIN_POINT_KEYWORDS, NEGATION_WORDS

def find_competitor_mentions(tokens: List[str]) -> List[Dict[str, Any]]:
    """
    Finds mentions of competitors in the list of tokens.
    Returns a list of dicts: {'competitor_key': str, 'original_name': str, 'token_index': int}
    """
    mentions = []
    for idx, token in enumerate(tokens):
        token_lower = token.lower()
        if token_lower in COMPETITORS:
            mentions.append({
                "competitor_key": token_lower,
                "original_name": COMPETITORS[token_lower],
                "token_index": idx
            })
    return mentions

def find_negative_phrases(sentence: str, tokens: List[str]) -> List[Dict[str, Any]]:
    """
    Finds negative phrases in a sentence/tokens.
    Handles both multi-word phrases (e.g., "bad candidate experience") and single-word complaints.
    Returns a list of dicts: {'phrase': str, 'category': str, 'start_token_idx': int, 'end_token_idx': int}
    """
    matches = []
    sentence_lower = sentence.lower()
    
    # We look for each negative phrase in constants
    for phrase, category in PAIN_POINT_KEYWORDS.items():
        # Match multi-word or single-word using word boundaries in regex
        # Use regex to find all start/end character offsets
        pattern = r'\b' + re.escape(phrase) + r'\b'
        for match in re.finditer(pattern, sentence_lower):
            char_start = match.start()
            char_end = match.end()
            
            # Map character offsets to token indices
            # Let's count how many words are before char_start
            before_text = sentence[:char_start]
            # Tokenize before_text to find start token index
            start_token_idx = len(re.findall(r'\b\w+\b', before_text))
            
            # Count tokens inside the matched phrase
            matched_text = sentence[char_start:char_end]
            phrase_token_count = len(re.findall(r'\b\w+\b', matched_text))
            end_token_idx = start_token_idx + phrase_token_count - 1
            
            matches.append({
                "phrase": phrase,
                "category": category,
                "start_token_idx": start_token_idx,
                "end_token_idx": end_token_idx
            })
            
    return matches

def is_negated(tokens: List[str], target_token_idx: int, window: int = 3) -> Tuple[bool, str]:
    """
    Checks if a negative phrase at target_token_idx is negated by a nearby negation word
    occurring up to `window` tokens to the left.
    Returns (is_negated, negation_word).
    """
    start_idx = max(0, target_token_idx - window)
    for idx in range(start_idx, target_token_idx):
        word = tokens[idx].lower()
        if word in NEGATION_WORDS:
            return True, word
    return False, ""
