from typing import Annotated

from email_validator import validate_email
from pydantic import AfterValidator


def validate_mailbox(value: str) -> str:
    validate_email(value, check_deliverability=False)
    return value


Mailbox = Annotated[str, AfterValidator(validate_mailbox)]
