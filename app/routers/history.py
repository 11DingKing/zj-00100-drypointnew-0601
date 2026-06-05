from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import EquipmentHistory, Equipment, DryingPoint, EquipmentStatus, HistoryEventType, MaintenanceRecord
from app.schemas.schemas import (
    EquipmentHistoryCreate, EquipmentHistoryOut, EquipmentHistoryWithDetail,
    EquipmentResumeOut, MaintenanceRecordOut
)

router = APIRouter(prefix="/api/history", tags=["设备履历管理"])


def _build_history_with_detail(h: EquipmentHistory, db: Session) -> EquipmentHistoryWithDetail:
    point_name = None
    if h.point_id:
        pt = db.query(DryingPoint).filter(DryingPoint.id == h.point_id).first()
        if pt:
            point_name = pt.name
    return EquipmentHistoryWithDetail(
        id=h.id, equipment_id=h.equipment_id, event_type=h.event_type,
        event_date=h.event_date, point_id=h.point_id, operator=h.operator,
        remark=h.remark, created_at=h.created_at, point_name=point_name
    )


@router.post("/", response_model=EquipmentHistoryOut, summary="新增履历节点")
def create_history(data: EquipmentHistoryCreate, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == data.equipment_id).first()
    if not eq:
        raise HTTPException(status_code=400, detail="设备不存在")
    history = EquipmentHistory(**data.model_dump())
    db.add(history)
    db.commit()
    db.refresh(history)
    return history


@router.get("/equipment/{equipment_id}", response_model=List[EquipmentHistoryWithDetail], summary="设备履历列表")
def list_equipment_history(
    equipment_id: int,
    event_type: HistoryEventType | None = Query(None),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    q = db.query(EquipmentHistory).filter(EquipmentHistory.equipment_id == equipment_id)
    if event_type:
        q = q.filter(EquipmentHistory.event_type == event_type)
    records = q.order_by(EquipmentHistory.event_date.desc()).all()
    return [_build_history_with_detail(h, db) for h in records]


@router.get("/resume/{equipment_id}", response_model=EquipmentResumeOut, summary="设备完整履历本")
def get_equipment_resume(equipment_id: int, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    pt = db.query(DryingPoint).filter(DryingPoint.id == eq.point_id).first()

    history_records = (
        db.query(EquipmentHistory)
        .filter(EquipmentHistory.equipment_id == equipment_id)
        .order_by(EquipmentHistory.event_date.desc())
        .all()
    )
    history_with_detail = [_build_history_with_detail(h, db) for h in history_records]

    maintenances = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.equipment_id == equipment_id)
        .order_by(MaintenanceRecord.maintenance_date.desc())
        .all()
    )
    maintenance_outs = []
    for m in maintenances:
        provider_name = None
        if m.provider_id:
            from app.models.models import ServiceProvider
            sp = db.query(ServiceProvider).filter(ServiceProvider.id == m.provider_id).first()
            if sp:
                provider_name = sp.name
        maintenance_outs.append(MaintenanceRecordOut(
            id=m.id, equipment_id=m.equipment_id, maintenance_type=m.maintenance_type,
            maintenance_date=m.maintenance_date, provider_id=m.provider_id,
            provider_name=provider_name, labor_cost=m.labor_cost, parts_cost=m.parts_cost,
            other_cost=m.other_cost, total_cost=m.total_cost, content=m.content,
            parts_changed=m.parts_changed, operator=m.operator,
            next_maintenance_date=m.next_maintenance_date, created_at=m.created_at
        ))

    total_cost = sum(m.total_cost for m in maintenances)
    yearly_cost = {}
    for m in maintenances:
        year = str(m.maintenance_date.year)
        yearly_cost[year] = yearly_cost.get(year, 0) + m.total_cost

    cost_exceeds = total_cost > eq.cost_warning_threshold
    suggestion = None
    if cost_exceeds:
        suggestion = f"设备累计维护成本 {total_cost:.2f} 元已超过阈值 {eq.cost_warning_threshold:.2f} 元，建议评估更新"
    if eq.status == EquipmentStatus.scrapped:
        suggestion = "设备已报废"

    return EquipmentResumeOut(
        equipment=eq,
        point_name=pt.name if pt else "未知",
        township=pt.township if pt else "未知",
        history=history_with_detail,
        maintenances=maintenance_outs,
        total_maintenance_cost=round(total_cost, 2),
        yearly_cost=yearly_cost,
        cost_exceeds_threshold=cost_exceeds,
        suggestion=suggestion
    )


@router.post("/equipment/{equipment_id}/scrap", summary="设备报废（自动记录履历）")
def scrap_equipment(
    equipment_id: int,
    event_date: str = Query(..., description="报废日期 YYYY-MM-DD"),
    operator: str | None = Query(None, max_length=50),
    remark: str | None = None,
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    if eq.status == EquipmentStatus.scrapped:
        raise HTTPException(status_code=400, detail="设备已报废")

    try:
        event_date_obj = datetime.strptime(event_date, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，应为 YYYY-MM-DD")

    eq.status = EquipmentStatus.scrapped
    eq.status_changed_at = datetime.now()

    history = EquipmentHistory(
        equipment_id=equipment_id,
        event_type=HistoryEventType.scrapped,
        event_date=event_date_obj,
        point_id=eq.point_id,
        operator=operator,
        remark=remark
    )
    db.add(history)
    db.commit()
    db.refresh(history)
    return {"detail": "设备已报废", "history_id": history.id}


@router.delete("/{history_id}", summary="删除履历记录")
def delete_history(history_id: int, db: Session = Depends(get_db)):
    h = db.query(EquipmentHistory).filter(EquipmentHistory.id == history_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="履历记录不存在")
    db.delete(h)
    db.commit()
    return {"detail": "已删除"}
