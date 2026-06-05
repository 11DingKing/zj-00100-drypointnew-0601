from fastapi import FastAPI
from app.database import engine, Base
from app.models.models import DryingPoint, Equipment, DailyReport, Alert, ServiceProvider, EquipmentHistory, MaintenanceRecord, EquipmentTransfer, TownshipHarvestForecast
from fastapi.staticfiles import StaticFiles
from app.routers import points, equipments, reports, alerts, export, statistics, service_providers, history, maintenance, transfers, dispatch

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="粮食烘干资产管理系统",
    description="管理全市烘干点与设备资产、设备全生命周期履历、保养维修成本、设备调拨、麦收季调度、每日上报、异常检测、提醒排查、统计导出",
    version="2.0.0",
)

import os
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app", "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

app.include_router(points.router)
app.include_router(equipments.router)
app.include_router(reports.router)
app.include_router(alerts.router)
app.include_router(export.router)
app.include_router(statistics.router)
app.include_router(service_providers.router)
app.include_router(history.router)
app.include_router(maintenance.router)
app.include_router(transfers.router)
app.include_router(dispatch.router)


@app.get("/", summary="系统首页")
def root():
    return {"system": "粮食烘干资产管理系统", "version": "1.0.0", "docs": "/docs"}
