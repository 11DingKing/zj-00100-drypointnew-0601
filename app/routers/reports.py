from datetime import date
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import DailyReport, DryingPoint
from app.schemas.schemas import DailyReportCreate, DailyReportOut
from app.services.report_rules import judge_report_anomaly
from app.services.capacity_service import (
    summarize_township_utilization,
)

router = APIRouter(prefix="/api/reports", tags=["每日上报"])


@router.post("/", response_model=DailyReportOut, summary="上报当日烘干量")
def create_report(data: DailyReportCreate, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == data.point_id).first()
    if not point:
        raise HTTPException(status_code=400, detail="烘干点不存在")

    judgement = judge_report_anomaly(db, data.point_id, data.actual_drying_ton)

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
        existing.is_anomaly = judgement.is_anomaly
        existing.anomaly_note = judgement.note
        db.commit()
        db.refresh(existing)
        return existing

    report = DailyReport(
        point_id=data.point_id,
        report_date=data.report_date,
        actual_drying_ton=data.actual_drying_ton,
        operating_hours=data.operating_hours,
        is_anomaly=judgement.is_anomaly,
        anomaly_note=judgement.note,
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
    util = summarize_township_utilization(db, township, start_date, end_date)
    return {
        "total_actual_ton": util.total_actual_ton,
        "total_operating_hours": util.total_operating_hours,
        "days": util.days,
        "daily_avg_ton": util.daily_avg_ton,
        "rated_daily_capacity_ton": util.rated_daily_capacity_ton,
        "utilization_rate_percent": util.utilization_rate_percent,
    }
