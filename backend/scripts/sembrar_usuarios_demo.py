"""Crea o elimina cuentas demo de autenticación (requiere secretos en .env)."""
import argparse, sys
from datetime import datetime, timezone, timedelta
from sqlalchemy import func, select
from app import config
from app.auth import hash_password
from app.db import crear_tablas, SessionLocal
from app.models import Usuario, Reporte, TransaccionPuntos, Promocion, Canje

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--limpiar",action="store_true");args=parser.parse_args()
    if not args.limpiar and (not config.DEMO_PASSWORD_ADMIN or not config.DEMO_PASSWORD_ISABELA):
        print("Configura DEMO_PASSWORD_ADMIN y DEMO_PASSWORD_ISABELA en backend/.env antes de sembrar.");return 2
    crear_tablas()
    with SessionLocal.begin() as db:
        if args.limpiar:
            isabela_cleanup=db.scalar(select(Usuario).where(func.lower(Usuario.email)=="isabela@sombra.demo"))
            if isabela_cleanup:
                prefix="l3_isabela_"
                for report in db.scalars(select(Reporte).where(Reporte.usuario_id==isabela_cleanup.id,Reporte.descripcion.like("[L3 demo]%"))).all():db.delete(report)
                for tx in db.scalars(select(TransaccionPuntos).where(TransaccionPuntos.usuario_id==isabela_cleanup.id,TransaccionPuntos.referencia.like(prefix+"%"))).all():db.delete(tx)
                for redemption in db.scalars(select(Canje).where(Canje.usuario_id==isabela_cleanup.id,Canje.codigo=="SOM-L3ISABELA120")).all():db.delete(redemption)
        rows=(("Administrador Sombra","admin@sombra.demo","admin_sombra","administrador",config.DEMO_PASSWORD_ADMIN),
              ("Isabela Henao García","isabela@sombra.demo","isabela_h","ciudadano",config.DEMO_PASSWORD_ISABELA))
        for name,email,alias,role,password in rows:
            user=db.scalar(select(Usuario).where(func.lower(Usuario.email)==email))
            if args.limpiar:
                if user:db.delete(user)
                continue
            if not user:
                user=Usuario(alias=alias,nombre=name,email=email,rol=role,activo=True,password_hash=hash_password(password),es_demo=True)
                db.add(user)
            else:
                user.nombre=name;user.rol=role;user.activo=True;user.password_hash=hash_password(password);user.es_demo=True
        db.flush()
        isabela=db.scalar(select(Usuario).where(func.lower(Usuario.email)=="isabela@sombra.demo"))
        if isabela:
            prefix="l3_isabela_"
            if args.limpiar:
                for report in db.scalars(select(Reporte).where(Reporte.usuario_id==isabela.id,Reporte.descripcion.like("[L3 demo]%"))).all():db.delete(report)
                for tx in db.scalars(select(TransaccionPuntos).where(TransaccionPuntos.usuario_id==isabela.id,TransaccionPuntos.referencia.like(prefix+"%"))).all():db.delete(tx)
                for redemption in db.scalars(select(Canje).where(Canje.usuario_id==isabela.id,Canje.codigo=="SOM-L3ISABELA120")).all():db.delete(redemption)
            else:
                seeded=db.scalars(select(Reporte).where(Reporte.usuario_id==isabela.id,Reporte.descripcion.like("[L3 demo]%"))).all()
                if not seeded:
                    now=datetime.now(timezone.utc)
                    samples=[("alumbrado","resuelto",4.7464,-75.9117,now-timedelta(days=8)),("bache","pendiente",4.7501,-75.9142,now-timedelta(days=2)),("arbolado","en_proceso",4.7428,-75.9071,now-timedelta(days=1))]
                    for index,(category,status,lat,lon,created) in enumerate(samples):
                        report=Reporte(usuario_id=isabela.id,categoria=category,urgencia="media",estado=status,descripcion=f"[L3 demo] Reporte de muestra {index+1}",lat=lat,lon=lon,es_demo=True,creado_en=created)
                        db.add(report);db.flush()
                        if index==0:report.resuelto_en=created+timedelta(days=1)
                        db.add(TransaccionPuntos(usuario_id=isabela.id,delta=40,motivo="reporte_validado",referencia=f"{prefix}reporte_{index+1}"))
                promo=db.scalar(select(Promocion).where(Promocion.stock>0).order_by(Promocion.id))
                if promo and not db.scalar(select(Canje.id).where(Canje.codigo=="SOM-L3ISABELA120")):
                    promo.stock-=1;db.add(Canje(usuario_id=isabela.id,promocion_id=promo.id,codigo="SOM-L3ISABELA120",estado="generado"));db.add(TransaccionPuntos(usuario_id=isabela.id,delta=-promo.costo_puntos,motivo="canje_promocion",referencia="l3_isabela_canje"))
    print("Cuentas demo eliminadas." if args.limpiar else "Cuentas demo listas.");return 0
if __name__=="__main__":sys.exit(main())
