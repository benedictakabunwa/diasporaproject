"""Countries, supported currencies, and administrative states lookup API."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db_session
from app.core.exceptions import DPHAppException
from app.models.foundation import Country, State

router = APIRouter(prefix="/countries", tags=["Countries & Locations"])


class StateItemDto(BaseModel):
    code: str
    name: str


class CountryDetailDto(BaseModel):
    iso_code: str
    name: str
    default_currency: str
    phone_dial_code: str
    default_timezone: str
    supported_currencies: list[str]
    professional_licensing_bodies: list[dict[str, str]]
    property_verification_rules: dict[str, Any]
    states: list[StateItemDto]


@router.get("", response_model=list[CountryDetailDto], summary="List active operating countries")
async def list_active_countries(
    session: AsyncSession = Depends(get_db_session),
) -> list[CountryDetailDto]:
    countries = (
        await session.scalars(
            select(Country)
            .where(Country.is_active.is_(True))
            .options(selectinload(Country.configuration), selectinload(Country.states))
            .order_by(Country.name)
        )
    ).all()

    results: list[CountryDetailDto] = []
    for c in countries:
        cfg = c.configuration
        results.append(
            CountryDetailDto(
                iso_code=c.iso_code,
                name=c.name,
                default_currency=c.default_currency,
                phone_dial_code=c.phone_dial_code,
                default_timezone=c.default_timezone,
                supported_currencies=cfg.supported_currencies if cfg else [c.default_currency],
                professional_licensing_bodies=cfg.professional_licensing_bodies if cfg else [],
                property_verification_rules=cfg.property_verification_rules if cfg else {},
                states=[
                    StateItemDto(code=s.code, name=s.name)
                    for s in sorted(c.states, key=lambda st: st.name)
                    if s.is_active
                ],
            )
        )
    return results


@router.get(
    "/{iso_code}",
    response_model=CountryDetailDto,
    summary="Get country configuration, currencies, licensing bodies, and states",
)
async def get_country_by_iso(
    iso_code: str,
    session: AsyncSession = Depends(get_db_session),
) -> CountryDetailDto:
    c = await session.scalar(
        select(Country)
        .where(Country.iso_code == iso_code.upper())
        .options(selectinload(Country.configuration), selectinload(Country.states))
    )
    if c is None or not c.is_active:
        raise DPHAppException(
            code="COUNTRY_NOT_ACTIVE",
            message=f"Country '{iso_code.upper()}' is not currently enabled for operations.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    cfg = c.configuration
    return CountryDetailDto(
        iso_code=c.iso_code,
        name=c.name,
        default_currency=c.default_currency,
        phone_dial_code=c.phone_dial_code,
        default_timezone=c.default_timezone,
        supported_currencies=cfg.supported_currencies if cfg else [c.default_currency],
        professional_licensing_bodies=cfg.professional_licensing_bodies if cfg else [],
        property_verification_rules=cfg.property_verification_rules if cfg else {},
        states=[
            StateItemDto(code=s.code, name=s.name)
            for s in sorted(c.states, key=lambda st: st.name)
            if s.is_active
        ],
    )
