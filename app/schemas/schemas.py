from datetime import date, datetime
from pydantic import BaseModel, Field
from app.models.models import EntityType, EquipmentStatus, HistoryEventType, MaintenanceType, TransferStatus


class DryingPointCreate(BaseModel):
    name: str = Field(..., max_length=100)
    township: str = Field(..., max_length=50)
    entity_type: EntityType
    entity_name: str = Field(..., max_length=100)
    area_mu: float = Field(ge=0)
    storage_capacity_ton: float = Field(ge=0)
    commissioning_date: date | None = None


class DryingPointUpdate(BaseModel):
    name: str | None = None
    township: str | None = None
    entity_type: EntityType | None = None
    entity_name: str | None = None
    area_mu: float | None = None
    storage_capacity_ton: float | None = None
    commissioning_date: date | None = None
    idle_flag: bool | None = None


class DryingPointOut(BaseModel):
    id: int
    name: str
    township: str
    entity_type: str
    entity_name: str
    area_mu: float
    storage_capacity_ton: float
    commissioning_date: date | None
    idle_flag: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EquipmentCreate(BaseModel):
    point_id: int
    asset_no: str | None = Field(None, max_length=50)
    model: str = Field(..., max_length=100)
    manufacturer: str | None = Field(None, max_length=100)
    serial_no: str | None = Field(None, max_length=100)
    daily_capacity_ton: float = Field(ge=0)
    purchase_amount: float = Field(ge=0, default=0)
    subsidy_amount: float = Field(ge=0, default=0)
    purchase_date: date | None = None
    install_date: date | None = None
    warranty_expiry: date | None = None
    maintenance_cycle_days: int = Field(default=90, ge=1)
    last_maintenance_date: date | None = None
    cost_warning_threshold: float = Field(ge=0, default=3000)


class EquipmentUpdate(BaseModel):
    asset_no: str | None = None
    model: str | None = None
    manufacturer: str | None = None
    serial_no: str | None = None
    daily_capacity_ton: float | None = None
    purchase_amount: float | None = None
    subsidy_amount: float | None = None
    purchase_date: date | None = None
    install_date: date | None = None
    warranty_expiry: date | None = None
    maintenance_cycle_days: int | None = None
    last_maintenance_date: date | None = None
    status: EquipmentStatus | None = None
    cost_warning_threshold: float | None = None


class EquipmentOut(BaseModel):
    id: int
    point_id: int
    asset_no: str | None
    model: str
    manufacturer: str | None
    serial_no: str | None
    daily_capacity_ton: float
    purchase_amount: float
    subsidy_amount: float
    purchase_date: date | None
    install_date: date | None
    warranty_expiry: date | None
    maintenance_cycle_days: int
    last_maintenance_date: date | None
    status: str
    status_changed_at: datetime | None
    cost_warning_threshold: float
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DailyReportCreate(BaseModel):
    point_id: int
    report_date: date
    actual_drying_ton: float = Field(ge=0)
    operating_hours: float = Field(ge=0)


class DailyReportOut(BaseModel):
    id: int
    point_id: int
    report_date: date
    actual_drying_ton: float
    operating_hours: float
    is_anomaly: bool
    anomaly_note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertOut(BaseModel):
    id: int
    equipment_id: int
    point_id: int
    alert_type: str
    message: str
    is_resolved: bool
    created_at: datetime
    resolved_at: datetime | None

    model_config = {"from_attributes": True}


class AlertResolve(BaseModel):
    is_resolved: bool = True


class ServiceProviderCreate(BaseModel):
    name: str = Field(..., max_length=100)
    contact_person: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=20)
    address: str | None = Field(None, max_length=200)
    qualification: str | None = Field(None, max_length=100)
    remark: str | None = None
    is_active: bool = True


class ServiceProviderUpdate(BaseModel):
    name: str | None = None
    contact_person: str | None = None
    phone: str | None = None
    address: str | None = None
    qualification: str | None = None
    remark: str | None = None
    is_active: bool | None = None


class ServiceProviderOut(BaseModel):
    id: int
    name: str
    contact_person: str | None
    phone: str | None
    address: str | None
    qualification: str | None
    remark: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EquipmentHistoryCreate(BaseModel):
    equipment_id: int
    event_type: HistoryEventType
    event_date: date
    point_id: int | None = None
    operator: str | None = Field(None, max_length=50)
    remark: str | None = None


class EquipmentHistoryOut(BaseModel):
    id: int
    equipment_id: int
    event_type: str
    event_date: date
    point_id: int | None
    operator: str | None
    remark: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class EquipmentHistoryWithDetail(EquipmentHistoryOut):
    point_name: str | None = None


class EquipmentResumeOut(BaseModel):
    equipment: EquipmentOut
    point_name: str
    township: str
    history: list[EquipmentHistoryWithDetail]
    maintenances: list["MaintenanceRecordOut"]
    total_maintenance_cost: float
    yearly_cost: dict[str, float]
    cost_exceeds_threshold: bool
    suggestion: str | None = None

    model_config = {"from_attributes": True}


class MaintenanceRecordCreate(BaseModel):
    equipment_id: int
    maintenance_type: MaintenanceType
    maintenance_date: date
    provider_id: int | None = None
    labor_cost: float = Field(ge=0, default=0)
    parts_cost: float = Field(ge=0, default=0)
    other_cost: float = Field(ge=0, default=0)
    content: str | None = None
    parts_changed: str | None = None
    operator: str | None = Field(None, max_length=50)
    next_maintenance_date: date | None = None


class MaintenanceRecordUpdate(BaseModel):
    maintenance_type: MaintenanceType | None = None
    maintenance_date: date | None = None
    provider_id: int | None = None
    labor_cost: float | None = None
    parts_cost: float | None = None
    other_cost: float | None = None
    content: str | None = None
    parts_changed: str | None = None
    operator: str | None = None
    next_maintenance_date: date | None = None


class MaintenanceRecordOut(BaseModel):
    id: int
    equipment_id: int
    maintenance_type: str
    maintenance_date: date
    provider_id: int | None
    provider_name: str | None = None
    labor_cost: float
    parts_cost: float
    other_cost: float
    total_cost: float
    content: str | None
    parts_changed: str | None
    operator: str | None
    next_maintenance_date: date | None
    created_at: datetime

    model_config = {"from_attributes": True}


class MaintenanceCostSummary(BaseModel):
    equipment_id: int
    equipment_model: str
    asset_no: str | None
    total_cost: float
    yearly_cost: dict[str, float]
    threshold: float
    exceeds_threshold: bool
    suggestion: str


class EquipmentTransferCreate(BaseModel):
    equipment_id: int
    from_point_id: int
    to_point_id: int
    transfer_date: date
    applicant: str | None = Field(None, max_length=50)
    transfer_reason: str | None = None
    remark: str | None = None


class EquipmentTransferApprove(BaseModel):
    status: TransferStatus = TransferStatus.completed
    approver: str = Field(..., max_length=50)
    remark: str | None = None


class EquipmentTransferOut(BaseModel):
    id: int
    equipment_id: int
    equipment_model: str | None = None
    from_point_id: int
    from_point_name: str | None = None
    to_point_id: int
    to_point_name: str | None = None
    transfer_date: date
    status: str
    applicant: str | None
    approver: str | None
    approved_at: datetime | None
    transfer_reason: str | None
    remark: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TownshipHarvestForecastCreate(BaseModel):
    township: str = Field(..., max_length=50)
    harvest_year: int
    season: str = Field("麦收", max_length=20)
    planting_area_mu: float = Field(ge=0, default=0)
    expected_yield_ton: float = Field(ge=0, default=0)
    need_drying_ratio: float = Field(ge=0, le=1, default=0.7)
    drying_days: int = Field(ge=1, default=15)
    remark: str | None = None


class TownshipHarvestForecastUpdate(BaseModel):
    planting_area_mu: float | None = None
    expected_yield_ton: float | None = None
    need_drying_ratio: float | None = None
    drying_days: int | None = None
    remark: str | None = None


class TownshipHarvestForecastOut(BaseModel):
    id: int
    township: str
    harvest_year: int
    season: str
    planting_area_mu: float
    expected_yield_ton: float
    need_drying_ratio: float
    drying_days: int
    expected_drying_ton: float
    required_daily_capacity: float
    current_capacity: float
    capacity_gap: float
    remark: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DispatchSuggestionItem(BaseModel):
    township: str
    expected_drying_ton: float
    current_capacity: float
    capacity_gap: float
    priority: str
    suggestion_type: str
    suggestion_detail: str
    estimated_equipments_needed: int
    estimated_points_needed: int


class DispatchSuggestionOut(BaseModel):
    harvest_year: int
    season: str
    total_expected_drying_ton: float
    total_current_capacity: float
    total_capacity_gap: float
    suggestions: list[DispatchSuggestionItem]
