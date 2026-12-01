from evaluation.rag_metrics import score


def test_labeled_retrieval_and_citation_metrics():
    result = score(
        ["irrelevant", "a", "a", "b"], ["a", "b", "c"], ["a", "irrelevant"], ["a"]
    )
    assert result == {
        "recall_at_k": 2 / 3,
        "reciprocal_rank": 0.5,
        "citation_precision": 0.5,
    }
    assert score([], ["required"])["citation_precision"] is None
