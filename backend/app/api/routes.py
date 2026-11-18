from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import BiomassHarvest, InventoryItem, ProductionBatch, LabResult
from app.schemas.core import (
    AIQuestion, BatchCreate, FormulationCalculate, HarvestCreate,
    InventoryCreate, LabResultCreate,
)
from app.services.ai import answer_question

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "service": "greenvita-api"}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    harvests = db.scalar(select(func.count()).select_from(BiomassHarvest)) or 0
    fresh = db.scalar(select(func.coalesce(func.sum(BiomassHarvest.fresh_kg), 0))) or 0
    inventory = db.scalar(select(func.count()).select_from(InventoryItem)) or 0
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
    db.commit()
    db.refresh(row)
    return {
        "id": row.id, "species": row.species, "fresh_kg": row.fresh_kg,
        "dry_kg": row.dry_kg,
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
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "name": row.name, "quantity": row.quantity, "unit": row.unit}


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
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return {"id": row.id, "batch_code": row.batch_code, "status": row.status}


@router.post("/quality/results", status_code=201)
def create_lab_result(payload: LabResultCreate, db: Session = Depends(get_db)):
    batch = db.scalar(
        select(ProductionBatch).where(ProductionBatch.batch_code == payload.batch_code)
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Production batch not found")
    row = LabResult(**payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {
        "id": row.id, "batch_code": row.batch_code, "parameter": row.parameter,
        "result_value": row.result_value, "unit": row.unit,
    }


@router.get("/quality/results/{batch_code}")
def get_lab_results(batch_code: str, db: Session = Depends(get_db)):
    rows = db.scalars(
        select(LabResult).where(LabResult.batch_code == batch_code)
        .order_by(LabResult.created_at.desc())
    ).all()
    return [
        {
            "parameter": r.parameter, "result_value": r.result_value,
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
async def ask_ai(payload: AIQuestion):
    return await answer_question(payload.question)
