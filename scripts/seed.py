import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, timedelta
from app.database import SessionLocal, engine, Base
from app.models.models import (
    DryingPoint, Equipment, DailyReport, Alert,
    EntityType, EquipmentStatus, ServiceProvider,
    EquipmentHistory, MaintenanceRecord, EquipmentTransfer,
    TownshipHarvestForecast, HistoryEventType, MaintenanceType, TransferStatus,
)
import random

Base.metadata.create_all(bind=engine)

db = SessionLocal()

TOWNSHIPS = ["张集镇", "李庄镇", "王寨镇", "刘河镇", "陈坪镇", "赵湾镇", "孙店镇", "周岗镇"]

POINT_TEMPLATES = [
    {"name": "金穗烘干中心", "entity_type": EntityType.cooperative, "entity_name": "金穗农机合作社", "area_mu": 15, "storage_capacity_ton": 800},
    {"name": "丰收烘干服务站", "entity_type": EntityType.cooperative, "entity_name": "丰收种植合作社", "area_mu": 12, "storage_capacity_ton": 600},
    {"name": "绿野烘干点", "entity_type": EntityType.large_farmer, "entity_name": "王建国", "area_mu": 8, "storage_capacity_ton": 300},
    {"name": "沃土烘干站", "entity_type": EntityType.enterprise, "entity_name": "沃土农业科技公司", "area_mu": 20, "storage_capacity_ton": 1200},
    {"name": "润禾烘干中心", "entity_type": EntityType.cooperative, "entity_name": "润禾粮食合作社", "area_mu": 18, "storage_capacity_ton": 1000},
    {"name": "大地烘干服务点", "entity_type": EntityType.large_farmer, "entity_name": "李德贵", "area_mu": 10, "storage_capacity_ton": 400},
    {"name": "金仓烘干站", "entity_type": EntityType.enterprise, "entity_name": "金仓粮油公司", "area_mu": 25, "storage_capacity_ton": 1500},
    {"name": "禾丰烘干点", "entity_type": EntityType.cooperative, "entity_name": "禾丰农服合作社", "area_mu": 14, "storage_capacity_ton": 700},
    {"name": "谷香烘干中心", "entity_type": EntityType.large_farmer, "entity_name": "张有福", "area_mu": 9, "storage_capacity_ton": 350},
    {"name": "万顷烘干服务站", "entity_type": EntityType.enterprise, "entity_name": "万顷农业发展公司", "area_mu": 22, "storage_capacity_ton": 1300},
]

EQUIPMENT_MODELS = [
    ("5H-15", 15), ("5H-20", 20), ("5H-30", 30), ("5H-50", 50),
    ("DLG-10", 10), ("DLG-25", 25), ("DLG-40", 40),
    ("GH-60", 60), ("GH-80", 80), ("GH-100", 100),
]

if db.query(DryingPoint).count() > 0:
    print("数据库已有数据，跳过种子数据初始化")
    db.close()
    sys.exit(0)

points_data = []
for i, township in enumerate(TOWNSHIPS):
    num_points = random.randint(2, 4)
    for j in range(num_points):
        tpl = POINT_TEMPLATES[(i * 3 + j) % len(POINT_TEMPLATES)]
        pt = DryingPoint(
            name=f"{township}{tpl['name']}",
            township=township,
            entity_type=tpl["entity_type"],
            entity_name=tpl["entity_name"],
            area_mu=tpl["area_mu"],
            storage_capacity_ton=tpl["storage_capacity_ton"],
            commissioning_date=date(2023, random.randint(1, 6), random.randint(1, 28)),
            idle_flag=False,
        )
        db.add(pt)
        db.flush()
        points_data.append(pt)

db.commit()

for pt in points_data:
    num_eq = random.randint(1, 3)
    for k in range(num_eq):
        model_name, model_cap = random.choice(EQUIPMENT_MODELS)
        subsidy = round(random.uniform(2, 15), 2)
        warranty = date.today() + timedelta(days=random.randint(-30, 365))
        status = EquipmentStatus.normal if random.random() > 0.15 else EquipmentStatus.stopped
        eq = Equipment(
            point_id=pt.id,
            model=model_name,
            daily_capacity_ton=model_cap,
            subsidy_amount=subsidy,
            warranty_expiry=warranty,
            maintenance_cycle_days=random.choice([60, 90, 120]),
            last_maintenance_date=date.today() - timedelta(days=random.randint(10, 200)),
            status=status,
        )
        db.add(eq)

db.commit()

report_dates = [date.today() - timedelta(days=d) for d in range(5)]
all_points = db.query(DryingPoint).all()

for rd in report_dates:
    for pt in all_points:
        total_cap = (
            db.query(Equipment)
            .filter(Equipment.point_id == pt.id, Equipment.status == EquipmentStatus.normal)
        )
        cap_sum = sum(e.daily_capacity_ton for e in total_cap.all())
        if cap_sum <= 0:
            continue
        actual = round(random.uniform(cap_sum * 0.4, cap_sum * 1.1), 2)
        hours = round(random.uniform(8, 24), 1)

        is_anomaly = actual > cap_sum
        anomaly_note = None
        if is_anomaly:
            anomaly_note = f"上报量 {actual} 吨超过该点设备额定日烘干能力 {cap_sum} 吨，需核实"

        rpt = DailyReport(
            point_id=pt.id,
            report_date=rd,
            actual_drying_ton=actual,
            operating_hours=hours,
            is_anomaly=is_anomaly,
            anomaly_note=anomaly_note,
        )
        db.add(rpt)

db.commit()

print("创建服务商数据...")
SERVICE_PROVIDERS = [
    {"name": "市农机维修服务中心", "contact_person": "张师傅", "phone": "13800138001", "address": "市中区农机路12号", "qualification": "一级维修资质"},
    {"name": "金穗农机专业维修社", "contact_person": "李工", "phone": "13800138002", "address": "东区工业园8号", "qualification": "二级维修资质"},
    {"name": "丰收农机维修有限公司", "contact_person": "王经理", "phone": "13800138003", "address": "西区建设路25号", "qualification": "一级维修资质"},
    {"name": "惠农设备维护服务部", "contact_person": "赵师傅", "phone": "13800138004", "address": "南区民生路67号", "qualification": "三级维修资质"},
]
for sp in SERVICE_PROVIDERS:
    db.add(ServiceProvider(**sp, is_active=True))
db.commit()

all_equipments = db.query(Equipment).all()
all_points = db.query(DryingPoint).all()
all_providers = db.query(ServiceProvider).all()

print("创建设备履历数据...")
for eq in all_equipments:
    eq.asset_no = f"GZ-{20230000 + eq.id}"
    eq.manufacturer = random.choice(["山东烘干机厂", "江苏农机制造", "浙江烘干设备有限公司", "河南机械制造"])
    eq.serial_no = f"SN{random.randint(100000, 999999)}"
    eq.purchase_amount = round(random.uniform(5, 30), 2)
    eq.purchase_date = eq.created_at.date() - timedelta(days=random.randint(30, 180))
    eq.install_date = eq.purchase_date + timedelta(days=random.randint(3, 15))

    db.add(EquipmentHistory(
        equipment_id=eq.id,
        event_type=HistoryEventType.purchase,
        event_date=eq.purchase_date,
        point_id=eq.point_id,
        remark=f"购置设备，型号{eq.model}，单价{eq.purchase_amount}万元",
        operator="系统管理员",
    ))
    db.add(EquipmentHistory(
        equipment_id=eq.id,
        event_type=HistoryEventType.install,
        event_date=eq.install_date,
        point_id=eq.point_id,
        remark=f"安装调试完成，正式投入使用",
        operator="系统管理员",
    ))

    if eq.status == EquipmentStatus.stopped:
        db.add(EquipmentHistory(
            equipment_id=eq.id,
            event_type=HistoryEventType.stop,
            event_date=date.today() - timedelta(days=random.randint(5, 30)),
            point_id=eq.point_id,
            remark=f"设备临时停用，待检修",
            operator="系统管理员",
        ))

db.commit()

print("创建保养维修记录...")
for eq in all_equipments:
    num_maint = random.randint(0, 4)
    for _ in range(num_maint):
        mtype = random.choice([MaintenanceType.routine, MaintenanceType.repair, MaintenanceType.overhaul])
        provider = random.choice(all_providers) if all_providers else None
        cost = round(random.uniform(200, 5000), 2)
        mdate = date.today() - timedelta(days=random.randint(10, 365))
        parts_cost = round(cost * 0.6, 2)
        labor_cost = round(cost * 0.3, 2)
        other_cost = round(cost * 0.1, 2)
        db.add(MaintenanceRecord(
            equipment_id=eq.id,
            maintenance_type=mtype,
            maintenance_date=mdate,
            provider_id=provider.id if provider else None,
            labor_cost=labor_cost,
            parts_cost=parts_cost,
            other_cost=other_cost,
            total_cost=cost,
            content=f"{mtype}作业，更换易损件",
            parts_changed="滤芯、机油、皮带" if mtype != MaintenanceType.routine else None,
            operator=provider.contact_person if provider else None,
            next_maintenance_date=mdate + timedelta(days=eq.maintenance_cycle_days),
        ))
        db.add(EquipmentHistory(
            equipment_id=eq.id,
            event_type=HistoryEventType.maintenance,
            event_date=mdate,
            point_id=eq.point_id,
            remark=f"{mtype}，费用{cost}元，服务商：{provider.name if provider else '自行维护'}",
            operator="系统管理员",
        ))

db.commit()

print("创建设备调拨记录...")
for _ in range(min(5, len(all_points) - 1)):
    from_pt = random.choice(all_points)
    to_pt = random.choice([p for p in all_points if p.id != from_pt.id])
    from_eqs = [e for e in all_equipments if e.point_id == from_pt.id]
    if not from_eqs:
        continue
    eq = random.choice(from_eqs)
    transfer_date = date.today() - timedelta(days=random.randint(1, 30))
    status = random.choice([TransferStatus.pending, TransferStatus.completed, TransferStatus.cancelled])

    tf = EquipmentTransfer(
        equipment_id=eq.id,
        from_point_id=from_pt.id,
        to_point_id=to_pt.id,
        transfer_date=transfer_date,
        status=status,
        applicant="调度员",
        transfer_reason="麦收季跨乡镇调度支援",
    )
    db.add(tf)
    db.flush()

    if status == TransferStatus.completed:
        eq.point_id = to_pt.id
        eq.status_changed_at = None
        db.add(EquipmentHistory(
            equipment_id=eq.id,
            event_type=HistoryEventType.transfer_out,
            event_date=transfer_date,
            point_id=from_pt.id,
            remark=f"调出至{to_pt.name}，调拨单号：{tf.id}",
            operator="系统管理员",
        ))
        db.add(EquipmentHistory(
            equipment_id=eq.id,
            event_type=HistoryEventType.transfer_in,
            event_date=transfer_date,
            point_id=to_pt.id,
            remark=f"从{from_pt.name}调入，调拨单号：{tf.id}",
            operator="系统管理员",
        ))

db.commit()

print("创建乡镇收割预测数据...")
current_year = date.today().year
for ts in TOWNSHIPS:
    expected_ton = round(random.uniform(500, 3000), 2)
    db.add(TownshipHarvestForecast(
        township=ts,
        harvest_year=current_year,
        season="麦收",
        planting_area_mu=round(expected_ton * 15, 2),
        expected_yield_ton=expected_ton,
        need_drying_ratio=0.7,
        drying_days=15,
        remark="预计产量根据播种面积测算",
    ))

db.commit()

print(f"种子数据初始化完成：")
print(f"  烘干点：{db.query(DryingPoint).count()} 个")
print(f"  设备：{db.query(Equipment).count()} 台")
print(f"  上报记录：{db.query(DailyReport).count()} 条")
print(f"  服务商：{db.query(ServiceProvider).count()} 家")
print(f"  设备履历事件：{db.query(EquipmentHistory).count()} 条")
print(f"  保养维修记录：{db.query(MaintenanceRecord).count()} 条")
print(f"  调拨记录：{db.query(EquipmentTransfer).count()} 条")
print(f"  乡镇预测：{db.query(TownshipHarvestForecast).count()} 条")

db.close()
