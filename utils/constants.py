"""
Constants and configurations for the Competitor Grievance Signal Detector.
"""

# Config-driven list of competitor platforms in the hiring-tech / interviewing space.
# Normalized to lowercase for robust matching.
COMPETITORS = {
    "hackerrank": "HackerRank",
    "hirevue": "HireVue",
    "codility": "Codility",
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "hackerearth": "HackerEarth",
    "testgorilla": "TestGorilla",
    "imocha": "iMocha"
}

# Mapping of negative complaint phrases and keywords to their primary pain point category.
# These phrases help categorize complaints and form the basis of sentiment detection.
PAIN_POINT_KEYWORDS = {
    # Cost related grievances
    "expensive": "cost",
    "overpriced": "cost",
    "costly": "cost",
    "pricey": "cost",
    "outrageous pricing": "cost",
    
    # Speed & latency issues
    "slow": "speed",
    "slow process": "speed",
    "time consuming": "speed",
    "takes too long": "speed",
    "takes forever": "speed",
    "laggy": "speed",
    
    # Fairness, cheating, discrimination
    "biased": "fairness",
    "unfair": "fairness",
    "bias": "fairness",
    "discrimination": "fairness",
    "cheating": "fairness",
    "plagiarism detection fails": "fairness",
    
    # Usability & UX complaints
    "poor ux": "usability",
    "bad ux": "usability",
    "hard to use": "usability",
    "confusing": "usability",
    "buggy": "usability",
    "frustrating": "usability",
    "clunky": "usability",
    "complicated": "usability",
    "interface is bad": "usability",
    
    # Reliability & inaccuracy issues
    "inaccurate scoring": "reliability",
    "false negatives": "reliability",
    "broken": "reliability",
    "crashed": "reliability",
    "down": "reliability",
    "errors": "reliability",
    "glitch": "reliability",
    "bug": "reliability",
    "failed to load": "reliability",
    
    # Recruiter process issues
    "recruiter bottleneck": "recruiter_efficiency",
    "manual review": "recruiter_efficiency",
    "admin heavy": "recruiter_efficiency",
    "hard to filter": "recruiter_efficiency",
    "clogged pipeline": "recruiter_efficiency",
    
    # Candidate experience issues
    "bad candidate experience": "candidate_experience",
    "poor candidate experience": "candidate_experience",
    "candidate complaint": "candidate_experience",
    "hated it": "candidate_experience",
    "candidates hate": "candidate_experience",
    "waste of time": "candidate_experience",
    
    # Customer support issues
    "terrible support": "support_quality",
    "no response": "support_quality",
    "slow support": "support_quality",
    "bad customer service": "support_quality",
    "support is useless": "support_quality"
}

# Negation words that cancel negative sentiment (e.g. "not slow", "never crashed")
NEGATION_WORDS = {
    "not", "never", "no", "don't", "dont", "doesn't", "doesnt", "won't", "wont", 
    "wasn't", "wasnt", "isn't", "isnt", "haven't", "havent", "hadn't", "hadnt", 
    "can't", "cant", "cannot", "without", "lack", "neither", "nor"
}

# Default scoring engine weights
SCORING_WEIGHTS = {
    "base_mention": 40,
    "same_sentence_match": 20,
    "proximity_window_match": 15,
    "multiple_complaints": 10,
    "pain_point_certainty": 10,
    "ambiguity_penalty": 15,
    "negation_penalty": 30,
    "not_grammatical_target_penalty": 20
}

# Token proximity window size
PROXIMITY_WINDOW_SIZE = 6

# Severity thresholds
SEVERITY_KEYWORDS = {
    "high": ["terrible", "outrageous", "crashed", "broken", "hated", "useless", "discrimination", "cheating"],
    "medium": ["expensive", "slow", "biased", "unfair", "confusing", "buggy", "frustrating", "clunky"]
}
