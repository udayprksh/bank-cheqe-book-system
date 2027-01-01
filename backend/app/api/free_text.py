"""Keeps full account numbers out of free-text fields, which are stored and shown unmasked."""

import re

MESSAGE = "Do not type an account number here"

# Nine or more digits in a row, or written in groups of four. Dates and serial ranges pass.
# A shorter account number is caught only where the request's own number is known.
LONG_NUMBER = re.compile(r"\d{9,}|(?:\d{4}[ -]){2,}\d+")


def check(value: str | None) -> str | None:
    if value and LONG_NUMBER.search(value):
        raise ValueError(MESSAGE)
    return value


def contains(account_no: str, *values: str | None) -> bool:
    """The request's own number, however it is spaced, whatever its length."""
    return any(account_no in re.sub(r"[ -]", "", value or "") for value in values)
