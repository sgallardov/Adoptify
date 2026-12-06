"""Script de limpieza de datos de prueba: qué fotos del bucket borra."""
from datetime import datetime, timedelta, timezone

from app.db.cleanup_demo import BucketFile, files_to_delete

NOW = datetime(2026, 12, 5, 20, 0, tzinfo=timezone.utc)


def file(name: str, minutes_ago: int | None) -> BucketFile:
    return BucketFile(name, None if minutes_ago is None else NOW - timedelta(minutes=minutes_ago))


def test_deletes_animal_and_report_photos_even_if_recent():
    files = [file("luna.jpg", 5), file("reporte.png", 600)]
    assert files_to_delete(files, {"luna.jpg", "reporte.png"}, set(), NOW) == ["luna.jpg", "reporte.png"]


def test_deletes_old_orphans_but_not_recent_uploads():
    # Una foto recién subida todavía puede estar esperando su fila (se publica justo ahora)
    files = [file("vieja.jpg", 120), file("recien.jpg", 10), file("sin_fecha.jpg", None)]
    assert files_to_delete(files, set(), set(), NOW) == ["vieja.jpg"]


def test_never_deletes_photos_still_in_use():
    files = [file("fundacion.png", 600), file("compartida.jpg", 600)]
    referenced = {"fundacion.png", "compartida.jpg"}
    assert files_to_delete(files, {"compartida.jpg"}, referenced, NOW) == []
