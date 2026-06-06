from dataclasses import dataclass
from sqlalchemy.orm import Session
from app.services.capacity_service import (
    summarize_point_capacity,
    CapacityScope,
)


@dataclass
class AnomalyJudgement:
    is_anomaly: bool
    note: str | None
    point_capacity_ton: float
    reported_ton: float


def judge_report_anomaly(
    db: Session,
    point_id: int,
    actual_drying_ton: float,
) -> AnomalyJudgement:
    cap_summary = summarize_point_capacity(db, point_id, CapacityScope.OPERABLE)
    total_capacity = cap_summary.rated_daily_capacity_ton

    if total_capacity > 0 and actual_drying_ton > total_capacity:
        return AnomalyJudgement(
            is_anomaly=True,
            note=(
                f"上报量 {actual_drying_ton} 吨超过该点设备额定日烘干能力 "
                f"{total_capacity} 吨，需核实"
            ),
            point_capacity_ton=total_capacity,
            reported_ton=actual_drying_ton,
        )

    return AnomalyJudgement(
        is_anomaly=False,
        note=None,
        point_capacity_ton=total_capacity,
        reported_ton=actual_drying_ton,
    )
