"""
Unit tests for scripts/utils.py Phase 1 additions.
No ONNX model or FastAPI required — pure numpy logic.
"""
import numpy as np
import pytest
from scripts.utils import (
    compute_similarity, l2_normalize, is_valid_embedding,
    compute_centroid, search_top_k, compute_margin, margin_status,
    compute_confidence, confidence_level,
)


def unit_vec(seed, dim=512):
    rng = np.random.RandomState(seed)
    v = rng.randn(dim).astype(np.float32)
    return l2_normalize(v)


# ---------- cosine similarity ----------
def test_identical_embeddings_similarity_is_one():
    v = unit_vec(1)
    assert compute_similarity(v, v) == pytest.approx(1.0, abs=1e-5)

def test_orthogonal_embeddings_similarity_near_zero():
    e1 = np.zeros(512, dtype=np.float32); e1[0] = 1.0
    e2 = np.zeros(512, dtype=np.float32); e2[1] = 1.0
    assert compute_similarity(e1, e2) == pytest.approx(0.0, abs=1e-6)


# ---------- l2_normalize / is_valid_embedding ----------
def test_l2_normalize_unit_norm():
    v = np.array([3.0, 4.0] + [0.0]*510, dtype=np.float32)
    n = l2_normalize(v)
    assert np.linalg.norm(n) == pytest.approx(1.0, abs=1e-5)

def test_l2_normalize_zero_vector_does_not_crash():
    v = np.zeros(512, dtype=np.float32)
    out = l2_normalize(v)
    assert out.shape == (512,)

def test_is_valid_embedding_rejects_wrong_dim():
    assert is_valid_embedding(np.ones(100, dtype=np.float32), expected_dim=512) is False

def test_is_valid_embedding_rejects_nan():
    v = unit_vec(2); v[0] = np.nan
    assert is_valid_embedding(v) is False

def test_is_valid_embedding_rejects_zero_norm():
    assert is_valid_embedding(np.zeros(512, dtype=np.float32)) is False

def test_is_valid_embedding_accepts_good_vector():
    assert is_valid_embedding(unit_vec(3)) is True


# ---------- compute_centroid ----------
def test_centroid_is_l2_normalized():
    embs = [unit_vec(i) for i in range(5)]
    c = compute_centroid(embs)
    assert np.linalg.norm(c) == pytest.approx(1.0, abs=1e-5)

def test_centroid_dimension_matches_input():
    embs = [unit_vec(i) for i in range(3)]
    c = compute_centroid(embs)
    assert c.shape[0] == 512

def test_centroid_of_identical_embeddings_equals_input():
    v = unit_vec(7)
    c = compute_centroid([v, v, v])
    assert np.allclose(c, v, atol=1e-5)

def test_centroid_empty_list_raises():
    with pytest.raises(ValueError):
        compute_centroid([])


# ---------- search_top_k ----------
def test_top_k_sorted_descending():
    query = unit_vec(0)
    users = [{"user_id": f"u{i}", "embedding": unit_vec(i).tolist()} for i in range(1, 8)]
    ranked, skipped = search_top_k(query, users, k=5)
    sims = [r["similarity"] for r in ranked]
    assert sims == sorted(sims, reverse=True)
    assert len(ranked) == 5
    assert skipped == []

def test_top_k_truncates_to_k():
    query = unit_vec(0)
    users = [{"user_id": f"u{i}", "embedding": unit_vec(i).tolist()} for i in range(10)]
    ranked, _ = search_top_k(query, users, k=5)
    assert len(ranked) == 5

def test_top_k_fewer_than_k_users_handled_safely():
    query = unit_vec(0)
    users = [{"user_id": "u1", "embedding": unit_vec(1).tolist()}]
    ranked, _ = search_top_k(query, users, k=5)
    assert len(ranked) == 1
    assert ranked[0]["rank"] == 1

def test_top_k_empty_users_returns_empty():
    ranked, skipped = search_top_k(unit_vec(0), [], k=5)
    assert ranked == []

def test_top_k_skips_malformed_embedding_without_crashing():
    query = unit_vec(0)
    users = [
        {"user_id": "good", "embedding": unit_vec(1).tolist()},
        {"user_id": "bad_dim", "embedding": [1.0, 2.0]},
        {"user_id": "bad_nan", "embedding": ([float("nan")] * 512)},
    ]
    ranked, skipped = search_top_k(query, users, k=5)
    assert len(ranked) == 1
    assert ranked[0]["user_id"] == "good"
    assert set(skipped) == {"bad_dim", "bad_nan"}

def test_top_k_ranks_are_sequential_starting_at_1():
    query = unit_vec(0)
    users = [{"user_id": f"u{i}", "embedding": unit_vec(i).tolist()} for i in range(4)]
    ranked, _ = search_top_k(query, users, k=5)
    assert [r["rank"] for r in ranked] == list(range(1, len(ranked) + 1))


# ---------- compute_margin / margin_status ----------
def test_margin_two_candidates():
    top_k = [{"similarity": 0.9}, {"similarity": 0.7}]
    assert compute_margin(top_k) == pytest.approx(0.2)

def test_margin_single_candidate_is_zero():
    assert compute_margin([{"similarity": 0.9}]) == 0.0

def test_margin_no_candidates_is_zero():
    assert compute_margin([]) == 0.0

def test_margin_status_large_vs_small():
    assert margin_status(0.2, margin_threshold=0.10) == "LARGE"
    assert margin_status(0.05, margin_threshold=0.10) == "SMALL"
    assert margin_status(0.10, margin_threshold=0.10) == "LARGE"  # boundary inclusive


# ---------- compute_confidence / confidence_level ----------
def test_confidence_bounded_0_to_1():
    c = compute_confidence(similarity=0.99, margin_score=0.5, quality_score=100,
                            w_similarity=0.5, w_margin=0.3, w_quality=0.2, margin_cap=0.3)
    assert 0.0 <= c <= 1.0

def test_confidence_deterministic_same_inputs_same_output():
    kwargs = dict(similarity=0.8, margin_score=0.15, quality_score=90,
                  w_similarity=0.5, w_margin=0.3, w_quality=0.2, margin_cap=0.3)
    assert compute_confidence(**kwargs) == compute_confidence(**kwargs)

def test_confidence_higher_similarity_gives_higher_confidence():
    base = dict(margin_score=0.15, quality_score=90,
                w_similarity=0.5, w_margin=0.3, w_quality=0.2, margin_cap=0.3)
    low = compute_confidence(similarity=0.4, **base)
    high = compute_confidence(similarity=0.9, **base)
    assert high > low

def test_confidence_negative_similarity_clipped_to_zero_contribution():
    c = compute_confidence(similarity=-0.5, margin_score=0.0, quality_score=0,
                            w_similarity=0.5, w_margin=0.3, w_quality=0.2, margin_cap=0.3)
    assert c == pytest.approx(0.0)

def test_confidence_level_boundaries():
    assert confidence_level(0.9, low_threshold=0.5, high_threshold=0.75) == "HIGH"
    assert confidence_level(0.6, low_threshold=0.5, high_threshold=0.75) == "MEDIUM"
    assert confidence_level(0.3, low_threshold=0.5, high_threshold=0.75) == "LOW"
    assert confidence_level(0.75, low_threshold=0.5, high_threshold=0.75) == "HIGH"  # boundary
