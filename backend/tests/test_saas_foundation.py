"""Smoke tests for the additive SaaS account foundation schema."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base
from app.models.entities import (
    Organisation,
    OrganisationMembership,
    OrganisationSubscription,
    PaymentTransaction,
    User,
)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def _user(db):
    user = User(
        email="owner@example.test",
        hashed_password="not-a-real-password-hash",
        full_name="Test Owner",
        role="admin",
    )
    db.add(user)
    db.flush()
    return user


def test_organisation_and_membership_are_persisted(db):
    user = _user(db)
    org = Organisation(name="GREENVITA Pilot", slug="greenvita-pilot")
    db.add(org)
    db.flush()
    membership = OrganisationMembership(
        organisation_id=org.id, user_id=user.id, role="owner"
    )
    db.add(membership)
    db.commit()

    assert membership.organisation.slug == "greenvita-pilot"
    assert membership.user.email == "owner@example.test"


def test_membership_prevents_duplicate_user_in_same_org(db):
    user = _user(db)
    org = Organisation(name="GREENVITA Pilot", slug="greenvita-pilot")
    db.add(org)
    db.flush()
    db.add(OrganisationMembership(organisation_id=org.id, user_id=user.id, role="owner"))
    db.commit()
    db.add(OrganisationMembership(organisation_id=org.id, user_id=user.id, role="manager"))

    with pytest.raises(IntegrityError):
        db.commit()


def test_subscription_and_payment_records_use_kes_and_status_constraints(db):
    org = Organisation(name="GREENVITA Pilot", slug="greenvita-pilot")
    db.add(org)
    db.flush()
    subscription = OrganisationSubscription(
        organisation_id=org.id, plan_code="free", status="trial",
        billing_cycle="monthly", amount_kes=0,
    )
    db.add(subscription)
    db.flush()
    payment = PaymentTransaction(
        organisation_id=org.id, subscription_id=subscription.id,
        provider="mpesa", provider_reference="test-ref-001",
        amount_kes=100, status="pending",
    )
    db.add(payment)
    db.commit()

    assert payment.amount_kes == 100
    assert subscription.plan_code == "free"
