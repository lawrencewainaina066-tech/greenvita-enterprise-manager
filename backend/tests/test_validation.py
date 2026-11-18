import pytest
from pydantic import ValidationError

from app.schemas.core import (
    AIQuestion, BatchCreate, FormulationCalculate, HarvestCreate,
    InventoryCreate, LabResultCreate,
)


def test_harvest_rejects_dry_weight_above_fresh_weight():
    with pytest.raises(ValidationError):
        HarvestCreate(species="Tithonia", fresh_kg=5, dry_kg=6)


def test_harvest_accepts_valid_measurements_and_trims_text():
    record = HarvestCreate(species=" Tithonia diversifolia ", fresh_kg=20, dry_kg=4)
    assert record.species == "Tithonia diversifolia"


@pytest.mark.parametrize("value", [0, -1, float("inf"), float("nan")])
def test_formulation_rejects_invalid_target_volume(value):
    with pytest.raises(ValidationError):
        FormulationCalculate(
            target_volume_litres=value,
            tithonia_dm_percent=20,
            calliandra_dm_percent=20,
            tagasaste_dm_percent=20,
        )


def test_inventory_rejects_negative_stock():
    with pytest.raises(ValidationError):
        InventoryCreate(name="Compost", quantity=-1)


def test_batch_requires_positive_quantity():
    with pytest.raises(ValidationError):
        BatchCreate(
            batch_code="GV-001", product_code="GV-NPK",
            product_name="GREENVITA NPK", target_quantity=0,
        )


def test_lab_result_rejects_non_finite_values():
    with pytest.raises(ValidationError):
        LabResultCreate(
            batch_code="GV-001", parameter="pH",
            result_value=float("nan"), unit="pH",
        )


def test_ai_question_is_trimmed_and_bounded():
    with pytest.raises(ValidationError):
        AIQuestion(question="  ")
