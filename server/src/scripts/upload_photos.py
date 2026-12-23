"""Upload cached demo portraits using the backend's fixed UUID WebP names."""

import argparse
import csv
import os
from pathlib import Path
from uuid import UUID

from azure.core.credentials import AzureNamedKeyCredential
from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import ContainerClient, ContentSettings

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


def upload_photos(picture_ids: list[UUID], directory: Path) -> None:
    """Upload cached WebPs under stable UUID names, skipping existing blobs."""
    paths = [directory / f"{picture_id}.webp" for picture_id in picture_ids]
    missing = [path for path in paths if not path.is_file() or not path.stat().st_size]
    if missing:
        raise ValueError(f"{len(missing)} portraits missing. Run python -m src.scripts.download_photos first.")
    prefix = os.getenv("BLOB_PICTURE_PREFIX", "").strip().strip("/")
    prefix = f"{prefix}/" if prefix else ""
    credential = AzureNamedKeyCredential(
        os.environ["AZURITE_ACCOUNT"], os.environ["AZURITE_KEY"]
    )
    with ContainerClient(
        os.environ["BLOB_ENDPOINT"], os.environ["BLOB_CONTAINER"],
        credential=credential, api_version="2023-11-03",
    ) as container:
        try:
            container.create_container()
        except ResourceExistsError:
            pass
        for path in paths:
            with path.open("rb") as file:
                try:
                    container.upload_blob(
                        f"{prefix}{path.name}", file,
                        content_settings=ContentSettings(content_type="image/webp"),
                    )
                except ResourceExistsError:
                    pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", type=Path, default=ARTIFACTS / "profiles.csv")
    parser.add_argument("--portraits", type=Path, default=ARTIFACTS / "portraits")
    args = parser.parse_args()
    with args.profiles.expanduser().resolve().open(newline="", encoding="utf-8") as file:
        picture_ids = [UUID(row["profile_picture_id"]) for row in csv.DictReader(file)]
    if not picture_ids or len(set(picture_ids)) != len(picture_ids):
        parser.error("CSV must contain unique picture IDs")
    upload_photos(picture_ids, args.portraits.expanduser().resolve())
    print(f"Ready: {len(picture_ids)} portrait blobs.")


if __name__ == "__main__":
    main()
