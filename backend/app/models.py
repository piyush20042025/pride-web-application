"""PRIDE data model. Column types are chosen to work on MySQL 8 and SQLite."""
from datetime import date, datetime

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Table, Text, UniqueConstraint,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# ---------------------------------------------------------------- places

class Zone(Base):
    __tablename__ = "zone"
    id: Mapped[int] = mapped_column(primary_key=True)
    no: Mapped[int] = mapped_column(Integer, unique=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    published_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("zone_boundary_version.id", use_alter=True, name="fk_zone_published_version", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    boundary_versions = relationship(
        "ZoneBoundaryVersion",
        back_populates="zone",
        foreign_keys="ZoneBoundaryVersion.zone_id",
        order_by="ZoneBoundaryVersion.version_no.desc()",
    )
    published_version = relationship(
        "ZoneBoundaryVersion",
        foreign_keys=[published_version_id],
        post_update=True,
    )


class ZoneBoundaryVersion(Base):
    """Versioned geographical boundary history (draft -> approved -> published -> archived) for a PRIDE Zone."""
    __tablename__ = "zone_boundary_version"
    __table_args__ = (UniqueConstraint("zone_id", "version_no", name="uq_zone_boundary_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zone.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="draft", index=True)  # draft | approved | published | archived
    validation_geojson: Mapped[str] = mapped_column(Text().with_variant(LONGTEXT(), "mysql"))
    display_geojson: Mapped[str] = mapped_column(Text().with_variant(LONGTEXT(), "mysql"))
    ward_codes: Mapped[str] = mapped_column(Text, default="[]")
    source_type: Mapped[str] = mapped_column(String(16), default="manual")  # manual | gis_wards | imported
    lock_version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True)
    published_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    zone = relationship("Zone", back_populates="boundary_versions", foreign_keys=[zone_id])


class Material(Base):
    __tablename__ = "material"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_per_kg: Mapped[float] = mapped_column(Float, default=0)  # rupees, set monthly


partner_zone = Table(
    "partner_zone", Base.metadata,
    Column("partner_id", ForeignKey("partner.id"), primary_key=True),
    Column("zone_id", ForeignKey("zone.id"), primary_key=True),
)
partner_material = Table(
    "partner_material", Base.metadata,
    Column("partner_id", ForeignKey("partner.id"), primary_key=True),
    Column("material_id", ForeignKey("material.id"), primary_key=True),
)

# ---------------------------------------------------------------- people

class Partner(Base):
    __tablename__ = "partner"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(40))  # DWCC, SHG, waste-picker collective
    phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)  # where it is, for road routes
    lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    zones = relationship("Zone", secondary=partner_zone, lazy="selectin")
    materials = relationship("Material", secondary=partner_material, lazy="selectin")


class User(Base):
    """People who sign in: super admin and power users (web MIS), agencies and waste collectors (mobile app)."""
    __tablename__ = "app_user"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    name: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(16))  # superadmin | power (web MIS) ; partner | collector (mobile app)
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("partner.id"), nullable=True)
    collector_id: Mapped[int | None] = mapped_column(ForeignKey("collector.id"), nullable=True)  # for role collector
    photo: Mapped[str] = mapped_column(String(255), default="")  # profile photo, /uploads/...
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    phone: Mapped[str] = mapped_column(String(20), default="")
    address: Mapped[str] = mapped_column(String(255), default="")
    language: Mapped[str] = mapped_column(String(16), default="English")
    active: Mapped[bool] = mapped_column(Boolean, default=True)  # off: can't sign in; sessions revoked
    partner = relationship("Partner", lazy="joined")
    collector = relationship("Collector", lazy="joined", foreign_keys=[collector_id])


class AuthSession(Base):
    """One sign-in. The JWTs carry its jti; refresh extends access until expires_at; sign-out revokes it."""
    __tablename__ = "auth_session"
    id: Mapped[int] = mapped_column(primary_key=True)
    jti: Mapped[str] = mapped_column(String(36), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"), index=True)
    client: Mapped[str] = mapped_column(String(8), default="app")  # mis | app
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)  # end of the refresh window
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    device: Mapped[str] = mapped_column(String(40), default="")


class LoginEvent(Base):
    __tablename__ = "login_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    at: Mapped[datetime] = mapped_column(DateTime)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    device: Mapped[str] = mapped_column(String(40), default="")


class Collector(Base):
    """A waste collector registered under one partner (agency). Has a smartphone: signs in to the app and is
    reached there and on WhatsApp. The sign-in is the app_user row whose collector_id points here."""
    __tablename__ = "collector"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partner.id"))
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(20))
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)  # where it is, for road routes
    lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zone.id"))
    zone2_id: Mapped[int | None] = mapped_column(ForeignKey("zone.id"), nullable=True)
    id_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    kit_issued: Mapped[bool] = mapped_column(Boolean, default=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    photo: Mapped[str] = mapped_column(String(255), default="")  # private relative path under backend/storage/
    joined_on: Mapped[date] = mapped_column(Date)
    partner = relationship("Partner", lazy="joined")


class Household(Base):
    __tablename__ = "household"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    language: Mapped[str] = mapped_column(String(16), default="English")
    age_band: Mapped[str] = mapped_column(String(16), default="")
    gender: Mapped[str] = mapped_column(String(24), default="")
    address: Mapped[str] = mapped_column(String(255), default="")
    lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)  # where it is, for road routes
    lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    location_address: Mapped[str] = mapped_column(String(255), default="")
    location_accuracy: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    location_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zone.id"), nullable=True)
    dwelling: Mapped[str] = mapped_column(String(24), default="")  # apartment | independent house
    consent_service_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    consent_questions_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Under-18s: a parent's or guardian's consent is needed before any questions (DPDP Act).
    guardian_consent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    questions_opted_out: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Where the household is in the WhatsApp conversation, and what it has typed so far.
    chat_state: Mapped[str] = mapped_column(String(32), default="start")
    chat_data: Mapped[str] = mapped_column(Text, default="{}")
    zone = relationship("Zone", lazy="joined")


class Message(Base):
    """One WhatsApp message, either from the household (in) or from the service (out)."""
    __tablename__ = "message"
    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    direction: Mapped[str] = mapped_column(String(4))  # in | out
    body: Mapped[str] = mapped_column(Text)
    options: Mapped[str] = mapped_column(Text, default="[]")  # tap-to-reply buttons, JSON list
    kind: Mapped[str] = mapped_column(String(16), default="text")  # text | photo | template | otp | image
    media_url: Mapped[str] = mapped_column(String(255), default="")
    wa_message_id: Mapped[str] = mapped_column(String(128), default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)

# ---------------------------------------------------------------- service

class Request(Base):
    __tablename__ = "pickup_request"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"))
    zone_id: Mapped[int] = mapped_column(ForeignKey("zone.id"))
    address: Mapped[str] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)  # where it is, for road routes
    lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    est_kg: Mapped[float] = mapped_column(Float)
    preferred_at: Mapped[datetime] = mapped_column(DateTime)
    note: Mapped[str] = mapped_column(String(255), default="")
    has_photo: Mapped[bool] = mapped_column(Boolean, default=False)
    # new -> with_partner -> assigned -> collected -> rated ; or cancelled
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)
    # While status is "assigned", where the collector is: assigned -> acknowledged -> on_the_way -> arrived
    stage: Mapped[str] = mapped_column(String(16), default="assigned")
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # The household's one-time code. Only its hash is kept; the code itself goes to the household on WhatsApp.
    otp_hash: Mapped[str] = mapped_column(String(128), default="")
    otp_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    otp_tries: Mapped[int] = mapped_column(Integer, default=0)
    otp_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    otp_ok_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    collected_lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)  # where the waste was recorded
    collected_lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    recorded_by: Mapped[str] = mapped_column(String(12), default="")  # collector | partner
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("partner.id"), nullable=True)
    collector_id: Mapped[int | None] = mapped_column(ForeignKey("collector.id"), nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    routed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_kg: Mapped[float | None] = mapped_column(Float, nullable=True)  # weighed at pickup
    pickup_photo: Mapped[str] = mapped_column(String(255), default="")
    cancel_reason: Mapped[str] = mapped_column(String(255), default="")
    household = relationship("Household", lazy="joined")
    zone = relationship("Zone", lazy="joined")
    partner = relationship("Partner", lazy="joined")
    collector = relationship("Collector", lazy="joined")
    items = relationship("RequestItem", lazy="selectin", cascade="all, delete-orphan")
    weighed = relationship("PickupItem", lazy="selectin", cascade="all, delete-orphan")
    photos = relationship("RequestPhoto", lazy="selectin", order_by="RequestPhoto.id", cascade="all, delete-orphan")
    rating = relationship("Rating", lazy="joined", uselist=False)


class RequestPhoto(Base):
    """Household waste material photo stored in private backend storage."""
    __tablename__ = "request_photo"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("pickup_request.id"), nullable=True, index=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    path: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    wa_media_id: Mapped[str] = mapped_column(String(128), default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class WebhookReceipt(Base):
    """Database-level idempotency ledger for incoming WhatsApp webhook message IDs."""
    __tablename__ = "webhook_receipt"
    wa_message_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), default="processing")  # processing | done | failed
    created_at: Mapped[datetime] = mapped_column(DateTime)


class LocationToken(Base):
    """Single-use, expiring token for public household GPS location picker links.

    Stores only the SHA-256 hex digest of the raw URL token so a database leak
    cannot be replayed as a valid link.
    """
    __tablename__ = "location_token"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zone.id"), nullable=True, index=True)
    boundary_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("zone_boundary_version.id"), nullable=True, index=True
    )
    purpose: Mapped[str] = mapped_column(String(32), default="pickup")
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class RequestItem(Base):
    __tablename__ = "request_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"))
    material_id: Mapped[int] = mapped_column(ForeignKey("material.id"))
    material = relationship("Material", lazy="joined")


class Routing(Base):
    """The central team sends a request to a partner; the partner assigns or denies."""
    __tablename__ = "routing"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"), index=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partner.id"))
    routed_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    routed_at: Mapped[datetime] = mapped_column(DateTime)
    response: Mapped[str] = mapped_column(String(16), default="pending")  # pending | accepted | denied
    reason: Mapped[str] = mapped_column(String(255), default="")
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    partner = relationship("Partner", lazy="joined")


class Assignment(Base):
    """Every assignment to a collector, so reassignments stay visible."""
    __tablename__ = "assignment"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"), index=True)
    collector_id: Mapped[int] = mapped_column(ForeignKey("collector.id"))
    assigned_by: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime)
    comment: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    collector = relationship("Collector", lazy="joined")


class PickupItem(Base):
    """Weight per material, recorded by the partner after collection."""
    __tablename__ = "pickup_item"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"))
    material_id: Mapped[int] = mapped_column(ForeignKey("material.id"))
    kg: Mapped[float] = mapped_column(Float)
    material = relationship("Material", lazy="joined")


class Rating(Base):
    __tablename__ = "rating"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"), unique=True)
    collector_id: Mapped[int] = mapped_column(ForeignKey("collector.id"))
    punctuality: Mapped[int | None] = mapped_column(Integer, nullable=True)
    behaviour: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Notification(Base):
    """Every WhatsApp or in-app message the platform sends, with its delivery status. No SMS is sent.
    App notifications carry the user they are for, a title, and when that user read them."""
    __tablename__ = "notification"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("pickup_request.id"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(12))  # whatsapp | app  (sms only in records from before Nov 2026)
    recipient_type: Mapped[str] = mapped_column(String(12))  # collector | household | partner
    recipient: Mapped[str] = mapped_column(String(40))  # phone number or partner code
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="delivered")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(120), default="")
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    wa_message_id: Mapped[str] = mapped_column(String(128), default="", index=True)
    kind: Mapped[str] = mapped_column(String(24), default="")


class Alert(Base):
    __tablename__ = "alert"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # denied | late | low_rating | no_ack | otp | stalled | far
    request_id: Mapped[int | None] = mapped_column(ForeignKey("pickup_request.id"), nullable=True)
    partner_id: Mapped[int | None] = mapped_column(ForeignKey("partner.id"), nullable=True)
    message: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    __table_args__ = (UniqueConstraint("kind", "request_id", name="uq_alert_kind_request"),)


class Event(Base):
    """Audit trail and request timeline."""
    __tablename__ = "event"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("pickup_request.id"), nullable=True, index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    actor: Mapped[str] = mapped_column(String(80))
    text: Mapped[str] = mapped_column(String(255))

# ---------------------------------------------------------------- questionnaires

class Festival(Base):
    __tablename__ = "festival"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)


class Question(Base):
    __tablename__ = "question"
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(String(255))
    options: Mapped[str] = mapped_column(Text)  # JSON list of answer choices
    trait: Mapped[str] = mapped_column(String(60), default="")  # persona trait this answer fills
    # Who the question suits, used when sets are built for each person.
    gender: Mapped[str] = mapped_column(String(24), default="Any")
    age_bands: Mapped[str] = mapped_column(String(80), default="Any")
    season: Mapped[str] = mapped_column(String(16), default="Any")
    festival_id: Mapped[int | None] = mapped_column(ForeignKey("festival.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    section: Mapped[str] = mapped_column(String(40), default="General")  # theme, e.g. Clothes, Festivals
    # {"Hindi": {"text": "...", "options": [...]}, ...}; answers are always stored in English.
    translations: Mapped[str] = mapped_column(Text, default="{}")
    festival = relationship("Festival", lazy="joined")


class QuestionSet(Base):
    __tablename__ = "question_set"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    gender: Mapped[str] = mapped_column(String(24), default="Any")
    age_bands: Mapped[str] = mapped_column(String(80), default="Any")  # comma list or Any
    season: Mapped[str] = mapped_column(String(16), default="Any")
    festival_id: Mapped[int | None] = mapped_column(ForeignKey("festival.id"), nullable=True)
    # Only for households who gave this answer to this question earlier.
    needs_question_id: Mapped[int | None] = mapped_column(ForeignKey("question.id"), nullable=True)
    needs_answer: Mapped[str] = mapped_column(String(120), default="")
    gap_days: Mapped[int] = mapped_column(Integer, default=14)
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft | active
    # fixed: built by the team for everyone who matches; personal: built for one household from its persona
    kind: Mapped[str] = mapped_column(String(12), default="fixed")  # fixed | personal | campaign
    household_id: Mapped[int | None] = mapped_column(ForeignKey("household.id"), nullable=True)
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaign.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    festival = relationship("Festival", lazy="joined")
    questions = relationship("SetQuestion", lazy="selectin", order_by="SetQuestion.position", cascade="all, delete-orphan")


class SetQuestion(Base):
    __tablename__ = "set_question"
    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("question_set.id"))
    question_id: Mapped[int] = mapped_column(ForeignKey("question.id"))
    position: Mapped[int] = mapped_column(Integer)
    why: Mapped[str] = mapped_column(String(120), default="")  # why a campaign chose this question for this person
    question = relationship("Question", lazy="joined")


class Campaign(Base):
    """A named campaign for a season and a festival or event. Each household gets its own question set."""
    __tablename__ = "campaign"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    season: Mapped[str] = mapped_column(String(16), default="Any")
    festival_id: Mapped[int | None] = mapped_column(ForeignKey("festival.id"), nullable=True)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    max_questions: Mapped[int] = mapped_column(Integer, default=4)
    gap_days: Mapped[int] = mapped_column(Integer, default=14)
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft | planned | launched
    created_by: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)
    launched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    festival = relationship("Festival", lazy="joined")


class Send(Base):
    """One question set sent to one household."""
    __tablename__ = "questionnaire_send"
    id: Mapped[int] = mapped_column(primary_key=True)
    set_id: Mapped[int] = mapped_column(ForeignKey("question_set.id"))
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued | asking | completed
    position: Mapped[int] = mapped_column(Integer, default=0)
    question_set = relationship("QuestionSet", lazy="joined")
    household = relationship("Household", lazy="joined")


class Answer(Base):
    __tablename__ = "answer"
    id: Mapped[int] = mapped_column(primary_key=True)
    send_id: Mapped[int] = mapped_column(ForeignKey("questionnaire_send.id"))
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("question.id"))
    answer: Mapped[str] = mapped_column(String(120))
    answered_at: Mapped[datetime] = mapped_column(DateTime)
    question = relationship("Question", lazy="joined")


class PersonaTrait(Base):
    __tablename__ = "persona_trait"
    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    trait: Mapped[str] = mapped_column(String(60))
    value: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(60))
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    __table_args__ = (UniqueConstraint("household_id", "trait", name="uq_trait"),)


class Query(Base):
    """A question a household asked on WhatsApp, answered by the central team in the MIS."""
    __tablename__ = "query"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    household_id: Mapped[int] = mapped_column(ForeignKey("household.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    topic: Mapped[str] = mapped_column(String(40), default="General")
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open | answered | closed
    created_at: Mapped[datetime] = mapped_column(DateTime)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    household = relationship("Household", lazy="joined")
    replies = relationship("QueryReply", lazy="selectin", order_by="QueryReply.id", cascade="all, delete-orphan")


class QueryReply(Base):
    __tablename__ = "query_reply"
    id: Mapped[int] = mapped_column(primary_key=True)
    query_id: Mapped[int] = mapped_column(ForeignKey("query.id"), index=True)
    author: Mapped[str] = mapped_column(String(80))  # team member's name, or the household
    from_household: Mapped[bool] = mapped_column(Boolean, default=False)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Document(Base):
    """A file in the admin document library. Only published, undeleted documents go to the AI step later."""
    __tablename__ = "document"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft | published
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    stored_name: Mapped[str] = mapped_column(String(80))
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # soft delete
    versions = relationship("DocumentVersion", lazy="selectin", order_by="DocumentVersion.version.desc()",
                            cascade="all, delete-orphan")


class DocumentVersion(Base):
    __tablename__ = "document_version"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(120))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    stored_name: Mapped[str] = mapped_column(String(80))
    uploaded_by: Mapped[str] = mapped_column(String(80))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)


class DocumentEvent(Base):
    __tablename__ = "document_event"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(160))


class HelpArticle(Base):
    __tablename__ = "help_article"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    points: Mapped[str] = mapped_column(Text)  # JSON list


# ---------------------------------------------------------------- collector trips

class Trip(Base):
    """One journey by a collector to a household: from "Start journey" to arriving and collecting.
    Location is recorded only while a trip is open."""
    __tablename__ = "trip"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("pickup_request.id"), index=True)
    collector_id: Mapped[int] = mapped_column(ForeignKey("collector.id"), index=True)
    mode: Mapped[str] = mapped_column(String(12), default="scooter")  # scooter | foot
    started_at: Mapped[datetime] = mapped_column(DateTime)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # collected, declined or reassigned
    start_lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    start_lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    planned_m: Mapped[int | None] = mapped_column(Integer, nullable=True)  # road distance of the planned route
    planned_s: Mapped[int | None] = mapped_column(Integer, nullable=True)  # its expected time
    travelled_m: Mapped[int] = mapped_column(Integer, default=0)  # from the location points
    last_lat: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    last_lng: Mapped[float | None] = mapped_column(Float(53), nullable=True)
    last_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    collector = relationship("Collector", lazy="joined")


class TripPoint(Base):
    __tablename__ = "trip_point"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trip.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime)
    lat: Mapped[float] = mapped_column(Float(53))
    lng: Mapped[float] = mapped_column(Float(53))
    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)  # metres

# ---------------------------------------------------------------- roles, settings, activity log

class RolePermission(Base):
    """What a web role may do in each MIS module: none | view | edit. The super admin can do everything."""
    __tablename__ = "role_permission"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(16))
    module: Mapped[str] = mapped_column(String(24))
    level: Mapped[str] = mapped_column(String(8), default="none")
    __table_args__ = (UniqueConstraint("role", "module", name="uq_role_module"),)


class Setting(Base):
    __tablename__ = "app_setting"
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(255))


class Activity(Base):
    """The activity log, for the super admin: who did what, when, from which app and IP address.
    Rows are only ever added. Passwords and OTPs are never written here."""
    __tablename__ = "activity"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id"), nullable=True, index=True)
    username: Mapped[str] = mapped_column(String(40), default="")
    name: Mapped[str] = mapped_column(String(80), default="")
    role: Mapped[str] = mapped_column(String(16), default="")  # a user role, or household | system | unknown
    app: Mapped[str] = mapped_column(String(16), default="")  # Web MIS | Mobile app | WhatsApp | Platform
    ip: Mapped[str] = mapped_column(String(45), default="")
    agent: Mapped[str] = mapped_column(String(160), default="")  # device and browser
    kind: Mapped[str] = mapped_column(String(24), index=True)
    detail: Mapped[str] = mapped_column(String(500), default="")
    request_id: Mapped[int | None] = mapped_column(ForeignKey("pickup_request.id"), nullable=True, index=True)
