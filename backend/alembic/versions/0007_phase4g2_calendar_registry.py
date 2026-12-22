"""Phase 4G-2 persistent exchange calendar registry, immutability triggers, v1 seed, and provenance.

Revision ID: 0007_phase4g2_calendar_registry
Revises: 0006_phase4g1b_daily_risk_sessions
Create Date: 2026-12-20 13:15:00
"""

from datetime import date, datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from alembic import op
import sqlalchemy as sa

from app.database.calendar_triggers import (
    drop_calendar_immutability_triggers,
    install_calendar_immutability_triggers,
)
from app.models.tables import UTCDateTime
from app.services.calendar_registry import compute_calendar_manifest_sha256

revision = "0007_phase4g2_calendar_registry"
down_revision = "0006_phase4g1b_daily_risk_sessions"
branch_labels = None
depends_on = None

_SEED_TS = datetime(2026, 12, 20, 7, 30, tzinfo=timezone.utc)
_VERSION_TAG = "cal-v1-initial-unverified-seed"

_PROVENANCE_TABLES: tuple[tuple[str, str], ...] = (
    ("market_data_ingestion_logs", "mdl"),
    ("risk_decisions", "rdec"),
    ("orders", "ord"),
    ("executions", "exec"),
    ("journal_entries", "jrn"),
    ("research_runs", "rr"),
    ("daily_risk_sessions", "drs"),
)


def _seed_oid(exchange: str, session_date: date) -> str:
    return str(uuid5(NAMESPACE_URL, f"legendquant:calendar:v1:{exchange}:{session_date.isoformat()}"))


def _seed_wid(override_id: str, window_seq: int) -> str:
    return str(uuid5(NAMESPACE_URL, f"legendquant:calendar:v1:win:{override_id}:{window_seq}"))


def _seed_id(tag: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"legendquant:calendar:v1:{tag}"))


def _bse_notice_url(notice_no: str) -> str:
    return f"https://www.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page={notice_no}"


def _build_v1_seed_data() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    coverage: list[dict[str, object]] = [
        {
            "exchange": "NSE",
            "year": 2024,
            "coverage_status": "unverified",
            "coverage_start_date": None,
            "coverage_end_date": None,
            "annual_circular_id": None,
            "annual_source_url": None,
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": "NSE primary circular archive unverified (nsearchives.nseindia.com CDN ReadTimeout in Step 0.1).",
        },
        {
            "exchange": "NSE",
            "year": 2025,
            "coverage_status": "unverified",
            "coverage_start_date": None,
            "coverage_end_date": None,
            "annual_circular_id": None,
            "annual_source_url": None,
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": "NSE primary circular archive unverified (nsearchives.nseindia.com CDN ReadTimeout in Step 0.1).",
        },
        {
            "exchange": "NSE",
            "year": 2026,
            "coverage_status": "unverified",
            "coverage_start_date": None,
            "coverage_end_date": None,
            "annual_circular_id": None,
            "annual_source_url": None,
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": "NSE primary circular archive unverified (nsearchives.nseindia.com CDN ReadTimeout in Step 0.1).",
        },
        {
            "exchange": "BSE",
            "year": 2023,
            "coverage_status": "partial",
            "coverage_start_date": date(2023, 11, 12),
            "coverage_end_date": date(2023, 11, 12),
            "annual_circular_id": None,
            "annual_source_url": None,
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": "Only 2023-11-12 Muhurat notice 20231027-40 verified (HTTP 200); full 2023 annual list not audited.",
        },
        {
            "exchange": "BSE",
            "year": 2024,
            "coverage_status": "partial",
            "coverage_start_date": date(2024, 1, 1),
            "coverage_end_date": date(2024, 12, 31),
            "annual_circular_id": "20231212-40",
            "annual_source_url": _bse_notice_url("20231212-40"),
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": (
                "Base schedule 20231212-40 and 2024-05-18 DR notice 20240507-18 verified; "
                "2024-01-20, 2024-01-22, 2024-03-02, 2024-05-20, and 2024-11-01 timings unverified."
            ),
        },
        {
            "exchange": "BSE",
            "year": 2025,
            "coverage_status": "partial",
            "coverage_start_date": date(2025, 10, 21),
            "coverage_end_date": date(2025, 10, 21),
            "annual_circular_id": None,
            "annual_source_url": None,
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": (
                "2025-10-21 afternoon Muhurat (13:45-14:45 IST) verified via 20250922-21; "
                "annual notice 20241213-30 and Budget notice 20241223-12 returned HTTP 406."
            ),
        },
        {
            "exchange": "BSE",
            "year": 2026,
            "coverage_status": "partial",
            "coverage_start_date": date(2026, 1, 1),
            "coverage_end_date": date(2026, 12, 31),
            "annual_circular_id": "20251212-8",
            "annual_source_url": _bse_notice_url("20251212-8"),
            "annual_source_sha256": None,
            "verified_by": None,
            "verified_at": None,
            "notes": (
                "Base schedule 20251212-8 and 2026-01-15 election closure 20260112-8 verified; "
                "2026-11-08 Muhurat notice 20261019-9 returned HTTP 406 and 2026-02-01 Budget Equity status unverified."
            ),
        },
    ]

    overrides: list[dict[str, object]] = [
        {
            "exchange": "BSE",
            "session_date": date(2023, 11, 12),
            "session_type": "muhurat",
            "is_open": True,
            "verification_status": "verified",
            "circular_id": "20231027-40",
            "source_url": _bse_notice_url("20231027-40"),
            "source_publication_date": date(2023, 10, 27),
            "source_sha256": None,
            "evidence_notes": "Diwali Laxmi Pujan Muhurat Trading Session for Equity Segment (HTTP 200 direct notice).",
            "windows": [
                {"window_seq": 1, "window_type": "block_deal", "open_time_ist": "17:45:00", "close_time_ist": "18:00:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 2, "window_type": "pre_open", "open_time_ist": "18:00:00", "close_time_ist": "18:15:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 3, "window_type": "normal", "open_time_ist": "18:15:00", "close_time_ist": "19:15:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 4, "window_type": "closing", "open_time_ist": "19:15:00", "close_time_ist": "19:25:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 5, "window_type": "post_close", "open_time_ist": "19:25:00", "close_time_ist": "19:35:00", "session_site": None, "verification_status": "verified"},
            ],
        },
        {
            "exchange": "BSE",
            "session_date": date(2024, 5, 18),
            "session_type": "special_weekend",
            "is_open": True,
            "verification_status": "verified",
            "circular_id": "20240507-18",
            "source_url": _bse_notice_url("20240507-18"),
            "source_publication_date": date(2024, 5, 7),
            "source_sha256": None,
            "evidence_notes": "Saturday split PR -> DR special live trading session (HTTP 200 direct notice; 5% price band cap).",
            "windows": [
                {"window_seq": 1, "window_type": "block_deal", "open_time_ist": "08:45:00", "close_time_ist": "09:00:00", "session_site": "PR", "verification_status": "verified"},
                {"window_seq": 2, "window_type": "pre_open", "open_time_ist": "09:00:00", "close_time_ist": "09:15:00", "session_site": "PR", "verification_status": "verified"},
                {"window_seq": 3, "window_type": "normal", "open_time_ist": "09:15:00", "close_time_ist": "10:00:00", "session_site": "PR", "verification_status": "verified"},
                {"window_seq": 4, "window_type": "pre_open", "open_time_ist": "11:15:00", "close_time_ist": "11:30:00", "session_site": "DR", "verification_status": "verified"},
                {"window_seq": 5, "window_type": "normal", "open_time_ist": "11:30:00", "close_time_ist": "12:30:00", "session_site": "DR", "verification_status": "verified"},
                {"window_seq": 6, "window_type": "closing", "open_time_ist": "12:30:00", "close_time_ist": "12:40:00", "session_site": "DR", "verification_status": "verified"},
                {"window_seq": 7, "window_type": "post_close", "open_time_ist": "12:40:00", "close_time_ist": "12:50:00", "session_site": "DR", "verification_status": "verified"},
            ],
        },
        {
            "exchange": "BSE",
            "session_date": date(2024, 11, 1),
            "session_type": "unverified_window",
            "is_open": True,
            "verification_status": "unverified",
            "circular_id": "20231212-40",
            "source_url": _bse_notice_url("20231212-40"),
            "source_publication_date": date(2023, 12, 12),
            "source_sha256": None,
            "evidence_notes": "Muhurat date stated in 20231212-40; exact timing notice 20241019-1/20241019-4 returned HTTP 406/ReadTimeout.",
            "windows": [],
        },
        {
            "exchange": "BSE",
            "session_date": date(2025, 10, 21),
            "session_type": "muhurat",
            "is_open": True,
            "verification_status": "verified",
            "circular_id": "20250922-21",
            "source_url": _bse_notice_url("20250922-21"),
            "source_publication_date": date(2025, 9, 22),
            "source_sha256": None,
            "evidence_notes": "Afternoon Muhurat session 13:45-14:45 IST verified directly from Equity notice 20250922-21.",
            "windows": [
                {"window_seq": 1, "window_type": "block_deal", "open_time_ist": "13:15:00", "close_time_ist": "13:30:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 2, "window_type": "pre_open", "open_time_ist": "13:30:00", "close_time_ist": "13:45:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 3, "window_type": "normal", "open_time_ist": "13:45:00", "close_time_ist": "14:45:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 4, "window_type": "closing", "open_time_ist": "14:45:00", "close_time_ist": "14:55:00", "session_site": None, "verification_status": "verified"},
                {"window_seq": 5, "window_type": "post_close", "open_time_ist": "14:55:00", "close_time_ist": "15:05:00", "session_site": None, "verification_status": "verified"},
            ],
        },
        {
            "exchange": "BSE",
            "session_date": date(2026, 1, 15),
            "session_type": "closed_holiday",
            "is_open": False,
            "verification_status": "verified",
            "circular_id": "20260112-8",
            "source_url": _bse_notice_url("20260112-8"),
            "source_publication_date": date(2026, 1, 12),
            "source_sha256": None,
            "evidence_notes": "Equity and Equity Derivatives closed on account of Municipal Corporation Elections in Maharashtra.",
            "windows": [],
        },
        {
            "exchange": "BSE",
            "session_date": date(2026, 11, 8),
            "session_type": "unverified_window",
            "is_open": True,
            "verification_status": "unverified",
            "circular_id": "20251212-8",
            "source_url": _bse_notice_url("20251212-8"),
            "source_publication_date": date(2025, 12, 12),
            "source_sha256": None,
            "evidence_notes": "Muhurat date confirmed in 20251212-8; exact Equity timing notice 20261019-9 returned HTTP 406.",
            "windows": [],
        },
    ]

    bse_2024_closed = (
        (date(2024, 1, 26), "Republic Day"),
        (date(2024, 3, 8), "Mahashivratri"),
        (date(2024, 3, 25), "Holi"),
        (date(2024, 3, 29), "Good Friday"),
        (date(2024, 4, 11), "Id-Ul-Fitr (Ramzan Id)"),
        (date(2024, 4, 17), "Ram Navami"),
        (date(2024, 5, 1), "Maharashtra Day"),
        (date(2024, 6, 17), "Bakri Id"),
        (date(2024, 7, 17), "Muharram"),
        (date(2024, 8, 15), "Independence Day"),
        (date(2024, 10, 2), "Mahatma Gandhi Jayanti"),
        (date(2024, 11, 15), "Gurunanak Jayanti"),
        (date(2024, 12, 25), "Christmas"),
    )
    for dt, desc in bse_2024_closed:
        overrides.append(
            {
                "exchange": "BSE",
                "session_date": dt,
                "session_type": "closed_holiday",
                "is_open": False,
                "verification_status": "verified",
                "circular_id": "20231212-40",
                "source_url": _bse_notice_url("20231212-40"),
                "source_publication_date": date(2023, 12, 12),
                "source_sha256": None,
                "evidence_notes": f"Scheduled 2024 Equity trading holiday: {desc}",
                "windows": [],
            }
        )

    bse_2026_closed = (
        (date(2026, 1, 26), "Republic Day"),
        (date(2026, 3, 3), "Holi"),
        (date(2026, 3, 26), "Shri Ram Navami"),
        (date(2026, 3, 31), "Shri Mahavir Jayanti"),
        (date(2026, 4, 3), "Good Friday"),
        (date(2026, 4, 14), "Dr.Baba Saheb Ambedkar Jayanti"),
        (date(2026, 5, 1), "Maharashtra Day"),
        (date(2026, 5, 28), "Bakri Id"),
        (date(2026, 6, 26), "Muharram"),
        (date(2026, 9, 14), "Ganesh Chaturthi"),
        (date(2026, 10, 2), "Mahatma Gandhi Jayanti"),
        (date(2026, 10, 20), "Dussehra"),
        (date(2026, 11, 10), "Diwali Balipratipada"),
        (date(2026, 11, 24), "Prakash Gurpurb Sri Guru Nanak Dev"),
        (date(2026, 12, 25), "Christmas"),
    )
    for dt, desc in bse_2026_closed:
        overrides.append(
            {
                "exchange": "BSE",
                "session_date": dt,
                "session_type": "closed_holiday",
                "is_open": False,
                "verification_status": "verified",
                "circular_id": "20251212-8",
                "source_url": _bse_notice_url("20251212-8"),
                "source_publication_date": date(2025, 12, 12),
                "source_sha256": None,
                "evidence_notes": f"Scheduled 2026 Equity trading holiday: {desc}",
                "windows": [],
            }
        )

    return coverage, overrides


def upgrade() -> None:
    op.create_table(
        "calendar_registry_versions",
        sa.Column("version_seq", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("version_tag", sa.String(length=64), nullable=False),
        sa.Column("manifest_sha256", sa.String(length=64), nullable=False),
        sa.Column("parent_version_seq", sa.Integer(), nullable=True),
        sa.Column("rollback_of_version_seq", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("source_summary", sa.String(length=256), nullable=False, server_default=""),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["parent_version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.ForeignKeyConstraint(["rollback_of_version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.PrimaryKeyConstraint("version_seq"),
        sa.UniqueConstraint("version_tag", name="uq_crv_version_tag"),
        sa.CheckConstraint("version_seq >= 1", name="ck_crv_seq_pos"),
        sa.CheckConstraint("length(manifest_sha256) = 64", name="ck_crv_manifest_sha256_len"),
        sa.CheckConstraint(
            "parent_version_seq IS NULL OR parent_version_seq < version_seq",
            name="ck_crv_parent_lt_seq",
        ),
        sa.CheckConstraint(
            "rollback_of_version_seq IS NULL OR rollback_of_version_seq < version_seq",
            name="ck_crv_rollback_lt_seq",
        ),
    )

    op.create_table(
        "calendar_registry_state",
        sa.Column("singleton_id", sa.Integer(), autoincrement=False, nullable=False, server_default="1"),
        sa.Column("active_version_seq", sa.Integer(), nullable=False),
        sa.Column("activated_by", sa.String(length=64), nullable=False),
        sa.Column("activated_at", UTCDateTime(), nullable=False),
        sa.Column("activation_reason", sa.Text(), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["active_version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.PrimaryKeyConstraint("singleton_id"),
        sa.CheckConstraint("singleton_id = 1", name="ck_cal_state_singleton"),
    )
    op.create_index("ix_cal_state_active_ver", "calendar_registry_state", ["active_version_seq"])

    op.create_table(
        "exchange_session_overrides",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("introduced_in_version_seq", sa.Integer(), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("session_type", sa.String(length=32), nullable=False),
        sa.Column("is_open", sa.Integer(), nullable=False),
        sa.Column("verification_status", sa.String(length=16), nullable=False),
        sa.Column("circular_id", sa.String(length=64), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_publication_date", sa.Date(), nullable=True),
        sa.Column("source_sha256", sa.String(length=64), nullable=True),
        sa.Column("evidence_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("verified_by", sa.String(length=64), nullable=True),
        sa.Column("verified_at", UTCDateTime(), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["introduced_in_version_seq"], ["calendar_registry_versions.version_seq"]
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "exchange", "session_date", name="uq_eso_id_exch_date"),
        sa.CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_eso_real_exchange"),
        sa.CheckConstraint(
            "session_type IN ('normal', 'closed_holiday', 'weekend_closed', 'special_weekend', 'muhurat', 'unverified_window')",
            name="ck_eso_session_type",
        ),
        sa.CheckConstraint("is_open IN (0, 1)", name="ck_eso_is_open"),
        sa.CheckConstraint("verification_status IN ('verified', 'unverified')", name="ck_eso_ver_status"),
        sa.CheckConstraint(
            "session_type != 'unverified_window' OR (is_open = 1 AND verification_status = 'unverified')",
            name="ck_eso_unverified_window_rule",
        ),
        sa.CheckConstraint(
            "source_sha256 IS NULL OR length(source_sha256) = 64",
            name="ck_eso_sha256_len",
        ),
    )
    op.create_index("ix_eso_intro_ver", "exchange_session_overrides", ["introduced_in_version_seq"])
    op.create_index("ix_eso_exch_date", "exchange_session_overrides", ["exchange", "session_date"])
    op.create_index("ix_eso_ver_status", "exchange_session_overrides", ["verification_status", "exchange"])

    op.create_table(
        "exchange_session_windows",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("override_id", sa.String(length=36), nullable=False),
        sa.Column("introduced_in_version_seq", sa.Integer(), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("window_seq", sa.Integer(), nullable=False),
        sa.Column("window_type", sa.String(length=24), nullable=False),
        sa.Column("open_time_ist", sa.String(length=8), nullable=False),
        sa.Column("close_time_ist", sa.String(length=8), nullable=False),
        sa.Column("session_site", sa.String(length=16), nullable=True),
        sa.Column("verification_status", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["override_id", "exchange", "session_date"],
            [
                "exchange_session_overrides.id",
                "exchange_session_overrides.exchange",
                "exchange_session_overrides.session_date",
            ],
            name="fk_esw_override_exch_date",
        ),
        sa.ForeignKeyConstraint(
            ["introduced_in_version_seq"], ["calendar_registry_versions.version_seq"]
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("override_id", "window_seq", name="uq_esw_override_seq"),
        sa.CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_esw_real_exchange"),
        sa.CheckConstraint("window_seq >= 1", name="ck_esw_seq_pos"),
        sa.CheckConstraint(
            "window_type IN ('block_deal', 'pre_open', 'normal', 'closing', 'post_close')",
            name="ck_esw_window_type",
        ),
        sa.CheckConstraint(
            "length(open_time_ist) = 8 AND length(close_time_ist) = 8 AND open_time_ist < close_time_ist",
            name="ck_esw_time_order",
        ),
        sa.CheckConstraint("session_site IS NULL OR session_site IN ('PR', 'DR')", name="ck_esw_site"),
        sa.CheckConstraint("verification_status IN ('verified', 'unverified')", name="ck_esw_ver_status"),
    )
    op.create_index("ix_esw_override_id", "exchange_session_windows", ["override_id"])
    op.create_index("ix_esw_intro_ver", "exchange_session_windows", ["introduced_in_version_seq"])
    op.create_index("ix_esw_exch_date", "exchange_session_windows", ["exchange", "session_date"])

    op.create_table(
        "calendar_version_overrides",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version_seq", sa.Integer(), nullable=False),
        sa.Column("override_id", sa.String(length=36), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("supersedes_override_id", sa.String(length=36), nullable=True),
        sa.Column("change_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.ForeignKeyConstraint(
            ["override_id", "exchange", "session_date"],
            [
                "exchange_session_overrides.id",
                "exchange_session_overrides.exchange",
                "exchange_session_overrides.session_date",
            ],
            name="fk_cvo_override_exch_date",
        ),
        sa.ForeignKeyConstraint(["supersedes_override_id"], ["exchange_session_overrides.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_seq", "override_id", name="uq_cvo_ver_override"),
        sa.UniqueConstraint("version_seq", "exchange", "session_date", name="uq_cvo_ver_exch_date"),
        sa.CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_cvo_real_exchange"),
        sa.CheckConstraint(
            "supersedes_override_id IS NULL OR supersedes_override_id != override_id",
            name="ck_cvo_no_self_supersede",
        ),
    )
    op.create_index("ix_cvo_ver_seq", "calendar_version_overrides", ["version_seq"])
    op.create_index("ix_cvo_override_id", "calendar_version_overrides", ["override_id"])
    op.create_index(
        "ix_cvo_ver_exch_date",
        "calendar_version_overrides",
        ["version_seq", "exchange", "session_date"],
    )

    op.create_table(
        "exchange_calendar_coverage",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version_seq", sa.Integer(), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("coverage_status", sa.String(length=16), nullable=False),
        sa.Column("coverage_start_date", sa.Date(), nullable=True),
        sa.Column("coverage_end_date", sa.Date(), nullable=True),
        sa.Column("annual_circular_id", sa.String(length=64), nullable=True),
        sa.Column("annual_source_url", sa.Text(), nullable=True),
        sa.Column("annual_source_sha256", sa.String(length=64), nullable=True),
        sa.Column("verified_by", sa.String(length=64), nullable=True),
        sa.Column("verified_at", UTCDateTime(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_seq", "exchange", "year", name="uq_ecc_ver_exch_year"),
        sa.CheckConstraint("exchange IN ('NSE', 'BSE')", name="ck_ecc_real_exchange"),
        sa.CheckConstraint("year >= 1990 AND year <= 2100", name="ck_ecc_year_bounds"),
        sa.CheckConstraint(
            "coverage_status IN ('unverified', 'partial', 'complete')",
            name="ck_ecc_status",
        ),
        sa.CheckConstraint(
            "(coverage_start_date IS NULL AND coverage_end_date IS NULL) OR "
            "(coverage_start_date IS NOT NULL AND coverage_end_date IS NOT NULL AND coverage_start_date <= coverage_end_date)",
            name="ck_ecc_date_bounds",
        ),
        sa.CheckConstraint(
            "annual_source_sha256 IS NULL OR length(annual_source_sha256) = 64",
            name="ck_ecc_sha256_len",
        ),
        sa.CheckConstraint(
            "coverage_status != 'complete' OR ("
            "coverage_start_date IS NOT NULL AND coverage_end_date IS NOT NULL "
            "AND annual_circular_id IS NOT NULL AND length(annual_circular_id) > 0 "
            "AND annual_source_sha256 IS NOT NULL AND length(annual_source_sha256) = 64 "
            "AND verified_by IS NOT NULL AND length(verified_by) > 0 "
            "AND verified_at IS NOT NULL"
            ")",
            name="ck_ecc_complete_attestation",
        ),
    )
    op.create_index("ix_ecc_ver_seq", "exchange_calendar_coverage", ["version_seq"])
    op.create_index("ix_ecc_ver_exch", "exchange_calendar_coverage", ["version_seq", "exchange"])

    op.create_table(
        "calendar_registry_audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("version_seq", sa.Integer(), nullable=True),
        sa.Column("actor", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["version_seq"], ["calendar_registry_versions.version_seq"]),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "action IN ('version_created', 'version_activated', 'version_rollback', "
            "'override_recorded', 'coverage_updated', 'seed_initialized')",
            name="ck_cal_audit_action",
        ),
    )
    op.create_index("ix_cal_audit_ver_seq", "calendar_registry_audit_logs", ["version_seq"])
    op.create_index("ix_cal_audit_created", "calendar_registry_audit_logs", ["created_at"])

    # Install database-level immutability triggers BEFORE inserting the v1 seed.
    install_calendar_immutability_triggers(op.get_bind())

    cov_seed, ovr_seed = _build_v1_seed_data()
    manifest_sha256 = compute_calendar_manifest_sha256(coverage=cov_seed, overrides=ovr_seed)

    t_versions = sa.table(
        "calendar_registry_versions",
        sa.column("version_seq", sa.Integer()),
        sa.column("version_tag", sa.String()),
        sa.column("manifest_sha256", sa.String()),
        sa.column("parent_version_seq", sa.Integer()),
        sa.column("rollback_of_version_seq", sa.Integer()),
        sa.column("notes", sa.Text()),
        sa.column("created_by", sa.String()),
        sa.column("source_summary", sa.String()),
        sa.column("created_at", UTCDateTime()),
    )
    t_state = sa.table(
        "calendar_registry_state",
        sa.column("singleton_id", sa.Integer()),
        sa.column("active_version_seq", sa.Integer()),
        sa.column("activated_by", sa.String()),
        sa.column("activated_at", UTCDateTime()),
        sa.column("activation_reason", sa.Text()),
    )
    t_cov = sa.table(
        "exchange_calendar_coverage",
        sa.column("id", sa.String()),
        sa.column("version_seq", sa.Integer()),
        sa.column("exchange", sa.String()),
        sa.column("year", sa.Integer()),
        sa.column("coverage_status", sa.String()),
        sa.column("coverage_start_date", sa.Date()),
        sa.column("coverage_end_date", sa.Date()),
        sa.column("annual_circular_id", sa.String()),
        sa.column("annual_source_url", sa.Text()),
        sa.column("annual_source_sha256", sa.String()),
        sa.column("verified_by", sa.String()),
        sa.column("verified_at", UTCDateTime()),
        sa.column("notes", sa.Text()),
        sa.column("created_at", UTCDateTime()),
    )
    t_ovr = sa.table(
        "exchange_session_overrides",
        sa.column("id", sa.String()),
        sa.column("introduced_in_version_seq", sa.Integer()),
        sa.column("exchange", sa.String()),
        sa.column("session_date", sa.Date()),
        sa.column("session_type", sa.String()),
        sa.column("is_open", sa.Integer()),
        sa.column("verification_status", sa.String()),
        sa.column("circular_id", sa.String()),
        sa.column("source_url", sa.Text()),
        sa.column("source_publication_date", sa.Date()),
        sa.column("source_sha256", sa.String()),
        sa.column("evidence_notes", sa.Text()),
        sa.column("verified_by", sa.String()),
        sa.column("verified_at", UTCDateTime()),
        sa.column("created_by", sa.String()),
        sa.column("created_at", UTCDateTime()),
    )
    t_win = sa.table(
        "exchange_session_windows",
        sa.column("id", sa.String()),
        sa.column("override_id", sa.String()),
        sa.column("introduced_in_version_seq", sa.Integer()),
        sa.column("exchange", sa.String()),
        sa.column("session_date", sa.Date()),
        sa.column("window_seq", sa.Integer()),
        sa.column("window_type", sa.String()),
        sa.column("open_time_ist", sa.String()),
        sa.column("close_time_ist", sa.String()),
        sa.column("session_site", sa.String()),
        sa.column("verification_status", sa.String()),
        sa.column("notes", sa.Text()),
        sa.column("created_at", UTCDateTime()),
    )
    t_vlinks = sa.table(
        "calendar_version_overrides",
        sa.column("id", sa.String()),
        sa.column("version_seq", sa.Integer()),
        sa.column("override_id", sa.String()),
        sa.column("exchange", sa.String()),
        sa.column("session_date", sa.Date()),
        sa.column("supersedes_override_id", sa.String()),
        sa.column("change_reason", sa.Text()),
        sa.column("created_at", UTCDateTime()),
    )
    t_audit = sa.table(
        "calendar_registry_audit_logs",
        sa.column("id", sa.String()),
        sa.column("version_seq", sa.Integer()),
        sa.column("actor", sa.String()),
        sa.column("action", sa.String()),
        sa.column("detail", sa.Text()),
        sa.column("payload_json", sa.Text()),
        sa.column("created_at", UTCDateTime()),
    )

    op.bulk_insert(
        t_versions,
        [
            {
                "version_seq": 1,
                "version_tag": _VERSION_TAG,
                "manifest_sha256": manifest_sha256,
                "parent_version_seq": None,
                "rollback_of_version_seq": None,
                "notes": (
                    "Initial honest v1 seed per Step 0.1 audit: NSE is unverified; "
                    "BSE is partial (7 HTTP-200 notices verified; 0 complete years)."
                ),
                "created_by": "alembic_0007_seed",
                "source_summary": "NSE: unverified | BSE: partial (7 HTTP-200 Equity/General notices)",
                "created_at": _SEED_TS,
            }
        ],
    )
    op.bulk_insert(
        t_state,
        [
            {
                "singleton_id": 1,
                "active_version_seq": 1,
                "activated_by": "alembic_0007_seed",
                "activated_at": _SEED_TS,
                "activation_reason": "Initial migration 0007 seed (NSE unverified, BSE partial)",
            }
        ],
    )
    op.bulk_insert(
        t_cov,
        [
            {
                "id": _seed_id(f"cov:{c['exchange']}:{c['year']}"),
                "version_seq": 1,
                "exchange": c["exchange"],
                "year": c["year"],
                "coverage_status": c["coverage_status"],
                "coverage_start_date": c["coverage_start_date"],
                "coverage_end_date": c["coverage_end_date"],
                "annual_circular_id": c["annual_circular_id"],
                "annual_source_url": c["annual_source_url"],
                "annual_source_sha256": c["annual_source_sha256"],
                "verified_by": c["verified_by"],
                "verified_at": c["verified_at"],
                "notes": c["notes"],
                "created_at": _SEED_TS,
            }
            for c in cov_seed
        ],
    )

    ovr_rows: list[dict[str, object]] = []
    win_rows: list[dict[str, object]] = []
    link_rows: list[dict[str, object]] = []
    for item in ovr_seed:
        sdate = item["session_date"]
        assert isinstance(sdate, date)
        exch = str(item["exchange"])
        oid = _seed_oid(exch, sdate)
        vstatus = str(item["verification_status"])
        ovr_rows.append(
            {
                "id": oid,
                "introduced_in_version_seq": 1,
                "exchange": exch,
                "session_date": sdate,
                "session_type": item["session_type"],
                "is_open": 1 if item["is_open"] else 0,
                "verification_status": vstatus,
                "circular_id": item["circular_id"],
                "source_url": item["source_url"],
                "source_publication_date": item["source_publication_date"],
                "source_sha256": None,
                "evidence_notes": item["evidence_notes"],
                "verified_by": "step01_http200_primary_fetch" if vstatus == "verified" else None,
                "verified_at": _SEED_TS if vstatus == "verified" else None,
                "created_by": "alembic_0007_seed",
                "created_at": _SEED_TS,
            }
        )
        link_rows.append(
            {
                "id": _seed_id(f"link:{exch}:{sdate.isoformat()}"),
                "version_seq": 1,
                "override_id": oid,
                "exchange": exch,
                "session_date": sdate,
                "supersedes_override_id": None,
                "change_reason": "Initial migration 0007 seed",
                "created_at": _SEED_TS,
            }
        )
        for w in list(item["windows"]):  # type: ignore[arg-type]
            wseq = int(w["window_seq"])
            win_rows.append(
                {
                    "id": _seed_wid(oid, wseq),
                    "override_id": oid,
                    "introduced_in_version_seq": 1,
                    "exchange": exch,
                    "session_date": sdate,
                    "window_seq": wseq,
                    "window_type": w["window_type"],
                    "open_time_ist": w["open_time_ist"],
                    "close_time_ist": w["close_time_ist"],
                    "session_site": w["session_site"],
                    "verification_status": w["verification_status"],
                    "notes": "",
                    "created_at": _SEED_TS,
                }
            )

    op.bulk_insert(t_ovr, ovr_rows)
    op.bulk_insert(t_win, win_rows)
    op.bulk_insert(t_vlinks, link_rows)
    op.bulk_insert(
        t_audit,
        [
            {
                "id": _seed_id("audit:seed"),
                "version_seq": 1,
                "actor": "alembic_0007_seed",
                "action": "seed_initialized",
                "detail": (
                    f"Seeded registry v1 ({_VERSION_TAG}) with NSE=unverified (3 years), "
                    f"BSE=partial (4 years, {len(ovr_rows)} overrides, {len(win_rows)} windows), 0 complete years."
                ),
                "payload_json": (
                    f'{{"manifest_sha256":"{manifest_sha256}","override_count":{len(ovr_rows)},'
                    f'"version_seq":1,"window_count":{len(win_rows)}}}'
                ),
                "created_at": _SEED_TS,
            }
        ],
    )

    for table_name, prefix in _PROVENANCE_TABLES:
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.add_column(sa.Column("calendar_version_seq", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column("calendar_version_tag", sa.String(length=64), nullable=True))
            batch_op.add_column(
                sa.Column(
                    "calendar_mode",
                    sa.String(length=32),
                    nullable=False,
                    server_default="legacy_pre_0007",
                )
            )
            batch_op.create_foreign_key(
                f"fk_{prefix}_cal_ver_seq",
                "calendar_registry_versions",
                ["calendar_version_seq"],
                ["version_seq"],
            )
            batch_op.create_check_constraint(
                f"ck_{prefix}_cal_mode",
                "calendar_mode IN ('verified_registry', 'synthetic_sample', 'legacy_pre_0007')",
            )
            batch_op.create_check_constraint(
                f"ck_{prefix}_cal_ver",
                "(calendar_mode != 'verified_registry') OR "
                "(calendar_version_seq IS NOT NULL AND calendar_version_tag IS NOT NULL)",
            )


def downgrade() -> None:
    for table_name, prefix in reversed(_PROVENANCE_TABLES):
        with op.batch_alter_table(table_name) as batch_op:
            batch_op.drop_constraint(f"ck_{prefix}_cal_ver", type_="check")
            batch_op.drop_constraint(f"ck_{prefix}_cal_mode", type_="check")
            batch_op.drop_constraint(f"fk_{prefix}_cal_ver_seq", type_="foreignkey")
            batch_op.drop_column("calendar_mode")
            batch_op.drop_column("calendar_version_tag")
            batch_op.drop_column("calendar_version_seq")

    drop_calendar_immutability_triggers(op.get_bind())

    op.drop_index("ix_cal_audit_created", table_name="calendar_registry_audit_logs")
    op.drop_index("ix_cal_audit_ver_seq", table_name="calendar_registry_audit_logs")
    op.drop_table("calendar_registry_audit_logs")

    op.drop_index("ix_ecc_ver_exch", table_name="exchange_calendar_coverage")
    op.drop_index("ix_ecc_ver_seq", table_name="exchange_calendar_coverage")
    op.drop_table("exchange_calendar_coverage")

    op.drop_index("ix_cvo_ver_exch_date", table_name="calendar_version_overrides")
    op.drop_index("ix_cvo_override_id", table_name="calendar_version_overrides")
    op.drop_index("ix_cvo_ver_seq", table_name="calendar_version_overrides")
    op.drop_table("calendar_version_overrides")

    op.drop_index("ix_esw_exch_date", table_name="exchange_session_windows")
    op.drop_index("ix_esw_intro_ver", table_name="exchange_session_windows")
    op.drop_index("ix_esw_override_id", table_name="exchange_session_windows")
    op.drop_table("exchange_session_windows")

    op.drop_index("ix_eso_ver_status", table_name="exchange_session_overrides")
    op.drop_index("ix_eso_exch_date", table_name="exchange_session_overrides")
    op.drop_index("ix_eso_intro_ver", table_name="exchange_session_overrides")
    op.drop_table("exchange_session_overrides")

    op.drop_index("ix_cal_state_active_ver", table_name="calendar_registry_state")
    op.drop_table("calendar_registry_state")

    op.drop_table("calendar_registry_versions")
