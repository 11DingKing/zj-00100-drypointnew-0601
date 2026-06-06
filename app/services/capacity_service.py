import enum
from datetime import date, datetime
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.models import (
    DryingPoint, Equipment, EquipmentStatus, DailyReport,
)


class CapacityScope(str, enum.Enum):
    REGISTERED = "registered"
    OPERABLE = "operable"
    DISPATCH = "dispatch"


@dataclass
class CapacitySummary:
    equipment_count: int
    rated_daily_capacity_ton: float
    normal_count: int = 0
    integrity_rate_percent: float = 0.0

    def __post_init__(self):
        if self.equipment_count > 0:
            self.integrity_rate_percent = round(
                self.normal_count / self.equipment_count * 100, 2
            )
        else:
            self.integrity_rate_percent = 0.0


@dataclass
class UtilizationSummary:
    total_actual_ton: float
    total_operating_hours: float
    days: int
    daily_avg_ton: float
    rated_daily_capacity_ton: float
    utilization_rate_percent: float


def _apply_scope_filter(query, scope: CapacityScope):
    if scope == CapacityScope.REGISTERED:
        return query.filter(Equipment.status != EquipmentStatus.scrapped)
    elif scope == CapacityScope.OPERABLE:
        return query.filter(Equipment.status == EquipmentStatus.normal)
    elif scope == CapacityScope.DISPATCH:
        return (
            query
            .join(DryingPoint, Equipment.point_id == DryingPoint.id)
            .filter(
                Equipment.status != EquipmentStatus.scrapped,
                DryingPoint.idle_flag == False,
            )
        )
    return query


def summarize_point_capacity(
    db: Session,
    point_id: int,
    scope: CapacityScope = CapacityScope.REGISTERED,
) -> CapacitySummary:
    base = db.query(Equipment).filter(Equipment.point_id == point_id)
    filtered = _apply_scope_filter(base, scope)
    total_cap = filtered.with_entities(
        func.coalesce(func.sum(Equipment.daily_capacity_ton), 0)
    ).scalar()
    eq_count = filtered.count()
    normal_count = (
        base.filter(Equipment.status == EquipmentStatus.normal).count()
        if scope != CapacityScope.OPERABLE else eq_count
    )
    return CapacitySummary(
        equipment_count=eq_count,
        rated_daily_capacity_ton=round(total_cap, 2),
        normal_count=normal_count,
    )


def summarize_township_capacity(
    db: Session,
    township: str,
    scope: CapacityScope = CapacityScope.REGISTERED,
) -> CapacitySummary:
    base = db.query(Equipment).join(DryingPoint).filter(DryingPoint.township == township)
    filtered = _apply_scope_filter(base, scope)
    total_cap = filtered.with_entities(
        func.coalesce(func.sum(Equipment.daily_capacity_ton), 0)
    ).scalar()
    eq_count = filtered.count()
    normal_count = (
        base.filter(Equipment.status == EquipmentStatus.normal).count()
        if scope != CapacityScope.OPERABLE else eq_count
    )
    return CapacitySummary(
        equipment_count=eq_count,
        rated_daily_capacity_ton=round(total_cap, 2),
        normal_count=normal_count,
    )


def summarize_city_capacity(
    db: Session,
    scope: CapacityScope = CapacityScope.REGISTERED,
) -> CapacitySummary:
    base = db.query(Equipment)
    filtered = _apply_scope_filter(base, scope)
    total_cap = filtered.with_entities(
        func.coalesce(func.sum(Equipment.daily_capacity_ton), 0)
    ).scalar()
    eq_count = filtered.count()
    total_all = db.query(func.count(Equipment.id)).scalar()
    normal_count = db.query(func.count(Equipment.id)).filter(
        Equipment.status == EquipmentStatus.normal
    ).scalar()
    return CapacitySummary(
        equipment_count=total_all if scope == CapacityScope.REGISTERED else eq_count,
        rated_daily_capacity_ton=round(total_cap, 2),
        normal_count=normal_count,
    )


def list_township_capacities(
    db: Session,
    scope: CapacityScope = CapacityScope.REGISTERED,
) -> list[dict]:
    base = (
        db.query(
            DryingPoint.township,
            func.count(func.distinct(DryingPoint.id)),
            func.count(func.distinct(Equipment.id)),
        )
        .outerjoin(Equipment, DryingPoint.id == Equipment.point_id)
    )
    if scope == CapacityScope.DISPATCH:
        base = base.filter(DryingPoint.idle_flag == False)

    rows = base.group_by(DryingPoint.township).all()

    result = []
    for township, point_cnt, eq_cnt in rows:
        cap_summary = summarize_township_capacity(db, township, scope)
        result.append({
            "township": township,
            "point_count": point_cnt,
            "equipment_count": eq_cnt if scope == CapacityScope.REGISTERED else cap_summary.equipment_count,
            "rated_daily_capacity_ton": cap_summary.rated_daily_capacity_ton,
        })
    return result


def _dedup_reports(reports: list[DailyReport]) -> list[DailyReport]:
    deduped = {}
    for r in reports:
        key = (r.point_id, r.report_date)
        if key not in deduped:
            deduped[key] = r
        else:
            if r.created_at > deduped[key].created_at:
                deduped[key] = r
    return list(deduped.values())


def summarize_point_utilization(
    db: Session,
    point_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
) -> UtilizationSummary:
    q = db.query(DailyReport).filter(DailyReport.point_id == point_id)
    if start_date:
        q = q.filter(DailyReport.report_date >= start_date)
    if end_date:
        q = q.filter(DailyReport.report_date <= end_date)
    reports = _dedup_reports(q.all())
    return _compute_utilization(reports, summarize_point_capacity(
        db, point_id, CapacityScope.OPERABLE
    ).rated_daily_capacity_ton)


def summarize_township_utilization(
    db: Session,
    township: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> UtilizationSummary:
    q = db.query(DailyReport)
    if township:
        point_ids = [r[0] for r in db.query(DryingPoint.id).filter(
            DryingPoint.township == township
        ).all()]
        q = q.filter(DailyReport.point_id.in_(point_ids))
    if start_date:
        q = q.filter(DailyReport.report_date >= start_date)
    if end_date:
        q = q.filter(DailyReport.report_date <= end_date)
    reports = _dedup_reports(q.all())
    cap = (
        summarize_township_capacity(db, township, CapacityScope.OPERABLE).rated_daily_capacity_ton
        if township
        else summarize_city_capacity(db, CapacityScope.OPERABLE).rated_daily_capacity_ton
    )
    return _compute_utilization(reports, cap)


def summarize_city_utilization(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
) -> UtilizationSummary:
    return summarize_township_utilization(db, None, start_date, end_date)


def _compute_utilization(
    reports: list[DailyReport],
    rated_capacity: float,
) -> UtilizationSummary:
    if not reports:
        return UtilizationSummary(
            total_actual_ton=0,
            total_operating_hours=0,
            days=0,
            daily_avg_ton=0,
            rated_daily_capacity_ton=round(rated_capacity, 2),
            utilization_rate_percent=0,
        )
    total_actual = sum(r.actual_drying_ton for r in reports)
    total_hours = sum(r.operating_hours for r in reports)
    days = len(set(r.report_date for r in reports))
    utilization = (
        round(total_actual / (rated_capacity * days) * 100, 2)
        if rated_capacity > 0 and days > 0
        else 0
    )
    return UtilizationSummary(
        total_actual_ton=round(total_actual, 2),
        total_operating_hours=round(total_hours, 2),
        days=days,
        daily_avg_ton=round(total_actual / days, 2) if days > 0 else 0,
        rated_daily_capacity_ton=round(rated_capacity, 2),
        utilization_rate_percent=utilization,
    )
