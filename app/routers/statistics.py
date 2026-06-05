from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import DryingPoint, Equipment, EquipmentStatus, EntityType, DailyReport, MaintenanceRecord, EquipmentHistory, HistoryEventType
from datetime import date, datetime

router = APIRouter(prefix="/api/statistics", tags=["统计"])


@router.get("/overview", summary="全市统计总览")
def overview(db: Session = Depends(get_db)):
    total_points = db.query(func.count(DryingPoint.id)).scalar()
    total_equipments = db.query(func.count(Equipment.id)).scalar()
    total_rated_capacity = (
        db.query(func.coalesce(func.sum(Equipment.daily_capacity_ton), 0))
        .filter(Equipment.status != EquipmentStatus.scrapped)
        .scalar()
    )

    normal_count = db.query(func.count(Equipment.id)).filter(Equipment.status == EquipmentStatus.normal).scalar()
    integrity_rate = round(normal_count / total_equipments * 100, 2) if total_equipments > 0 else 0

    entity_dist = (
        db.query(DryingPoint.entity_type, func.count(DryingPoint.id))
        .group_by(DryingPoint.entity_type)
        .all()
    )
    entity_distribution = {str(et.value if hasattr(et, 'value') else et): cnt for et, cnt in entity_dist}

    today = date.today()
    recent_reports = db.query(DailyReport).filter(DailyReport.report_date >= today).all()
    if not recent_reports:
        from datetime import timedelta
        latest_date = db.query(func.max(DailyReport.report_date)).scalar()
        if latest_date:
            recent_reports = db.query(DailyReport).filter(DailyReport.report_date == latest_date).all()

    if recent_reports:
        deduped = {}
        for r in recent_reports:
            key = (r.point_id, r.report_date)
            if key not in deduped:
                deduped[key] = r
            else:
                if r.created_at > deduped[key].created_at:
                    deduped[key] = r
        unique_reports = list(deduped.values())
        daily_actual = sum(r.actual_drying_ton for r in unique_reports)
        days_count = len(set(r.report_date for r in unique_reports))
    else:
        daily_actual = 0
        days_count = 0

    utilization_rate = round(daily_actual / (total_rated_capacity * days_count) * 100, 2) if total_rated_capacity > 0 and days_count > 0 else 0

    return {
        "total_points": total_points,
        "total_equipments": total_equipments,
        "total_rated_daily_capacity_ton": round(total_rated_capacity, 2),
        "utilization_rate_percent": utilization_rate,
        "entity_distribution": entity_distribution,
        "equipment_integrity_rate_percent": integrity_rate,
    }


@router.get("/by-township", summary="按乡镇统计烘干能力")
def by_township(db: Session = Depends(get_db)):
    rows = (
        db.query(
            DryingPoint.township,
            func.count(func.distinct(DryingPoint.id)),
            func.coalesce(func.sum(Equipment.daily_capacity_ton), 0),
            func.count(func.distinct(Equipment.id)),
        )
        .outerjoin(Equipment, DryingPoint.id == Equipment.point_id)
        .filter(
            (Equipment.status != EquipmentStatus.scrapped) | (Equipment.id.is_(None))
        )
        .group_by(DryingPoint.township)
        .all()
    )
    result = []
    for township, pts, cap, eqs in rows:
        result.append({
            "township": township,
            "point_count": pts,
            "equipment_count": eqs,
            "rated_daily_capacity_ton": round(cap, 2),
        })
    return result


@router.get("/by-entity-type", summary="按运营主体统计")
def by_entity_type(db: Session = Depends(get_db)):
    rows = (
        db.query(
            DryingPoint.entity_type,
            func.count(DryingPoint.id),
        )
        .group_by(DryingPoint.entity_type)
        .all()
    )
    total = sum(cnt for _, cnt in rows)
    result = []
    for et, cnt in rows:
        label = str(et.value if hasattr(et, 'value') else et)
        result.append({
            "entity_type": label,
            "count": cnt,
            "percent": round(cnt / total * 100, 2) if total > 0 else 0,
        })
    return result


@router.get("/equipment-status", summary="设备状态分布")
def equipment_status_stats(db: Session = Depends(get_db)):
    rows = (
        db.query(Equipment.status, func.count(Equipment.id))
        .group_by(Equipment.status)
        .all()
    )
    total = sum(cnt for _, cnt in rows)
    result = []
    for st, cnt in rows:
        label = str(st.value if hasattr(st, 'value') else st)
        result.append({
            "status": label,
            "count": cnt,
            "percent": round(cnt / total * 100, 2) if total > 0 else 0,
        })
    return result


@router.get("/maintenance-cost", summary="维护成本统计")
def maintenance_cost_stats(
    year: int | None = Query(None, description="年份，不填则统计全部"),
    db: Session = Depends(get_db),
):
    q = db.query(MaintenanceRecord)
    if year:
        q = q.filter(func.strftime("%Y", MaintenanceRecord.maintenance_date) == str(year))
    records = q.all()

    total = sum(m.total_cost for m in records)
    by_type = {}
    for m in records:
        t = str(m.maintenance_type.value if hasattr(m.maintenance_type, 'value') else m.maintenance_type)
        by_type[t] = by_type.get(t, 0) + m.total_cost

    by_township = {}
    for m in records:
        eq = db.query(Equipment).filter(Equipment.id == m.equipment_id).first()
        if eq:
            pt = db.query(DryingPoint).filter(DryingPoint.id == eq.point_id).first()
            if pt:
                by_township[pt.township] = by_township.get(pt.township, 0) + m.total_cost

    yearly_cost = {}
    for m in records:
        y = str(m.maintenance_date.year)
        yearly_cost[y] = yearly_cost.get(y, 0) + m.total_cost

    return {
        "year": year if year else "全部",
        "total_maintenance_cost": round(total, 2),
        "by_type": {k: round(v, 2) for k, v in by_type.items()},
        "by_township": {k: round(v, 2) for k, v in by_township.items()},
        "yearly_trend": {k: round(v, 2) for k, v in sorted(yearly_cost.items())},
    }


@router.get("/equipment-lifecycle", summary="设备生命周期统计")
def equipment_lifecycle_stats(db: Session = Depends(get_db)):
    total = db.query(func.count(Equipment.id)).scalar()
    scrapped = db.query(func.count(Equipment.id)).filter(Equipment.status == EquipmentStatus.scrapped).scalar()

    events_count = (
        db.query(EquipmentHistory.event_type, func.count(EquipmentHistory.id))
        .group_by(EquipmentHistory.event_type)
        .all()
    )
    events_dist = {}
    for et, cnt in events_count:
        label = str(et.value if hasattr(et, 'value') else et)
        events_dist[label] = cnt

    avg_lifespan_days = None
    scrapped_eqs = db.query(Equipment).filter(Equipment.status == EquipmentStatus.scrapped).all()
    if scrapped_eqs:
        lifespans = []
        for eq in scrapped_eqs:
            if eq.purchase_date and eq.status_changed_at:
                lifespan = (eq.status_changed_at.date() - eq.purchase_date).days
                lifespans.append(lifespan)
        if lifespans:
            avg_lifespan_days = int(sum(lifespans) / len(lifespans))

    return {
        "total_equipment": total,
        "scrapped_count": scrapped,
        "active_count": total - scrapped,
        "events_distribution": events_dist,
        "avg_lifespan_days": avg_lifespan_days,
    }


@router.get("/transfer-stats", summary="设备调拨统计")
def transfer_stats(
    year: int | None = Query(None),
    db: Session = Depends(get_db),
):
    from app.models.models import EquipmentTransfer, TransferStatus
    q = db.query(EquipmentTransfer)
    if year:
        q = q.filter(func.strftime("%Y", EquipmentTransfer.transfer_date) == str(year))

    total = q.count()
    completed = q.filter(EquipmentTransfer.status == TransferStatus.completed).count()
    pending = q.filter(EquipmentTransfer.status == TransferStatus.pending).count()
    cancelled = q.filter(EquipmentTransfer.status == TransferStatus.cancelled).count()

    by_township_out = {}
    by_township_in = {}
    for t in q.filter(EquipmentTransfer.status == TransferStatus.completed).all():
        from_pt = db.query(DryingPoint).filter(DryingPoint.id == t.from_point_id).first()
        to_pt = db.query(DryingPoint).filter(DryingPoint.id == t.to_point_id).first()
        if from_pt:
            by_township_out[from_pt.township] = by_township_out.get(from_pt.township, 0) + 1
        if to_pt:
            by_township_in[to_pt.township] = by_township_in.get(to_pt.township, 0) + 1

    return {
        "year": year if year else "全部",
        "total_transfers": total,
        "completed": completed,
        "pending": pending,
        "cancelled": cancelled,
        "by_township_out": by_township_out,
        "by_township_in": by_township_in,
    }
