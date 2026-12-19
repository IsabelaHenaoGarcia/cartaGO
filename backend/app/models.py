"""Modelos SQLAlchemy del ciclo detectar → actuar → recompensar → medir."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    alias: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    puntos_saldo: Mapped[int] = mapped_column(Integer, default=0)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)
    nombre: Mapped[str | None] = mapped_column(String(160), nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True, unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(512), nullable=True)
    rol: Mapped[str] = mapped_column(String(24), default="ciudadano", nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ultimo_acceso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    reportes: Mapped[list[Reporte]] = relationship(back_populates="usuario")
    transacciones: Mapped[list[TransaccionPuntos]] = relationship(back_populates="usuario")


class Reporte(Base):
    __tablename__ = "reportes"
    __table_args__ = (Index("ix_reportes_estado_categoria", "estado", "categoria"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    categoria: Mapped[str] = mapped_column(String(24), index=True)
    urgencia: Mapped[str] = mapped_column(String(16), default="media")
    estado: Mapped[str] = mapped_column(String(16), default="pendiente", index=True)
    descripcion: Mapped[str] = mapped_column(Text, default="")
    lat: Mapped[float] = mapped_column(Float, index=True)
    lon: Mapped[float] = mapped_column(Float, index=True)
    barrio: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    foto_antes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    foto_despues: Mapped[str | None] = mapped_column(String(500), nullable=True)
    hash_imagen: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    confirmaciones: Mapped[int] = mapped_column(Integer, default=0)
    prioridad: Mapped[float] = mapped_column(Float, default=0.0)
    riesgo_puntaje: Mapped[int] = mapped_column(Integer, default=0)
    riesgo_nivel: Mapped[str] = mapped_column(String(16), default="bajo", index=True)
    riesgo_desglose: Mapped[str] = mapped_column(Text, default="{}")
    verificacion_gemini: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    verificacion_motivo: Mapped[str | None] = mapped_column(Text, nullable=True)
    verificacion_fuente: Mapped[str | None] = mapped_column(String(32), nullable=True)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc, index=True)
    resuelto_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    usuario: Mapped[Usuario | None] = relationship(back_populates="reportes")


class AccionReporte(Base):
    __tablename__ = "acciones_reportes"
    id: Mapped[int] = mapped_column(primary_key=True)
    reporte_id: Mapped[int] = mapped_column(ForeignKey("reportes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(48), index=True)
    nivel: Mapped[str] = mapped_column(String(16), index=True)
    texto: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(16), default="propuesta", index=True)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)


class ConfirmacionReporte(Base):
    __tablename__ = "confirmaciones_reportes"
    __table_args__ = (UniqueConstraint("reporte_id", "usuario_id", name="uq_confirmacion_reporte_usuario"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reporte_id: Mapped[int] = mapped_column(ForeignKey("reportes.id", ondelete="CASCADE"), index=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)


class SitioTuristico(Base):
    __tablename__ = "sitios_turisticos"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    categoria: Mapped[str] = mapped_column(String(80), default="sitio de interés")
    descripcion_historica: Mapped[str] = mapped_column(Text, default="Información general pendiente de verificación.")
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    costo_cop: Mapped[int] = mapped_column(Integer, default=0)
    duracion_min: Mapped[int] = mapped_column(Integer, default=30)
    horario_apertura: Mapped[str | None] = mapped_column(String(8), nullable=True)
    horario_cierre: Mapped[str | None] = mapped_column(String(8), nullable=True)
    techado: Mapped[bool] = mapped_column(Boolean, default=False)
    sombra: Mapped[bool] = mapped_column(Boolean, default=False)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class MarcaAliada(Base):
    __tablename__ = "marcas_aliadas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(140), unique=True, index=True)
    tipo: Mapped[str] = mapped_column(String(80), default="comercio")
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    direccion: Mapped[str | None] = mapped_column(String(240), nullable=True)
    es_oasis: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    es_demo: Mapped[bool] = mapped_column(Boolean, default=True)

    promociones: Mapped[list[Promocion]] = relationship(back_populates="marca", cascade="all, delete-orphan")
    patrocinios: Mapped[list[Patrocinio]] = relationship(back_populates="marca")


class Promocion(Base):
    __tablename__ = "promociones"

    id: Mapped[int] = mapped_column(primary_key=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("marcas_aliadas.id", ondelete="CASCADE"), index=True)
    titulo: Mapped[str] = mapped_column(String(180))
    descuento: Mapped[str] = mapped_column(String(80), default="")
    costo_puntos: Mapped[int] = mapped_column(Integer, default=0)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    vigencia: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    marca: Mapped[MarcaAliada] = relationship(back_populates="promociones")


class Canje(Base):
    __tablename__ = "canjes"
    __table_args__ = (UniqueConstraint("codigo", name="uq_canjes_codigo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    promocion_id: Mapped[int] = mapped_column(ForeignKey("promociones.id", ondelete="RESTRICT"), index=True)
    codigo: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    estado: Mapped[str] = mapped_column(String(16), default="generado")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)


class TransaccionPuntos(Base):
    __tablename__ = "transacciones_puntos"

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    delta: Mapped[int] = mapped_column(Integer)
    motivo: Mapped[str] = mapped_column(String(160))
    referencia: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc, index=True)

    usuario: Mapped[Usuario] = relationship(back_populates="transacciones")


class Patrocinio(Base):
    __tablename__ = "patrocinios"

    id: Mapped[int] = mapped_column(primary_key=True)
    marca_id: Mapped[int] = mapped_column(ForeignKey("marcas_aliadas.id", ondelete="RESTRICT"), index=True)
    reporte_id: Mapped[int | None] = mapped_column(ForeignKey("reportes.id", ondelete="SET NULL"), nullable=True, index=True)
    descripcion: Mapped[str] = mapped_column(Text)
    arboles: Mapped[int] = mapped_column(Integer, default=0)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    estado: Mapped[str] = mapped_column(String(24), default="propuesto")
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora_utc)

    marca: Mapped[MarcaAliada] = relationship(back_populates="patrocinios")


class Barrio(Base):
    __tablename__ = "barrios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    centroide_lat: Mapped[float] = mapped_column(Float)
    centroide_lon: Mapped[float] = mapped_column(Float)
    geometria: Mapped[str | None] = mapped_column(Text, nullable=True, doc="GeoJSON simplificado si OSM lo provee.")
    es_aproximado: Mapped[bool] = mapped_column(Boolean, default=False)
