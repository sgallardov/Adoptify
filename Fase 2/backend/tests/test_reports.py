import random
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.report import AbandonedDogReport
from app.models.user import User

# Punto de búsqueda en Coyhaique: lejos de los datos del seed y de las pruebas de animales cercanos
ORIGIN = {"lat": -45.5712, "lng": -72.0685}


@pytest.fixture
async def auth_headers(async_client: AsyncClient, db_session: AsyncSession):
    """Registra un usuario, inicia sesión y elimina al usuario (y sus reportes) al terminar."""
    email = f"reporte_{uuid.uuid4().hex[:10]}@adoptify.cl"
    rut = f"{random.randint(30_000_000, 99_999_999)}-{random.choice('0123456789K')}"
    await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "rut": rut, "password": "ClaveSegura123!", "full_name": "Usuario Reporte"},
    )
    login = await async_client.post("/api/v1/auth/login", json={"email": email, "password": "ClaveSegura123!"})
    yield {"Authorization": f"Bearer {login.json()['access_token']}"}

    user_id = (await db_session.execute(select(User.id).where(User.email == email))).scalar_one()
    await db_session.execute(delete(AbandonedDogReport).where(AbandonedDogReport.reporter_id == user_id))
    await db_session.execute(delete(User).where(User.id == user_id))
    await db_session.commit()


@pytest.fixture
async def nearby_reports(db_session: AsyncSession):
    """Reportes a distancias conocidas al sur del punto de búsqueda."""
    def report(description: str, lat: float, status: str = "reported") -> AbandonedDogReport:
        return AbandonedDogReport(
            description=description, status=status,
            location=WKTElement(f"POINT({ORIGIN['lng']} {lat})", srid=4326),
        )

    reports = [
        report("Test cercano", -45.5770),               # ~0,64 km
        report("Test medio", -45.6100),                 # ~4,31 km
        report("Test lejos", -45.9000),                 # ~36,6 km
        report("Test resuelto", -45.5730, "resolved"),  # cerca, pero ya resuelto
    ]
    db_session.add_all(reports)
    await db_session.commit()
    yield reports
    for item in reports:
        await db_session.delete(item)
    await db_session.commit()


# Ficha mínima válida de un reporte; cada prueba agrega o cambia lo que necesita
REPORT = {
    "latitude": -45.58, "longitude": -72.07, "species": "perro", "size": "mediano", "color": "Café",
    "conditions": ["herido"], "description": "Está cerca del paradero y cojea de una pata",
}


def descriptions(data: list[dict]) -> list[str]:
    return [r["description"] for r in data if r["description"].startswith("Test ")]


class TestCreateReport:
    """
    Creación de reportes de mascotas abandonadas (POST /api/v1/reports).
    """

    async def test_logged_in_user_creates_report(self, async_client: AsyncClient, auth_headers: dict):
        response = await async_client.post("/api/v1/reports", json=REPORT, headers=auth_headers)

        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "reported"
        assert data["species"] == "perro"
        assert data["size"] == "mediano"
        assert data["conditions"] == ["herido"]
        assert data["weight_kg"] is None
        assert data["behaviors"] == []
        assert data["latitude"] == pytest.approx(-45.58)
        assert data["longitude"] == pytest.approx(-72.07)
        assert "reporter_id" not in data
        assert "location" not in data

    async def test_report_with_full_details(self, async_client: AsyncClient, auth_headers: dict):
        payload = {
            **REPORT, "species": "gato", "size": "pequeño", "weight_kg": 3.5, "color": "  Negro  ",
            "features": "  Collar azul sin placa  ", "conditions": ["desnutrido", "herido", "herido"],
            "behaviors": ["asustado", "agresivo"],
        }
        response = await async_client.post("/api/v1/reports", json=payload, headers=auth_headers)

        assert response.status_code == 201
        data = response.json()
        assert data["weight_kg"] == pytest.approx(3.5)
        assert data["color"] == "Negro"
        assert data["features"] == "Collar azul sin placa"
        assert data["conditions"] == ["desnutrido", "herido"]  # sin repetidos
        assert data["behaviors"] == ["asustado", "agresivo"]

    async def test_report_without_session_returns_401_or_403(self, async_client: AsyncClient):
        response = await async_client.post("/api/v1/reports", json=REPORT)

        assert response.status_code in (401, 403)

    @pytest.mark.parametrize("changes", [
        {"latitude": 100},                    # latitud fuera de rango
        {"longitude": -200},                  # longitud fuera de rango
        {"description": "Corta"},             # comentario de menos de 10 caracteres
        {"latitude": None},                   # falta la latitud
        {"species": "conejo"},                # tipo de animal no permitido
        {"species": None},                    # falta el tipo de animal
        {"size": "enorme"},                   # tamaño no permitido
        {"conditions": None},                 # falta el estado
        {"conditions": []},                   # hay que marcar al menos un estado
        {"conditions": ["regular"]},          # estado no permitido
        {"color": " "},                       # color vacío
        {"weight_kg": 0},                     # peso debe ser mayor que 0
        {"weight_kg": 500},                   # peso máximo 150 kg
        {"behaviors": ["volando"]},           # comportamiento no permitido
    ])
    async def test_invalid_report_returns_422(self, async_client: AsyncClient, auth_headers: dict, changes: dict):
        payload = {key: value for key, value in {**REPORT, **changes}.items() if value is not None}
        response = await async_client.post("/api/v1/reports", json=payload, headers=auth_headers)

        assert response.status_code == 422


class TestNearbyReports:
    """
    Búsqueda de reportes por cercanía con PostGIS (GET /api/v1/reports/nearby).
    """

    async def test_returns_active_reports_within_radius_sorted_by_distance(self, async_client: AsyncClient, nearby_reports):
        response = await async_client.get("/api/v1/reports/nearby", params={**ORIGIN, "radius_km": 10})

        assert response.status_code == 200
        data = response.json()
        assert descriptions(data) == ["Test cercano", "Test medio"]
        distances = {r["description"]: r["distance_km"] for r in data}
        assert distances["Test cercano"] == pytest.approx(0.64, abs=0.05)
        assert distances["Test medio"] == pytest.approx(4.31, abs=0.05)

    async def test_larger_radius_includes_farther_reports(self, async_client: AsyncClient, nearby_reports):
        response = await async_client.get("/api/v1/reports/nearby", params={**ORIGIN, "radius_km": 50})

        assert descriptions(response.json()) == ["Test cercano", "Test medio", "Test lejos"]

    async def test_nearby_does_not_require_session(self, async_client: AsyncClient, nearby_reports):
        response = await async_client.get("/api/v1/reports/nearby", params={**ORIGIN, "radius_km": 1})

        assert response.status_code == 200
        assert descriptions(response.json()) == ["Test cercano"]

    @pytest.mark.parametrize("params", [
        {"lng": -72.0},                                    # falta lat
        {"lat": 100, "lng": -72.0},                        # latitud fuera de rango
        {"lat": -45.5, "lng": -72.0, "radius_km": 0},      # radio debe ser mayor que 0
        {"lat": -45.5, "lng": -72.0, "radius_km": 101},    # radio máximo 100 km
    ])
    async def test_invalid_parameters_return_422(self, async_client: AsyncClient, params: dict):
        response = await async_client.get("/api/v1/reports/nearby", params=params)

        assert response.status_code == 422


class TestReportTtl:
    """
    Caducidad de reportes por antigüedad (HU-AE): REPORT_TTL_DAYS, hoy 3 días.
    Aplica igual a cualquier estado no resuelto (reported o in_rescue).
    """

    @pytest.fixture
    async def aged_reports(self, db_session: AsyncSession):
        now = datetime.now(timezone.utc)

        def report(description: str, age_days: float, status: str = "reported") -> AbandonedDogReport:
            return AbandonedDogReport(
                description=description, status=status,
                location=WKTElement(f"POINT({ORIGIN['lng']} {ORIGIN['lat'] - 0.001})", srid=4326),
                created_at=now - timedelta(days=age_days),
            )

        reports = [
            report("Test de 1 día", 1),
            report("Test justo en el límite", settings.REPORT_TTL_DAYS - 0.01),
            report("Test vencido", settings.REPORT_TTL_DAYS + 0.01),
            report("Test en rescate vencido", settings.REPORT_TTL_DAYS + 0.01, "in_rescue"),
        ]
        db_session.add_all(reports)
        await db_session.commit()
        yield reports
        for item in reports:
            await db_session.delete(item)
        await db_session.commit()

    async def test_expired_reports_are_excluded(self, async_client: AsyncClient, aged_reports):
        response = await async_client.get("/api/v1/reports/nearby", params={**ORIGIN, "radius_km": 10})

        assert response.status_code == 200
        assert descriptions(response.json()) == ["Test de 1 día", "Test justo en el límite"]

    async def test_resolved_report_is_excluded_regardless_of_age(self, async_client: AsyncClient, db_session: AsyncSession):
        report = AbandonedDogReport(
            description="Test resuelto reciente", status="resolved",
            location=WKTElement(f"POINT({ORIGIN['lng']} {ORIGIN['lat'] - 0.001})", srid=4326),
            created_at=datetime.now(timezone.utc),
        )
        db_session.add(report)
        await db_session.commit()

        response = await async_client.get("/api/v1/reports/nearby", params={**ORIGIN, "radius_km": 10})

        assert "Test resuelto reciente" not in descriptions(response.json())

        await db_session.delete(report)
        await db_session.commit()


class TestReportOptions:
    """
    Estados y comportamientos: se pueden combinar libremente, también "bien" con otros.
    """

    async def test_good_can_be_combined_with_other_conditions(self, async_client: AsyncClient, auth_headers: dict):
        payload = {**REPORT, "conditions": ["bien", "prenada", "parasitos"], "behaviors": ["amistoso", "sigue_personas"]}
        response = await async_client.post("/api/v1/reports", json=payload, headers=auth_headers)

        assert response.status_code == 201
        assert response.json()["conditions"] == ["bien", "prenada", "parasitos"]
        assert response.json()["behaviors"] == ["amistoso", "sigue_personas"]

    async def test_new_options_are_accepted(self, async_client: AsyncClient, auth_headers: dict):
        payload = {
            **REPORT,
            "conditions": ["atropellado", "sangrando", "no_se_mueve", "problemas_ojos", "problemas_piel"],
            "behaviors": ["decaido", "se_esconde", "huye", "ruidoso", "protector"],
        }
        response = await async_client.post("/api/v1/reports", json=payload, headers=auth_headers)

        assert response.status_code == 201
