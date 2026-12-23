"""Import the demo profile CSV into a migrated Matcha PostgreSQL database."""

import argparse
import csv
import os
from datetime import date
from pathlib import Path
from uuid import UUID, uuid5

import psycopg
from src.scripts.upload_photos import upload_photos

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
USER_NAMESPACE = UUID("9c191405-83d8-46ce-9b60-9f4638571bc2")


def connect() -> psycopg.Connection:
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        sslmode=os.getenv("POSTGRES_SSLMODE", "prefer"),
    )


def import_profiles(
    connection: psycopg.Connection,
    profiles: list[dict[str, str]],
    picture_ids: list[UUID],
    with_photos: bool,
) -> None:
    """Write demo profiles and their related rows in one database transaction."""
    today = date.today()
    users = []
    locations = []
    interests = []
    pictures = []
    for row, picture_id in zip(profiles, picture_ids, strict=True):
        user_id = uuid5(USER_NAMESPACE, str(picture_id))
        username = f"demo_{user_id.hex[:16]}"
        users.append((
            user_id, username, f"{username}@example.invalid", "Demo",
            f"Profile {int(row['profile_id']):03d}",
            date(today.year - int(row["age"]), 1, 1), row["gender"],
            row["sexual_preference"], "Synthetic profile for the Matcha demo.",
            int(row["final_fame"]),
        ))
        locations.append((user_id, row["area"], float(row["latitude"]), float(row["longitude"])))
        interests.extend((user_id, tag) for tag in row["interest_tags"].split("|") if tag)
        pictures.append((picture_id, user_id))

    with connection.transaction(), connection.cursor() as cursor:
        cursor.executemany("""
            INSERT INTO users (
                id, username, email, first_name, last_name, birth_date, gender,
                sexual_preference, biography, fame_rating, email_verified_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (id) DO UPDATE SET fame_rating = EXCLUDED.fame_rating
            """, users)
        cursor.executemany("""
            INSERT INTO user_locations (user_id, source, name, latitude, longitude)
            VALUES (%s, 'manual', %s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE SET
                source = EXCLUDED.source, name = EXCLUDED.name,
                latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
                accuracy_m = NULL, gps_consent_at = NULL
            """, locations)
        cursor.executemany("""
            INSERT INTO user_interests (user_id, tag_name)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            """, interests)
        if with_photos:
            cursor.executemany("""
                INSERT INTO profile_pictures (id, user_id, is_profile_picture)
                VALUES (%s, %s, true)
                ON CONFLICT (id) DO NOTHING
                """, pictures)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, default=ARTIFACTS / "profiles.csv")
    parser.add_argument("--portraits", type=Path, default=ARTIFACTS / "portraits")
    parser.add_argument("--without-photos", action="store_true")
    args = parser.parse_args()

    with args.profiles.expanduser().resolve().open(newline="", encoding="utf-8") as file:
        profiles = list(csv.DictReader(file))
    picture_ids = [UUID(row["profile_picture_id"]) for row in profiles]
    if not picture_ids or len(set(picture_ids)) != len(picture_ids):
        parser.error("CSV must contain unique picture IDs")
    with connect() as connection:
        if not args.without_photos:
            upload_photos(picture_ids, args.portraits.expanduser().resolve())
        import_profiles(connection, profiles, picture_ids, not args.without_photos)
    print(f"Processed {len(profiles)} demo profiles.")


if __name__ == "__main__":
    main()
