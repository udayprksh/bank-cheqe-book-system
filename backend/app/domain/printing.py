"""Three-up overlay rules (Master v1.5 section 7). Variable data only: no bank artwork.

Nothing here holds coordinates or a MICR format. Both come from the bank (B2, B3).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

LEAVES_PER_SHEET = 3
POSITIONS = ("TOP", "MIDDLE", "BOTTOM")

# No setting turns this on. It needs validated stationery, MICR and printer, and Bank
# Operations approval, followed by a change to the code.
PRODUCTION_OUTPUT_ENABLED = False


class CalibrationStatus(StrEnum):
    UNCALIBRATED = "UNCALIBRATED"
    CALIBRATED = "CALIBRATED"


def sheet_count(leaves_per_book: int) -> int:
    return -(-leaves_per_book // LEAVES_PER_SHEET)


@dataclass(frozen=True)
class PrintSnapshot:
    """What the overlay is built from. Print Once (Phase 7) will store it with the print job.

    The account number is not part of it: it stays encrypted on the request.
    """

    template_code: str
    template_version: int
    branch_address: tuple[str, ...]
    micr_code: str | None
    account_code: str | None
    transaction_code: str | None
    customer_name: str
    leaves_per_book: int
    # One entry per book: its cheque numbers in leaf order.
    books: tuple[tuple[str, ...], ...]

    @property
    def physical_sheet_count(self) -> int:
        return len(self.books) * sheet_count(self.leaves_per_book)


@dataclass(frozen=True)
class Leaf:
    position: str
    branch_address: tuple[str, ...]
    account_number: str
    customer_name: str
    cheque_number: str
    micr_code: str | None
    account_code: str | None
    transaction_code: str | None


@dataclass(frozen=True)
class Sheet:
    sheet_number: int
    # Always top, middle, bottom. None is a blank position.
    leaves: tuple[Leaf | None, ...]


def book_sheets(snapshot: PrintSnapshot, book: int, account_number: str) -> list[Sheet]:
    """The sheets of one book (numbered from 1). A book never shares a sheet with another."""
    numbers: Sequence[str] = snapshot.books[book - 1]
    sheets = []
    for first in range(0, len(numbers), LEAVES_PER_SHEET):
        on_sheet = numbers[first : first + LEAVES_PER_SHEET]
        leaves = [
            Leaf(
                position=position,
                branch_address=snapshot.branch_address,
                account_number=account_number,
                customer_name=snapshot.customer_name,
                cheque_number=number,
                micr_code=snapshot.micr_code,
                account_code=snapshot.account_code,
                transaction_code=snapshot.transaction_code,
            )
            for position, number in zip(POSITIONS, on_sheet)
        ]
        leaves += [None] * (LEAVES_PER_SHEET - len(leaves))
        sheets.append(Sheet(first // LEAVES_PER_SHEET + 1, tuple(leaves)))
    return sheets


def sample_numbers(book_count: int, leaves_per_book: int) -> tuple[tuple[str, ...], ...]:
    """Stand-ins for the preview (decision D3). They cannot be mistaken for serials."""
    return tuple(
        tuple(f"SAMPLE-{book * leaves_per_book + leaf:04d}" for leaf in range(1, leaves_per_book + 1))
        for book in range(book_count)
    )


class PrintOutcome(StrEnum):
    PRINTED = "PRINTED"
    FAILED = "FAILED"
    UNCERTAIN = "UNCERTAIN"


class BookStatus(StrEnum):
    AUTHORIZED = "AUTHORIZED"
    PRINTED = "PRINTED"
    VERIFIED = "VERIFIED"
    EXCEPTION = "EXCEPTION"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"


# Master v1.5 section 7.3. A PASS needs every item.
VERIFICATION_CHECKLIST: dict[str, str] = {
    "customer_account": "Customer name and account reference are correct; account type matches",
    "book_quantity": "Physical book count equals the approved request",
    "leaves": "Leaves per book equal the approved configuration",
    "serial_ranges": "First and last serial of every book match the assignment ledger",
    "completeness": "No missing, duplicate, out-of-order or extra leaves",
    "quality": "Print quality, alignment and legibility meet bank standards",
    "security_stationery": "Bank security and stationery checks are completed",
    "address_placement": "Branch address is correct and below the bank name on all leaves",
    "account_placement": "Full account number is inside the A/c box on every leaf",
    "name_placement": "Customer name is above 'Please sign above' on every leaf",
    "bottom_fields": "Cheque number, MICR, account and transaction codes are at bottom centre",
    "sheet_layout": "Top, middle, bottom order and blank positions are correct",
    "micr_readability": "MICR output uses the bank-approved encoding, equipment and ink",
}
