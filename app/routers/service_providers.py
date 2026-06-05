from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import ServiceProvider
from app.schemas.schemas import ServiceProviderCreate, ServiceProviderUpdate, ServiceProviderOut

router = APIRouter(prefix="/api/service-providers", tags=["服务商管理"])


@router.post("/", response_model=ServiceProviderOut, summary="新增服务商")
def create_provider(data: ServiceProviderCreate, db: Session = Depends(get_db)):
    provider = ServiceProvider(**data.model_dump())
    db.add(provider)
    db.commit()
    db.refresh(provider)
    return provider


@router.get("/", response_model=List[ServiceProviderOut], summary="服务商列表")
def list_providers(
    is_active: bool | None = Query(None, description="按状态筛选"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(ServiceProvider)
    if is_active is not None:
        q = q.filter(ServiceProvider.is_active == is_active)
    return q.order_by(ServiceProvider.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/{provider_id}", response_model=ServiceProviderOut, summary="服务商详情")
def get_provider(provider_id: int, db: Session = Depends(get_db)):
    provider = db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="服务商不存在")
    return provider


@router.put("/{provider_id}", response_model=ServiceProviderOut, summary="更新服务商")
def update_provider(provider_id: int, data: ServiceProviderUpdate, db: Session = Depends(get_db)):
    provider = db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="服务商不存在")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(provider, k, v)
    db.commit()
    db.refresh(provider)
    return provider


@router.delete("/{provider_id}", summary="删除服务商")
def delete_provider(provider_id: int, db: Session = Depends(get_db)):
    provider = db.query(ServiceProvider).filter(ServiceProvider.id == provider_id).first()
    if not provider:
        raise HTTPException(status_code=404, detail="服务商不存在")
    db.delete(provider)
    db.commit()
    return {"detail": "已删除"}
