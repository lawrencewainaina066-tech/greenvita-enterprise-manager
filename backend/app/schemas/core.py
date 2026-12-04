from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class HarvestCreate(StrictInput):
    species: str = Field(min_length=2, max_length=120)
    plot_code: str = Field(default="DEMO-01", min_length=1, max_length=80)
    fresh_kg: float = Field(gt=0, allow_inf_nan=False)
    dry_kg: float = Field(gt=0, allow_inf_nan=False)
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def validate_weights(self):
        if self.dry_kg > self.fresh_kg:
            raise ValueError("Dry weight cannot exceed fresh weight")
        return self


class InventoryCreate(StrictInput):
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="raw_material", min_length=2, max_length=80)
    quantity: float = Field(ge=0, allow_inf_nan=False)
    unit: str = Field(default="kg", min_length=1, max_length=30)
    reorder_level: float = Field(default=0, ge=0, allow_inf_nan=False)


class BatchCreate(StrictInput):
    batch_code: str = Field(min_length=3, max_length=80)
    product_code: str = Field(min_length=2, max_length=80)
    product_name: str = Field(min_length=2, max_length=160)
    target_quantity: float = Field(gt=0, allow_inf_nan=False)
    unit: str = Field(default="L", min_length=1, max_length=30)


class LabResultCreate(StrictInput):
    batch_code: str = Field(min_length=3, max_length=80)
    parameter: str = Field(min_length=1, max_length=120)
    result_value: float = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=40)
    method: str = Field(default="", max_length=160)
    laboratory: str = Field(default="", max_length=160)


class FormulationCalculate(StrictInput):
    target_volume_litres: float = Field(gt=0, le=1000000, allow_inf_nan=False)
    tithonia_dm_percent: float = Field(gt=0, le=100, allow_inf_nan=False)
    calliandra_dm_percent: float = Field(gt=0, le=100, allow_inf_nan=False)
    tagasaste_dm_percent: float = Field(gt=0, le=100, allow_inf_nan=False)
    dry_matter_per_100l_kg: float = Field(default=10, gt=0, allow_inf_nan=False)


class AIQuestion(StrictInput):
    question: str = Field(min_length=3, max_length=4000)


class InventoryMovementCreate(StrictInput):
    movement_type: str = Field(pattern="^(receipt|issue|adjustment)$")
    quantity: float = Field(ge=0, allow_inf_nan=False)
    reason: str = Field(min_length=3, max_length=240)
    reference: str = Field(default="", max_length=100)

    @model_validator(mode="after")
    def validate_quantity(self):
        if self.movement_type in {"receipt", "issue"} and self.quantity <= 0:
            raise ValueError("Receipts and issues must have a quantity greater than zero")
        return self


class BatchStatusUpdate(StrictInput):
    status: str = Field(pattern="^(in_production|awaiting_qc|released|rejected)$")
    reason: str = Field(min_length=3, max_length=500)



class CustomerCreate(StrictInput):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=255)
    location: str = Field(default="", max_length=160)


class SalesOrderCreate(StrictInput):
    order_number: str = Field(min_length=3, max_length=80)
    customer_id: int = Field(gt=0)
    product_code: str = Field(min_length=2, max_length=80)
    product_name: str = Field(min_length=2, max_length=160)
    quantity: float = Field(gt=0, allow_inf_nan=False)
    unit: str = Field(default="kg", min_length=1, max_length=30)
    unit_price: float = Field(ge=0, allow_inf_nan=False)


class SalesOrderStatusUpdate(StrictInput):
    status: str = Field(pattern="^(confirmed|dispatched|cancelled)$")
    dispatch_reference: str = Field(default="", max_length=100)


class FinanceEntryCreate(StrictInput):
    entry_type: str = Field(pattern="^(income|expense)$")
    category: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=3, max_length=240)
    amount: float = Field(gt=0, allow_inf_nan=False)
    reference: str = Field(default="", max_length=100)


class CropTrialCreate(StrictInput):
    trial_code: str = Field(min_length=3, max_length=80)
    title: str = Field(min_length=3, max_length=180)
    crop: str = Field(min_length=2, max_length=100)
    variety: str = Field(default="", max_length=120)
    site: str = Field(default="Nyandarua", max_length=160)
    treatment: str = Field(min_length=3, max_length=240)
    control: str = Field(min_length=3, max_length=240)
    hypothesis: str = Field(default="", max_length=3000)
    status: str = Field(default="planned", pattern="^(planned|active|completed|paused)$")
    start_date: str = Field(pattern=r"^\\d{4}-\\d{2}-\\d{2}$")
    end_date: str = Field(default="", max_length=10)


class TrialObservationCreate(StrictInput):
    observed_on: str = Field(pattern=r"^\\d{4}-\\d{2}-\\d{2}$")
    plot_code: str = Field(default="", max_length=80)
    metric: str = Field(min_length=2, max_length=120)
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=2000)


class OrganizationSettingsUpdate(StrictInput):
    organisation_name: str = Field(min_length=2, max_length=160)
    contact_email: str = Field(default="", max_length=255)
    phone: str = Field(default="", max_length=40)
    location: str = Field(default="Nyandarua, Kenya", max_length=160)
