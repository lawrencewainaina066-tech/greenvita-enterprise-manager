import secrets
import re
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session
from jose import JWTError

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models.entities import AuditLog, Organisation, OrganisationMembership, OrganisationSubscription, User

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/token")


class OperatorCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=128)


class OrganisationRegistration(BaseModel):
    organisation_name: str = Field(min_length=2, max_length=180)
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=128)
    business_type: str = Field(default="organic_inputs", min_length=2, max_length=80)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise credentials_error
        user = db.get(User, int(user_id))
    except (JWTError, ValueError, TypeError):
        raise credentials_error
    if not user or not user.is_active:
        raise credentials_error
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user



def _organisation_slug(name: str, db: Session) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80] or "organisation"
    slug = base
    suffix = 2
    while db.scalar(select(Organisation.id).where(Organisation.slug == slug)) is not None:
        tail = f"-{suffix}"
        slug = f"{base[:100-len(tail)]}{tail}"
        suffix += 1
    return slug


@router.post("/auth/organisations/register", status_code=201)
def register_organisation(payload: OrganisationRegistration, db: Session = Depends(get_db)):
    """Create an account, organisation, owner membership and free subscription atomically."""
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="A valid email address is required")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=email, full_name=payload.full_name.strip(),
                hashed_password=hash_password(payload.password), role="operator", is_active=True)
    organisation = Organisation(name=payload.organisation_name.strip(),
        slug=_organisation_slug(payload.organisation_name, db),
        business_type=payload.business_type.strip().lower(), country_code="KE", currency="KES")
    try:
        db.add_all([user, organisation])
        db.flush()
        db.add(OrganisationMembership(organisation_id=organisation.id, user_id=user.id,
                                      role="owner", is_active=True))
        db.add(OrganisationSubscription(organisation_id=organisation.id, plan_code="free",
                                        status="active", billing_cycle="monthly", amount_kes=0))
        db.add(AuditLog(actor_user_id=user.id, action="organisation_registered",
                        entity_type="organisation", entity_id=str(organisation.id),
                        details="New organisation registered on the free plan"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    db.refresh(organisation)
    return {"user": {"id": user.id, "email": user.email, "full_name": user.full_name},
            "organisation": {"id": organisation.id, "name": organisation.name,
                             "slug": organisation.slug, "business_type": organisation.business_type,
                             "country_code": organisation.country_code, "currency": organisation.currency},
            "membership": {"role": "owner"},
            "subscription": {"plan_code": "free", "status": "active", "amount_kes": 0}}


@router.get("/auth/organisations")
def list_my_organisations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(OrganisationMembership).where(
        OrganisationMembership.user_id == user.id,
        OrganisationMembership.is_active.is_(True)).order_by(OrganisationMembership.created_at.asc())).all()
    return [{"id": row.organisation.id, "name": row.organisation.name,
             "slug": row.organisation.slug, "role": row.role,
             "is_active": row.organisation.is_active}
            for row in rows if row.organisation and row.organisation.is_active]


@router.post("/auth/bootstrap", status_code=201)
def bootstrap_first_admin(
    payload: OAuth2PasswordRequestForm = Depends(),
    x_bootstrap_token: str = Header(default=""),
    db: Session = Depends(get_db),
):
    configured_token = settings.bootstrap_admin_token
    if not configured_token:
        raise HTTPException(status_code=403, detail="Administrator bootstrap is not enabled")
    if not secrets.compare_digest(x_bootstrap_token, configured_token):
        raise HTTPException(status_code=403, detail="Invalid administrator bootstrap token")
    if db.scalar(select(User.id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="An account already exists; bootstrap is permanently closed")
    if payload.username.lower().strip() != settings.bootstrap_admin_email.lower():
        raise HTTPException(status_code=403, detail="Bootstrap email does not match the configured administrator")
    if len(payload.password) < 12:
        raise HTTPException(status_code=400, detail="Password must be at least 12 characters long")
    user = User(
        email=settings.bootstrap_admin_email.lower(),
        full_name=settings.bootstrap_admin_name,
        hashed_password=hash_password(payload.password),
        role="admin",
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(AuditLog(
        actor_user_id=user.id, action="admin_bootstrapped",
        entity_type="user", entity_id=str(user.id),
        details="Initial administrator account created",
    ))
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@router.get("/auth/setup-status")
def setup_status(db: Session = Depends(get_db)):
    account_exists = db.scalar(select(User.id).limit(1)) is not None
    bootstrap_enabled = bool(settings.bootstrap_admin_token)
    return {
        "account_exists": account_exists,
        "bootstrap_enabled": bootstrap_enabled,
        "setup_required": not account_exists and bootstrap_enabled,
    }


@router.post("/auth/token")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower().strip()))
    if not user or not user.is_active or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_access_token(str(user.id), user.role),
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


@router.get("/auth/me")
def who_am_i(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@router.get("/auth/users")
def list_users(
    admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    users = db.scalars(select(User).order_by(User.created_at.asc(), User.id.asc())).all()
    return [
        {"id": user.id, "email": user.email, "full_name": user.full_name,
         "role": user.role, "is_active": user.is_active, "created_at": user.created_at}
        for user in users
    ]


@router.post("/auth/users", status_code=201)
def create_operator(
    payload: OperatorCreate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=422, detail="A valid email address is required")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        email=email, full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role="operator", is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(AuditLog(
        actor_user_id=admin.id, action="operator_created",
        entity_type="user", entity_id=str(user.id),
        details=f"Created operator account for {email}",
    ))
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email, "full_name": user.full_name,
            "role": user.role, "is_active": user.is_active}


@router.patch("/auth/users/{user_id}/deactivate")
def deactivate_operator(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=409, detail="You cannot deactivate your own administrator account")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Administrator accounts cannot be deactivated here")
    if user.is_active:
        user.is_active = False
        db.add(AuditLog(
            actor_user_id=admin.id, action="operator_deactivated",
            entity_type="user", entity_id=str(user.id),
            details=f"Deactivated operator account for {user.email}",
        ))
        db.commit()
    return {"id": user.id, "email": user.email, "role": user.role, "is_active": user.is_active}


@router.get("/auth/audit-logs")
def list_audit_logs(
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(200)
    ).all()
    return [
        {"id": row.id, "actor_user_id": row.actor_user_id, "action": row.action,
         "entity_type": row.entity_type, "entity_id": row.entity_id,
         "details": row.details, "created_at": row.created_at}
        for row in rows
    ]


# Organisation membership administration. These endpoints manage account access only;
# operational records remain unavailable to tenant users until tenant scoping is complete.
ORG_ROLES = {
    "owner", "admin", "manager", "production_operator",
    "researcher", "sales_operator", "viewer",
}


class OrganisationMemberCreate(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    role: str = Field(default="viewer", min_length=3, max_length=40)


class OrganisationMemberUpdate(BaseModel):
    role: str | None = Field(default=None, min_length=3, max_length=40)
    is_active: bool | None = None


def _require_org_manager(organisation_id: int, user: User, db: Session) -> OrganisationMembership:
    organisation = db.get(Organisation, organisation_id)
    if not organisation or not organisation.is_active:
        raise HTTPException(status_code=404, detail="Organisation not found")
    membership = db.scalar(select(OrganisationMembership).where(
        OrganisationMembership.organisation_id == organisation_id,
        OrganisationMembership.user_id == user.id,
        OrganisationMembership.is_active.is_(True),
    ))
    if not membership or membership.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Active organisation owner or admin access required")
    return membership


def _audit_membership_change(db: Session, actor_id: int, action: str,
                             membership: OrganisationMembership, details: str) -> None:
    db.add(AuditLog(
        actor_user_id=actor_id, action=action,
        entity_type="organisation_membership", entity_id=str(membership.id),
        details=details,
    ))


@router.get("/auth/organisations/{organisation_id}/members")
def list_organisation_members(
    organisation_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _require_org_manager(organisation_id, user, db)
    rows = db.scalars(select(OrganisationMembership).where(
        OrganisationMembership.organisation_id == organisation_id
    ).order_by(OrganisationMembership.created_at.asc(), OrganisationMembership.id.asc())).all()
    return [{
        "membership_id": row.id, "user_id": row.user_id,
        "email": row.user.email, "full_name": row.user.full_name,
        "role": row.role, "is_active": row.is_active, "joined_at": row.created_at,
    } for row in rows]


@router.post("/auth/organisations/{organisation_id}/members", status_code=201)
def add_organisation_member(
    organisation_id: int,
    payload: OrganisationMemberCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    actor = _require_org_manager(organisation_id, user, db)
    email = payload.email.strip().lower()
    role = payload.role.strip().lower()
    if not re.fullmatch(r"[^\\s@]+@[^\\s@]+\\.[^\\s@]+", email):
        raise HTTPException(status_code=422, detail="A valid email address is required")
    if role not in ORG_ROLES:
        raise HTTPException(status_code=422, detail="Invalid organisation role")
    if role == "owner" and actor.role != "owner":
        raise HTTPException(status_code=403, detail="Only an owner can assign the owner role")
    target = db.scalar(select(User).where(User.email == email))
    if not target or not target.is_active:
        raise HTTPException(status_code=404, detail="Active user account not found")
    existing = db.scalar(select(OrganisationMembership).where(
        OrganisationMembership.organisation_id == organisation_id,
        OrganisationMembership.user_id == target.id,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="This user already has an organisation membership")
    membership = OrganisationMembership(
        organisation_id=organisation_id, user_id=target.id, role=role, is_active=True,
    )
    try:
        db.add(membership)
        db.flush()
        _audit_membership_change(db, user.id, "organisation_member_added", membership,
                                 f"Added {email} with role {role} to organisation {organisation_id}")
        db.commit()
        db.refresh(membership)
    except Exception:
        db.rollback()
        raise
    return {
        "membership_id": membership.id, "user_id": target.id,
        "email": target.email, "full_name": target.full_name,
        "role": membership.role, "is_active": membership.is_active,
    }


@router.patch("/auth/organisations/{organisation_id}/members/{membership_id}")
def update_organisation_member(
    organisation_id: int,
    membership_id: int,
    payload: OrganisationMemberUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    actor = _require_org_manager(organisation_id, user, db)
    if payload.role is None and payload.is_active is None:
        raise HTTPException(status_code=422, detail="Provide a role or is_active value")

    # Lock the organisation row so concurrent owner changes serialize on databases
    # that support row-level locks (including PostgreSQL).
    organisation = db.scalar(select(Organisation).where(
        Organisation.id == organisation_id
    ).with_for_update())
    if not organisation or not organisation.is_active:
        raise HTTPException(status_code=404, detail="Organisation not found")

    member = db.scalar(select(OrganisationMembership).where(
        OrganisationMembership.id == membership_id,
        OrganisationMembership.organisation_id == organisation_id,
    ).with_for_update())
    if not member:
        raise HTTPException(status_code=404, detail="Organisation member not found")
    if actor.role != "owner" and member.role == "owner":
        raise HTTPException(status_code=403, detail="Admins cannot modify an owner membership")

    new_role = payload.role.strip().lower() if payload.role is not None else member.role
    new_active = payload.is_active if payload.is_active is not None else member.is_active
    if new_role not in ORG_ROLES:
        raise HTTPException(status_code=422, detail="Invalid organisation role")
    if new_role == "owner" and actor.role != "owner":
        raise HTTPException(status_code=403, detail="Only an owner can assign the owner role")

    removes_active_owner = member.role == "owner" and member.is_active and (
        new_role != "owner" or not new_active
    )
    if removes_active_owner:
        owners = db.scalar(select(OrganisationMembership.id).where(
            OrganisationMembership.organisation_id == organisation_id,
            OrganisationMembership.role == "owner",
            OrganisationMembership.is_active.is_(True),
        ).limit(2))
        owner_ids = db.scalars(select(OrganisationMembership.id).where(
            OrganisationMembership.organisation_id == organisation_id,
            OrganisationMembership.role == "owner",
            OrganisationMembership.is_active.is_(True),
        ).with_for_update()).all()
        if len(owner_ids) <= 1:
            raise HTTPException(status_code=409, detail="The organisation must retain at least one active owner")

    old_role, old_active = member.role, member.is_active
    member.role, member.is_active = new_role, new_active
    _audit_membership_change(
        db, user.id, "organisation_member_updated", member,
        f"Organisation {organisation_id}: role {old_role} -> {new_role}; active {old_active} -> {new_active}",
    )
    try:
        db.commit()
        db.refresh(member)
    except Exception:
        db.rollback()
        raise
    return {
        "membership_id": member.id, "user_id": member.user_id,
        "role": member.role, "is_active": member.is_active,
    }
