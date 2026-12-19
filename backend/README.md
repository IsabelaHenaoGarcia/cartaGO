# SOMBRA AI — backend

Backend de SOMBRA AI para Cartago, Valle del Cauca. Expone SOMBRA CORE, MOVE, VISION, Impact & Rewards, EXPLORE y Analytics mediante FastAPI. Los activos geoespaciales se descargan con el seed y se guardan localmente.

Las capas descargadas provienen de OpenStreetMap: © colaboradores de OpenStreetMap, disponibles bajo licencia ODbL. Los registros generados por el seed están identificados como datos de demostración.

## Requisitos

- Python 3.11 o superior.
- Conexión a Internet para instalar dependencias y descargar datos de OpenStreetMap.

## Instalación en Windows PowerShell

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m scripts.seed_datos
python -m scripts.verificar_backend
uvicorn app.main:app --reload
```

Edita `.env` y coloca tu propia clave de Gemini. La clave no se devuelve en el endpoint de salud y `.env` está excluido de Git.

## Instalación en Linux/macOS

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python -m scripts.seed_datos
python -m scripts.verificar_backend
uvicorn app.main:app --reload
```

## Servidor y endpoint de salud

Desde `backend/`:

```powershell
uvicorn app.main:app --reload
Invoke-RestMethod http://127.0.0.1:8000/api/health | ConvertTo-Json -Depth 5
```

```bash
uvicorn app.main:app --reload
curl http://127.0.0.1:8000/api/health
```

La documentación interactiva queda en [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Los activos que aún no se hayan descargado aparecen como `false`; esto no oculta el estado operativo de la API.

## SOMBRA CORE

Las horas se interpretan en `America/Bogota`. Las consultas de punto admiten únicamente la caja geográfica configurada para Cartago. Clima y sombras usan caché local de 15 minutos; si Open-Meteo falla o la fecha queda fuera del pronóstico, el clima responde con `fuente: "estimado"` y `es_demo: true`. Los cálculos numéricos de comodidad son deterministas; Gemini solo redacta una explicación del resultado ya calculado y usa plantilla si la clave falta o el servicio no responde.

| Método y ruta | Parámetros / cuerpo | Resultado |
| --- | --- | --- |
| `GET /api/core/clima?hora=12:00` | `hora` opcional: hora local o ISO 8601 | Variables meteorológicas horarias, `fuente` y `es_demo`. |
| `GET /api/core/sol?fecha=2026-12-13&hora=12:00` | `fecha` y `hora` opcionales | Elevación y azimut solar, amanecer, atardecer, mediodía solar y hora de máxima exposición. |
| `GET /api/core/sombras?hora=12:00&bbox=-75.95,4.73,-75.90,4.78` | `bbox` opcional: `min_lon,min_lat,max_lon,max_lat` | FeatureCollection GeoJSON EPSG:4326; alturas estimadas se marcan en `altura_fuente`. |
| `GET /api/core/comodidad?lat=4.7464&lon=-75.9117&hora=12:00` | Coordenadas y hora | Índice 0–100, categoría/color, subíndices ponderados, efecto de sombra y clima usado. |
| `GET /api/core/comodidad/linea-tiempo?lat=4.7464&lon=-75.9117&fecha=2026-12-13` | Coordenadas y fecha requeridas | Índice por hora y mejor franja de hasta tres horas. |
| `GET /api/core/comodidad/mapa?hora=12:00&resolucion=0.01` | Hora opcional; resolución entre 0.005° y 0.05° | FeatureCollection de puntos coloreados con metadatos de área, resolución y origen estimado. |
| `POST /api/core/explicar` | JSON `{"clima":{"apparent_temperature":29},"resultado":{"indice":68,"categoria":"Cómodo"}}` | Texto breve y recomendaciones; la respuesta identifica si provino de Gemini o plantilla. |

Los sombreadores combinan edificios, copas de árboles y cubiertas permanentes de OpenStreetMap. Cuando OSM no incluye altura o número de pisos, se aplica un valor por tipo de edificio y se identifica como estimado. El modelo de comodidad reduce radiación directa y UV bajo sombra, conserva parte de la difusa y omite radiación y UV de noche.

## SOMBRA MOVE

MOVE usa los grafos locales dirigidos de OSM. El modo peatonal compara sombra durante el día e iluminación y fallas de alumbrado de noche. Moto y carro usan el grafo vehicular, velocidades por tipo de vía y penalizaciones por baches graves activos. Los reportes resueltos no penalizan. Las penalizaciones de reportes se pueden invalidar desde `app.services.ruteador.invalidar_cache_penalizaciones()` cuando otro módulo las actualice.

`POST /api/move/ruta` recibe origen/destino como `{ "lat": ..., "lon": ... }` o `{ "nombre": "..." }`, `modo` (`peaton`, `moto`, `carro`), hora opcional y `preferencia` continua 0–1 o `preset` (`rapida`, `equilibrada`, `fresca`, `segura`). Devuelve ruta rápida y recomendada, métricas comparativas, alertas y tramos GeoJSON segmentados. Los ejemplos completos están en `/docs`.

También están disponibles `GET /api/move/lugares?q=Casa%20del%20Virrey`, `GET /api/move/oasis-cercanos?lat=4.7464&lon=-75.9117&radio=800` y `GET /api/move/alertas?bbox=-75.95,4.73,-75.90,4.78`. La búsqueda de lugares y oasis usa la base de datos/capas OSM locales; resultados de registros sembrados aparecen marcados como demostración.

## SOMBRA VISION

`POST /api/vision/reportes` recibe multipart opcional con `archivo`, `lat`, `lon`, `descripcion` y `usuario_id`. Las imágenes admitidas (JPEG, PNG, WEBP) se decodifican para validar contenido; se permite MP4 de hasta 30 s si `ffmpeg`/`ffprobe` están instalados. Tamaño máximo: 8 MB. Se guardan con UUID en `uploads/` y las URLs se sirven bajo `/uploads/`. GPS EXIF se usa si está disponible. Gemini clasifica con esquema Pydantic; sin clave o ante error, el reporte queda pendiente de clasificación, sin puntos.

El endpoint confirma el reporte del mismo tipo abierto a menos de 40 m. Rechaza reutilización de hash perceptual mientras el reporte correspondiente siga abierto. `POST /api/vision/reportes/{id}/resolucion` adjunta foto después y solo marca resuelto si la verificación visual supera el umbral configurado. Administración de estado requiere `VISION_ADMIN_TOKEN` en `.env` y header `X-Admin-Token`. Las rutas de consulta son `GET /api/vision/reportes` (filtros y paginación) y `GET /api/vision/reportes/{id}`. Los eventos de puntos quedan sin acreditar hasta el Módulo 5.

Pruebas VISION: `pytest -q tests/test_vision.py` (incluye Gemini simulado, duplicados a 39/41 m, imagen inválida, hash reutilizado y reparación aceptada/rechazada). No se ejecutaron por indicación del usuario.

## SOMBRA IMPACT & REWARDS

`GET /api/impact/marcas` y `GET /api/impact/promociones` consultan el catálogo; promociones acepta `marca_id`, `costo_max` y ubicación/radio opcionales. `POST /api/impact/canjear` recibe `usuario_id` y `promocion_id`, valida saldo, vigencia y stock, reserva stock y crea un débito del libro mayor en una transacción. Los códigos vencen a las 72 horas; `POST /api/impact/canjes/{codigo}/usar` requiere `X-Marca-Token` configurado con `VISION_ADMIN_TOKEN`.

El perfil está en `GET /api/impact/usuarios/{id}`. `POST /api/impact/patrocinios` registra propuestas y `PATCH /api/impact/patrocinios/{id}?estado=en_ejecucion` avanza el estado; completar exige referencia de evidencia y activa Oasis Aliado. Los puntos se calculan como suma de `TransaccionPuntos`; reglas y límites están en `config.py`. Tests escritos en `tests/test_impact.py`; no ejecutados en esta entrega.

## Seed y pruebas

```powershell
python -m scripts.seed_datos
python -m scripts.seed_datos --reset
pytest -q
```

```bash
python -m scripts.seed_datos
python -m scripts.seed_datos --reset
pytest -q
```

`--reset` elimina únicamente los registros demo propios del seed en una base SQLite y luego los vuelve a insertar. Conserva otros reportes, cuentas y archivos locales. Para ejecutar sin red y usar las capas locales disponibles, agrega `--sin-descarga`. El comando único de regresión y cobertura aproximada CORE/MOVE es `python -m scripts.verificar_backend`; regenera el contrato con `python -m scripts.generar_contrato_api`.

## Configuración

Las variables se leen desde `.env`:

| Variable | Uso |
| --- | --- |
| `GEMINI_API_KEY` | Clave opcional del SDK Gemini; el estado de salud solo indica si está configurada. |
| `GEMINI_MODEL` | Modelo principal, por defecto `gemini-3.5-flash-lite`. |
| `GEMINI_MODELOS_RESPALDO` | Modelos alternativos, en orden, para un 404 de modelo no disponible. |
| `DATABASE_URL` | SQLAlchemy URL. Por defecto SQLite en `data/sombra_cartago.db`. |
| `OSM_OVERPASS_URL` | API regional de Overpass, por defecto `https://overpass.osm.lat/api`. |

Para migrar a PostgreSQL instala `pip install "psycopg[binary]"` y cambia `DATABASE_URL` por `postgresql+psycopg://usuario:clave@host:5432/sombra`. En SQLite la exclusión de canjes es local a un proceso: usa un solo worker; PostgreSQL usa bloqueo de fila.

## SOMBRA EXPLORE

POST /api/explore/itinerario recibe presupuesto_cop, tiempo_min, intereses, hora_inicio ISO, punto_inicio y movilidad. Filtra catálogo por interés, costo, duración y horario; planifica tramos MOVE frescos con sombra y comodidad, y devuelve alternativas gratuitas, sugerencias Oasis y resumen de gasto. La narrativa usa datos locales con fallback cauteloso. Tests escritos en tests/test_explore.py; revisar estado de ejecución en el informe.

## SOMBRA ANALYTICS & TRANSPARENCY

Endpoints: GET /api/analytics/kpis, /series, /mapa-calor, /antes-despues; POST /api/analytics/informe; exportaciones GET /exportar/reportes.csv, /exportar/kpis.csv y /exportar/informe.md. Todos aceptan filtros opcionales desde, hasta, barrio y categoria. El informe usa Gemini estructurado con fallback de plantilla y caché por hash en proceso. La reducción térmica publicada es una estimación ilustrativa (0.02 °C por árbol de patrocinios completados), no medición del microclima; el estrés por barrio usa un clima de referencia compartido porque no hay observaciones meteorológicas locales por barrio. Tests en tests/test_analytics.py.
