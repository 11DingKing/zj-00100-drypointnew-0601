from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import DryingPoint, EntityType
from app.schemas.schemas import DryingPointCreate, DryingPointUpdate, DryingPointOut

router = APIRouter(prefix="/api/points", tags=["烘干点管理"])


@router.post("/", response_model=DryingPointOut, summary="新建烘干点")
def create_point(data: DryingPointCreate, db: Session = Depends(get_db)):
    point = DryingPoint(**data.model_dump())
    db.add(point)
    db.commit()
    db.refresh(point)
    return point


@router.get("/", response_model=List[DryingPointOut], summary="烘干点列表（支持筛选）")
def list_points(
    township: str | None = Query(None, description="按乡镇筛选"),
    entity_type: EntityType | None = Query(None, description="按运营主体筛选"),
    idle_flag: bool | None = Query(None, description="按停用标记筛选"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(DryingPoint)
    if township:
        q = q.filter(DryingPoint.township == township)
    if entity_type:
        q = q.filter(DryingPoint.entity_type == entity_type)
    if idle_flag is not None:
        q = q.filter(DryingPoint.idle_flag == idle_flag)
    return q.offset(skip).limit(limit).all()


@router.get("/{point_id}", response_model=DryingPointOut, summary="烘干点详情")
def get_point(point_id: int, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == point_id).first()
    if not point:
        raise HTTPException(status_code=404, detail="烘干点不存在")
    return point


@router.put("/{point_id}", response_model=DryingPointOut, summary="更新烘干点")
def update_point(point_id: int, data: DryingPointUpdate, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == point_id).first()
    if not point:
        raise HTTPException(status_code=404, detail="烘干点不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(point, k, v)
    db.commit()
    db.refresh(point)
    return point


@router.delete("/{point_id}", summary="删除烘干点")
def delete_point(point_id: int, db: Session = Depends(get_db)):
    point = db.query(DryingPoint).filter(DryingPoint.id == point_id).first()
    if not point:
        raise HTTPException(status_code=404, detail="烘干点不存在")
    db.delete(point)
    db.commit()
    return {"detail": "已删除"}
