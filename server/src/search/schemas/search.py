from typing import Literal

from src.browse.schemas.browse import BrowseQuery


class SearchQuery(BrowseQuery):
    sort: Literal["age", "distance", "fame", "shared_tags", "interest_tags"] = "distance"
