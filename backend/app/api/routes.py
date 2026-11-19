from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.database import get_db
from app.api.auth import get_current_user
from app.models.entities import (
    BatchStatusEvent, BiomassHarvest, InventoryItem, InventoryMovement,
    ProductionBatch, LabResult, AuditLog, User, CropTrial, TrialObservation,\n    Customer, SalesOrder, FinanceEntry,
)
from app.schemas.core import (
    AIQuestion, BatchCreate, BatchStatusUpdate, FormulationCalculate,
    HarvestCreate, InventoryCreate, InventoryMovementCreate, LabResultCreate,\n    CropTrialCreate, TrialObservationCreate, CustomerCreate, SalesOrderCreate, FinanceEntryCreate,
)
from app.services.ai import answer_question

public_router = APIRouter()
router = APIRouter(dependencies=[Depends(get_current_user)])


@public_router.get("/health")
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
def create_harvest(payload: HarvestCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    row = BiomassHarvest(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="harvest_created", entity_type="biomass_harvest", entity_id=str(row.id), details=f"Recorded {row.fresh_kg} kg fresh biomass from {row.species}"))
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
def create_inventory(payload: InventoryCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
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
        db.add(AuditLog(actor_user_id=actor.id, action="inventory_item_created", entity_type="inventory_item", entity_id=str(row.id), details=f"Created inventory item {row.name}"))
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
    item_id: int, payload: InventoryMovementCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)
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
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="inventory_movement_created", entity_type="inventory_item", entity_id=str(item.id), details=f"{payload.movement_type}: {delta} {item.unit}; balance {new_balance}"))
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
def create_batch(payload: BatchCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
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
        db.add(AuditLog(actor_user_id=actor.id, action="production_batch_created", entity_type="production_batch", entity_id=row.batch_code, details=f"Created batch for {row.product_name}"))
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
    batch_code: str, payload: BatchStatusUpdate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)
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
    db.add(AuditLog(actor_user_id=actor.id, action="batch_status_changed", entity_type="production_batch", entity_id=batch_code, details=f"Status changed from {previous} to {payload.status}"))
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
def create_lab_result(payload: LabResultCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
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
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="lab_result_created", entity_type="lab_result", entity_id=str(row.id), details=f"Recorded {row.parameter} result for batch {row.batch_code}"))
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


# Research & crop-trial workflows
@router.get("/research/trials")
def list_trials(db: Session = Depends(get_db)):
    rows = db.scalars(select(CropTrial).order_by(CropTrial.created_at.desc()).limit(250)).all()
    return [{k: getattr(r, k) for k in ("id","trial_code","title","crop","variety","location","treatment","control_description","replication_count","duration_days","start_date","status","notes","created_at")} for r in rows]


@router.post("/research/trials", status_code=201)
def create_trial(payload: CropTrialCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if db.scalar(select(CropTrial.id).where(CropTrial.trial_code == payload.trial_code)):
        raise HTTPException(status_code=409, detail="Trial code already exists")
    row = CropTrial(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="crop_trial_created", entity_type="crop_trial", entity_id=row.trial_code, details=f"Created trial: {row.title}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "trial_code": row.trial_code, "status": row.status}


@router.get("/research/trials/{trial_code}/observations")
def list_trial_observations(trial_code: str, db: Session = Depends(get_db)):
    trial = db.scalar(select(CropTrial).where(CropTrial.trial_code == trial_code))
    if not trial:
        raise HTTPException(status_code=404, detail="Crop trial not found")
    rows = db.scalars(select(TrialObservation).where(TrialObservation.trial_id == trial.id).order_by(TrialObservation.observation_date.desc())).all()
    return [{"id": r.id, "observation_date": r.observation_date, "plot_code": r.plot_code, "measurement": r.measurement, "value": r.value, "unit": r.unit, "notes": r.notes} for r in rows]


@router.post("/research/trials/{trial_code}/observations", status_code=201)
def create_trial_observation(trial_code: str, payload: TrialObservationCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    trial = db.scalar(select(CropTrial).where(CropTrial.trial_code == trial_code))
    if not trial:
        raise HTTPException(status_code=404, detail="Crop trial not found")
    if trial.status in {"completed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Cannot add observations to a closed trial")
    row = TrialObservation(trial_id=trial.id, **payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="trial_observation_created", entity_type="crop_trial", entity_id=trial_code, details=f"{row.measurement}: {row.value} {row.unit} on plot {row.plot_code}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "trial_code": trial_code, "measurement": row.measurement, "value": row.value, "unit": row.unit}


@router.patch("/research/trials/{trial_code}/status")
def update_trial_status(trial_code: str, status_value: str, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if status_value not in {"active", "completed", "cancelled"}:
        raise HTTPException(status_code=422, detail="Status must be active, completed or cancelled")
    row = db.scalar(select(CropTrial).where(CropTrial.trial_code == trial_code).with_for_update())
    if not row:
        raise HTTPException(status_code=404, detail="Crop trial not found")
    previous = row.status
    row.status = status_value
    try:
        db.add(AuditLog(actor_user_id=actor.id, action="crop_trial_status_changed", entity_type="crop_trial", entity_id=trial_code, details=f"{previous} -> {status_value}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"trial_code": trial_code, "status": row.status}


# Customer, order and distribution records
@router.get("/sales/customers")
def list_customers(db: Session = Depends(get_db)):
    rows = db.scalars(select(Customer).order_by(Customer.name).limit(500)).all()
    return [{k: getattr(r, k) for k in ("id","customer_code","name","phone","email","location","customer_type","created_at")} for r in rows]


@router.post("/sales/customers", status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if db.scalar(select(Customer.id).where(Customer.customer_code == payload.customer_code)):
        raise HTTPException(status_code=409, detail="Customer code already exists")
    row = Customer(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="customer_created", entity_type="customer", entity_id=row.customer_code, details=f"Registered customer {row.name}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "customer_code": row.customer_code, "name": row.name}


@router.get("/sales/orders")
def list_sales_orders(db: Session = Depends(get_db)):
    rows = db.execute(select(SalesOrder, Customer.name).join(Customer).order_by(SalesOrder.created_at.desc()).limit(500)).all()
    return [{"id": r.SalesOrder.id, "order_number": r.SalesOrder.order_number, "customer_id": r.SalesOrder.customer_id, "customer_name": r.name, "product_code": r.SalesOrder.product_code, "product_name": r.SalesOrder.product_name, "quantity": r.SalesOrder.quantity, "unit": r.SalesOrder.unit, "unit_price": r.SalesOrder.unit_price, "total_amount": r.SalesOrder.total_amount, "status": r.SalesOrder.status, "order_date": r.SalesOrder.order_date, "notes": r.SalesOrder.notes} for r in rows]


@router.post("/sales/orders", status_code=201)
def create_sales_order(payload: SalesOrderCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if db.scalar(select(SalesOrder.id).where(SalesOrder.order_number == payload.order_number)):
        raise HTTPException(status_code=409, detail="Order number already exists")
    if not db.get(Customer, payload.customer_id):
        raise HTTPException(status_code=404, detail="Customer not found")
    data = payload.model_dump()
    data["total_amount"] = round(data["quantity"] * data["unit_price"], 2)
    row = SalesOrder(**data)
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="sales_order_created", entity_type="sales_order", entity_id=row.order_number, details=f"Order total KES {row.total_amount:.2f}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "order_number": row.order_number, "total_amount": row.total_amount, "status": row.status}


@router.patch("/sales/orders/{order_number}/status")
def update_sales_order_status(order_number: str, status_value: str, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if status_value not in {"confirmed", "dispatched", "delivered", "cancelled"}:
        raise HTTPException(status_code=422, detail="Invalid order status")
    row = db.scalar(select(SalesOrder).where(SalesOrder.order_number == order_number).with_for_update())
    if not row:
        raise HTTPException(status_code=404, detail="Sales order not found")
    if row.status in {"delivered", "cancelled"}:
        raise HTTPException(status_code=409, detail="Closed order cannot be changed")
    previous = row.status
    row.status = status_value
    try:
        db.add(AuditLog(actor_user_id=actor.id, action="sales_order_status_changed", entity_type="sales_order", entity_id=order_number, details=f"{previous} -> {status_value}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"order_number": order_number, "status": row.status}


# Cashbook: entries are recorded separately from orders to avoid treating an order as paid.
@router.get("/finance/entries")
def list_finance_entries(db: Session = Depends(get_db)):
    rows = db.scalars(select(FinanceEntry).order_by(FinanceEntry.entry_date.desc(), FinanceEntry.id.desc()).limit(1000)).all()
    return [{"id": r.id, "entry_type": r.entry_type, "category": r.category, "description": r.description, "amount": r.amount, "entry_date": r.entry_date, "reference": r.reference} for r in rows]


@router.post("/finance/entries", status_code=201)
def create_finance_entry(payload: FinanceEntryCreate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    row = FinanceEntry(**payload.model_dump())
    db.add(row)
    try:
        db.flush()
        db.add(AuditLog(actor_user_id=actor.id, action="finance_entry_created", entity_type="finance_entry", entity_id=str(row.id), details=f"{row.entry_type} KES {row.amount:.2f}: {row.category}"))
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "entry_type": row.entry_type, "amount": row.amount}


@router.get("/finance/summary")
def finance_summary(db: Session = Depends(get_db)):
    income = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "income")) or 0
    expenses = db.scalar(select(func.coalesce(func.sum(FinanceEntry.amount), 0)).where(FinanceEntry.entry_type == "expense")) or 0
    orders = db.scalar(select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(SalesOrder.status != "cancelled")) or 0
    return {"recorded_income_kes": round(float(income),2), "recorded_expenses_kes": round(float(expenses),2), "cashbook_net_kes": round(float(income)-float(expenses),2), "open_order_value_kes": round(float(orders),2), "currency":"KES", "note":"Cashbook income is manually recorded. Sales orders are not counted as received cash."}


@router.get("/reports/overview")
def reports_overview(db: Session = Depends(get_db)):
    return {
        "harvest_records": db.scalar(select(func.count()).select_from(BiomassHarvest)) or 0,
        "fresh_biomass_kg": float(db.scalar(select(func.coalesce(func.sum(BiomassHarvest.fresh_kg),0))) or 0),
        "dry_biomass_kg": float(db.scalar(select(func.coalesce(func.sum(BiomassHarvest.dry_kg),0))) or 0),
        "inventory_items": db.scalar(select(func.count()).select_from(InventoryItem)) or 0,
        "production_batches": db.scalar(select(func.count()).select_from(ProductionBatch)) or 0,
        "crop_trials": db.scalar(select(func.count()).select_from(CropTrial)) or 0,
        "trial_observations": db.scalar(select(func.count()).select_from(TrialObservation)) or 0,
        "customers": db.scalar(select(func.count()).select_from(Customer)) or 0,
        "sales_orders": db.scalar(select(func.count()).select_from(SalesOrder)) or 0,
        "finance_entries": db.scalar(select(func.count()).select_from(FinanceEntry)) or 0,
        "finance": finance_summary(db),
        "currency":"KES",
    }
