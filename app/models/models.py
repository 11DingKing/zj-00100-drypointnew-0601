import enum
from datetime import date, datetime
from sqlalchemy import String, Float, Integer, Date, DateTime, Enum, ForeignKey, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class EntityType(str, enum.Enum):
    cooperative = "合作社"
    large_farmer = "种粮大户"
    enterprise = "企业"


class EquipmentStatus(str, enum.Enum):
    normal = "正常"
    maintenance = "检修中"
    stopped = "停用"
    scrapped = "已报废"


class HistoryEventType(str, enum.Enum):
    purchase = "购置"
    install = "安装投用"
    maintenance = "保养"
    repair = "维修"
    stop = "停用"
    restart = "重新启用"
    transfer_out = "调出"
    transfer_in = "调入"
    scrapped = "报废"


class MaintenanceType(str, enum.Enum):
    routine = "常规保养"
    repair = "故障维修"
    overhaul = "大修"
    inspection = "年检"


class TransferStatus(str, enum.Enum):
    pending = "待确认"
    completed = "已完成"
    cancelled = "已取消"


class AlertType(str, enum.Enum):
    maintenance = "保养提醒"
    warranty = "保修到期提醒"
    idle = "停用排查"


class DryingPoint(Base):
    __tablename__ = "drying_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    township: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_type: Mapped[str] = mapped_column(Enum(EntityType), nullable=False)
    entity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    area_mu: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    storage_capacity_ton: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    commissioning_date: Mapped[date] = mapped_column(Date, nullable=True)
    idle_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    equipments: Mapped[list["Equipment"]] = relationship(back_populates="drying_point", cascade="all, delete-orphan")
    daily_reports: Mapped[list["DailyReport"]] = relationship(back_populates="drying_point", cascade="all, delete-orphan")


class Equipment(Base):
    __tablename__ = "equipments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=False)
    asset_no: Mapped[str] = mapped_column(String(50), nullable=True, unique=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(100), nullable=True)
    serial_no: Mapped[str] = mapped_column(String(100), nullable=True)
    daily_capacity_ton: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    purchase_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    subsidy_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=True)
    install_date: Mapped[date] = mapped_column(Date, nullable=True)
    warranty_expiry: Mapped[date] = mapped_column(Date, nullable=True)
    maintenance_cycle_days: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    last_maintenance_date: Mapped[date] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(Enum(EquipmentStatus), default=EquipmentStatus.normal)
    status_changed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    cost_warning_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=3000)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    drying_point: Mapped["DryingPoint"] = relationship(back_populates="equipments")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="equipment", cascade="all, delete-orphan")
    history: Mapped[list["EquipmentHistory"]] = relationship(back_populates="equipment", cascade="all, delete-orphan")
    maintenances: Mapped[list["MaintenanceRecord"]] = relationship(back_populates="equipment", cascade="all, delete-orphan")


class DailyReport(Base):
    __tablename__ = "daily_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=False)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_drying_ton: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    operating_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    is_anomaly: Mapped[bool] = mapped_column(Boolean, default=False)
    anomaly_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    drying_point: Mapped["DryingPoint"] = relationship(back_populates="daily_reports")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[int] = mapped_column(Integer, ForeignKey("equipments.id"), nullable=False)
    point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=False)
    alert_type: Mapped[str] = mapped_column(Enum(AlertType), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    equipment: Mapped["Equipment"] = relationship(back_populates="alerts")


class ServiceProvider(Base):
    __tablename__ = "service_providers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(50), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=True)
    address: Mapped[str] = mapped_column(String(200), nullable=True)
    qualification: Mapped[str] = mapped_column(String(100), nullable=True)
    remark: Mapped[str] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    maintenances: Mapped[list["MaintenanceRecord"]] = relationship(back_populates="provider")


class EquipmentHistory(Base):
    __tablename__ = "equipment_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[int] = mapped_column(Integer, ForeignKey("equipments.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(Enum(HistoryEventType), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=True)
    operator: Mapped[str] = mapped_column(String(50), nullable=True)
    remark: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    equipment: Mapped["Equipment"] = relationship(back_populates="history")
    drying_point: Mapped["DryingPoint"] = relationship()


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[int] = mapped_column(Integer, ForeignKey("equipments.id"), nullable=False)
    maintenance_type: Mapped[str] = mapped_column(Enum(MaintenanceType), nullable=False)
    maintenance_date: Mapped[date] = mapped_column(Date, nullable=False)
    provider_id: Mapped[int] = mapped_column(Integer, ForeignKey("service_providers.id"), nullable=True)
    labor_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    parts_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    other_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    total_cost: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=True)
    parts_changed: Mapped[str] = mapped_column(Text, nullable=True)
    operator: Mapped[str] = mapped_column(String(50), nullable=True)
    next_maintenance_date: Mapped[date] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    equipment: Mapped["Equipment"] = relationship(back_populates="maintenances")
    provider: Mapped["ServiceProvider"] = relationship(back_populates="maintenances")


class EquipmentTransfer(Base):
    __tablename__ = "equipment_transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    equipment_id: Mapped[int] = mapped_column(Integer, ForeignKey("equipments.id"), nullable=False)
    from_point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=False)
    to_point_id: Mapped[int] = mapped_column(Integer, ForeignKey("drying_points.id"), nullable=False)
    transfer_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(Enum(TransferStatus), default=TransferStatus.pending)
    applicant: Mapped[str] = mapped_column(String(50), nullable=True)
    approver: Mapped[str] = mapped_column(String(50), nullable=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    transfer_reason: Mapped[str] = mapped_column(Text, nullable=True)
    remark: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    equipment: Mapped["Equipment"] = relationship()
    from_point: Mapped["DryingPoint"] = relationship(foreign_keys=[from_point_id])
    to_point: Mapped["DryingPoint"] = relationship(foreign_keys=[to_point_id])


class TownshipHarvestForecast(Base):
    __tablename__ = "township_harvest_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    township: Mapped[str] = mapped_column(String(50), nullable=False)
    harvest_year: Mapped[int] = mapped_column(Integer, nullable=False)
    season: Mapped[str] = mapped_column(String(20), nullable=False, default="麦收")
    planting_area_mu: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    expected_yield_ton: Mapped[float] = mapped_column(Float, nullable=False, default=0)
    need_drying_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    drying_days: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    remark: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
