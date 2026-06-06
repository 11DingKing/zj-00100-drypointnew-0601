from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import Equipment, EquipmentStatus, DryingPoint
from app.schemas.schemas import EquipmentCreate, EquipmentUpdate, EquipmentOut
from app.services.asset_service import change_equipment_status

router = APIRouter(prefix="/api/equipments", tags=["烘干设备管理"])


@router.post("/", response_model=EquipmentOut, summary="登记烘干设备")
def create_equipment(data: EquipmentCreate, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == data.point_id).first()
    if not point:
        raise HTTPException(status_code=400, detail="所属烘干点不存在")
    eq = Equipment(**data.model_dump())
    if data.status or True:
        eq.status = EquipmentStatus.normal
        eq.status_changed_at = datetime.now()
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return eq


@router.get("/", response_model=List[EquipmentOut], summary="设备列表（支持筛选）")
def list_equipments(
    point_id: int | None = Query(None, description="按烘干点筛选"),
    status: EquipmentStatus | None = Query(None, description="按设备状态筛选"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(Equipment)
    if point_id:
        q = q.filter(Equipment.point_id == point_id)
    if status:
        q = q.filter(Equipment.status == status)
    return q.offset(skip).limit(limit).all()


@router.get("/{eq_id}", response_model=EquipmentOut, summary="设备详情")
def get_equipment(eq_id: int, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == eq_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    return eq


@router.put("/{eq_id}", response_model=EquipmentOut, summary="更新设备信息/切换状态")
def update_equipment(eq_id: int, data: EquipmentUpdate, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == eq_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    update_data = data.model_dump(exclude_unset=True)
    if "status" in update_data and update_data["status"] != eq.status:
        result = change_equipment_status(
            db, eq_id, update_data["status"]
        )
        if not result.success:
            raise HTTPException(status_code=400, detail=result.message)
        del update_data["status"]
    for k, v in update_data.items():
        setattr(eq, k, v)
    db.commit()
    db.refresh(eq)
    return eq


@router.delete("/{eq_id}", summary="删除设备")
def delete_equipment(eq_id: int, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == eq_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="设备不存在")
    db.delete(eq)
    db.commit()
    return {"detail": "已删除"}
