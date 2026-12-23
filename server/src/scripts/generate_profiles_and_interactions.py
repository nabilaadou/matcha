"""Generate profiles and chronological browsing sessions with simulated likes."""

import argparse
import csv
from collections.abc import Iterable
from dataclasses import dataclass
from math import exp, log1p
from pathlib import Path
from random import Random
from uuid import UUID, uuid5

from src.ml.features import FEATURE_NAMES, distance_km

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
PICTURE_NAMESPACE = UUID("3b405066-0497-4d4e-8d27-2d58daf3cf5b")
CITIES = (
    ("Casablanca", 33.573, -7.590),
    ("Rabat", 34.020, -6.840),
    ("Marrakech", 31.630, -8.008),
    ("Fes", 34.034, -5.001),
    ("Tangier", 35.760, -5.834),
    ("Agadir", 30.427, -9.598),
    ("Meknes", 33.894, -5.548),
    ("Kenitra", 34.261, -6.580),
)
TAG_GROUPS = (
    ("hiking", "camping", "cycling", "running", "climbing", "surfing"),
    ("music", "concerts", "guitar", "jazz", "rock", "hip-hop"),
    ("art", "photography", "painting", "reading", "museums", "theatre"),
    ("swimming", "yoga", "gym", "football", "basketball", "tennis"),
)
TAGS = sorted({tag for group in TAG_GROUPS for tag in group})
SESSION_SIZE = 10


@dataclass
class Profile:
    id: int
    age: int
    gender: str
    preference: str
    area: str
    latitude: float
    longitude: float
    tags: set[str]
    distance_weight: float
    tags_weight: float
    selectivity: float
    appeal: float
    fame: int = 0


def make_profile(profile_id: int, rng: Random) -> Profile:
    """Draw one profile and its fixed preferences from the shared seeded RNG."""
    area, latitude, longitude = rng.choices(CITIES, weights=(25, 16, 14, 12, 11, 9, 7, 6))[0]
    group = rng.choice(TAG_GROUPS)
    tags = set(rng.sample(group, rng.randint(2, 5)))
    tags.update(rng.sample(TAGS, rng.randint(1, 3)))
    return Profile(
        profile_id,
        round(rng.triangular(18, 55, 27)),
        rng.choice(("male", "female")),
        rng.choices(("heterosexual", "bisexual", "homosexual"), (76, 18, 6))[0],
        area,
        round(rng.gauss(latitude, 0.025), 6),
        round(rng.gauss(longitude, 0.030), 6),
        tags,
        rng.uniform(0.25, 1.45),
        rng.uniform(0.20, 0.95),
        rng.gauss(-0.65, 0.65),
        rng.gauss(0, 0.70),
    )


def accepts(viewer: Profile, candidate: Profile) -> bool:
    """Check whether the candidate fits the viewer’s dating preference."""
    return viewer.preference == "bisexual" or (
        (viewer.preference == "homosexual") == (viewer.gender == candidate.gender)
    )


type InteractionRow = tuple[int, int, int, int, int, float, int, int, int]


def simulate(profiles: list[Profile], views: int, rng: Random) -> list[InteractionRow]:
    """Draw browsing sessions and likes, updating candidate fame after each like."""
    sessions = []
    for viewer in profiles:
        eligible = [
            candidate for candidate in profiles
            if viewer.id != candidate.id
            and accepts(viewer, candidate) and accepts(candidate, viewer)
        ]
        if len(eligible) < views:
            raise ValueError(
                f"Profile {viewer.id} has only {len(eligible)} eligible candidates. "
                "Increase --profiles or lower --views."
            )
        nearby = [candidate for candidate in eligible if candidate.area == viewer.area]
        elsewhere = [candidate for candidate in eligible if candidate.area != viewer.area]
        local_count = min(len(nearby), max(views - len(elsewhere), round(views * 0.75)))
        shown = rng.sample(nearby, local_count)
        shown.extend(rng.sample(elsewhere, views - local_count))
        rng.shuffle(shown)
        sessions.extend((viewer, shown[i:i + SESSION_SIZE])
                        for i in range(0, views, SESSION_SIZE))

    rng.shuffle(sessions)
    rows = []
    for session_id, (viewer, candidates) in enumerate(sessions, start=1):
        for position, candidate in enumerate(candidates, start=1):
            distance = round(distance_km(
                viewer.latitude, viewer.longitude, candidate.latitude, candidate.longitude
            ), 3)
            shared = len(viewer.tags & candidate.tags)
            fame = candidate.fame
            score = (
                viewer.selectivity + candidate.appeal
                - viewer.distance_weight * log1p(distance)
                + viewer.tags_weight * shared
                + 0.22 * log1p(fame)
                + rng.gauss(0, 0.55)
            )
            liked = int(rng.random() < 1 / (1 + exp(-score)))
            rows.append((len(rows) + 1, session_id, position, viewer.id, candidate.id,
                         distance, shared, fame, liked))
            candidate.fame += liked
    return rows


def write_csv(path: Path, header: Iterable[str], rows: Iterable[Iterable[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=int, default=500)
    parser.add_argument("--views", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=ARTIFACTS)
    args = parser.parse_args()
    if not 1 <= args.views < args.profiles:
        parser.error("require 1 <= views < profiles")
    rng = Random(args.seed)
    profiles = [make_profile(i, rng) for i in range(1, args.profiles + 1)]
    try:
        interactions = simulate(profiles, args.views, rng)
    except ValueError as error:
        parser.error(str(error))

    output = args.output.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    write_csv(
        output / "profiles.csv",
        ("profile_id", "age", "gender", "sexual_preference", "area", "latitude",
         "longitude", "interest_tags", "final_fame", "profile_picture_id"),
        ((p.id, p.age, p.gender, p.preference, p.area, p.latitude, p.longitude,
          "|".join(sorted(p.tags)), p.fame,
          uuid5(PICTURE_NAMESPACE, f"{args.seed}:{p.id}")) for p in profiles),
    )
    write_csv(
        output / "interactions.csv",
        ("impression_id", "session_id", "position", "viewer_id", "candidate_id",
         *FEATURE_NAMES, "liked"),
        interactions,
    )
    print(f"Wrote {len(profiles):,} profiles and {len(interactions):,} interactions.")


if __name__ == "__main__":
    main()
