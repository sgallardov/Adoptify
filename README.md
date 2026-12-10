# Adoptify

Plataforma de rescate y adopción animal. Conecta a personas que quieren adoptar con fundaciones, y permite reportar mascotas abandonadas en un mapa para que las fundaciones las rescaten.

Proyecto de título (Capstone) de Ingeniería en Informática, Duoc UC.

**Equipo:** Tiare Alarcón, Santiago Gallardo y Vittorio Dotte.

## Qué hace

- **App móvil (adoptantes y ciudadanos):** mapa de mascotas en adopción, reportes de mascotas abandonadas y veterinarias; **Conecta**, que sugiere mascotas compatibles; favoritos; chat con las fundaciones y postulación a adopción u hogar temporal.
- **App móvil (fundaciones):** vista propia para publicar animales, revisar el mapa y responder mensajes.
- **Portal web (fundaciones y administración):** gestión de animales, reportes cercanos, postulaciones, cuestionario de adopción, mensajes y administración de cuentas.

## Arquitectura

| Parte | Tecnología | Carpeta |
| --- | --- | --- |
| API | FastAPI (Python) + PostgreSQL/PostGIS, en Docker | [`Fase 2/backend`](Fase%202/backend) |
| Portal web | React + TypeScript + Vite + TailwindCSS | [`Fase 2/portal-fundaciones`](Fase%202/portal-fundaciones) |
| App móvil | Flutter | [`Fase 2/adoptify_app`](Fase%202/adoptify_app) |

Mapas con OpenStreetMap; fotos en un almacenamiento privado (Supabase Storage) con enlaces que caducan.

## Cómo levantarlo

Requisitos: Docker Desktop, Node.js 20.19+ y Flutter 3.47+.

```powershell
# API y base de datos (desde "Fase 2")
docker compose up --build -d
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.db.seed

# Portal web (desde "Fase 2/portal-fundaciones")
npm ci
npm run dev

# App móvil (desde "Fase 2/adoptify_app")
flutter pub get
flutter run
```

- Documentación de la API (Swagger): http://localhost:8000/docs
- Portal web: http://localhost:5173

Antes de levantar la API hay que copiar `Fase 2/.env.example` a `Fase 2/.env` y completarlo.

## Documentación

- [Backend, API, base de datos y pruebas](Fase%202/README.md)
- [Portal de fundaciones](Fase%202/portal-fundaciones/README.md)
- [App móvil](Fase%202/adoptify_app/README.md)

## Estructura del repositorio

| Carpeta | Contenido |
| --- | --- |
| `Fase 1/` | Documentos académicos de la primera fase |
| `Fase 2/` | Código: API, portal web y app móvil |
| `Fase 3/` | Documentos académicos de la fase final |
