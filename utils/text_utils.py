import re
from typing import List

# Common abbreviations that should not trigger sentence boundaries
ABBREVIATIONS = {
    "eg", "ie", "vs", "dr", "mr", "mrs", "co", "inc", "corp", "approx", "etc", 
    "vol", "dept", "univ", "approx", "al"
}

def clean_text(text: str) -> str:
    """
    Strips HTML tags, normalizes whitespace, and cleans up raw crawled content.
    """
    if not text:
        return ""
    # Strip HTML tags by replacing with space
    text = re.sub(r'<[^>]*>', ' ', text)
    # Replace multiple spaces/newlines with a single space
    text = re.sub(r'\s+', ' ', text)
    # Clean up spaces before punctuation marks
    text = re.sub(r'\s+([.!?])', r'\1', text)
    return text.strip()

def segment_sentences(text: str) -> List[str]:
    """
    Splits text into individual sentences. Handles abbreviations and newlines.
    """
    if not text:
        return []
    
    # Pre-split on multiple newlines as structural sentence breaks
    blocks = [b.strip() for b in re.split(r'\n+', text) if b.strip()]
    
    sentences = []
    for block in blocks:
        # Split on standard punctuation followed by space while capturing delimiters
        raw_splits = re.split(r'(\s*[.!?]\s+)', block)
        
        current_sentence = ""
        i = 0
        while i < len(raw_splits):
            part = raw_splits[i]
            
            if i % 2 == 0:
                # Segment content
                current_sentence += part
            else:
                # Delimiter content
                # Inspect preceding words in the accumulated sentence
                words = re.findall(r'\b\w+\b', current_sentence)
                last_word = words[-1].lower() if words else ""
                
                # Check for standard abbreviations or multipart abbreviations like e.g., i.e.
                is_abbrev = False
                if last_word in ABBREVIATIONS:
                    is_abbrev = True
                elif last_word == "g" and len(words) >= 2 and words[-2].lower() == "e":
                    is_abbrev = True
                elif last_word == "e" and len(words) >= 2 and words[-2].lower() == "i":
                    is_abbrev = True
                    
                if is_abbrev:
                    # Preceded by abbreviation, do not split
                    current_sentence += part
                else:
                    # Valid sentence end
                    full_sentence = (current_sentence + part.strip()).strip()
                    if full_sentence:
                        sentences.append(full_sentence)
                    current_sentence = ""
            i += 1
            
        if current_sentence.strip():
            sentences.append(current_sentence.strip())
            
    return [s for s in sentences if s]

def tokenize(text: str) -> List[str]:
    """
    Splits a string into a list of alphanumeric tokens, keeping case.
    Useful for token window analysis.
    """
    if not text:
        return []
    # Match words and numbers, or common punctuation tags if needed, 
    # but standard alphanumeric tokenization is best for token distance.
    return re.findall(r'\b\w+\b', text)
