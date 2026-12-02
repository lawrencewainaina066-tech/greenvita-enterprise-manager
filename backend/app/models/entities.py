from datetime import datetime
from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="operator", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BiomassHarvest(Base):
    __tablename__ = "biomass_harvests"
    __table_args__ = (
        CheckConstraint("fresh_kg > 0", name="ck_harvest_fresh_positive"),
        CheckConstraint("dry_kg > 0 AND dry_kg <= fresh_kg", name="ck_harvest_dry_valid"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    species: Mapped[str] = mapped_column(String(120), nullable=False)
    plot_code: Mapped[str] = mapped_column(String(80), default="DEMO-01", nullable=False)
    fresh_kg: Mapped[float] = mapped_column(Float, nullable=False)
    dry_kg: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    harvested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="ck_inventory_quantity_nonnegative"),
        CheckConstraint("reorder_level >= 0", name="ck_inventory_reorder_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="raw_material", nullable=False)
    quantity: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), default="kg", nullable=False)
    reorder_level: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    movements: Mapped[list["InventoryMovement"]] = relationship(
        back_populates="item", order_by="InventoryMovement.created_at.desc()"
    )


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    inventory_item_id: Mapped[int] = mapped_column(ForeignKey("inventory_items.id"), index=True, nullable=False)
    movement_type: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity_delta: Mapped[float] = mapped_column(Float, nullable=False)
    balance_after: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    reference: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    item: Mapped["InventoryItem"] = relationship(back_populates="movements")


class ProductionBatch(Base):
    __tablename__ = "production_batches"
    __table_args__ = (CheckConstraint("target_quantity > 0", name="ck_batch_target_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    product_code: Mapped[str] = mapped_column(String(80), nullable=False)
    product_name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), default="L", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="planned", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    status_events: Mapped[list["BatchStatusEvent"]] = relationship(
        back_populates="batch", order_by="BatchStatusEvent.created_at.desc()"
    )


class BatchStatusEvent(Base):
    __tablename__ = "batch_status_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("production_batches.id"), index=True, nullable=False)
    previous_status: Mapped[str] = mapped_column(String(40), nullable=False)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    batch: Mapped["ProductionBatch"] = relationship(back_populates="status_events")


class LabResult(Base):
    __tablename__ = "lab_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    batch_code: Mapped[str] = mapped_column(ForeignKey("production_batches.batch_code"), index=True, nullable=False)
    parameter: Mapped[str] = mapped_column(String(120), nullable=False)
    result_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    method: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    laboratory: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class AuditLog(Base):
    """Append-only record of security-sensitive and operational actions."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class CropTrial(Base):
    __tablename__ = "crop_trials"
    __table_args__ = (CheckConstraint("duration_days > 0", name="ck_trial_duration_positive"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trial_code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    crop: Mapped[str] = mapped_column(String(100), nullable=False)
    variety: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    treatment: Mapped[str] = mapped_column(String(240), nullable=False)
    control_description: Mapped[str] = mapped_column(String(240), nullable=False)
    replication_count: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="planned", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class TrialObservation(Base):
    __tablename__ = "trial_observations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trial_id: Mapped[int] = mapped_column(ForeignKey("crop_trials.id"), index=True, nullable=False)
    observation_date: Mapped[str] = mapped_column(String(10), nullable=False)
    plot_code: Mapped[str] = mapped_column(String(80), nullable=False)
    measurement: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    phone: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    customer_type: Mapped[str] = mapped_column(String(50), default="retail", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SalesOrder(Base):
    __tablename__ = "sales_orders"
    __table_args__ = (CheckConstraint("quantity > 0 AND unit_price >= 0", name="ck_sales_order_amounts"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_number: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True, nullable=False)
    product_code: Mapped[str] = mapped_column(String(80), nullable=False)
    product_name: Mapped[str] = mapped_column(String(160), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    order_date: Mapped[str] = mapped_column(String(10), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class FinanceEntry(Base):
    __tablename__ = "finance_entries"
    __table_args__ = (CheckConstraint("amount > 0", name="ck_finance_amount_positive"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entry_type: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    entry_date: Mapped[str] = mapped_column(String(10), nullable=False)
    reference: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Organisation(Base):
    """Tenant account. Operational records are not tenant-enabled until scoped migration is complete."""

    __tablename__ = "organisations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    business_type: Mapped[str] = mapped_column(String(80), default="organic_inputs", nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="KE", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="KES", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrganisationMembership(Base):
    """A user's role within one organisation; distinct from legacy global User.role."""

    __tablename__ = "organisation_memberships"
    __table_args__ = (
        UniqueConstraint("organisation_id", "user_id", name="uq_org_membership_user"),
        CheckConstraint(
            "role IN ('owner', 'admin', 'manager', 'production_operator', 'researcher', 'sales_operator', 'viewer')",
            name="ck_org_membership_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(40), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    organisation: Mapped["Organisation"] = relationship()
    user: Mapped["User"] = relationship()


class OrganisationSubscription(Base):
    """Subscription state only; provider credentials and payment secrets are never stored here."""

    __tablename__ = "organisation_subscriptions"
    __table_args__ = (
        CheckConstraint("status IN ('trial', 'active', 'past_due', 'cancelled', 'expired')",
                        name="ck_org_subscription_status"),
        CheckConstraint("billing_cycle IN ('monthly', 'annual')",
                        name="ck_org_subscription_cycle"),
        CheckConstraint("amount_kes >= 0", name="ck_org_subscription_amount_nonnegative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    plan_code: Mapped[str] = mapped_column(String(40), default="free", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="trial", nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(20), default="monthly", nullable=False)
    amount_kes: Mapped[float] = mapped_column(Float, default=0, nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    renews_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    organisation: Mapped["Organisation"] = relationship()


class PaymentTransaction(Base):
    """Auditable payment-provider event; sensitive Daraja credentials are configuration-only."""

    __tablename__ = "payment_transactions"
    __table_args__ = (
        UniqueConstraint("provider", "provider_reference", name="uq_payment_provider_reference"),
        CheckConstraint("amount_kes > 0", name="ck_payment_amount_positive"),
        CheckConstraint("status IN ('initiated', 'pending', 'succeeded', 'failed', 'reversed')",
                        name="ck_payment_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    subscription_id: Mapped[int | None] = mapped_column(
        ForeignKey("organisation_subscriptions.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(30), default="mpesa", nullable=False)
    provider_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    checkout_request_id: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    amount_kes: Mapped[float] = mapped_column(Float, nullable=False)
    phone_number: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="initiated", nullable=False)
    result_code: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    result_description: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
