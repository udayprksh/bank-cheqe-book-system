"""Roles, branches, users, sessions, cheque book products and audit events.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)
PRODUCTS = {"SB": "Savings Bank", "CA": "Current Account", "CC": "Cash Credit", "OD": "Overdraft"}
LEAVES = (20, 25, 50, 100)


def upgrade() -> None:
    roles = op.create_table(
        "roles",
        sa.Column("code", sa.String(10), primary_key=True),
        sa.Column("name", sa.String(50), nullable=False),
    )
    op.create_table(
        "branches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("branch_code", sa.String(10), nullable=False),
        sa.Column("branch_name", sa.String(100), nullable=False),
        sa.Column("address_line1", sa.String(150), nullable=False),
        sa.Column("address_line2", sa.String(150)),
        sa.Column("city", sa.String(60), nullable=False),
        sa.Column("district", sa.String(60), nullable=False),
        sa.Column("state", sa.String(60), nullable=False),
        sa.Column("pin_code", sa.String(10), nullable=False),
        sa.Column("micr_code", sa.String(20)),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.UniqueConstraint("branch_code", name="uq_branches_branch_code"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role_code", sa.String(10), nullable=False),
        sa.Column("branch_id", sa.Integer),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("failed_login_count", sa.Integer, nullable=False),
        sa.Column("created_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["role_code"], ["roles.code"], name="fk_users_role_code_roles"),
        sa.ForeignKeyConstraint(["branch_id"], ["branches.id"], name="fk_users_branch_id_branches"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE', 'LOCKED')", name=op.f("ck_users_status")),
        sa.CheckConstraint(
            "(role_code = 'BRANCH') = (branch_id IS NOT NULL)", name=op.f("ck_users_branch_scope")
        ),
        sa.CheckConstraint("username = lower(username)", name=op.f("ck_users_username_lowercase")),
    )
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
        sa.Column("last_seen_at", TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_sessions_user_id_users"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])
    products = op.create_table(
        "cheque_book_products",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("product_code", sa.String(2), nullable=False),
        sa.Column("product_name", sa.String(50), nullable=False),
        sa.Column("leaves_count", sa.Integer, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.UniqueConstraint(
            "product_code", "leaves_count", name="uq_cheque_book_products_code_leaves"
        ),
        sa.CheckConstraint(
            "product_code IN ('SB', 'CA', 'CC', 'OD')",
            name=op.f("ck_cheque_book_products_product_code"),
        ),
        sa.CheckConstraint(
            "leaves_count IN (20, 25, 50, 100)", name=op.f("ck_cheque_book_products_leaves_count")
        ),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("actor_id", sa.Integer),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.String(50)),
        sa.Column("reason", sa.String(500)),
        sa.Column("before_json", postgresql.JSONB),
        sa.Column("after_json", postgresql.JSONB),
        sa.Column("ip_address", sa.String(45)),
        sa.Column("correlation_id", sa.String(64)),
        sa.Column("occurred_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name="fk_audit_events_actor_id_users"),
    )
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])
    op.create_index("ix_audit_events_occurred_at", "audit_events", ["occurred_at"])
    op.execute(
        """
        CREATE FUNCTION reject_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only';
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE OR TRUNCATE "
        "ON audit_events FOR EACH STATEMENT EXECUTE FUNCTION reject_audit_change()"
    )

    op.bulk_insert(
        roles,
        [{"code": "BRANCH", "name": "Branch User"}, {"code": "ADMIN", "name": "Head Office Admin"}],
    )
    op.bulk_insert(
        products,
        [
            {"product_code": code, "product_name": name, "leaves_count": leaves, "active": True}
            for code, name in PRODUCTS.items()
            for leaves in LEAVES
        ],
    )


def downgrade() -> None:
    for table in (
        "audit_events",
        "cheque_book_products",
        "user_sessions",
        "users",
        "branches",
        "roles",
    ):
        op.drop_table(table)
    op.execute("DROP FUNCTION reject_audit_change()")
