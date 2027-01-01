from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    LargeBinary,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import DateTime

from app.domain.requests import MAX_BOOKS, MIN_BOOKS, RequestStatus
from app.infrastructure.database import Base

TIMESTAMP = DateTime(timezone=True)


class RoleRecord(Base):
    __tablename__ = "roles"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(primary_key=True)
    branch_code: Mapped[str] = mapped_column(String(10), unique=True)
    branch_name: Mapped[str] = mapped_column(String(100))
    address_line1: Mapped[str] = mapped_column(String(150))
    address_line2: Mapped[str | None] = mapped_column(String(150))
    city: Mapped[str] = mapped_column(String(60))
    district: Mapped[str] = mapped_column(String(60))
    state: Mapped[str] = mapped_column(String(60))
    pin_code: Mapped[str] = mapped_column(String(10))
    # No format is enforced until the bank supplies the MICR specification.
    micr_code: Mapped[str | None] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(default=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE', 'LOCKED')", name="status"),
        CheckConstraint("(role_code = 'BRANCH') = (branch_id IS NOT NULL)", name="branch_scope"),
        CheckConstraint("username = lower(username)", name="username_lowercase"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    full_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_code: Mapped[str] = mapped_column(ForeignKey("roles.code"))
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"))
    status: Mapped[str] = mapped_column(String(10), default="ACTIVE")
    failed_login_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())

    branch: Mapped[Branch | None] = relationship()


class UserSession(Base):
    __tablename__ = "user_sessions"

    # SHA-256 of the cookie token. The token itself is never stored.
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    last_seen_at: Mapped[datetime] = mapped_column(TIMESTAMP)

    user: Mapped[User] = relationship()


class ChequeBookProduct(Base):
    __tablename__ = "cheque_book_products"
    __table_args__ = (
        UniqueConstraint("product_code", "leaves_count", name="uq_cheque_book_products_code_leaves"),
        CheckConstraint("product_code IN ('SB', 'CA', 'CC', 'OD')", name="product_code"),
        CheckConstraint("leaves_count IN (20, 25, 50, 100)", name="leaves_count"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_code: Mapped[str] = mapped_column(String(2))
    product_name: Mapped[str] = mapped_column(String(50))
    leaves_count: Mapped[int]
    active: Mapped[bool] = mapped_column(default=True)


class AuditEvent(Base):
    """Append-only. A database trigger rejects update, delete and truncate."""

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(50), index=True)
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str | None] = mapped_column(String(50), index=True)
    reason: Mapped[str | None] = mapped_column(String(500))
    before_json: Mapped[dict | None] = mapped_column(JSONB)
    after_json: Mapped[dict | None] = mapped_column(JSONB)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now(), index=True)


class ChequeBookRequest(Base):
    __tablename__ = "cheque_book_requests"
    __table_args__ = (
        CheckConstraint("account_type IN ('SB', 'CA', 'CC', 'OD')", name="account_type"),
        CheckConstraint(f"book_count BETWEEN {MIN_BOOKS} AND {MAX_BOOKS}", name="book_count"),
        CheckConstraint("leaves_per_book IN (20, 25, 50, 100)", name="leaves_per_book"),
        CheckConstraint(
            "status IN (" + ", ".join(f"'{s}'" for s in RequestStatus) + ")", name="status"
        ),
        CheckConstraint("authorization_verified", name="attested"),
        Index("ix_cheque_book_requests_branch_submitted", "branch_id", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    request_no: Mapped[str] = mapped_column(String(20), unique=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    customer_name: Mapped[str] = mapped_column(String(120))
    encrypted_account_no: Mapped[bytes] = mapped_column(LargeBinary)
    account_no_hash: Mapped[str] = mapped_column(String(64), index=True)
    account_last4: Mapped[str] = mapped_column(String(4))
    account_type: Mapped[str] = mapped_column(String(2))
    book_count: Mapped[int]
    leaves_per_book: Mapped[int]
    remarks: Mapped[str | None] = mapped_column(String(500))
    authorization_verified: Mapped[bool]
    authorization_reference: Mapped[str | None] = mapped_column(String(100))
    cbs_checked_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    status: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[int] = mapped_column(default=1)
    submitted_at: Mapped[datetime] = mapped_column(TIMESTAMP)

    branch: Mapped[Branch] = relationship()
    history: Mapped[list["RequestHistory"]] = relationship(order_by="RequestHistory.id")


class RequestHistory(Base):
    """Append-only, enforced by a database trigger."""

    __tablename__ = "request_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("cheque_book_requests.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(40))
    to_status: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str | None] = mapped_column(String(500))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())

    actor: Mapped[User] = relationship()


class SerialSequenceControl(Base):
    """One row per global sequence. A trigger stops it moving backwards or being removed."""

    __tablename__ = "serial_sequence_controls"
    __table_args__ = (
        CheckConstraint("sequence_group IN ('SB', 'CA_FAMILY')", name="group"),
        CheckConstraint(
            "next_serial >= 101 AND next_serial = last_allocated_serial + 1", name="serials"
        ),
    )

    sequence_group: Mapped[str] = mapped_column(String(10), primary_key=True)
    serial_format: Mapped[str | None] = mapped_column(String(50))
    last_allocated_serial: Mapped[int] = mapped_column(BigInteger)
    next_serial: Mapped[int] = mapped_column(BigInteger)
    active: Mapped[bool]
    version: Mapped[int]
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())

    updated_by_user: Mapped[User | None] = relationship()


class SerialAssignment(Base):
    """One row per cheque book. A trigger allows only allocation_status to change."""

    __tablename__ = "serial_assignment_ledger"
    # Range, group and overlap constraints are defined in migration 0004.
    __table_args__ = (
        UniqueConstraint(
            "request_id", "book_sequence", name="uq_serial_assignment_ledger_request_book"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    assignment_no: Mapped[str] = mapped_column(String(20), unique=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("cheque_book_requests.id"))
    book_sequence: Mapped[int]
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), index=True)
    account_reference: Mapped[str] = mapped_column(String(64))
    masked_account_no: Mapped[str] = mapped_column(String(20))
    account_type: Mapped[str] = mapped_column(String(2))
    sequence_group: Mapped[str] = mapped_column(
        ForeignKey(
            "serial_sequence_controls.sequence_group",
            name="fk_serial_assignment_ledger_sequence_group",
        )
    )
    serial_start: Mapped[int] = mapped_column(BigInteger)
    serial_end: Mapped[int] = mapped_column(BigInteger)
    leaves_count: Mapped[int]
    allocated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    allocated_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())
    allocation_status: Mapped[str] = mapped_column(String(10))

    request: Mapped[ChequeBookRequest] = relationship()
    branch: Mapped[Branch] = relationship()
    allocated_by_user: Mapped[User] = relationship()


class ChequePrintTemplate(Base):
    """Coordinates are millimetres and stay empty until measured on real stationery."""

    __tablename__ = "cheque_print_templates"
    __table_args__ = (
        UniqueConstraint(
            "template_code", "version", name="uq_cheque_print_templates_code_version"
        ),
        Index(
            "uq_cheque_print_templates_one_active",
            "active",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    template_code: Mapped[str] = mapped_column(String(20))
    version: Mapped[int]
    approved_stationery_profile: Mapped[str | None] = mapped_column(String(100))
    leaves_per_sheet: Mapped[int]
    sheet_width_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    sheet_height_mm: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    orientation: Mapped[str | None] = mapped_column(String(10))
    leaf_regions_json: Mapped[dict | None] = mapped_column(JSONB)
    field_coordinates_json: Mapped[dict | None] = mapped_column(JSONB)
    scaling_profile: Mapped[str | None] = mapped_column(String(100))
    calibration_status: Mapped[str] = mapped_column(String(15))
    active: Mapped[bool]
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)


class ChequePrintCodeMapping(Base):
    """Bank-approved account and transaction codes. Empty until the bank supplies them."""

    __tablename__ = "cheque_print_code_mappings"
    __table_args__ = (
        Index(
            "uq_cheque_print_code_mappings_one_active",
            "account_type",
            unique=True,
            postgresql_where=text("active"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_type: Mapped[str] = mapped_column(String(2))
    account_code: Mapped[str] = mapped_column(String(20))
    transaction_code: Mapped[str] = mapped_column(String(20))
    effective_from: Mapped[date]
    effective_to: Mapped[date | None]
    active: Mapped[bool]
    approved_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime] = mapped_column(TIMESTAMP)


class PrintJob(Base):
    """One per request. Triggers keep the authorization snapshot unchangeable."""

    __tablename__ = "print_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_number: Mapped[str] = mapped_column(String(20), unique=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("cheque_book_requests.id"), unique=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("cheque_print_templates.id"))
    template_version: Mapped[int]
    serial_assignment_snapshot: Mapped[list] = mapped_column(JSONB)
    customer_name_snapshot: Mapped[str] = mapped_column(String(120))
    leaves_per_book: Mapped[int]
    branch_address_snapshot: Mapped[list] = mapped_column(JSONB)
    branch_micr_code_snapshot: Mapped[str | None] = mapped_column(String(20))
    account_code_snapshot: Mapped[str | None] = mapped_column(String(20))
    transaction_code_snapshot: Mapped[str | None] = mapped_column(String(20))
    physical_sheet_count: Mapped[int]
    print_data_manifest_hash: Mapped[str] = mapped_column(String(64))
    authorization_consumed_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    authorization_consumed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    print_attempt_count: Mapped[int]
    print_locked: Mapped[bool]
    output_released_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    outcome: Mapped[str | None] = mapped_column(String(10))
    outcome_recorded_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    printed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    sheets_printed: Mapped[int | None]
    print_location: Mapped[str | None] = mapped_column(String(100))
    stationery_batch_ref: Mapped[str | None] = mapped_column(String(100))
    outcome_remarks: Mapped[str | None] = mapped_column(String(500))

    request: Mapped[ChequeBookRequest] = relationship()
    template: Mapped[ChequePrintTemplate] = relationship()
    authorized_by_user: Mapped[User] = relationship(foreign_keys=[authorization_consumed_by])
    printed_by_user: Mapped[User | None] = relationship(foreign_keys=[printed_by])
    verification: Mapped["PrintVerification | None"] = relationship()
    books: Mapped[list["ChequeBook"]] = relationship(order_by="ChequeBook.id")


class PrintVerification(Base):
    """Append-only: one PASS or FAIL per print job."""

    __tablename__ = "print_verifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    print_job_id: Mapped[int] = mapped_column(ForeignKey("print_jobs.id"), unique=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("cheque_book_requests.id"))
    verified_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    outcome: Mapped[str] = mapped_column(String(4))
    checklist_json: Mapped[dict] = mapped_column(JSONB)
    comments: Mapped[str | None] = mapped_column(String(500))

    verified_by_user: Mapped[User] = relationship()


class ChequeBook(Base):
    __tablename__ = "cheque_books"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("cheque_book_requests.id"), index=True)
    serial_assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("serial_assignment_ledger.id", name="fk_cheque_books_serial_assignment_id"),
        unique=True,
    )
    print_job_id: Mapped[int] = mapped_column(ForeignKey("print_jobs.id"), index=True)
    verification_id: Mapped[int | None] = mapped_column(ForeignKey("print_verifications.id"))
    book_status: Mapped[str] = mapped_column(String(10))
    dispatch_id: Mapped[int | None] = mapped_column(ForeignKey("dispatches.id"), index=True)
    received_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)

    assignment: Mapped[SerialAssignment] = relationship()


class Dispatch(Base):
    """One parcel for one branch. Triggers keep it moving forward only."""

    __tablename__ = "dispatches"

    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_no: Mapped[str] = mapped_column(String(20), unique=True)
    slip_no: Mapped[str] = mapped_column(String(20), unique=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"), index=True)
    delivery_address_snapshot: Mapped[list] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10))
    version: Mapped[int]
    mode: Mapped[str] = mapped_column(String(20))
    courier_name: Mapped[str | None] = mapped_column(String(100))
    tracking_no: Mapped[str | None] = mapped_column(String(100))
    dispatch_date: Mapped[date]
    remarks: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    dispatched_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    dispatched_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    discrepancy_note: Mapped[str | None] = mapped_column(String(500))
    discrepancy_reported_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    discrepancy_reported_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    received_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    received_at: Mapped[datetime | None] = mapped_column(TIMESTAMP)
    receipt_remarks: Mapped[str | None] = mapped_column(String(500))

    branch: Mapped[Branch] = relationship()
    created_by_user: Mapped[User] = relationship(foreign_keys=[created_by])
    dispatched_by_user: Mapped[User | None] = relationship(foreign_keys=[dispatched_by])
    discrepancy_user: Mapped[User | None] = relationship(foreign_keys=[discrepancy_reported_by])
    received_by_user: Mapped[User | None] = relationship(foreign_keys=[received_by])
    items: Mapped[list["DispatchItem"]] = relationship(order_by="DispatchItem.id")
    slips: Mapped[list["DispatchSlip"]] = relationship(order_by="DispatchSlip.copy_number")


class DispatchItem(Base):
    """One row per book. Append-only."""

    __tablename__ = "dispatch_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(ForeignKey("dispatches.id"), index=True)
    cheque_book_id: Mapped[int] = mapped_column(ForeignKey("cheque_books.id"), unique=True)
    serial_assignment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("serial_assignment_ledger.id", name="fk_dispatch_items_serial_assignment_id"),
        unique=True,
    )
    serial_start_snapshot: Mapped[int] = mapped_column(BigInteger)
    serial_end_snapshot: Mapped[int] = mapped_column(BigInteger)

    book: Mapped[ChequeBook] = relationship()
    assignment: Mapped[SerialAssignment] = relationship()


class DispatchSlip(Base):
    """One row per printed copy of a slip. Append-only."""

    __tablename__ = "dispatch_slips"
    __table_args__ = (
        UniqueConstraint("dispatch_id", "copy_number", name="uq_dispatch_slips_dispatch_copy"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dispatch_id: Mapped[int] = mapped_column(ForeignKey("dispatches.id"))
    copy_number: Mapped[int]
    duplicate_flag: Mapped[bool]
    printed_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    printed_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    content_hash: Mapped[str] = mapped_column(String(64))

    printed_by_user: Mapped[User] = relationship()
