"""Dispatch and branch receipt (Master v1.5 sections 6.3 and 8; decisions D13 to D15)."""

from enum import StrEnum


class DispatchStatus(StrEnum):
    PREPARED = "PREPARED"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"


class DispatchMode(StrEnum):
    COURIER = "COURIER"
    BANK_MESSENGER = "BANK_MESSENGER"
    OTHER = "OTHER"
