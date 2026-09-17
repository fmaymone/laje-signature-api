"""CRUD de serviços (nome + receitas + data/hora)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from api.routes.auth import get_current_user
from api.schemas_services import (
    ServiceCreate,
    ServiceListResponse,
    ServiceRead,
    ServiceUpdate,
)
from app.db.models import KitchenLayout, Recipe, Service, User
from app.db.session import get_db

router = APIRouter(prefix="/v1/services", tags=["services"])


def _normalize_recipe_ids(
    recipe_ids: list[uuid.UUID],
    db: Session,
    user: User,
) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for recipe_id in recipe_ids:
        key = str(recipe_id)
        if key in seen:
            continue
        recipe = db.get(Recipe, recipe_id)
        if not recipe or recipe.owner_id != user.id:
            raise HTTPException(
                status_code=400,
                detail=f"Receita '{recipe_id}' não encontrada ou não pertence a você.",
            )
        seen.add(key)
        result.append(key)
    return result


def _validate_kitchen_layout(
    db: Session,
    layout_id: uuid.UUID | None,
    user: User,
) -> uuid.UUID | None:
    if layout_id is None:
        return None
    layout = db.get(KitchenLayout, layout_id)
    if not layout or layout.owner_id != user.id:
        raise HTTPException(
            status_code=400,
            detail="Planta da cozinha não encontrada ou não pertence a você.",
        )
    return layout_id


def _normalize_completed_steps(
    keys: list[str] | None,
    recipe_ids: list[str],
) -> list[str]:
    allowed = set(recipe_ids)
    seen: set[str] = set()
    result: list[str] = []
    for raw in keys or []:
        key = str(raw).strip()
        if not key or key in seen or len(key) > 200:
            continue
        recipe_part, sep, step_part = key.partition(":")
        if not sep or not recipe_part or not step_part.strip():
            continue
        if recipe_part not in allowed:
            continue
        seen.add(key)
        result.append(key)
    return result


def _copy_name(name: str) -> str:
    base = (name or "").strip() or "Serviço"
    suffix = " (cópia)"
    if base.endswith(suffix):
        copied = base
    else:
        copied = f"{base}{suffix}"
    return copied[:200]


def _copy_recipe_ids(recipe_ids: list[str], db: Session, user: User) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for raw in recipe_ids or []:
        key = str(raw)
        if key in seen:
            continue
        try:
            recipe_id = uuid.UUID(key)
        except ValueError:
            continue
        recipe = db.get(Recipe, recipe_id)
        if not recipe or recipe.owner_id != user.id:
            continue
        seen.add(key)
        result.append(key)
    return result


def _copy_kitchen_layout(
    layout_id: uuid.UUID | None,
    db: Session,
    user: User,
) -> uuid.UUID | None:
    if layout_id is None:
        return None
    layout = db.get(KitchenLayout, layout_id)
    if not layout or layout.owner_id != user.id:
        return None
    return layout_id


def _to_read(row: Service) -> ServiceRead:
    recipe_ids: list[uuid.UUID] = []
    for raw in row.recipe_ids or []:
        try:
            recipe_ids.append(uuid.UUID(str(raw)))
        except ValueError:
            continue
    return ServiceRead(
        id=row.id,
        name=row.name,
        notes=row.notes,
        owner_id=row.owner_id,
        service_date=row.service_date,
        recipe_ids=recipe_ids,
        kitchen_layout_id=row.kitchen_layout_id,
        completed_steps=list(row.completed_steps or []),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _get_owned_service(db: Session, service_id: uuid.UUID, user: User) -> Service:
    service = db.get(Service, service_id)
    if not service or service.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Serviço não encontrado.")
    return service


@router.post("", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ServiceRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ServiceRead:
    recipe_ids = _normalize_recipe_ids(payload.recipe_ids, db, user)
    kitchen_layout_id = _validate_kitchen_layout(db, payload.kitchen_layout_id, user)
    service = Service(
        name=payload.name.strip() or "Serviço",
        notes=payload.notes,
        owner_id=user.id,
        service_date=payload.service_date,
        recipe_ids=recipe_ids,
        kitchen_layout_id=kitchen_layout_id,
        completed_steps=_normalize_completed_steps(payload.completed_steps, recipe_ids),
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return _to_read(service)


@router.get("", response_model=ServiceListResponse)
@router.get("/", response_model=ServiceListResponse, include_in_schema=False)
def list_services(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> ServiceListResponse:
    owned = Service.owner_id == user.id
    total = db.scalar(select(func.count()).select_from(Service).where(owned)) or 0
    items = db.scalars(
        select(Service)
        .where(owned)
        .order_by(Service.service_date.desc(), Service.updated_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return ServiceListResponse(items=[_to_read(item) for item in items], total=total)


@router.get("/{service_id}", response_model=ServiceRead)
def get_service(
    service_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ServiceRead:
    return _to_read(_get_owned_service(db, service_id, user))


@router.put("/{service_id}", response_model=ServiceRead)
def update_service(
    service_id: uuid.UUID,
    payload: ServiceUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ServiceRead:
    service = _get_owned_service(db, service_id, user)
    data = payload.model_dump(exclude_unset=True)

    if "name" in data and data["name"] is not None:
        service.name = data["name"].strip() or service.name
    if "notes" in data:
        service.notes = data["notes"]
    if "service_date" in data and data["service_date"] is not None:
        service.service_date = data["service_date"]
    if "recipe_ids" in data and data["recipe_ids"] is not None:
        service.recipe_ids = _normalize_recipe_ids(data["recipe_ids"], db, user)
        flag_modified(service, "recipe_ids")
    if "kitchen_layout_id" in data:
        service.kitchen_layout_id = _validate_kitchen_layout(db, data["kitchen_layout_id"], user)

    next_completed = data["completed_steps"] if "completed_steps" in data else service.completed_steps
    pruned = _normalize_completed_steps(next_completed, service.recipe_ids or [])
    if pruned != list(service.completed_steps or []):
        service.completed_steps = pruned
        flag_modified(service, "completed_steps")

    db.add(service)
    db.commit()
    db.refresh(service)
    return _to_read(service)


@router.post("/{service_id}/duplicate", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
def duplicate_service(
    service_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ServiceRead:
    source = _get_owned_service(db, service_id, user)
    service = Service(
        name=_copy_name(source.name),
        notes=source.notes,
        owner_id=user.id,
        service_date=source.service_date,
        recipe_ids=_copy_recipe_ids(source.recipe_ids or [], db, user),
        kitchen_layout_id=_copy_kitchen_layout(source.kitchen_layout_id, db, user),
        completed_steps=[],
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return _to_read(service)


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    service = _get_owned_service(db, service_id, user)
    db.delete(service)
    db.commit()
