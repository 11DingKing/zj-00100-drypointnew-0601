import io
from typing import List
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.models import DryingPoint, Equipment, EquipmentStatus, EntityType, DailyReport, EquipmentHistory, MaintenanceRecord, ServiceProvider
from app.services.capacity_service import summarize_township_capacity, CapacityScope
from openpyxl import Workbook

router = APIRouter(prefix="/api/export", tags=["导出"])


@router.get("/township", summary="导出某乡镇烘干能力家底")
def export_township(
    township: str = Query(..., description="乡镇名称"),
    db: Session = Depends(get_db),
):
    points = (
        db.query(DryingPoint)
        .filter(DryingPoint.township == township)
        .all()
    )
    if not points:
        return {"detail": "该乡镇暂无烘干点数据"}

    wb = Workbook()
    ws = wb.active
    ws.title = "烘干能力家底"

    ws.append([
        "烘干点名称", "乡镇", "运营主体类型", "运营主体名称",
        "占地(亩)", "仓容(吨)", "投用日期", "停用标记",
        "设备型号", "日处理能力(吨)", "补贴金额(元)",
        "保修到期日", "设备状态",
    ])

    for pt in points:
        equipments = db.query(Equipment).filter(Equipment.point_id == pt.id).all()
        if equipments:
            for eq in equipments:
                ws.append([
                    pt.name, pt.township, pt.entity_type.value if hasattr(pt.entity_type, 'value') else pt.entity_type,
                    pt.entity_name, pt.area_mu, pt.storage_capacity_ton,
                    str(pt.commissioning_date) if pt.commissioning_date else "",
                    "是" if pt.idle_flag else "否",
                    eq.model, eq.daily_capacity_ton, eq.subsidy_amount,
                    str(eq.warranty_expiry) if eq.warranty_expiry else "",
                    eq.status.value if hasattr(eq.status, 'value') else eq.status,
                ])
        else:
            ws.append([
                pt.name, pt.township, pt.entity_type.value if hasattr(pt.entity_type, 'value') else pt.entity_type,
                pt.entity_name, pt.area_mu, pt.storage_capacity_ton,
                str(pt.commissioning_date) if pt.commissioning_date else "",
                "是" if pt.idle_flag else "否",
                "", "", "", "", "",
            ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={township}_烘干能力家底.xlsx"},
    )


@router.get("/equipment-resume", summary="导出设备完整履历本")
def export_equipment_resume(
    equipment_id: int = Query(..., description="设备ID"),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        return {"detail": "设备不存在"}
    pt = db.query(DryingPoint).filter(DryingPoint.id == eq.point_id).first()

    wb = Workbook()

    ws1 = wb.active
    ws1.title = "设备基本信息"
    ws1.append(["资产编号", eq.asset_no or ""])
    ws1.append(["设备型号", eq.model])
    ws1.append(["生产厂家", eq.manufacturer or ""])
    ws1.append(["序列号", eq.serial_no or ""])
    ws1.append(["所属烘干点", pt.name if pt else ""])
    ws1.append(["所属乡镇", pt.township if pt else ""])
    ws1.append(["日烘干能力(吨)", eq.daily_capacity_ton])
    ws1.append(["购置金额(元)", eq.purchase_amount])
    ws1.append(["补贴金额(元)", eq.subsidy_amount])
    ws1.append(["购置日期", str(eq.purchase_date) if eq.purchase_date else ""])
    ws1.append(["安装日期", str(eq.install_date) if eq.install_date else ""])
    ws1.append(["保修到期日", str(eq.warranty_expiry) if eq.warranty_expiry else ""])
    ws1.append(["当前状态", eq.status.value if hasattr(eq.status, 'value') else eq.status])
    ws1.append(["成本预警阈值(元)", eq.cost_warning_threshold])

    ws2 = wb.create_sheet("履历记录")
    ws2.append(["日期", "事件类型", "所在烘干点", "操作人", "备注"])
    history = (
        db.query(EquipmentHistory)
        .filter(EquipmentHistory.equipment_id == equipment_id)
        .order_by(EquipmentHistory.event_date.asc())
        .all()
    )
    for h in history:
        point_name = ""
        if h.point_id:
            hpt = db.query(DryingPoint).filter(DryingPoint.id == h.point_id).first()
            if hpt:
                point_name = hpt.name
        event_type = str(h.event_type.value if hasattr(h.event_type, 'value') else h.event_type)
        ws2.append([str(h.event_date), event_type, point_name, h.operator or "", h.remark or ""])

    ws3 = wb.create_sheet("保养维修记录")
    ws3.append(["日期", "类型", "服务商", "人工费(元)", "配件费(元)", "其他费用(元)", "总费用(元)", "内容", "更换配件", "操作人", "下次保养日期"])
    maintenances = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.equipment_id == equipment_id)
        .order_by(MaintenanceRecord.maintenance_date.asc())
        .all()
    )
    for m in maintenances:
        provider_name = ""
        if m.provider_id:
            sp = db.query(ServiceProvider).filter(ServiceProvider.id == m.provider_id).first()
            if sp:
                provider_name = sp.name
        mt = str(m.maintenance_type.value if hasattr(m.maintenance_type, 'value') else m.maintenance_type)
        ws3.append([
            str(m.maintenance_date), mt, provider_name,
            m.labor_cost, m.parts_cost, m.other_cost, m.total_cost,
            m.content or "", m.parts_changed or "", m.operator or "",
            str(m.next_maintenance_date) if m.next_maintenance_date else ""
        ])

    total_cost = sum(m.total_cost for m in maintenances)
    ws3.append([])
    ws3.append(["累计维护成本", "", "", "", "", "", total_cost, "", "", "", ""])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"设备{equipment_id}_{eq.model}_履历本.xlsx"
    encoded_filename = filename.encode('utf-8').decode('latin-1')
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={encoded_filename}"},
    )


@router.get("/maintenance-cost", summary="导出维护成本汇总")
def export_maintenance_cost(
    year: int | None = Query(None, description="年份，不填则导出全部"),
    db: Session = Depends(get_db),
):
    wb = Workbook()
    ws = wb.active
    ws.title = "维护成本汇总"
    ws.append([
        "设备ID", "资产编号", "设备型号", "所属烘干点", "所属乡镇",
        "累计维护成本(元)", "成本阈值(元)", "是否超阈值", "建议"
    ])

    from app.models.models import MaintenanceType, MaintenanceRecord
    from app.schemas.schemas import MaintenanceCostSummary

    equipments = db.query(Equipment).filter(Equipment.status != EquipmentStatus.scrapped).all()
    for eq in equipments:
        q = db.query(MaintenanceRecord).filter(MaintenanceRecord.equipment_id == eq.id)
        if year:
            q = q.filter(func.strftime("%Y", MaintenanceRecord.maintenance_date) == str(year))
        records = q.all()
        total_cost = sum(m.total_cost for m in records)
        exceeds = total_cost > eq.cost_warning_threshold
        suggestion = "正常"
        if exceeds:
            suggestion = f"维护成本{total_cost:.2f}元超过阈值{eq.cost_warning_threshold:.2f}元，建议评估更新"
        if eq.status == EquipmentStatus.stopped:
            suggestion = "设备已停用"

        pt = db.query(DryingPoint).filter(DryingPoint.id == eq.point_id).first()
        ws.append([
            eq.id, eq.asset_no or "", eq.model,
            pt.name if pt else "", pt.township if pt else "",
            round(total_cost, 2), eq.cost_warning_threshold,
            "是" if exceeds else "否", suggestion
        ])

    ws2 = wb.create_sheet("费用明细")
    ws2.append([
        "日期", "设备型号", "类型", "服务商", "人工费", "配件费",
        "其他费用", "总费用", "内容", "操作人"
    ])
    q2 = db.query(MaintenanceRecord)
    if year:
        q2 = q2.filter(func.strftime("%Y", MaintenanceRecord.maintenance_date) == str(year))
    for m in q2.order_by(MaintenanceRecord.maintenance_date.desc()).all():
        eq = db.query(Equipment).filter(Equipment.id == m.equipment_id).first()
        provider_name = ""
        if m.provider_id:
            sp = db.query(ServiceProvider).filter(ServiceProvider.id == m.provider_id).first()
            if sp:
                provider_name = sp.name
        mt = str(m.maintenance_type.value if hasattr(m.maintenance_type, 'value') else m.maintenance_type)
        ws2.append([
            str(m.maintenance_date), eq.model if eq else "", mt, provider_name,
            m.labor_cost, m.parts_cost, m.other_cost, m.total_cost,
            m.content or "", m.operator or ""
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"维护成本汇总_{year if year else '全部'}.xlsx"
    encoded_filename = filename.encode('utf-8').decode('latin-1')
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={encoded_filename}"},
    )


def _get_township_capacity(township: str, db: Session) -> float:
    cap = summarize_township_capacity(db, township, CapacityScope.DISPATCH)
    return cap.rated_daily_capacity_ton


@router.get("/dispatch-suggestions", summary="导出麦收季调度建议")
def export_dispatch_suggestions(
    harvest_year: int = Query(..., description="麦收年份"),
    season: str = Query("麦收"),
    db: Session = Depends(get_db),
):
    from app.models.models import TownshipHarvestForecast

    forecasts = (
        db.query(TownshipHarvestForecast)
        .filter(
            TownshipHarvestForecast.harvest_year == harvest_year,
            TownshipHarvestForecast.season == season
        )
        .all()
    )

    if not forecasts:
        return {"detail": "未找到预测数据"}

    wb = Workbook()
    ws = wb.active
    ws.title = "调度建议"
    ws.append([
        "乡镇", "种植面积(亩)", "预计产量(吨)", "需烘干比例",
        "预计需烘干(吨)", "烘干天数", "需日烘干能力(吨/日)",
        "现有日烘干能力(吨/日)", "缺口(吨/日)",
        "优先级", "建议类型", "建议详情",
        "需新增设备数", "需新建烘干点数"
    ])

    total_expected = 0.0
    total_current = 0.0
    total_gap = 0.0

    avg_equipment_capacity = 15.0
    avg_point_capacity = 30.0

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
            suggestion_detail = f"缺口{gap}吨/日，建议新增{equip_needed}台烘干设备"
        elif gap <= avg_point_capacity:
            priority = "高"
            suggestion_type = "新建烘干点"
            equip_needed = int(avg_point_capacity / avg_equipment_capacity)
            point_needed = 1
            suggestion_detail = f"缺口{gap}吨/日，建议新建1个烘干点"
        else:
            priority = "紧急"
            suggestion_type = "新建点+增设备"
            point_needed = int(gap / avg_point_capacity) + (1 if gap % avg_point_capacity > 0 else 0)
            equip_needed = point_needed * int(avg_point_capacity / avg_equipment_capacity)
            suggestion_detail = f"缺口{gap}吨/日，建议新建{point_needed}个烘干点，配套{equip_needed}台设备"

        ws.append([
            f.township, f.planting_area_mu, f.expected_yield_ton,
            f"{f.need_drying_ratio * 100}%",
            expected_drying, f.drying_days, required_daily,
            current_cap, gap, priority, suggestion_type,
            suggestion_detail, equip_needed, point_needed
        ])

    ws.append([])
    total_equip = sum([row[12].value for row in ws.iter_rows(min_row=2, max_row=ws.max_row) if row[12].value and isinstance(row[12].value, (int, float))])
    total_points = sum([row[13].value for row in ws.iter_rows(min_row=2, max_row=ws.max_row) if row[13].value and isinstance(row[13].value, (int, float))])
    ws.append(["全市合计", "", "", "", round(total_expected, 2), "", "", round(total_current, 2), round(total_gap, 2), "", "", "", total_equip, total_points])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    filename = f"{harvest_year}年{season}调度建议.xlsx"
    encoded_filename = filename.encode('utf-8').decode('latin-1')
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={encoded_filename}"},
    )
