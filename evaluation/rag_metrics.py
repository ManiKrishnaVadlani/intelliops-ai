"""Deterministic RAG metrics against explicitly labeled document and citation IDs."""

import argparse
import json
from pathlib import Path


def score(ranked_ids, relevant_ids, cited_ids=(), supported_citation_ids=()):
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("A retrieval evaluation needs at least one relevance judgment")
    ranked = list(dict.fromkeys(ranked_ids))
    cited, supported = set(cited_ids), set(supported_citation_ids)
    first = next(
        (index for index, key in enumerate(ranked, 1) if key in relevant), None
    )
    return {
        "recall_at_k": len(relevant.intersection(ranked)) / len(relevant),
        "reciprocal_rank": 1 / first if first else 0,
        "citation_precision": len(cited.intersection(supported)) / len(cited)
        if cited
        else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "judgments",
        type=Path,
        help="JSON array of labeled retrieval and citation cases",
    )
    arguments = parser.parse_args()
    cases = json.loads(arguments.judgments.read_text(encoding="utf-8"))
    print(
        json.dumps(
            [
                {
                    "id": case["id"],
                    **score(
                        case["ranked_ids"],
                        case["relevant_ids"],
                        case.get("cited_ids", []),
                        case.get("supported_citation_ids", []),
                    ),
                }
                for case in cases
            ],
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
