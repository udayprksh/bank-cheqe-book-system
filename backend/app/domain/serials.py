"""Global serial rules (Master v1.5 section 5). A branch never forms part of a sequence."""

from enum import StrEnum


class SequenceGroup(StrEnum):
    SB = "SB"
    CA_FAMILY = "CA_FAMILY"


class AllocationStatus(StrEnum):
    ALLOCATED = "ALLOCATED"
    PRINTED = "PRINTED"
    VERIFIED = "VERIFIED"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"
    VOID = "VOID"


# Opening value, subject to bank approval (B1).
FIRST_SERIAL = 101

GROUP_ACCOUNT_TYPES: dict[SequenceGroup, tuple[str, ...]] = {
    SequenceGroup.SB: ("SB",),
    SequenceGroup.CA_FAMILY: ("CA", "CC", "OD"),
}


def group_for(account_type: str) -> SequenceGroup:
    for group, account_types in GROUP_ACCOUNT_TYPES.items():
        if account_type in account_types:
            return group
    raise ValueError(f"Unsupported account type: {account_type}")


def book_ranges(next_serial: int, book_count: int, leaves_per_book: int) -> list[tuple[int, int]]:
    """One consecutive (first, last) range per book, in book order."""
    return [
        (start, start + leaves_per_book - 1)
        for start in range(
            next_serial, next_serial + book_count * leaves_per_book, leaves_per_book
        )
    ]
