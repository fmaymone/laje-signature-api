"""CRUD da planta espacial da cozinha."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from api.routes.auth import get_current_user
from api.schemas_kitchen_layouts import (
    KitchenLayoutCreate,
    KitchenLayoutListResponse,
    KitchenLayoutRead,
    KitchenLayoutUpdate,
)
from app.db.models import KitchenLayout, User
from app.db.session import get_db

router = APIRouter(prefix="/v1/kitchen-layouts", tags=["kitchen-layouts"])


def _dump_canvas(canvas) -> dict:
    return canvas.model_dump()


def _dump_stations(stations) -> list[dict]:
    return [station.model_dump() for station in stations]


def _get_owned_layout(
    db: Session,
    layout_id: uuid.UUID,
    user: User,
) -> KitchenLayout:
    layout = db.get(KitchenLayout, layout_id)
    if not layout or layout.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Planta não encontrada.")
    return layout


@router.post("", response_model=KitchenLayoutRead, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=KitchenLayoutRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_layout(
    payload: KitchenLayoutCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> KitchenLayout:
    layout = KitchenLayout(
        name=payload.name.strip() or "Cozinha",
        notes=payload.notes,
        owner_id=user.id,
        canvas=_dump_canvas(payload.canvas),
        stations=_dump_stations(payload.stations),
    )
    db.add(layout)
    db.commit()
    db.refresh(layout)
    return layout


@router.get("", response_model=KitchenLayoutListResponse)
@router.get("/", response_model=KitchenLayoutListResponse, include_in_schema=False)
def list_layouts(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> KitchenLayoutListResponse:
    owned = KitchenLayout.owner_id == user.id
    total = db.scalar(select(func.count()).select_from(KitchenLayout).where(owned)) or 0
    items = db.scalars(
        select(KitchenLayout)
        .where(owned)
        .order_by(KitchenLayout.updated_at.desc())
        .offset(skip)
        .limit(limit)
    ).all()
    return KitchenLayoutListResponse(items=list(items), total=total)


@router.get("/{layout_id}", response_model=KitchenLayoutRead)
def get_layout(
    layout_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> KitchenLayout:
    return _get_owned_layout(db, layout_id, user)


@router.put("/{layout_id}", response_model=KitchenLayoutRead)
def update_layout(
    layout_id: uuid.UUID,
    payload: KitchenLayoutUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> KitchenLayout:
    layout = _get_owned_layout(db, layout_id, user)

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        layout.name = data["name"].strip() or layout.name
    if "notes" in data:
        layout.notes = data["notes"]
    if "canvas" in data and data["canvas"] is not None:
        layout.canvas = data["canvas"]
        flag_modified(layout, "canvas")
    if "stations" in data and data["stations"] is not None:
        layout.stations = data["stations"]
        flag_modified(layout, "stations")

    db.add(layout)
    db.commit()
    db.refresh(layout)
    return layout


@router.delete("/{layout_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_layout(
    layout_id: uuid.UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    layout = _get_owned_layout(db, layout_id, user)
    db.delete(layout)
    db.commit()
