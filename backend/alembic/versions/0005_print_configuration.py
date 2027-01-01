"""Versioned print templates and bank-approved print codes.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)
MILLIMETRES = sa.Numeric(6, 2)
TEMPLATES = "cheque_print_templates"
CODES = "cheque_print_code_mappings"


def check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def upgrade() -> None:
    templates = op.create_table(
        TEMPLATES,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("template_code", sa.String(20), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("approved_stationery_profile", sa.String(100)),
        sa.Column("leaves_per_sheet", sa.Integer, nullable=False),
        # Measured on the actual stationery. Empty until then: nothing is guessed.
        sa.Column("sheet_width_mm", MILLIMETRES),
        sa.Column("sheet_height_mm", MILLIMETRES),
        sa.Column("orientation", sa.String(10)),
        sa.Column("leaf_regions_json", postgresql.JSONB),
        sa.Column("field_coordinates_json", postgresql.JSONB),
        sa.Column("scaling_profile", sa.String(100)),
        sa.Column("calibration_status", sa.String(15), nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("approved_by", sa.Integer),
        sa.Column("approved_at", TIMESTAMP),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name=f"fk_{TEMPLATES}_approved_by_users"
        ),
        sa.UniqueConstraint("template_code", "version", name=f"uq_{TEMPLATES}_code_version"),
        check(TEMPLATES, "three_up", "leaves_per_sheet = 3"),
        check(TEMPLATES, "status", "calibration_status IN ('UNCALIBRATED', 'CALIBRATED')"),
        check(
            TEMPLATES,
            "calibrated_is_complete",
            "calibration_status <> 'CALIBRATED' OR num_nulls(approved_stationery_profile, "
            "sheet_width_mm, sheet_height_mm, orientation, leaf_regions_json, "
            "field_coordinates_json, scaling_profile, approved_by, approved_at) = 0",
        ),
    )
    op.create_index(
        f"uq_{TEMPLATES}_one_active",
        TEMPLATES,
        ["active"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.bulk_insert(
        templates,
        [
            {
                "template_code": "CHQ-3UP",
                "version": 1,
                "leaves_per_sheet": 3,
                "calibration_status": "UNCALIBRATED",
                "active": True,
            }
        ],
    )

    # No rows: the codes are the bank's to supply (B4).
    op.create_table(
        CODES,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("account_type", sa.String(2), nullable=False),
        sa.Column("account_code", sa.String(20), nullable=False),
        sa.Column("transaction_code", sa.String(20), nullable=False),
        sa.Column("effective_from", sa.Date, nullable=False),
        sa.Column("effective_to", sa.Date),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("approved_by", sa.Integer, nullable=False),
        sa.Column("approved_at", TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name=f"fk_{CODES}_approved_by_users"
        ),
        check(CODES, "account_type", "account_type IN ('SB', 'CA', 'CC', 'OD')"),
        check(CODES, "period", "effective_to IS NULL OR effective_to >= effective_from"),
    )
    op.create_index(
        f"uq_{CODES}_one_active",
        CODES,
        ["account_type"],
        unique=True,
        postgresql_where=sa.text("active"),
    )


def downgrade() -> None:
    op.drop_table(CODES)
    op.drop_table(TEMPLATES)
