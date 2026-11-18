from pydantic import BaseModel, Field

class HarvestCreate(BaseModel):
    species: str = Field(min_length=2, max_length=120)
    plot_code: str = "DEMO-01"
    fresh_kg: float = Field(gt=0)
    dry_kg: float = Field(gt=0)
    notes: str = ""

class InventoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = "raw_material"
    quantity: float = Field(ge=0)
    unit: str = "kg"
    reorder_level: float = Field(ge=0, default=0)

class BatchCreate(BaseModel):
    batch_code: str = Field(min_length=3, max_length=80)
    product_code: str
    product_name: str
    target_quantity: float = Field(gt=0)
    unit: str = "L"

class LabResultCreate(BaseModel):
    batch_code: str
    parameter: str
    result_value: float
    unit: str
    method: str = ""
    laboratory: str = ""

class FormulationCalculate(BaseModel):
    target_volume_litres: float = Field(gt=0, le=1000000)
    tithonia_dm_percent: float = Field(gt=0, le=100)
    calliandra_dm_percent: float = Field(gt=0, le=100)
    tagasaste_dm_percent: float = Field(gt=0, le=100)
    dry_matter_per_100l_kg: float = Field(default=10, gt=0)
