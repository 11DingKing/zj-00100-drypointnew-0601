from datetime import date
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import DailyReport, Equipment, DryingPoint, EquipmentStatus
from app.schemas.schemas import DailyReportCreate, DailyReportOut

router = APIRouter(prefix="/api/reports", tags=["每日上报"])


@router.post("/", response_model=DailyReportOut, summary="上报当日烘干量")
def create_report(data: DailyReportCreate, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == data.point_id).first()
    if not point:
        raise HTTPException(status_code=400, detail="烘干点不存在")

    total_capacity = (
        db.query(func.coalesce(func.sum(Equipment.daily_capacity_ton), 0))
        .filter(
            Equipment.point_id == data.point_id,
            Equipment.status == EquipmentStatus.normal,
        )
        .scalar()
    )

    is_anomaly = False
    anomaly_note = None
    if total_capacity > 0 and data.actual_drying_ton > total_capacity:
        is_anomaly = True
        anomaly_note = (
            f"上报量 {data.actual_drying_ton} 吨超过该点设备额定日烘干能力 {total_capacity} 吨，需核实"
        )

    existing = (
        db.query(DailyReport)
        .filter(
            DailyReport.point_id == data.point_id,
            DailyReport.report_date == data.report_date,
        )
        .first()
    )

    if existing:
        existing.actual_drying_ton = data.actual_drying_ton
        existing.operating_hours = data.operating_hours
        existing.is_anomaly = is_anomaly
        existing.anomaly_note = anomaly_note
        db.commit()
        db.refresh(existing)
        return existing

    report = DailyReport(
        point_id=data.point_id,
        report_date=data.report_date,
        actual_drying_ton=data.actual_drying_ton,
        operating_hours=data.operating_hours,
        is_anomaly=is_anomaly,
        anomaly_note=anomaly_note,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/", response_model=List[DailyReportOut], summary="上报记录查询")
def list_reports(
    point_id: int | None = Query(None),
    township: str | None = Query(None),
    report_date: date | None = Query(None),
    is_anomaly: bool | None = Query(None, description="仅看异常数据"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(DailyReport)
    if point_id:
        q = q.filter(DailyReport.point_id == point_id)
    if report_date:
        q = q.filter(DailyReport.report_date == report_date)
    if is_anomaly is not None:
        q = q.filter(DailyReport.is_anomaly == is_anomaly)
    if township:
        q = q.join(DryingPoint).filter(DryingPoint.township == township)
    return q.order_by(DailyReport.report_date.desc()).offset(skip).limit(limit).all()


@router.get("/anomalies", response_model=List[DailyReportOut], summary="异常数据列表")
def list_anomalies(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    return (
        db.query(DailyReport)
        .filter(DailyReport.is_anomaly == True)
        .order_by(DailyReport.report_date.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/cumulative", summary="滚动累计日烘干能力发挥情况")
def cumulative(
    township: str | None = Query(None, description="按乡镇汇总"),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(DailyReport)
    if start_date:
        q = q.filter(DailyReport.report_date >= start_date)
    if end_date:
        q = q.filter(DailyReport.report_date <= end_date)

    if township:
        point_ids = [
            r[0]
            for r in db.query(DryingPoint.id)
            .filter(DryingPoint.township == township)
            .all()
        ]
        q = q.filter(DailyReport.point_id.in_(point_ids))

    reports = q.all()
    if not reports:
        return {"total_actual_ton": 0, "total_operating_hours": 0, "days": 0, "daily_avg_ton": 0}

    deduped = {}
    for r in reports:
        key = (r.point_id, r.report_date)
        if key not in deduped:
            deduped[key] = r
        else:
            if r.created_at > deduped[key].created_at:
                deduped[key] = r

    unique_reports = list(deduped.values())
    total_actual = sum(r.actual_drying_ton for r in unique_reports)
    total_hours = sum(r.operating_hours for r in unique_reports)
    days = len(set(r.report_date for r in unique_reports))

    if township:
        rated = (
            db.query(func.coalesce(func.sum(Equipment.daily_capacity_ton), 0))
            .join(DryingPoint)
            .filter(
                DryingPoint.township == township,
                Equipment.status == EquipmentStatus.normal,
            )
            .scalar()
        )
    else:
        rated = (
            db.query(func.coalesce(func.sum(Equipment.daily_capacity_ton), 0))
            .filter(Equipment.status == EquipmentStatus.normal)
            .scalar()
        )

    utilization = round(total_actual / (rated * days) * 100, 2) if rated > 0 and days > 0 else 0

    return {
        "total_actual_ton": round(total_actual, 2),
        "total_operating_hours": round(total_hours, 2),
        "days": days,
        "daily_avg_ton": round(total_actual / days, 2) if days > 0 else 0,
        "rated_daily_capacity_ton": round(rated, 2),
        "utilization_rate_percent": utilization,
    }
