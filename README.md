# Adoptify

Adoptify es una plataforma de rescate y adopción animal: una app móvil y un portal web que comparten una misma API. Reúne en un solo lugar el reporte de mascotas en situación de calle y el proceso de adopción, y conecta a vecinos, adoptantes y fundaciones.

**Equipo:** Tiare Alarcón, Santiago Gallardo y Vittorio Dotte.

## Problema y objetivo

En Chile, el rescate y la adopción dependen de fundaciones que trabajan con información repartida entre Facebook, Instagram y WhatsApp. Los avisos se pierden en horas, no queda registro de quién atiende cada caso y quien quiere adoptar revisa fundación por fundación sin saber si el animal es compatible con su hogar.

**Objetivo:** construir una app móvil y un portal web sobre una API común que centralicen el reporte de mascotas y el proceso de adopción, protejan los datos personales según la normativa chilena y cubran el ciclo completo de rescate y adopción.

## Qué hace

Hay tres roles con un mismo login: **adoptante** (también el vecino que reporta), **fundación** y **administrador**.

- **App móvil (adoptantes):** mapa con mascotas en adopción, reportes de animales abandonados y veterinarias; reporte con foto y GPS; **Conecta**, que ordena los animales por compatibilidad; favoritos, postulación a adopción o a hogar temporal, y chat con las fundaciones.
- **App móvil (fundaciones):** animales por estado, publicación de animales, toma y resolución de reportes, interesados y chat.
- **Portal web:** gestión de animales, reportes en el mapa, hogares temporales cercanos, mensajes, revisión de postulaciones con cuestionario de adopción y socios. El administrador gestiona fundaciones, cuentas y altas de fundaciones nuevas, con registro de auditoría.

**Conecta** calcula un puntaje de 0 a 100 entre las preferencias del adoptante y cada animal, ponderando especie (30), tamaño (25), edad (25) y energía (20) ([`match.py`](Fase%202/backend/app/services/match.py)).

## Arquitectura y tecnologías

| Componente | Tecnologías | Carpeta |
| --- | --- | --- |
| **API REST** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 async | [`Fase 2/backend`](Fase%202/backend) |
| **Base de datos** | PostgreSQL 15 + PostGIS, Alembic (29 migraciones), Supabase en la nube | [`Fase 2/backend/alembic`](Fase%202/backend/alembic) |
| **Portal web** | React 19, TypeScript, Vite, Tailwind CSS, Leaflet | [`Fase 2/portal-fundaciones`](Fase%202/portal-fundaciones) |
| **App móvil** | Flutter, go_router, flutter_map, geolocator, camera | [`Fase 2/adoptify_app`](Fase%202/adoptify_app) |
| **Infraestructura** | Docker Compose, Supabase Storage, OpenStreetMap, SMTP | [`Fase 2/docker-compose.yml`](Fase%202/docker-compose.yml) |

- **Búsquedas por cercanía** con PostGIS (`ST_DWithin` e índices GiST). La API entrega latitud y longitud ya calculadas.
- **Seguridad:** JWT con roles, contraseñas con bcrypt, verificación en dos pasos por correo, RUT cifrado (Fernet + HMAC), seguridad por filas (RLS) en todas las tablas y fotos privadas con enlaces firmados.
- **Mapas con OpenStreetMap** en vez de Google Maps, para no depender de un servicio de pago.

## Desarrollo por fases

Se usó Scrum adaptado al semestre: 18 semanas, 3 fases y 9 sprints. El backlog pasó de 16 a 65 historias de usuario.

**[Fase 1](Fase%201) — Definición (semanas 1 a 4).** Análisis del problema, objetivos, alcance del MVP, elección de la arquitectura y del stack, plan de trabajo, carta Gantt y backlog inicial. Incluye la presentación del proyecto y las evidencias individuales.

**[Fase 2](Fase%202) — Desarrollo (semanas 5 a 15, sprints 1 a 6).** Entorno Docker con PostGIS, API base, registro y login con JWT y RUT, modelo de datos geoespacial, motor de compatibilidad, base del portal y de la app, mapa y reportes con GPS, subida de fotos, base compartida en Supabase, RUT cifrado, verificación en dos pasos, hogares temporales y veterinarias. Incluye el informe de avance con la evaluación económica.

**[Fase 3](Fase%203) — Integración y cierre (semanas 16 a 18, sprints 7 a 9).** Proceso de adopción completo (interesados, chat, cuestionario y postulaciones), expiración de reportes, pestañas por estado, vista de administración con auditoría, plan de QA, despliegue del backend y APK firmado. Documentación final: Product Vision, Product Backlog, Sprint Backlog, retrospectivas, modelo de datos, diseño UML, requerimientos no funcionales (ISO/IEC 25010), informe y presentación final.

## Cómo levantarlo

Requisitos: Docker Desktop, Node.js 20.19+ y Flutter 3.47+. Antes, copia `Fase 2/.env.example` a `Fase 2/.env` y complétalo.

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

- API (Swagger): http://localhost:8000/docs
- Portal web: http://localhost:5173

**Pruebas** (más de 580): `docker compose exec backend pytest` · `npm test` en el portal · `flutter test` en la app.

## Documentación

- [Backend: endpoints, base de datos, cuentas de prueba y pruebas](Fase%202/README.md)
- [Portal de fundaciones](Fase%202/portal-fundaciones/README.md)
- [App móvil](Fase%202/adoptify_app/README.md)
- [Informe final del proyecto](Fase%203/Informe_Final_Proyecto_APT_Adoptify.pdf)
