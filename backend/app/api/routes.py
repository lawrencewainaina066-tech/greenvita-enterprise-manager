from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.models.entities import (
    BatchStatusEvent, BiomassHarvest, InventoryItem, InventoryMovement,
    ProductionBatch, LabResult,
)
from app.schemas.core import (
    AIQuestion, BatchCreate, BatchStatusUpdate, FormulationCalculate,
    HarvestCreate, InventoryCreate, InventoryMovementCreate, LabResultCreate,
)
from app.services.ai import answer_question

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok", "service": "greenvita-api", "database": "connected"}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    harvests = db.scalar(select(func.count()).select_from(BiomassHarvest)) or 0
    fresh = db.scalar(select(func.coalesce(func.sum(BiomassHarvest.fresh_kg), 0))) or 0
    inventory = db.scalar(select(func.count()).select_from(InventoryItem)) or 0
    low_stock = db.scalar(
        select(func.count()).select_from(InventoryItem).where(
            InventoryItem.quantity <= InventoryItem.reorder_level
        )
    ) or 0
    batches = db.scalar(select(func.count()).select_from(ProductionBatch)) or 0
    pending = db.scalar(
        select(func.count()).select_from(ProductionBatch).where(
            ProductionBatch.status.in_(["planned", "in_production", "awaiting_qc"])
        )
    ) or 0
    return {
        "harvest_records": harvests,
        "fresh_biomass_kg": round(float(fresh), 2),
        "inventory_items": inventory,
        "low_stock_items": low_stock,
        "production_batches": batches,
        "batches_in_progress": pending,
        "currency": "KES",
    }


@router.get("/biomass/harvests")
def list_harvests(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(BiomassHarvest).order_by(BiomassHarvest.harvested_at.desc()).limit(100)
    ).all()
    return [
        {
            "id": r.id, "species": r.species, "plot_code": r.plot_code,
            "fresh_kg": r.fresh_kg, "dry_kg": r.dry_kg,
            "dm_percent": round(r.dry_kg / r.fresh_kg * 100, 2),
            "notes": r.notes, "harvested_at": r.harvested_at,
        }
        for r in rows
    ]


@router.post("/biomass/harvests", status_code=201)
def create_harvest(payload: HarvestCreate, db: Session = Depends(get_db)):
    row = BiomassHarvest(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {
        "id": row.id, "species": row.species, "plot_code": row.plot_code,
        "fresh_kg": row.fresh_kg, "dry_kg": row.dry_kg,
        "dm_percent": round(row.dry_kg / row.fresh_kg * 100, 2),
    }


@router.get("/inventory")
def list_inventory(db: Session = Depends(get_db)):
    rows = db.scalars(select(InventoryItem).order_by(InventoryItem.name)).all()
    return [
        {
            "id": r.id, "name": r.name, "category": r.category,
            "quantity": r.quantity, "unit": r.unit,
            "reorder_level": r.reorder_level,
            "low_stock": r.quantity <= r.reorder_level,
        }
        for r in rows
    ]


@router.post("/inventory", status_code=201)
def create_inventory(payload: InventoryCreate, db: Session = Depends(get_db)):
    existing = db.scalar(select(InventoryItem).where(InventoryItem.name == payload.name))
    if existing:
        raise HTTPException(status_code=409, detail="An inventory item with this name already exists")
    row = InventoryItem(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        if row.quantity > 0:
            db.add(InventoryMovement(
                inventory_item_id=row.id,
                movement_type="receipt",
                quantity_delta=row.quantity,
                balance_after=row.quantity,
                reason="Opening balance",
                reference="OPENING",
            ))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Inventory item already exists or violates a data constraint") from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "name": row.name, "quantity": row.quantity, "unit": row.unit}


@router.get("/inventory/{item_id}/movements")
def list_inventory_movements(item_id: int, db: Session = Depends(get_db)):
    item = db.get(InventoryItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")
    rows = db.scalars(
        select(InventoryMovement)
        .where(InventoryMovement.inventory_item_id == item_id)
        .order_by(InventoryMovement.created_at.desc())
        .limit(200)
    ).all()
    return [
        {
            "id": r.id, "movement_type": r.movement_type,
            "quantity_delta": r.quantity_delta, "balance_after": r.balance_after,
            "reason": r.reason, "reference": r.reference, "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/inventory/{item_id}/movements", status_code=201)
def create_inventory_movement(
    item_id: int, payload: InventoryMovementCreate, db: Session = Depends(get_db)
):
    item = db.scalar(
        select(InventoryItem).where(InventoryItem.id == item_id).with_for_update()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    old_balance = float(item.quantity)
    if payload.movement_type == "receipt":
        new_balance = old_balance + payload.quantity
    elif payload.movement_type == "issue":
        if payload.quantity > old_balance:
            raise HTTPException(status_code=409, detail="Insufficient stock for this issue")
        new_balance = old_balance - payload.quantity
    else:
        new_balance = payload.quantity

    delta = new_balance - old_balance
    item.quantity = new_balance
    movement = InventoryMovement(
        inventory_item_id=item.id,
        movement_type=payload.movement_type,
        quantity_delta=delta,
        balance_after=new_balance,
        reason=payload.reason,
        reference=payload.reference,
    )
    db.add(movement)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(movement)
    return {
        "id": movement.id, "item_id": item.id, "movement_type": movement.movement_type,
        "quantity_delta": movement.quantity_delta, "balance_after": movement.balance_after,
        "unit": item.unit,
    }


@router.get("/batches")
def list_batches(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ProductionBatch).order_by(ProductionBatch.created_at.desc()).limit(100)
    ).all()
    return [
        {
            "id": r.id, "batch_code": r.batch_code, "product_code": r.product_code,
            "product_name": r.product_name, "target_quantity": r.target_quantity,
            "unit": r.unit, "status": r.status,
        }
        for r in rows
    ]


@router.post("/batches", status_code=201)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    existing = db.scalar(
        select(ProductionBatch).where(ProductionBatch.batch_code == payload.batch_code)
    )
    if existing:
        raise HTTPException(status_code=409, detail="Batch code already exists")
    row = ProductionBatch(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(BatchStatusEvent(
            batch_id=row.id, previous_status="none",
            new_status="planned", reason="Batch created",
        ))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Batch code already exists or violates a data constraint") from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "batch_code": row.batch_code, "status": row.status}


@router.patch("/batches/{batch_code}/status")
def update_batch_status(
    batch_code: str, payload: BatchStatusUpdate, db: Session = Depends(get_db)
):
    batch = db.scalar(
        select(ProductionBatch)
        .where(ProductionBatch.batch_code == batch_code)
        .with_for_update()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found")

    allowed = {
        "planned": {"in_production"},
        "in_production": {"awaiting_qc"},
        "awaiting_qc": {"released", "rejected", "in_production"},
        "rejected": {"in_production"},
        "released": set(),
    }
    if payload.status not in allowed.get(batch.status, set()):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change batch status from {batch.status} to {payload.status}",
        )
    if payload.status == "released":
        result_count = db.scalar(
            select(func.count()).select_from(LabResult)
            .where(LabResult.batch_code == batch_code)
        ) or 0
        if result_count == 0:
            raise HTTPException(
                status_code=409,
                detail="At least one laboratory result must be recorded before release consideration",
            )

    previous = batch.status
    batch.status = payload.status
    db.add(BatchStatusEvent(
        batch_id=batch.id, previous_status=previous,
        new_status=payload.status, reason=payload.reason,
    ))
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"batch_code": batch_code, "previous_status": previous, "status": batch.status}


@router.get("/batches/{batch_code}/history")
def get_batch_history(batch_code: str, db: Session = Depends(get_db)):
    batch = db.scalar(select(ProductionBatch).where(ProductionBatch.batch_code == batch_code))
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found")
    rows = db.scalars(
        select(BatchStatusEvent).where(BatchStatusEvent.batch_id == batch.id)
        .order_by(BatchStatusEvent.created_at.asc())
    ).all()
    return [
        {
            "previous_status": r.previous_status, "new_status": r.new_status,
            "reason": r.reason, "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/quality/results", status_code=201)
def create_lab_result(payload: LabResultCreate, db: Session = Depends(get_db)):
    batch = db.scalar(
        select(ProductionBatch).where(ProductionBatch.batch_code == payload.batch_code)
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found")
    if batch.status in {"released", "rejected"}:
        raise HTTPException(status_code=409, detail="Cannot add results to a closed batch")
    row = LabResult(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {
        "id": row.id, "batch_code": row.batch_code, "parameter": row.parameter,
        "result_value": row.result_value, "unit": row.unit,
    }


@router.get("/quality/results/{batch_code}")
def get_lab_results(batch_code: str, db: Session = Depends(get_db)):
    batch = db.scalar(select(ProductionBatch).where(ProductionBatch.batch_code == batch_code))
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found")
    rows = db.scalars(
        select(LabResult).where(LabResult.batch_code == batch_code)
        .order_by(LabResult.created_at.desc())
    ).all()
    return [
        {
            "id": r.id, "parameter": r.parameter, "result_value": r.result_value,
            "unit": r.unit, "method": r.method, "laboratory": r.laboratory,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/formulations/calculate")
def calculate_formulation(payload: FormulationCalculate):
    scale = payload.target_volume_litres / 100
    total_dm = payload.dry_matter_per_100l_kg * scale
    shares = {"Tithonia": 0.60, "Calliandra": 0.25, "Tagasaste": 0.15}
    moisture = {
        "Tithonia": payload.tithonia_dm_percent,
        "Calliandra": payload.calliandra_dm_percent,
        "Tagasaste": payload.tagasaste_dm_percent,
    }
    ingredients = []
    for name, share in shares.items():
        dm_kg = total_dm * share
        fresh_kg = dm_kg / (moisture[name] / 100)
        ingredients.append({
            "material": name,
            "dry_matter_kg": round(dm_kg, 3),
            "dry_matter_percent": moisture[name],
            "fresh_weight_kg": round(fresh_kg, 3),
        })
    return {
        "formulation": "GV-001",
        "target_volume_litres": payload.target_volume_litres,
        "total_dry_matter_kg": round(total_dm, 3),
        "ingredients": ingredients,
        "status": "research_calculation",
        "warning": (
            "Experimental extraction calculation only. It does not establish "
            "nutrient grade, safety, efficacy, shelf life or regulatory approval."
        ),
    }


@router.post("/ai/ask")
async def ask_ai(payload: AIQuestion, db: Session = Depends(get_db)):
    """Answer a question using a limited, read-only snapshot of enterprise records."""
    harvest_count = db.scalar(select(func.count()).select_from(BiomassHarvest)) or 0
    fresh_total = db.scalar(
        select(func.coalesce(func.sum(BiomassHarvest.fresh_kg), 0))
    ) or 0
    dry_total = db.scalar(
        select(func.coalesce(func.sum(BiomassHarvest.dry_kg), 0))
    ) or 0

    inventory_rows = db.scalars(
        select(InventoryItem).order_by(InventoryItem.name).limit(50)
    ).all()
    batch_rows = db.scalars(
        select(ProductionBatch)
        .order_by(ProductionBatch.created_at.desc())
        .limit(20)
    ).all()

    context_lines = [
        "Enterprise snapshot (read-only; values reflect records currently in the database):",
        f"Harvest records: {harvest_count}",
        f"Total recorded fresh biomass: {float(fresh_total):.2f} kg",
        f"Total recorded dry biomass: {float(dry_total):.2f} kg",
        "Inventory (up to 50 items):",
    ]
    if inventory_rows:
        for item in inventory_rows:
            stock_flag = "LOW STOCK" if item.quantity <= item.reorder_level else "in stock"
            context_lines.append(
                f"- {item.name}: {item.quantity} {item.unit}; "
                f"reorder level {item.reorder_level} {item.unit}; {stock_flag}"
            )
    else:
        context_lines.append("- No inventory items recorded.")

    context_lines.append("Recent production batches (up to 20):")
    if batch_rows:
        for batch in batch_rows:
            context_lines.append(
                f"- {batch.batch_code}: {batch.product_name}; "
                f"target {batch.target_quantity} {batch.unit}; status {batch.status}"
            )
    else:
        context_lines.append("- No production batches recorded.")

    return await answer_question(
        payload.question,
        permitted_context="\\n".join(context_lines),
    )



# Presentation-scope enterprise modules. These routes remain development-only:
# app.main intentionally refuses ENVIRONMENT=production until authentication/RBAC
# and the associated security controls have been implemented.
from app.models.entities import Customer, SalesOrder, FinanceEntry, CropTrial, TrialObservation, OrganizationSetting
from app.schemas.core import (
    CustomerCreate, SalesOrderCreate, SalesOrderStatusUpdate,
    FinanceEntryCreate, CropTrialCreate, TrialObservationCreate,
    OrganizationSettingsUpdate,
)


@router.get("/sales/customers")
def list_customers(db: Session = Depends(get_db)):
    rows = db.scalars(select(Customer).order_by(Customer.name).limit(500)).all()
    return [{"id": x.id, "name": x.name, "phone": x.phone, "email": x.email, "location": x.location} for x in rows]


@router.post("/sales/customers", status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    row = Customer(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name, "phone": row.phone, "email": row.email, "location": row.location}


@router.get("/sales/orders")
def list_sales_orders(db: Session = Depends(get_db)):
    rows = db.scalars(select(SalesOrder).order_by(SalesOrder.created_at.desc()).limit(500)).all()
    return [{
        "id": x.id, "order_number": x.order_number, "customer_id": x.customer_id,
        "customer_name": x.customer.name, "product_code": x.product_code,
        "product_name": x.product_name, "quantity": x.quantity, "unit": x.unit,
        "unit_price": x.unit_price, "total_value": round(x.quantity * x.unit_price, 2),
        "status": x.status, "dispatch_reference": x.dispatch_reference,
        "created_at": x.created_at,
    } for x in rows]


@router.post("/sales/orders", status_code=201)
def create_sales_order(payload: SalesOrderCreate, db: Session = Depends(get_db)):
    if db.scalar(select(SalesOrder).where(SalesOrder.order_number == payload.order_number)):
        raise HTTPException(status_code=409, detail="Order number already exists")
    if not db.get(Customer, payload.customer_id):
        raise HTTPException(status_code=404, detail="Customer not found")
    row = SalesOrder(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Order number already exists or violates a data constraint") from exc
    db.refresh(row)
    return {"id": row.id, "order_number": row.order_number, "status": row.status, "total_value": round(row.quantity * row.unit_price, 2)}


@router.patch("/sales/orders/{order_number}/status")
def update_sales_order_status(order_number: str, payload: SalesOrderStatusUpdate, db: Session = Depends(get_db)):
    row = db.scalar(select(SalesOrder).where(SalesOrder.order_number == order_number).with_for_update())
    if not row:
        raise HTTPException(status_code=404, detail="Sales order not found")
    allowed = {"pending": {"confirmed", "cancelled"}, "confirmed": {"dispatched", "cancelled"}, "dispatched": set(), "cancelled": set()}
    if payload.status not in allowed.get(row.status, set()):
        raise HTTPException(status_code=409, detail=f"Cannot move order from {row.status} to {payload.status}")
    if payload.status == "dispatched" and not payload.dispatch_reference.strip():
        raise HTTPException(status_code=422, detail="A dispatch reference is required before dispatch")
    row.status = payload.status
    if payload.dispatch_reference:
        row.dispatch_reference = payload.dispatch_reference.strip()
    db.commit()
    return {"order_number": row.order_number, "status": row.status, "dispatch_reference": row.dispatch_reference}


@router.get("/finance/entries")
def list_finance_entries(db: Session = Depends(get_db)):
    rows = db.scalars(select(FinanceEntry).order_by(FinanceEntry.entry_date.desc()).limit(1000)).all()
    return [{"id": x.id, "entry_type": x.entry_type, "category": x.category, "description": x.description, "amount": x.amount, "reference": x.reference, "entry_date": x.entry_date} for x in rows]


@router.get("/finance/summary")
def finance_summary(db: Session = Depends(get_db)):
    income = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "income")) or 0
    expenses = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "expense")) or 0
    return {"income_kes": round(float(income), 2), "expenses_kes": round(float(expenses), 2), "net_kes": round(float(income) - float(expenses), 2), "currency": "KES", "note": "Based only on manually recorded finance entries; not bank-reconciled accounts."}


@router.post("/finance/entries", status_code=201)
def create_finance_entry(payload: FinanceEntryCreate, db: Session = Depends(get_db)):
    row = FinanceEntry(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "entry_type": row.entry_type, "category": row.category, "description": row.description, "amount": row.amount, "reference": row.reference}


@router.get("/research/trials")
def list_crop_trials(db: Session = Depends(get_db)):
    rows = db.scalars(select(CropTrial).order_by(CropTrial.created_at.desc()).limit(500)).all()
    return [{
        "id": x.id, "trial_code": x.trial_code, "title": x.title, "crop": x.crop,
        "variety": x.variety, "site": x.site, "treatment": x.treatment,
        "control": x.control, "hypothesis": x.hypothesis, "status": x.status,
        "start_date": x.start_date, "end_date": x.end_date,
    } for x in rows]


@router.post("/research/trials", status_code=201)
def create_crop_trial(payload: CropTrialCreate, db: Session = Depends(get_db)):
    if db.scalar(select(CropTrial).where(CropTrial.trial_code == payload.trial_code)):
        raise HTTPException(status_code=409, detail="Trial code already exists")
    row = CropTrial(**payload.model_dump())
    db.add(row)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Trial code already exists") from exc
    db.refresh(row)
    return {"id": row.id, "trial_code": row.trial_code, "status": row.status}


@router.get("/research/trials/{trial_id}/observations")
def list_trial_observations(trial_id: int, db: Session = Depends(get_db)):
    if not db.get(CropTrial, trial_id):
        raise HTTPException(status_code=404, detail="Crop trial not found")
    rows = db.scalars(select(TrialObservation).where(TrialObservation.trial_id == trial_id).order_by(TrialObservation.observed_on.desc())).all()
    return [{"id": x.id, "observed_on": x.observed_on, "plot_code": x.plot_code, "metric": x.metric, "value": x.value, "unit": x.unit, "notes": x.notes} for x in rows]


@router.post("/research/trials/{trial_id}/observations", status_code=201)
def create_trial_observation(trial_id: int, payload: TrialObservationCreate, db: Session = Depends(get_db)):
    if not db.get(CropTrial, trial_id):
        raise HTTPException(status_code=404, detail="Crop trial not found")
    row = TrialObservation(trial_id=trial_id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "trial_id": row.trial_id, "metric": row.metric, "value": row.value, "unit": row.unit}


@router.get("/reports/summary")
def reports_summary(db: Session = Depends(get_db)):
    harvest_count = db.scalar(select(func.count()).select_from(BiomassHarvest)) or 0
    fresh_kg = db.scalar(select(func.coalesce(func.sum(BiomassHarvest.fresh_kg), 0))) or 0
    dry_kg = db.scalar(select(func.coalesce(func.sum(BiomassHarvest.dry_kg), 0))) or 0
    inventory_count = db.scalar(select(func.count()).select_from(InventoryItem)) or 0
    low_stock = db.scalar(select(func.count()).select_from(InventoryItem).where(InventoryItem.quantity <= InventoryItem.reorder_level)) or 0
    batch_count = db.scalar(select(func.count()).select_from(ProductionBatch)) or 0
    sales_count = db.scalar(select(func.count()).select_from(SalesOrder)) or 0
    sales_value = db.scalar(select(func.coalesce(func.sum(SalesOrder.quantity * SalesOrder.unit_price), 0)).where(SalesOrder.status != "cancelled")) or 0
    income = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "income")) or 0
    expenses = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "expense")) or 0
    trial_count = db.scalar(select(func.count()).select_from(CropTrial)) or 0
    return {
        "generated_from": "live development database",
        "biomass": {"harvest_records": harvest_count, "fresh_kg": round(float(fresh_kg), 2), "dry_kg": round(float(dry_kg), 2)},
        "inventory": {"items": inventory_count, "low_stock_items": low_stock},
        "production": {"batches": batch_count},
        "sales": {"orders": sales_count, "open_order_value_kes": round(float(sales_value), 2)},
        "finance": {"income_kes": round(float(income), 2), "expenses_kes": round(float(expenses), 2), "net_kes": round(float(income) - float(expenses), 2)},
        "research": {"trials": trial_count},
        "currency": "KES",
        "limitations": ["Sales order value is a pipeline figure, not collected cash.", "Finance totals include only manually recorded entries and are not bank-reconciled.", "Research observations do not establish scientific efficacy."],
    }


@router.get("/admin/settings")
def get_organisation_settings(db: Session = Depends(get_db)):
    rows = db.scalars(select(OrganizationSetting)).all()
    values = {x.setting_key: x.setting_value for x in rows}
    return {
        "organisation_name": values.get("organisation_name", "GREENVITA Enterprise"),
        "contact_email": values.get("contact_email", ""),
        "phone": values.get("phone", ""),
        "location": values.get("location", "Nyandarua, Kenya"),
        "environment": "development",
        "security_notice": "Development-only settings endpoint. User authentication, role enforcement and audit review are not yet enabled.",
        "role_matrix": [{"role": "owner", "description": "Organisation ownership (planned)"}, {"role": "admin", "description": "Administration and configuration (planned)"}, {"role": "operator", "description": "Operational records (planned)"}, {"role": "viewer", "description": "Read-only access (planned)"}],
    }


@router.put("/admin/settings")
def update_organisation_settings(payload: OrganizationSettingsUpdate, db: Session = Depends(get_db)):
    values = payload.model_dump()
    for key, value in values.items():
        row = db.scalar(select(OrganizationSetting).where(OrganizationSetting.setting_key == key))
        if row:
            row.setting_value = value
        else:
            db.add(OrganizationSetting(setting_key=key, setting_value=value))
    db.commit()
    return get_organisation_settings(db)
