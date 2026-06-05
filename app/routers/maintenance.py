from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import (
    MaintenanceRecord, Equipment, ServiceProvider,
    EquipmentHistory, HistoryEventType, MaintenanceType, EquipmentStatus
)
from app.schemas.schemas import (
    MaintenanceRecordCreate, MaintenanceRecordUpdate,
    MaintenanceRecordOut, MaintenanceCostSummary
)

router = APIRouter(prefix="/api/maintenance", tags=["保养维修管理"])


def _build_maintenance_out(m: MaintenanceRecord, db: Session) -> MaintenanceRecordOut:
    provider_name = None
    if m.provider_id:
        sp = db.query(ServiceProvider).filter(ServiceProvider.id == m.provider_id).first()
        if sp:
            provider_name = sp.name
    return MaintenanceRecordOut(
        id=m.id, equipment_id=m.equipment_id, maintenance_type=m.maintenance_type,
        maintenance_date=m.maintenance_date, provider_id=m.provider_id,
        provider_name=provider_name, labor_cost=m.labor_cost, parts_cost=m.parts_cost,
        other_cost=m.other_cost, total_cost=m.total_cost, content=m.content,
        parts_changed=m.parts_changed, operator=m.operator,
        next_maintenance_date=m.next_maintenance_date, created_at=m.created_at
    )


@router.post("/", response_model=MaintenanceRecordOut, summary="登记保养维修记录")
def create_maintenance(data: MaintenanceRecordCreate, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == data.equipment_id).first()
    if not eq:
        raise HTTPException(status_code=400, detail="设备不存在")
    if eq.status == EquipmentStatus.scrapped:
        raise HTTPException(status_code=400, detail="设备已报废")

    total_cost = data.labor_cost + data.parts_cost + data.other_cost

    record = MaintenanceRecord(
        equipment_id=data.equipment_id,
        maintenance_type=data.maintenance_type,
        maintenance_date=data.maintenance_date,
        provider_id=data.provider_id,
        labor_cost=data.labor_cost,
        parts_cost=data.parts_cost,
        other_cost=data.other_cost,
        total_cost=total_cost,
        content=data.content,
        parts_changed=data.parts_changed,
        operator=data.operator,
        next_maintenance_date=data.next_maintenance_date
    )
    db.add(record)

    if data.maintenance_type in [MaintenanceType.routine, MaintenanceType.overhaul, MaintenanceType.inspection]:
        eq.last_maintenance_date = data.maintenance_date

    if data.next_maintenance_date:
        eq.last_maintenance_date = data.maintenance_date

    history_event = HistoryEventType.maintenance if data.maintenance_type == MaintenanceType.routine else HistoryEventType.repair
    history = EquipmentHistory(
        equipment_id=data.equipment_id,
        event_type=history_event,
        event_date=data.maintenance_date,
        point_id=eq.point_id,
        operator=data.operator,
        remark=f"{data.maintenance_type.value}，费用{total_cost:.2f}元"
    )
    db.add(history)

    db.commit()
    db.refresh(record)
    return _build_maintenance_out(record, db)


@router.get("/", response_model=List[MaintenanceRecordOut], summary="保养维修记录列表")
def list_maintenance(
    equipment_id: int | None = Query(None),
    maintenance_type: MaintenanceType | None = Query(None),
    provider_id: int | None = Query(None),
    start_date: str | None = Query(None, description="YYYY-MM-DD"),
    end_date: str | None = Query(None, description="YYYY-MM-DD"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(MaintenanceRecord)
    if equipment_id:
        q = q.filter(MaintenanceRecord.equipment_id == equipment_id)
    if maintenance_type:
        q = q.filter(MaintenanceRecord.maintenance_type == maintenance_type)
    if provider_id:
        q = q.filter(MaintenanceRecord.provider_id == provider_id)
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
            q = q.filter(MaintenanceRecord.maintenance_date >= start)
        except ValueError:
            raise HTTPException(status_code=400, detail="start_date格式错误")
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
            q = q.filter(MaintenanceRecord.maintenance_date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="end_date格式错误")

    records = q.order_by(MaintenanceRecord.maintenance_date.desc()).offset(skip).limit(limit).all()
    return [_build_maintenance_out(m, db) for m in records]


@router.get("/{record_id}", response_model=MaintenanceRecordOut, summary="保养维修详情")
def get_maintenance(record_id: int, db: Session = Depends(get_db)):
    m = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="记录不存在")
    return _build_maintenance_out(m, db)


@router.put("/{record_id}", response_model=MaintenanceRecordOut, summary="更新保养维修记录")
def update_maintenance(record_id: int, data: MaintenanceRecordUpdate, db: Session = Depends(get_db)):
    m = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="记录不存在")

    update_data = data.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(m, k, v)

    if "labor_cost" in update_data or "parts_cost" in update_data or "other_cost" in update_data:
        m.total_cost = m.labor_cost + m.parts_cost + m.other_cost

    db.commit()
    db.refresh(m)
    return _build_maintenance_out(m, db)


@router.get("/cost/summary", response_model=List[MaintenanceCostSummary], summary="设备维护成本汇总（含预警）")
def cost_summary(
    year: int | None = Query(None, description="按年份统计，不填则统计全部"),
    db: Session = Depends(get_db),
):
    equipments = db.query(Equipment).filter(Equipment.status != EquipmentStatus.scrapped).all()
    result = []

    for eq in equipments:
        q = db.query(MaintenanceRecord).filter(MaintenanceRecord.equipment_id == eq.id)
        if year:
            q = q.filter(func.strftime("%Y", MaintenanceRecord.maintenance_date) == str(year))
        records = q.all()

        total_cost = sum(m.total_cost for m in records)
        yearly_cost = {}
        for m in records:
            y = str(m.maintenance_date.year)
            yearly_cost[y] = yearly_cost.get(y, 0) + m.total_cost

        exceeds = total_cost > eq.cost_warning_threshold
        suggestion = "正常"
        if exceeds:
            suggestion = f"维护成本{total_cost:.2f}元超过阈值{eq.cost_warning_threshold:.2f}元，建议评估设备更新"
        if eq.status == EquipmentStatus.stopped:
            suggestion = "设备已停用"

        result.append(MaintenanceCostSummary(
            equipment_id=eq.id,
            equipment_model=eq.model,
            asset_no=eq.asset_no,
            total_cost=round(total_cost, 2),
            yearly_cost=yearly_cost,
            threshold=eq.cost_warning_threshold,
            exceeds_threshold=exceeds,
            suggestion=suggestion
        ))

    result.sort(key=lambda x: x.total_cost, reverse=True)
    return result


@router.get("/cost/by-year", summary="按年统计维护成本")
def cost_by_year(
    equipment_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(MaintenanceRecord)
    if equipment_id:
        q = q.filter(MaintenanceRecord.equipment_id == equipment_id)
    records = q.all()

    yearly = {}
    for m in records:
        year = str(m.maintenance_date.year)
        yearly[year] = yearly.get(year, 0) + m.total_cost

    return {
        "yearly_cost": {k: round(v, 2) for k, v in sorted(yearly.items())},
        "total_cost": round(sum(yearly.values()), 2)
    }


@router.delete("/{record_id}", summary="删除保养维修记录")
def delete_maintenance(record_id: int, db: Session = Depends(get_db)):
    m = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == record_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(m)
    db.commit()
    return {"detail": "已删除"}
