import pytest
from utils.text_utils import clean_text, segment_sentences, tokenize
from utils.keyword_utils import find_competitor_mentions, find_negative_phrases, is_negated
from signals.models import Document
from signals.scorer import SentimentScorer
from signals.classifier import build_signal
from signals.storage import SignalStorage
from signals.detector import GrievanceDetector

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
    comp, cat, score, breakdown, _, _ = matches[0]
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
    comp, cat, score2, breakdown2, _, _ = matches2[0]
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
    
    # HackerRank: Base (40) + Sentence (20) - Target (30) = 30 (since 'slow' is distant)
    assert hackerrank_match[2] == 30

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
    comp, cat, score, breakdown, sentence, pain_points = scorer.score_document_sentences(doc)[0]
    
    sig = build_signal(doc, comp, cat, score, breakdown, sentence, pain_points)
    
    assert sig.company == "HireVue"
    assert sig.pain_point_category == "recruiter_efficiency"
    assert "HireVue" in sig.matched_keywords
    assert "recruiter bottleneck" in sig.matched_keywords
    assert sig.signal_score > 50
    assert sig.severity_level in ["High", "Medium", "Low"]

def test_multi_complaint_bonus():
    """
    Tests that multiple distinct negative phrases in one sentence increase the score.
    """
    scorer = SentimentScorer()
    doc = Document(
        source_url="https://test.com",
        content="Codility is slow and has inaccurate scoring.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches = scorer.score_document_sentences(doc)
    # Multiple negative phrases can generate multiple matches for the same competitor
    assert len(matches) >= 1
    
    # Check that at least one match has the multi-complaint bonus
    has_multi_bonus = any(m[3].multi_complaint_bonus == 10 for m in matches)
    assert has_multi_bonus, "Expected at least one match with multi-complaint bonus"

def test_certainty_bonus():
    """
    Tests that high-certainty multi-word phrases receive a bonus.
    """
    scorer = SentimentScorer()
    doc = Document(
        source_url="https://test.com",
        content="Greenhouse has a recruiter bottleneck.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches = scorer.score_document_sentences(doc)
    comp, cat, score, breakdown, _, _ = matches[0]
    
    # Should have certainty bonus for "recruiter bottleneck"
    assert breakdown.certainty_bonus == 10
    assert cat == "recruiter_efficiency"

def test_pain_point_categories():
    """
    Tests that different negative phrases map to correct pain point categories.
    """
    scorer = SentimentScorer()
    
    # Cost category
    doc1 = Document(
        source_url="https://test.com",
        content="HackerRank is expensive.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches1 = scorer.score_document_sentences(doc1)
    assert matches1[0][1] == "cost"
    
    # Speed category
    doc2 = Document(
        source_url="https://test.com",
        content="Lever is slow.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches2 = scorer.score_document_sentences(doc2)
    assert matches2[0][1] == "speed"
    
    # Fairness category
    doc3 = Document(
        source_url="https://test.com",
        content="HireVue is biased.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches3 = scorer.score_document_sentences(doc3)
    assert matches3[0][1] == "fairness"

def test_edge_case_punctuation():
    """
    Tests that punctuation doesn't break detection when competitor and keyword are in same sentence.
    """
    scorer = SentimentScorer()
    doc = Document(
        source_url="https://test.com",
        content="HackerRank is buggy (really clunky).",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches = scorer.score_document_sentences(doc)
    # Should detect in at least one sentence
    assert len(matches) >= 1

def test_complex_negation():
    """
    Tests more complex negation scenarios with negation words that are in the keyword list.
    """
    scorer = SentimentScorer()
    
    # "not" as negation with a keyword that's in the list
    doc1 = Document(
        source_url="https://test.com",
        content="Codility is not buggy.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches1 = scorer.score_document_sentences(doc1)
    # Should generate a match but with negation penalty
    assert len(matches1) >= 1
    assert matches1[0][3].negation_penalty == 30
    
    # "without" as negation with a keyword that's in the list
    doc2 = Document(
        source_url="https://test.com",
        content="Greenhouse works without errors.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches2 = scorer.score_document_sentences(doc2)
    # Should generate a match but with negation penalty
    assert len(matches2) >= 1
    assert matches2[0][3].negation_penalty == 30

def test_advanced_features():
    """
    Verifies that the new advanced production-grade features work correctly:
    - Target competitor precision filtering (downgrading non-targets below threshold).
    - Multi-pain point grouping (no duplicate signal inflation, tracking primary and all pain points).
    - Structured score breakdowns in JSON.
    - Context window highlighting.
    """
    scorer = SentimentScorer()
    
    # 1. Test multi-pain point grouping in a single sentence
    doc_multi = Document(
        source_url="https://test.com/multi",
        content="Codility was extremely slow to load and had highly inaccurate scoring.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches = scorer.score_document_sentences(doc_multi)
    # Should have exactly ONE signal for Codility in the sentence
    assert len(matches) == 1
    comp, primary_pain, score, breakdown, sentence, pain_points = matches[0]
    
    assert comp == "Codility"
    assert "speed" in pain_points
    assert "reliability" in pain_points
    # "slow" is closer than "inaccurate scoring", so speed gets proximity bonus and becomes primary
    assert primary_pain == "speed"
    
    # 2. Test visual context window and serialized score breakdown
    sig = build_signal(doc_multi, comp, primary_pain, score, breakdown, sentence, pain_points)
    assert sig.primary_pain_point == "speed"
    assert sig.pain_points == ["reliability", "speed"] or sig.pain_points == ["speed", "reliability"]
    assert sig.context_window.startswith("...") or "Codility" in sig.context_window
    assert sig.score_breakdown["competitor_detected"] == 40
    assert sig.score_breakdown["same_sentence_negative_phrase"] == 20
    assert sig.score_breakdown["certainty_bonus"] == 0
    assert sig.score_breakdown["token_window_bonus"] == 15
    
    # 3. Test precision target filtering (suppression of non-targets)
    # With a sentence targeting Codility, HackerRank should get downgraded to score 30
    doc_comparison = Document(
        source_url="https://test.com/comparison",
        content="We loved the user interface of HackerRank, but Codility has inaccurate scoring.",
        created_at="2026-05-27T10:00:00Z",
        platform="Test"
    )
    matches_comp = scorer.score_document_sentences(doc_comparison)
    assert len(matches_comp) == 2
    
    hr_match = [m for m in matches_comp if m[0] == "HackerRank"][0]
    assert hr_match[2] == 30  # Downgraded to 30 (Base 40 + Sentence 20 - Target Penalty 30)
    
    # Filter with min_score threshold of 40 (standard default)
    detector = GrievanceDetector(min_score=40)
    signals = detector.run(source="local")
    
    # Ensure HackerRank is not surfaced as a signal for the comparative sentences where it isn't the target
    # Specifically, check the comparative mock post (Sample 5)
    for sig in signals:
        if "HackerRank has a great library, but Codility was very slow to load" in sig.raw_text_snippet:
            # The signal should ONLY be for Codility, NOT HackerRank!
            assert sig.company == "Codility"
            assert sig.company != "HackerRank"

    # 4. Test target-based duplicate suppression
    # For Sample 9 (HackerRank slow compiler), the document has two sentences with speed complaints.
    # Our deduplication must merge them, resulting in only ONE HackerRank speed signal.
    hr_speed_signals = [s for s in signals if s.company == "HackerRank" and s.pain_point_category == "speed"]
    # We should have exactly 1 signal (not 2)
    assert len(hr_speed_signals) == 1
    # Verify that the tie-breaker correctly kept the longer/more descriptive context sentence (length 39 > 28)
    assert len(hr_speed_signals[0].raw_text_snippet) >= 35

