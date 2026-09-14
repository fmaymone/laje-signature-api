"""Schemas da planta espacial da cozinha."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


KitchenStationType = Literal[
    "refrigerated_counter",
    "workbench",
    "grill",
    "stove",
    "oven",
    "pass",
    "fryer",
    "custom",
]

DEFAULT_CANVAS_WIDTH = 1200
DEFAULT_CANVAS_HEIGHT = 800
DEFAULT_CANVAS_GRID = 20


class KitchenCanvas(BaseModel):
    width: float = Field(default=DEFAULT_CANVAS_WIDTH, ge=200, le=8000)
    height: float = Field(default=DEFAULT_CANVAS_HEIGHT, ge=200, le=8000)
    grid: int = Field(default=DEFAULT_CANVAS_GRID, ge=5, le=80)


class KitchenStation(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    type: KitchenStationType
    name: str = Field(min_length=1, max_length=120)
    x: float
    y: float
    width: float = Field(ge=40, le=2000)
    height: float = Field(ge=40, le=2000)
    rotation: float = Field(default=0, ge=-180, le=180)
    color: str | None = Field(default=None, max_length=40)

    @field_validator("id", "name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("campo obrigatório")
        return text

    @field_validator("color", mode="before")
    @classmethod
    def empty_color_none(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value


class KitchenLayoutCreate(BaseModel):
    name: str = Field(default="Cozinha", min_length=1, max_length=200)
    notes: str | None = None
    canvas: KitchenCanvas = Field(default_factory=KitchenCanvas)
    stations: list[KitchenStation] = Field(default_factory=list, max_length=80)

    @model_validator(mode="after")
    def unique_station_ids(self) -> KitchenLayoutCreate:
        ids = [station.id for station in self.stations]
        if len(ids) != len(set(ids)):
            raise ValueError("ids de estação devem ser únicos na planta")
        return self


class KitchenLayoutUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = None
    canvas: KitchenCanvas | None = None
    stations: list[KitchenStation] | None = Field(default=None, max_length=80)

    @model_validator(mode="after")
    def unique_station_ids(self) -> KitchenLayoutUpdate:
        if self.stations is None:
            return self
        ids = [station.id for station in self.stations]
        if len(ids) != len(set(ids)):
            raise ValueError("ids de estação devem ser únicos na planta")
        return self


class KitchenLayoutRead(BaseModel):
    id: uuid.UUID
    name: str
    notes: str | None = None
    owner_id: uuid.UUID | None = None
    canvas: KitchenCanvas
    stations: list[KitchenStation]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("canvas", mode="before")
    @classmethod
    def default_canvas(cls, value: object) -> object:
        if value is None or value == {}:
            return KitchenCanvas()
        return value

    @field_validator("stations", mode="before")
    @classmethod
    def default_stations(cls, value: object) -> object:
        if value is None:
            return []
        return value


class KitchenLayoutListResponse(BaseModel):
    items: list[KitchenLayoutRead]
    total: int
