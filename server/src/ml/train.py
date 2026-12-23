"""Train, evaluate, and use the Browse recommendation model."""

from __future__ import annotations

import argparse
import csv
import json
from collections.abc import Iterable
from itertools import groupby
from math import asin, cos, log1p, radians, sin, sqrt
from pathlib import Path
from typing import TYPE_CHECKING

from joblib import dump

if TYPE_CHECKING:
    from sklearn.pipeline import Pipeline

FEATURE_NAMES = ("distance_km", "shared_tags", "candidate_fame")

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "artifacts" / "logistic.joblib"



def distance_km(
    first_lat: float, first_lon: float, second_lat: float, second_lon: float
) -> float:
    """Return the distance in kilometers between two coordinates in degrees."""
    lat1, lon1, lat2, lon2 = map(
        radians, (first_lat, first_lon, second_lat, second_lon)
    )
    a = sin((lat2 - lat1) / 2) ** 2 + (
        cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 6371.0088 * 2 * asin(sqrt(min(1.0, a)))


def feature_row(distance: float, shared_tags: float, candidate_fame: float) -> list[float]:
    """Build one model input from the raw CSV or backend values."""
    return [log1p(distance), shared_tags, log1p(candidate_fame)]


def score_candidates(
    model: Pipeline, candidates: Iterable[tuple[float, float, float]]
) -> list[float]:
    """Return like scores for (distance_km, shared_tags, candidate_fame) tuples."""
    features = [feature_row(*candidate) for candidate in candidates]
    if not features:
        return []
    return model.predict_proba(features)[:, 1].tolist()


def session_metrics(
    rows: list[dict[str, str]], scores: list[float]
) -> dict[str, float | int | None]:
    """Measure like prediction and how well scores rank candidates within sessions."""
    from sklearn.metrics import average_precision_score, ndcg_score, roc_auc_score

    labels = [int(row["liked"]) for row in rows]
    session_ndcg = []
    paired_rows = zip(rows, scores)
    for _, group in groupby(paired_rows, key=lambda item: item[0]["session_id"]):
        session = list(group)
        outcomes = [int(row["liked"]) for row, _ in session]
        if len(session) > 1 and any(outcomes):
            session_ndcg.append(ndcg_score([outcomes], [[score for _, score in session]], k=10))
    return {
        "roc_auc": roc_auc_score(labels, scores),
        "average_precision": average_precision_score(labels, scores),
        "ndcg_at_10": sum(session_ndcg) / len(session_ndcg) if session_ndcg else None,
        "sessions_used_for_ndcg": len(session_ndcg),
    }


def raw_features(row: dict[str, str]) -> tuple[float, float, float]:
    distance, shared, fame = (float(row[key]) for key in FEATURE_NAMES)
    return distance, shared, fame


def baseline_score(distance: float, shared: float, fame: float) -> float:
    """Fixed proximity, shared interests, and fame score."""
    return -distance / 10 + shared / 3 + 0.2 * log1p(fame)


def main() -> None:
    from sklearn import __version__ as sklearn_version
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_MODEL.with_name("interactions.csv"))
    parser.add_argument("--output", type=Path, default=DEFAULT_MODEL.parent)
    args = parser.parse_args()
    with args.input.expanduser().resolve().open(encoding="utf-8", newline="") as file:
        rows = sorted(csv.DictReader(file), key=lambda row: int(row["impression_id"]))

    sessions = list(dict.fromkeys(row["session_id"] for row in rows))
    cutoff = int(len(sessions) * 0.8)
    if not 0 < cutoff < len(sessions):
        parser.error("at least two sessions are needed")
    test_sessions = set(sessions[cutoff:])
    train = [row for row in rows if row["session_id"] not in test_sessions]
    test = [row for row in rows if row["session_id"] in test_sessions]
    labels = [int(row["liked"]) for row in train]
    if set(labels) != {0, 1} or {int(row["liked"]) for row in test} != {0, 1}:
        parser.error("train and test splits must each contain both classes")

    model = make_pipeline(StandardScaler(), LogisticRegression())
    model.fit([feature_row(*raw_features(row)) for row in train], labels)
    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    candidates = [raw_features(row) for row in test]
    scores = score_candidates(model, candidates)
    report = {
        "train_rows": len(train),
        "test_rows": len(test),
        "test_sessions": len(test_sessions),
        "test_like_rate": sum(int(row["liked"]) for row in test) / len(test),
        "logistic_regression": session_metrics(test, scores),
        "weighted_baseline": session_metrics(test, [baseline_score(*row) for row in candidates]),
    }
    result = json.dumps(report, indent=2)
    dump({
        "schema_version": 1,
        "features": FEATURE_NAMES,
        "sklearn_version": sklearn_version,
        "model": model,
    }, output / DEFAULT_MODEL.name)
    (output / "metrics.json").write_text(result + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
