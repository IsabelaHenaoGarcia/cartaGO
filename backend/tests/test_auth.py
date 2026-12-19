from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app import db as database
from app.auth import crear_token, hash_password
from app.db import Base
from app.main import app
from app.models import Usuario
from app.routers import auth as auth_router


@pytest.fixture
def auth_context(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'auth.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(database, "SessionLocal", factory)
    monkeypatch.setattr(auth_router, "SessionLocal", factory)
    auth_router._FAILS.clear()
    with factory.begin() as session:
        user = Usuario(
            alias="isabela_test",
            nombre="Isabela Test",
            email="isabela@example.test",
            password_hash=hash_password("clave-segura-123"),
            rol="ciudadano",
            activo=True,
        )
        admin = Usuario(
            alias="admin_test",
            nombre="Admin Test",
            email="admin@example.test",
            password_hash=hash_password("clave-admin-123"),
            rol="administrador",
            activo=True,
        )
        session.add_all([user, admin])
        session.flush()
        ids = user.id, admin.id
    with TestClient(app) as client:
        yield client, factory, ids
    auth_router._FAILS.clear()
    engine.dispose()


def test_login_case_insensitive_me_and_logout(auth_context):
    client, _, _ = auth_context
    response = client.post(
        "/api/auth/login",
        json={"email": "  ISABELA@Example.Test ", "password": "clave-segura-123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["usuario"]["email"] == "isabela@example.test"
    assert body["usuario"]["rol"] == "ciudadano"
    headers = {"Authorization": f"Bearer {body['token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["usuario"]["id"] == body["usuario"]["id"]
    assert client.post("/api/auth/logout", headers=headers).status_code == 204


def test_credenciales_incorrectas_no_revelan_que_campo_fallo(auth_context):
    client, _, _ = auth_context
    wrong_password = client.post(
        "/api/auth/login", json={"email": "isabela@example.test", "password": "incorrecta"}
    )
    wrong_email = client.post(
        "/api/auth/login", json={"email": "no-existe@example.test", "password": "incorrecta"}
    )
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json()["detail"] == wrong_email.json()["detail"] == "Correo o contraseña incorrectos."


def test_rechaza_sin_token_token_expirado_y_token_manipulado(auth_context):
    client, _, (user_id, _) = auth_context
    assert client.get("/api/auth/me").status_code == 401
    expired = crear_token(user_id, "ciudadano", ttl=-1)
    valid = crear_token(user_id, "ciudadano", ttl=3600)
    altered = valid[:-1] + ("A" if valid[-1] != "A" else "B")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {altered}"}).status_code == 401


def test_admin_route_denies_citizen_and_allows_admin(auth_context):
    client, _, (user_id, admin_id) = auth_context
    citizen = {"Authorization": f"Bearer {crear_token(user_id, 'ciudadano')}"}
    administrator = {"Authorization": f"Bearer {crear_token(admin_id, 'administrador')}"}
    assert client.get("/api/vision/acciones", headers=citizen).status_code == 403
    response = client.get("/api/vision/acciones", headers=administrator)
    assert response.status_code == 200


def test_registro_rechaza_correo_repetido_sin_importar_mayusculas(auth_context):
    client, factory, _ = auth_context
    response = client.post(
        "/api/auth/registro",
        json={"nombre": "Nueva Ciudadana", "email": "nueva@example.test", "password": "clave-nueva-123"},
    )
    assert response.status_code == 201
    duplicate = client.post(
        "/api/auth/registro",
        json={"nombre": "Duplicada", "email": "NUEVA@EXAMPLE.TEST", "password": "clave-nueva-123"},
    )
    assert duplicate.status_code == 409
    with factory() as session:
        assert session.query(Usuario).filter(Usuario.email == "nueva@example.test").count() == 1


def test_limitador_bloquea_el_sexto_intento(auth_context):
    client, _, _ = auth_context
    responses = [
        client.post(
            "/api/auth/login",
            json={"email": "limite@example.test", "password": "incorrecta"},
        )
        for _ in range(6)
    ]
    assert [response.status_code for response in responses] == [401, 401, 401, 401, 401, 429]
    assert "Espera un minuto" in responses[-1].json()["detail"]


def test_limitador_concurrente_no_admite_mas_de_cinco_intentos(auth_context):
    _, _, _ = auth_context

    def reservar(_):
        try:
            auth_router._limite("test-concurrente")
            return "permitido"
        except HTTPException as error:
            return error.status_code

    with ThreadPoolExecutor(max_workers=20) as executor:
        results = list(executor.map(reservar, range(20)))
    assert results.count("permitido") == 5
    assert results.count(429) == 15


def test_migracion_usuarios_antiguos_es_idempotente_y_conserva_datos(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'usuarios_antiguos.db').as_posix()}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE usuarios (id INTEGER PRIMARY KEY, alias VARCHAR(80) NOT NULL, "
                "puntos_saldo INTEGER NOT NULL DEFAULT 0, creado_en DATETIME)"
            )
        )
        connection.execute(
            text("INSERT INTO usuarios (id, alias, puntos_saldo) VALUES (7, 'antigua', 42)")
        )
    monkeypatch.setattr(database, "engine", engine)
    database.crear_tablas()
    database.crear_tablas()
    columns = {column["name"] for column in inspect(engine).get_columns("usuarios")}
    assert {"nombre", "email", "password_hash", "rol", "activo", "ultimo_acceso"} <= columns
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT id, alias, puntos_saldo, rol, activo FROM usuarios WHERE id = 7")
        ).one()
    assert tuple(row) == (7, "antigua", 42, "ciudadano", 1)
    engine.dispose()
