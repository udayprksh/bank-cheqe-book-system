from enum import StrEnum


class RequestStatus(StrEnum):
    """Master v1.5 section 8, without DRAFT (decision D1)."""

    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    RETURNED = "RETURNED"
    RESUBMITTED = "RESUBMITTED"
    REJECTED = "REJECTED"
    APPROVED = "APPROVED"
    PRINT_READY = "PRINT_READY"
    PRINT_ATTEMPT_CONSUMED = "PRINT_ATTEMPT_CONSUMED"
    PRINTED_PENDING_VERIFICATION = "PRINTED_PENDING_VERIFICATION"
    PRINT_VERIFIED_APPROVED = "PRINT_VERIFIED_APPROVED"
    PRINT_EXCEPTION = "PRINT_EXCEPTION"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"
    COMPLETED = "COMPLETED"


S = RequestStatus

# Statuses that no longer count as an open request for duplicate warnings.
CLOSED = (S.REJECTED, S.RECEIVED, S.COMPLETED)

# Branch dashboard cards. Returned, rejected and exception requests appear in the total only.
DASHBOARD_GROUPS = {
    "submitted": (
        S.SUBMITTED,
        S.RESUBMITTED,
        S.UNDER_REVIEW,
        S.APPROVED,
        S.PRINT_READY,
        S.PRINT_ATTEMPT_CONSUMED,
        S.PRINTED_PENDING_VERIFICATION,
    ),
    "printed": (S.PRINT_VERIFIED_APPROVED,),
    "dispatched": (S.DISPATCHED,),
    "received": (S.RECEIVED, S.COMPLETED),
}

MIN_BOOKS, MAX_BOOKS = 1, 20

# Waiting for a Head Office decision.
PENDING_REVIEW = (S.SUBMITTED, S.RESUBMITTED, S.UNDER_REVIEW)

# Allowed status changes up to branch receipt.
TRANSITIONS: dict[S, tuple[S, ...]] = {
    S.SUBMITTED: (S.UNDER_REVIEW,),
    S.RESUBMITTED: (S.UNDER_REVIEW,),
    S.UNDER_REVIEW: (S.APPROVED, S.RETURNED, S.REJECTED),
    S.APPROVED: (S.PRINT_READY,),
    # Nothing leads back to PRINT_READY: a request is authorized once.
    S.PRINT_READY: (S.PRINT_ATTEMPT_CONSUMED,),
    S.PRINT_ATTEMPT_CONSUMED: (S.PRINTED_PENDING_VERIFICATION, S.PRINT_EXCEPTION),
    S.PRINTED_PENDING_VERIFICATION: (S.PRINT_VERIFIED_APPROVED, S.PRINT_EXCEPTION),
    S.PRINT_VERIFIED_APPROVED: (S.DISPATCHED,),
    S.DISPATCHED: (S.RECEIVED,),
    S.RETURNED: (S.RESUBMITTED,),
}

# Head Office dashboard cards (decision D9).
ADMIN_DASHBOARD_GROUPS = {
    "pending_review": PENDING_REVIEW,
    "print_ready": (S.APPROVED, S.PRINT_READY),
    "printing_pending": (S.PRINT_ATTEMPT_CONSUMED,),
    "verification_pending": (S.PRINTED_PENDING_VERIFICATION,),
    "dispatched": (S.DISPATCHED,),
    "received": (S.RECEIVED, S.COMPLETED),
}
