"""Create synthetic GREENVITA presentation records only when the database is empty.

This script never deletes, overwrites, or modifies existing records. If any
operational or presentation records already exist, it exits without seeding.
"""
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models.entities import (
    BiomassHarvest, InventoryItem, InventoryMovement, ProductionBatch,
    BatchStatusEvent, LabResult, Customer, SalesOrder, FinanceEntry,
    CropTrial, TrialObservation, OrganizationSetting,
)


def main():
    db = SessionLocal()
    try:
        models = (
            BiomassHarvest, InventoryItem, ProductionBatch, LabResult,
            Customer, SalesOrder, FinanceEntry, CropTrial, TrialObservation, OrganizationSetting,
        )
        existing = sum(db.scalar(select(func.count()).select_from(model)) or 0 for model in models)
        if existing:
            print(f"Skipped: database already contains {existing} records. No data was changed.")
            return

        harvests = [
            BiomassHarvest(species="Tithonia diversifolia", plot_code="DEMO-PLOT-A", fresh_kg=120, dry_kg=24, notes="Synthetic presentation record"),
            BiomassHarvest(species="Calliandra calothyrsus", plot_code="DEMO-PLOT-B", fresh_kg=80, dry_kg=24, notes="Synthetic presentation record"),
        ]
        inventory = [
            InventoryItem(name="Tithonia biomass", category="raw_material", quantity=180, unit="kg", reorder_level=40),
            InventoryItem(name="Packaging containers", category="packaging", quantity=35, unit="units", reorder_level=50),
        ]
        customer_a = Customer(name="DEMO – Kipipiri Growers Group", phone="0700000000", location="Kipipiri, Nyandarua")
        customer_b = Customer(name="DEMO – Rironi Market Garden", phone="0700000001", location="Rironi, Nyandarua")
        batch = ProductionBatch(batch_code="GV-DEMO-001", product_code="GV-NPK", product_name="GREENVITA NPK", target_quantity=50, unit="L", status="awaiting_qc")
        trial = CropTrial(
            trial_code="DEMO-MZ-001", title="Maize organic-input observation pilot",
            crop="Maize", variety="Demo variety", site="Nyandarua demonstration plot",
            treatment="Illustrative treatment group", control="Untreated comparison group",
            hypothesis="Example hypothesis only; not a validated protocol.",
            status="active", start_date="2026-12-04",
        )
        db.add_all(harvests + inventory + [customer_a, customer_b, batch, trial])
        db.flush()

        for item in inventory:
            db.add(InventoryMovement(
                inventory_item_id=item.id, movement_type="receipt",
                quantity_delta=item.quantity, balance_after=item.quantity,
                reason="Synthetic demo opening balance", reference="DEMO-OPENING",
            ))

        db.add_all([
            BatchStatusEvent(batch_id=batch.id, previous_status="none", new_status="planned", reason="Synthetic demo batch"),
            BatchStatusEvent(batch_id=batch.id, previous_status="planned", new_status="in_production", reason="Synthetic demo production started"),
            BatchStatusEvent(batch_id=batch.id, previous_status="in_production", new_status="awaiting_qc", reason="Synthetic demo batch awaiting QC"),
            LabResult(batch_code=batch.batch_code, parameter="pH", result_value=6.4, unit="pH", method="Illustrative demo value", laboratory="Demo only"),
            SalesOrder(order_number="GV-DEMO-SO-001", customer_id=customer_a.id, product_code="BG-001", product_name="BIOGROW GRANULES", quantity=20, unit="kg", unit_price=150, status="pending"),
            FinanceEntry(entry_type="income", category="Demo sales receipt", description="Illustrative income entry", amount=12500, reference="DEMO-INC-001"),
            FinanceEntry(entry_type="expense", category="Raw materials", description="Illustrative biomass collection cost", amount=4200, reference="DEMO-EXP-001"),
            FinanceEntry(entry_type="expense", category="Transport", description="Illustrative delivery cost", amount=1800, reference="DEMO-EXP-002"),
            TrialObservation(trial_id=trial.id, observed_on="2026-12-04", plot_code="DEMO-T1", metric="Plant height", value=32, unit="cm", notes="Synthetic observation; not real field data."),
            OrganizationSetting(setting_key="organisation_name", setting_value="GREENVITA Enterprise (Demo)"),
            OrganizationSetting(setting_key="contact_email", setting_value="demo@example.test"),
            OrganizationSetting(setting_key="location", setting_value="Nyandarua, Kenya"),
        ])
        db.commit()
        print("Inserted synthetic GREENVITA presentation records.")
        print("All records are labelled DEMO and must not be treated as real enterprise or scientific data.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
