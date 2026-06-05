from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import (
    EquipmentTransfer, Equipment, DryingPoint,
    EquipmentHistory, HistoryEventType, TransferStatus, EquipmentStatus
)
from app.schemas.schemas import (
    EquipmentTransferCreate, EquipmentTransferApprove, EquipmentTransferOut
)

router = APIRouter(prefix="/api/transfers", tags=["设备调拨管理"])


def _build_transfer_out(t: EquipmentTransfer, db: Session) -> EquipmentTransferOut:
    eq = db.query(Equipment).filter(Equipment.id == t.equipment_id).first()
    from_pt = db.query(DryingPoint).filter(DryingPoint.id == t.from_point_id).first()
    to_pt = db.query(DryingPoint).filter(DryingPoint.id == t.to_point_id).first()
    return EquipmentTransferOut(
        id=t.id, equipment_id=t.equipment_id,
        equipment_model=eq.model if eq else None,
        from_point_id=t.from_point_id, from_point_name=from_pt.name if from_pt else None,
        to_point_id=t.to_point_id, to_point_name=to_pt.name if to_pt else None,
        transfer_date=t.transfer_date, status=t.status,
        applicant=t.applicant, approver=t.approver,
        approved_at=t.approved_at, transfer_reason=t.transfer_reason,
        remark=t.remark, created_at=t.created_at
    )


@router.post("/", response_model=EquipmentTransferOut, summary="申请设备调拨")
def create_transfer(data: EquipmentTransferCreate, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == data.equipment_id).first()
    if not eq:
        raise HTTPException(status_code=400, detail="设备不存在")
    if eq.status == EquipmentStatus.scrapped:
        raise HTTPException(status_code=400, detail="设备已报废，无法调拨")
    if eq.point_id != data.from_point_id:
        raise HTTPException(status_code=400, detail="设备当前不在调出烘干点")
    if data.from_point_id == data.to_point_id:
        raise HTTPException(status_code=400, detail="调出和调入烘干点不能相同")

    from_pt = db.query(DryingPoint).filter(DryingPoint.id == data.from_point_id).first()
    to_pt = db.query(DryingPoint).filter(DryingPoint.id == data.to_point_id).first()
    if not from_pt or not to_pt:
        raise HTTPException(status_code=400, detail="烘干点不存在")

    transfer = EquipmentTransfer(
        equipment_id=data.equipment_id,
        from_point_id=data.from_point_id,
        to_point_id=data.to_point_id,
        transfer_date=data.transfer_date,
        status=TransferStatus.pending,
        applicant=data.applicant,
        transfer_reason=data.transfer_reason,
        remark=data.remark
    )
    db.add(transfer)
    db.commit()
    db.refresh(transfer)
    return _build_transfer_out(transfer, db)


@router.get("/", response_model=List[EquipmentTransferOut], summary="调拨记录列表")
def list_transfers(
    equipment_id: int | None = Query(None),
    from_point_id: int | None = Query(None),
    to_point_id: int | None = Query(None),
    status: TransferStatus | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(EquipmentTransfer)
    if equipment_id:
        q = q.filter(EquipmentTransfer.equipment_id == equipment_id)
    if from_point_id:
        q = q.filter(EquipmentTransfer.from_point_id == from_point_id)
    if to_point_id:
        q = q.filter(EquipmentTransfer.to_point_id == to_point_id)
    if status:
        q = q.filter(EquipmentTransfer.status == status)
    transfers = q.order_by(EquipmentTransfer.created_at.desc()).offset(skip).limit(limit).all()
    return [_build_transfer_out(t, db) for t in transfers]


@router.get("/{transfer_id}", response_model=EquipmentTransferOut, summary="调拨详情")
def get_transfer(transfer_id: int, db: Session = Depends(get_db)):
    t = db.query(EquipmentTransfer).filter(EquipmentTransfer.id == transfer_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="调拨记录不存在")
    return _build_transfer_out(t, db)


@router.put("/{transfer_id}/approve", response_model=EquipmentTransferOut, summary="审批调拨（执行台账变更）")
def approve_transfer(
    transfer_id: int,
    data: EquipmentTransferApprove,
    db: Session = Depends(get_db),
):
    t = db.query(EquipmentTransfer).filter(EquipmentTransfer.id == transfer_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="调拨记录不存在")
    if t.status != TransferStatus.pending:
        raise HTTPException(status_code=400, detail="该调拨已处理，无法重复审批")

    eq = db.query(Equipment).filter(Equipment.id == t.equipment_id).first()
    if not eq:
        raise HTTPException(status_code=400, detail="设备不存在")
    if eq.point_id != t.from_point_id:
        raise HTTPException(status_code=400, detail="设备当前位置与调出点不符，调拨可能已执行")

    if data.status == TransferStatus.completed:
        old_point_id = eq.point_id
        new_point_id = t.to_point_id
        eq.point_id = new_point_id
        eq.status_changed_at = datetime.now()

        history_out = EquipmentHistory(
            equipment_id=t.equipment_id,
            event_type=HistoryEventType.transfer_out,
            event_date=t.transfer_date,
            point_id=old_point_id,
            operator=data.approver,
            remark=f"调拨至烘干点ID: {new_point_id}"
        )
        history_in = EquipmentHistory(
            equipment_id=t.equipment_id,
            event_type=HistoryEventType.transfer_in,
            event_date=t.transfer_date,
            point_id=new_point_id,
            operator=data.approver,
            remark=f"从烘干点ID: {old_point_id} 调入"
        )
        db.add_all([history_out, history_in])

        t.status = TransferStatus.completed
        t.approver = data.approver
        t.approved_at = datetime.now()
        if data.remark:
            t.remark = data.remark

    elif data.status == TransferStatus.cancelled:
        t.status = TransferStatus.cancelled
        t.approver = data.approver
        t.approved_at = datetime.now()
        if data.remark:
            t.remark = data.remark

    db.commit()
    db.refresh(t)
    return _build_transfer_out(t, db)


@router.delete("/{transfer_id}", summary="删除待审批的调拨申请")
def delete_transfer(transfer_id: int, db: Session = Depends(get_db)):
    t = db.query(EquipmentTransfer).filter(EquipmentTransfer.id == transfer_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="调拨记录不存在")
    if t.status != TransferStatus.pending:
        raise HTTPException(status_code=400, detail="仅待审批的申请可删除")
    db.delete(t)
    db.commit()
    return {"detail": "已删除"}
