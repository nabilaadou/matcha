"""Cache one synthetic base portrait per CSV row as a Matcha WebP blob."""

import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import urlopen
from uuid import UUID

from PIL import Image

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
DATASET = "willalexm/synthetic-identity-faces"
REVISION = "f2a1faf358022729bc31724f4e4175e29655e9d8"
ENDPOINT = "https://datasets-server.huggingface.co"
# The viewer exposes a partial train index for this revision.
INDEXED_BASE_COUNTS = (("train", 275), ("validation", 173), ("test", 186))


def fetch(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def save_photo(path: Path, url: str) -> None:
    if path.is_file() and path.stat().st_size:
        return
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as file:
        temp = Path(file.name)
    try:
        with Image.open(BytesIO(fetch(url))) as image:
            image.convert("RGB").save(temp, "WEBP", quality=82)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def download(profiles: Path, directory: Path) -> None:
    """Cache one WebP portrait per picture ID in the profile CSV."""
    with profiles.open(newline="", encoding="utf-8") as file:
        paths = [
            directory / f"{UUID(row['profile_picture_id'])}.webp"
            for row in csv.DictReader(file)
        ]
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("CSV must contain unique picture IDs")
    if all(path.is_file() and path.stat().st_size for path in paths):
        print(f"All {len(paths)} portraits are already cached.")
        return

    directory.mkdir(parents=True, exist_ok=True)
    seen = set()
    ready = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for split, indexed_count in INDEXED_BASE_COUNTS:
            offset = 0
            while ready < len(paths) and offset < indexed_count:
                length = min(100, len(paths) - ready, indexed_count - offset)
                batch = paths[ready:ready + length]
                if all(path.is_file() and path.stat().st_size for path in batch):
                    ready += length
                    offset += length
                    continue
                query = urlencode({
                    "dataset": DATASET,
                    "config": "default",
                    "split": split,
                    "where": '"is_base" = true',
                    "offset": offset,
                    "length": length,
                })
                page = json.loads(fetch(f"{ENDPOINT}/filter?{query}"))
                if len(page["rows"]) != length:
                    raise ValueError(f"Unexpected base portrait count in {split} at {offset}")
                jobs = []
                for entry in page["rows"]:
                    row = entry["row"]
                    url = row["image"]["src"]
                    if not row["is_base"] or row["identity"] in seen or f"/{REVISION}/" not in url:
                        raise ValueError("Portrait dataset selection or revision changed")
                    seen.add(row["identity"])
                    jobs.append(pool.submit(save_photo, paths[ready], url))
                    ready += 1
                for job in jobs:
                    job.result()
                print(f"Ready: {ready}/{len(paths)} portraits", flush=True)
                offset += len(jobs)
            if ready == len(paths):
                break

    if ready != len(paths):
        raise ValueError(f"Found only {ready} base portraits for {len(paths)} profiles")

    (directory / "ATTRIBUTION.txt").write_text(
        f"Synthetic Identity Faces by willalexm (CC BY 4.0)\n"
        f"https://huggingface.co/datasets/{DATASET}\n"
        "https://creativecommons.org/licenses/by/4.0/\n"
        f"Source revision: {REVISION}\n"
        "Base portraits selected and converted to WebP for the Matcha demo.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, default=ARTIFACTS / "profiles.csv")
    parser.add_argument("--output", type=Path, default=ARTIFACTS / "portraits")
    args = parser.parse_args()
    download(args.profiles.expanduser().resolve(), args.output.expanduser().resolve())
