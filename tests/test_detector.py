import pytest
from utils.text_utils import clean_text, segment_sentences, tokenize
from utils.keyword_utils import find_competitor_mentions, find_negative_phrases, is_negated
from signals.models import Document
from signals.scorer import SentimentScorer
from signals.classifier import build_signal
from signals.storage import SignalStorage

def test_text_cleaning():
    """
    Verifies that clean_text removes HTML tags and normalizes whitespace.
    """
    html_text = "<div>Hello   <strong>world</strong>! \nNew line.</div>"
    assert clean_text(html_text) == "Hello world! New line."
    assert clean_text("") == ""

def test_sentence_segmentation():
    """
    Tests that sentence segmentation correctly splits on punctuation
    but ignores common abbreviations like 'e.g.', 'vs.', and 'Mr.'.
    """
    text = "Greenhouse is a tool vs. Lever. However, HackerRank is too slow (e.g. for candidates). Is it buggy?"
    sentences = segment_sentences(text)
    
    assert len(sentences) == 3
    assert sentences[0] == "Greenhouse is a tool vs. Lever."
    assert sentences[1] == "However, HackerRank is too slow (e.g. for candidates)."
    assert sentences[2] == "Is it buggy?"

def test_tokenization():
    """
    Tests alphanumeric tokenization.
    """
    text = "HackerRank's tool is clunky."
    tokens = tokenize(text)
    # HackerRank's is split into ['HackerRank', 's']
    assert "HackerRank" in tokens
    assert "clunky" in tokens

def test_competitor_mention_detection():
    """
    Verifies competitor mentions are detected case-insensitive.
    """
    tokens = ["we", "used", "hackerrank", "and", "HireVue"]
    mentions = find_competitor_mentions(tokens)
    assert len(mentions) == 2
    assert mentions[0]["original_name"] == "HackerRank"
    assert mentions[0]["token_index"] == 2
    assert mentions[1]["original_name"] == "HireVue"
    assert mentions[1]["token_index"] == 4

def test_negative_phrase_matching():
    """
    Checks that negative phrases are correctly identified and mapped.
    """
    sentence = "HireVue is expensive and buggy."
    tokens = tokenize(sentence)
    negatives = find_negative_phrases(sentence, tokens)
    
    assert len(negatives) == 2
    phrases = [n["phrase"] for n in negatives]
    assert "expensive" in phrases
    assert "buggy" in phrases

def test_negation_detection():
    """
    Tests that negations within a token window are correctly identified.
    """
    tokens = ["the", "system", "is", "not", "slow", "at", "all"]
    # 'slow' is at token index 4, 'not' is at token index 3
    negated, word = is_negated(tokens, 4, window=3)
    assert negated is True
    assert word == "not"

    # Testing no negation
    tokens_no_neg = ["the", "system", "is", "very", "slow", "at", "all"]
    negated_no, _ = is_negated(tokens_no_neg, 4, window=3)
    assert negated_no is False

def test_sentiment_scorer_logic():
    """
    Verifies the scoring engine's factors, negation penalty, and ambiguity penalty.
    """
    scorer = SentimentScorer()
    
    # Test case 1: Standard clean complaint
    doc1 = Document(
        source_url="https://test.com/1",
        content="HackerRank is expensive.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches = scorer.score_document_sentences(doc1)
    assert len(matches) == 1
    comp, cat, score, breakdown, _ = matches[0]
    assert comp == "HackerRank"
    assert cat == "cost"
    # Base (40) + Same sentence (20) + Proximity (15) = 75
    assert score == 75
    assert breakdown.negation_penalty == 0

    # Test case 2: Negated complaint
    doc2 = Document(
        source_url="https://test.com/2",
        content="HackerRank is not expensive.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches2 = scorer.score_document_sentences(doc2)
    comp, cat, score2, breakdown2, _ = matches2[0]
    # Base (40) + Same sentence (20) + Proximity (15) - Negation (30) = 45
    assert score2 == 45
    assert breakdown2.negation_penalty == 30

    # Test case 3: Ambiguity (Multiple competitors, targets another)
    doc3 = Document(
        source_url="https://test.com/3",
        content="HackerRank is indeed very great, but Codility is slow.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches3 = scorer.score_document_sentences(doc3)
    # We should have matches for both competitors
    assert len(matches3) == 2
    
    # Codility should have the higher score since 'slow' is closer to it
    codility_match = [m for m in matches3 if m[0] == "Codility"][0]
    hackerrank_match = [m for m in matches3 if m[0] == "HackerRank"][0]
    
    # Codility: Base (40) + Sentence (20) + Proximity (15) - Ambiguity (15) = 60
    assert codility_match[2] == 60
    
    # HackerRank: Base (40) + Sentence (20) - Target (20) = 40 (since 'slow' is distant)
    assert hackerrank_match[2] == 40

def test_build_signal():
    """
    Tests building the structured Signal object.
    """
    doc = Document(
        source_url="https://test.com",
        content="HireVue is a recruiter bottleneck.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    scorer = SentimentScorer()
    comp, cat, score, breakdown, sentence = scorer.score_document_sentences(doc)[0]
    
    sig = build_signal(doc, comp, cat, score, breakdown, sentence)
    
    assert sig.company == "HireVue"
    assert sig.pain_point_category == "recruiter_efficiency"
    assert "HireVue" in sig.matched_keywords
    assert "recruiter bottleneck" in sig.matched_keywords
    assert sig.signal_score > 50
    assert sig.severity_level in ["High", "Medium", "Low"]
