from __future__ import annotations

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from joblib import load

from src.exceptions.http import RecommendationUnavailable
from src.browse.schemas.browse import BrowseProfile
from src.ml.train import DEFAULT_MODEL, FEATURE_NAMES, score_candidates

if TYPE_CHECKING:
    from sklearn.pipeline import Pipeline


@lru_cache(maxsize=1)
def load_model(path: Path = DEFAULT_MODEL) -> Pipeline:
    """Load a saved pipeline and verify the expected feature schema."""
    artifact = load(path)
    if artifact["schema_version"] != 1 or tuple(artifact["features"]) != FEATURE_NAMES:
        raise ValueError("Incompatible recommendation model feature schema")
    return artifact["model"]


class RankerService:
    def _scores(self, profiles: list[BrowseProfile]) -> list[float]:
        try:
            model = load_model()
        except (FileNotFoundError, ValueError):
            raise RecommendationUnavailable from None
        return score_candidates(
            model,
            (
                (profile.distance_km, len(profile.shared_tags), profile.fame_rating)
                for profile in profiles
            ),
        )

    async def rank(self, profiles: list[BrowseProfile]) -> list[BrowseProfile]:
        if not profiles:
            return []
        scores = await asyncio.to_thread(self._scores, profiles)
        ranked = sorted(
            zip(profiles, scores, strict=True),
            key=lambda pair: (-pair[1], pair[0].id),
        )
        return [profile for profile, _ in ranked]
