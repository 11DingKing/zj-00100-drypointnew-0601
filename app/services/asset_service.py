from datetime import date, datetime
from dataclasses import dataclass
from sqlalchemy.orm import Session
from app.models.models import (
    Equipment, EquipmentStatus, EquipmentHistory, HistoryEventType,
    EquipmentTransfer, TransferStatus, DryingPoint,
)


@dataclass
class AssetChangeResult:
    success: bool
    message: str
    equipment: Equipment | None = None
    history_records: list[EquipmentHistory] | None = None


def _record_history(
    db: Session,
    equipment_id: int,
    event_type: HistoryEventType,
    event_date: date,
    point_id: int | None,
    operator: str | None,
    remark: str | None,
) -> EquipmentHistory:
    history = EquipmentHistory(
        equipment_id=equipment_id,
        event_type=event_type,
        event_date=event_date,
        point_id=point_id,
        operator=operator,
        remark=remark,
    )
    db.add(history)
    return history


def change_equipment_status(
    db: Session,
    equipment_id: int,
    new_status: EquipmentStatus,
    operator: str | None = None,
    event_date: date | None = None,
    remark: str | None = None,
) -> AssetChangeResult:
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        return AssetChangeResult(success=False, message="设备不存在")

    if eq.status == new_status:
        return AssetChangeResult(
            success=True,
            message=f"设备已是{new_status.value if hasattr(new_status, 'value') else new_status}状态",
            equipment=eq,
        )

    old_status = eq.status
    eq.status = new_status
    eq.status_changed_at = datetime.now()

    evt_date = event_date or datetime.now().date()
    event_type = None
    if new_status == EquipmentStatus.stopped:
        event_type = HistoryEventType.stop
    elif new_status == EquipmentStatus.normal and old_status == EquipmentStatus.stopped:
        event_type = HistoryEventType.restart
    elif new_status == EquipmentStatus.scrapped:
        event_type = HistoryEventType.scrapped
    elif new_status == EquipmentStatus.maintenance:
        event_type = HistoryEventType.repair

    history_records = []
    if event_type:
        h = _record_history(
            db, equipment_id, event_type, evt_date, eq.point_id, operator, remark
        )
        history_records.append(h)

    db.commit()
    db.refresh(eq)
    return AssetChangeResult(
        success=True,
        message="状态已更新",
        equipment=eq,
        history_records=history_records,
    )


def scrap_equipment(
    db: Session,
    equipment_id: int,
    event_date: date,
    operator: str | None = None,
    remark: str | None = None,
) -> AssetChangeResult:
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        return AssetChangeResult(success=False, message="设备不存在")
    if eq.status == EquipmentStatus.scrapped:
        return AssetChangeResult(success=False, message="设备已报废", equipment=eq)

    eq.status = EquipmentStatus.scrapped
    eq.status_changed_at = datetime.now()

    history = _record_history(
        db, equipment_id, HistoryEventType.scrapped, event_date,
        eq.point_id, operator, remark
    )

    db.commit()
    db.refresh(eq)
    return AssetChangeResult(
        success=True,
        message="设备已报废",
        equipment=eq,
        history_records=[history],
    )


def execute_transfer(
    db: Session,
    transfer: EquipmentTransfer,
    approver: str | None = None,
    remark: str | None = None,
) -> AssetChangeResult:
    eq = db.query(Equipment).filter(Equipment.id == transfer.equipment_id).first()
    if not eq:
        return AssetChangeResult(success=False, message="设备不存在")
    if eq.point_id != transfer.from_point_id:
        return AssetChangeResult(
            success=False, message="设备当前位置与调出点不符，调拨可能已执行"
        )

    old_point_id = eq.point_id
    new_point_id = transfer.to_point_id
    eq.point_id = new_point_id
    eq.status_changed_at = datetime.now()

    history_out = _record_history(
        db, transfer.equipment_id, HistoryEventType.transfer_out,
        transfer.transfer_date, old_point_id, approver,
        f"调拨至烘干点ID: {new_point_id}"
    )
    history_in = _record_history(
        db, transfer.equipment_id, HistoryEventType.transfer_in,
        transfer.transfer_date, new_point_id, approver,
        f"从烘干点ID: {old_point_id} 调入"
    )

    transfer.status = TransferStatus.completed
    transfer.approver = approver
    transfer.approved_at = datetime.now()
    if remark:
        transfer.remark = remark

    db.commit()
    db.refresh(transfer)
    db.refresh(eq)
    return AssetChangeResult(
        success=True,
        message="调拨已执行",
        equipment=eq,
        history_records=[history_out, history_in],
    )


def cancel_transfer(
    db: Session,
    transfer: EquipmentTransfer,
    approver: str | None = None,
    remark: str | None = None,
) -> AssetChangeResult:
    transfer.status = TransferStatus.cancelled
    transfer.approver = approver
    transfer.approved_at = datetime.now()
    if remark:
        transfer.remark = remark
    db.commit()
    db.refresh(transfer)
    return AssetChangeResult(success=True, message="调拨已取消")
