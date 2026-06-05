from datetime import date, datetime, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import Alert, AlertType, Equipment, EquipmentStatus, DryingPoint
from app.schemas.schemas import AlertOut, AlertResolve

router = APIRouter(prefix="/api/alerts", tags=["提醒与排查"])


@router.post("/check", summary="主动触发提醒检查")
def check_alerts(db: Session = Depends(get_db)):
    today = date.today()
    warranty_warn_days = 30
    new_alerts = 0

    equipments = db.query(Equipment).all()
    for eq in equipments:
        if eq.warranty_expiry:
            warn_date = eq.warranty_expiry - timedelta(days=warranty_warn_days)
            if today >= warn_date:
                existing = (
                    db.query(Alert)
                    .filter(
                        Alert.equipment_id == eq.id,
                        Alert.alert_type == AlertType.warranty,
                        Alert.is_resolved == False,
                    )
                    .first()
                )
                if not existing:
                    a = Alert(
                        equipment_id=eq.id,
                        point_id=eq.point_id,
                        alert_type=AlertType.warranty,
                        message=f"设备 {eq.model}(ID:{eq.id}) 保修将于 {eq.warranty_expiry} 到期，请及时处理",
                    )
                    db.add(a)
                    new_alerts += 1

        if eq.last_maintenance_date and eq.maintenance_cycle_days:
            next_maintenance = eq.last_maintenance_date + timedelta(days=eq.maintenance_cycle_days)
            warn_date = next_maintenance - timedelta(days=7)
            if today >= warn_date:
                existing = (
                    db.query(Alert)
                    .filter(
                        Alert.equipment_id == eq.id,
                        Alert.alert_type == AlertType.maintenance,
                        Alert.is_resolved == False,
                    )
                    .first()
                )
                if not existing:
                    a = Alert(
                        equipment_id=eq.id,
                        point_id=eq.point_id,
                        alert_type=AlertType.maintenance,
                        message=f"设备 {eq.model}(ID:{eq.id}) 已到保养周期，上次保养 {eq.last_maintenance_date}，请安排保养",
                    )
                    db.add(a)
                    new_alerts += 1

    idle_threshold_days = 15
    idle_equipments = (
        db.query(Equipment)
        .filter(
            Equipment.status == EquipmentStatus.stopped,
            Equipment.status_changed_at != None,
        )
        .all()
    )
    for eq in idle_equipments:
        if eq.status_changed_at:
            idle_days = (datetime.now() - eq.status_changed_at).days
            if idle_days >= idle_threshold_days:
                existing = (
                    db.query(Alert)
                    .filter(
                        Alert.equipment_id == eq.id,
                        Alert.alert_type == AlertType.idle,
                        Alert.is_resolved == False,
                    )
                    .first()
                )
                if not existing:
                    a = Alert(
                        equipment_id=eq.id,
                        point_id=eq.point_id,
                        alert_type=AlertType.idle,
                        message=f"设备 {eq.model}(ID:{eq.id}) 已停用 {idle_days} 天，请排查原因",
                    )
                    db.add(a)
                    new_alerts += 1

    stopped_points = (
        db.query(DryingPoint)
        .filter(DryingPoint.idle_flag == True)
        .all()
    )
    for pt in stopped_points:
        stopped_equipments = (
            db.query(Equipment)
            .filter(Equipment.point_id == pt.id, Equipment.status == EquipmentStatus.stopped)
            .all()
        )
        for eq in stopped_equipments:
            if eq.status_changed_at:
                idle_days = (datetime.now() - eq.status_changed_at).days
                if idle_days >= idle_threshold_days:
                    existing = (
                        db.query(Alert)
                        .filter(
                            Alert.equipment_id == eq.id,
                            Alert.alert_type == AlertType.idle,
                            Alert.is_resolved == False,
                        )
                        .first()
                    )
                    if not existing:
                        a = Alert(
                            equipment_id=eq.id,
                            point_id=eq.point_id,
                            alert_type=AlertType.idle,
                            message=f"烘干点「{pt.name}」设备 {eq.model}(ID:{eq.id}) 已停用 {idle_days} 天，需排查",
                        )
                        db.add(a)
                        new_alerts += 1

    db.commit()
    return {"new_alerts": new_alerts, "detail": "检查完成"}


@router.get("/", response_model=List[AlertOut], summary="提醒列表")
def list_alerts(
    alert_type: AlertType | None = Query(None),
    is_resolved: bool | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(Alert)
    if alert_type:
        q = q.filter(Alert.alert_type == alert_type)
    if is_resolved is not None:
        q = q.filter(Alert.is_resolved == is_resolved)
    return q.order_by(Alert.created_at.desc()).offset(skip).limit(limit).all()


@router.put("/{alert_id}/resolve", response_model=AlertOut, summary="标记提醒已处理")
def resolve_alert(alert_id: int, data: AlertResolve, db: Session = Depends(get_db)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="提醒不存在")
    alert.is_resolved = data.is_resolved
    if data.is_resolved:
        alert.resolved_at = datetime.now()
    db.commit()
    db.refresh(alert)
    return alert
