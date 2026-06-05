from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import (
    TownshipHarvestForecast, DryingPoint, Equipment, EquipmentStatus
)
from app.schemas.schemas import (
    TownshipHarvestForecastCreate, TownshipHarvestForecastUpdate,
    TownshipHarvestForecastOut, DispatchSuggestionOut, DispatchSuggestionItem
)

router = APIRouter(prefix="/api/dispatch", tags=["麦收季调度"])


def _get_township_capacity(township: str, db: Session) -> float:
    capacity = (
        db.query(func.coalesce(func.sum(Equipment.daily_capacity_ton), 0))
        .join(DryingPoint, Equipment.point_id == DryingPoint.id)
        .filter(
            DryingPoint.township == township,
            Equipment.status != EquipmentStatus.scrapped,
            DryingPoint.idle_flag == False
        )
        .scalar()
    )
    return round(capacity, 2)


def _build_forecast_out(f: TownshipHarvestForecast, db: Session) -> TownshipHarvestForecastOut:
    expected_drying = round(f.expected_yield_ton * f.need_drying_ratio, 2)
    required_daily = round(expected_drying / f.drying_days, 2) if f.drying_days > 0 else 0
    current_cap = _get_township_capacity(f.township, db)
    gap = round(max(0, required_daily - current_cap), 2)

    return TownshipHarvestForecastOut(
        id=f.id, township=f.township, harvest_year=f.harvest_year,
        season=f.season, planting_area_mu=f.planting_area_mu,
        expected_yield_ton=f.expected_yield_ton, need_drying_ratio=f.need_drying_ratio,
        drying_days=f.drying_days, expected_drying_ton=expected_drying,
        required_daily_capacity=required_daily, current_capacity=current_cap,
        capacity_gap=gap, remark=f.remark,
        created_at=f.created_at, updated_at=f.updated_at
    )


@router.post("/forecast", response_model=TownshipHarvestForecastOut, summary="录入乡镇麦收预测")
def create_forecast(data: TownshipHarvestForecastCreate, db: Session = Depends(get_db)):
    existing = (
        db.query(TownshipHarvestForecast)
        .filter(
            TownshipHarvestForecast.township == data.township,
            TownshipHarvestForecast.harvest_year == data.harvest_year,
            TownshipHarvestForecast.season == data.season
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="该乡镇本年度该季预测已存在，请更新")

    forecast = TownshipHarvestForecast(**data.model_dump())
    db.add(forecast)
    db.commit()
    db.refresh(forecast)
    return _build_forecast_out(forecast, db)


@router.get("/forecast", response_model=List[TownshipHarvestForecastOut], summary="麦收预测列表")
def list_forecast(
    harvest_year: int | None = Query(None),
    season: str | None = Query(None),
    township: str | None = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(TownshipHarvestForecast)
    if harvest_year:
        q = q.filter(TownshipHarvestForecast.harvest_year == harvest_year)
    if season:
        q = q.filter(TownshipHarvestForecast.season == season)
    if township:
        q = q.filter(TownshipHarvestForecast.township == township)
    forecasts = q.order_by(TownshipHarvestForecast.harvest_year.desc(), TownshipHarvestForecast.township).all()
    return [_build_forecast_out(f, db) for f in forecasts]


@router.get("/forecast/{forecast_id}", response_model=TownshipHarvestForecastOut, summary="预测详情")
def get_forecast(forecast_id: int, db: Session = Depends(get_db)):
    f = db.query(TownshipHarvestForecast).filter(TownshipHarvestForecast.id == forecast_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="预测记录不存在")
    return _build_forecast_out(f, db)


@router.put("/forecast/{forecast_id}", response_model=TownshipHarvestForecastOut, summary="更新预测")
def update_forecast(forecast_id: int, data: TownshipHarvestForecastUpdate, db: Session = Depends(get_db)):
    f = db.query(TownshipHarvestForecast).filter(TownshipHarvestForecast.id == forecast_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="预测记录不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(f, k, v)
    db.commit()
    db.refresh(f)
    return _build_forecast_out(f, db)


@router.get("/suggestions", response_model=DispatchSuggestionOut, summary="麦收季调度建议")
def get_dispatch_suggestions(
    harvest_year: int = Query(..., description="麦收年份"),
    season: str = Query("麦收", description="季节"),
    avg_equipment_capacity: float = Query(15.0, ge=1, description="单台设备平均日烘干能力（吨）"),
    avg_point_capacity: float = Query(30.0, ge=1, description="新建烘干点平均日烘干能力（吨）"),
    db: Session = Depends(get_db),
):
    forecasts = (
        db.query(TownshipHarvestForecast)
        .filter(
            TownshipHarvestForecast.harvest_year == harvest_year,
            TownshipHarvestForecast.season == season
        )
        .all()
    )

    if not forecasts:
        raise HTTPException(status_code=404, detail="未找到本年度该季预测数据，请先录入")

    total_expected = 0.0
    total_current = 0.0
    total_gap = 0.0
    suggestions = []

    for f in forecasts:
        expected_drying = round(f.expected_yield_ton * f.need_drying_ratio, 2)
        required_daily = round(expected_drying / f.drying_days, 2) if f.drying_days > 0 else 0
        current_cap = _get_township_capacity(f.township, db)
        gap = round(max(0, required_daily - current_cap), 2)

        total_expected += expected_drying
        total_current += current_cap
        total_gap += gap

        if gap <= 0:
            priority = "低"
            suggestion_type = "无需新增"
            suggestion_detail = f"当前烘干能力{current_cap}吨/日，满足需求{required_daily}吨/日"
            equip_needed = 0
            point_needed = 0
        elif gap <= avg_equipment_capacity * 2:
            priority = "中"
            suggestion_type = "新增设备"
            equip_needed = max(1, int(gap / avg_equipment_capacity) + (1 if gap % avg_equipment_capacity > 0 else 0))
            point_needed = 0
            suggestion_detail = f"缺口{gap}吨/日，建议新增{equip_needed}台烘干设备（单台约{avg_equipment_capacity}吨/日）"
        elif gap <= avg_point_capacity:
            priority = "高"
            suggestion_type = "新建烘干点"
            equip_needed = int(avg_point_capacity / avg_equipment_capacity)
            point_needed = 1
            suggestion_detail = f"缺口{gap}吨/日，建议新建1个烘干点（约{avg_point_capacity}吨/日，配{equip_needed}台设备）"
        else:
            priority = "紧急"
            suggestion_type = "新建点+增设备"
            point_needed = int(gap / avg_point_capacity) + (1 if gap % avg_point_capacity > 0 else 0)
            equip_needed = point_needed * int(avg_point_capacity / avg_equipment_capacity)
            suggestion_detail = f"缺口{gap}吨/日，建议新建{point_needed}个烘干点，配套{equip_needed}台设备"

        suggestions.append(DispatchSuggestionItem(
            township=f.township,
            expected_drying_ton=expected_drying,
            current_capacity=current_cap,
            capacity_gap=gap,
            priority=priority,
            suggestion_type=suggestion_type,
            suggestion_detail=suggestion_detail,
            estimated_equipments_needed=equip_needed,
            estimated_points_needed=point_needed
        ))

    suggestions.sort(key=lambda x: x.capacity_gap, reverse=True)

    return DispatchSuggestionOut(
        harvest_year=harvest_year,
        season=season,
        total_expected_drying_ton=round(total_expected, 2),
        total_current_capacity=round(total_current, 2),
        total_capacity_gap=round(total_gap, 2),
        suggestions=suggestions
    )


@router.delete("/forecast/{forecast_id}", summary="删除预测记录")
def delete_forecast(forecast_id: int, db: Session = Depends(get_db)):
    f = db.query(TownshipHarvestForecast).filter(TownshipHarvestForecast.id == forecast_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="预测记录不存在")
    db.delete(f)
    db.commit()
    return {"detail": "已删除"}
