"""Postulación pública de una fundación nueva (HU-AR). Sin autenticación: todavía no tiene cuenta."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.models.foundation import Foundation
from app.models.foundation_application import FoundationApplication
from app.models.user import User
from app.schemas.foundation_application import FoundationApplicationIn, FoundationApplicationOut

router = APIRouter()


@router.post(
    "",
    response_model=FoundationApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Postular para registrar una fundación nueva",
    description=(
        "Pública, sin autenticación. Queda pendiente hasta que un admin la revisa: no crea todavía ninguna cuenta. "
        "Avisa si ya existe una fundación o una postulación pendiente con ese RUT o ese correo de contacto."
    ),
    responses={409: {"description": "Ya existe una fundación, un usuario o una postulación pendiente con ese RUT o correo"}},
)
async def apply(payload: FoundationApplicationIn, db: AsyncSession = Depends(get_db)):
    try:
        existing_foundation = (
            await db.execute(select(Foundation).where((Foundation.rut == payload.rut) | (Foundation.email == payload.contact_email)))
        ).scalar_one_or_none()
        if existing_foundation is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una fundación registrada con ese RUT o ese correo.")

        existing_user = (await db.execute(select(User).where(User.email == payload.contact_email))).scalar_one_or_none()
        if existing_user is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya existe una cuenta con ese correo.")

        existing_application = (
            await db.execute(
                select(FoundationApplication).where(
                    FoundationApplication.status == "pending",
                    (FoundationApplication.rut == payload.rut) | (FoundationApplication.contact_email == payload.contact_email),
                )
            )
        ).scalar_one_or_none()
        if existing_application is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Ya hay una postulación pendiente con ese RUT o ese correo.")

        application = FoundationApplication(**payload.model_dump())
        db.add(application)
        await db.commit()
    except HTTPException:
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="No se pudo guardar tu postulación. Inténtalo nuevamente.")
    await db.refresh(application)
    return application
