from typing import Annotated

from pydantic import BeforeValidator, StringConstraints


def normalize_tag(value: object) -> object:
    if isinstance(value, str):
        return value.strip().removeprefix("#").casefold()
    return value


Tag = Annotated[
    str,
    StringConstraints(pattern=r"^[\p{L}\p{N}_][\p{L}\p{N}_-]{0,39}$"),
    BeforeValidator(normalize_tag),
]
