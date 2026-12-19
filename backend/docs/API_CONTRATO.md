# Contrato API SOMBRA AI

Contrato generado desde `app.openapi()`; fuente normativa: `/openapi.json`.

Versión: `0.1.0`

## Endpoints

### `GET /api/analytics/antes-despues`

Antes Despues

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/exportar/informe.md`

Exportar Markdown

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/exportar/kpis.csv`

Exportar Kpis

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/exportar/reportes.csv`

Exportar Reportes

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/analytics/informe`

Informe

Cuerpo:

- `application/json`; esquema `#/components/schemas/InformeIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/kpis`

Kpis

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/mapa-calor`

Mapa

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/analytics/series`

Series

Parámetros:

- `desde` (query, opcional): 
- `hasta` (query, opcional): 
- `barrio` (query, opcional): 
- `categoria` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/auth/cuentas-demo`

Cuentas Demo

Respuestas documentadas:

- `200`: Successful Response

### `POST /api/auth/login`

Login

Cuerpo:

- `application/json`; esquema `#/components/schemas/LoginIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/auth/logout`

Logout

Respuestas documentadas:

- `204`: Successful Response

### `GET /api/auth/me`

Me

Parámetros:

- `authorization` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/auth/registro`

Registro

Cuerpo:

- `application/json`; esquema `#/components/schemas/RegistroIn`.

Respuestas documentadas:

- `201`: Successful Response
- `422`: Validation Error

### `GET /api/core/capas`

Capas urbanas de calor, vegetación y zonas verdes

Respuestas documentadas:

- `200`: Successful Response

### `GET /api/core/capas/{identificador}/imagen.png`

Imagen coloreada de una capa

Parámetros:

- `identificador` (path, requerido): string

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/capas/{identificador}/limites`

Límites geográficos de una capa

Parámetros:

- `identificador` (path, requerido): string

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/clima`

Clima horario de Cartago

Parámetros:

- `hora` (query, opcional): HH:MM local o fecha-hora ISO 8601; por defecto la hora actual.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/comodidad`

Índice de comodidad para un punto

Parámetros:

- `lat` (query, requerido): Latitud WGS84 dentro del área de Cartago.
- `lon` (query, requerido): Longitud WGS84 dentro del área de Cartago.
- `hora` (query, opcional): HH:MM local o fecha-hora ISO 8601.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/comodidad/linea-tiempo`

Comodidad hora a hora y mejor franja

Parámetros:

- `lat` (query, requerido): Latitud WGS84 dentro de Cartago.
- `lon` (query, requerido): Longitud WGS84 dentro de Cartago.
- `fecha` (query, requerido): Día local en formato AAAA-MM-DD.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/comodidad/mapa`

Cuadrícula de comodidad para el mapa

Parámetros:

- `hora` (query, opcional): HH:MM local o fecha-hora ISO 8601.
- `resolucion` (query, opcional): Separación aproximada entre puntos, en grados.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/core/explicar`

Explica un resultado ya calculado de comodidad

Cuerpo:

- `application/json`; esquema `#/components/schemas/ExplicarCORERequest`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/sol`

Posición solar y eventos del día

Parámetros:

- `fecha` (query, opcional): Día local de Cartago, formato AAAA-MM-DD.
- `hora` (query, opcional): HH:MM local o fecha-hora ISO 8601.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/core/sombras`

Sombras de edificios, árboles y cubiertas

Parámetros:

- `hora` (query, opcional): HH:MM local o fecha-hora ISO 8601.
- `bbox` (query, opcional): min_lon,min_lat,max_lon,max_lat; si falta usa el área urbana.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/explore/itinerario`

Planifica visitas con presupuesto, horario y rutas frescas

Cuerpo:

- `application/json`; esquema `#/components/schemas/ItinerarioIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/health`

Estado de la API y sus recursos

Respuestas documentadas:

- `200`: Successful Response

### `POST /api/impact/canjear`

Canjear

Parámetros:

- `authorization` (header, opcional): 

Cuerpo:

- `application/json`; esquema `#/components/schemas/CanjearIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/impact/canjes/{codigo}/usar`

Usar

Parámetros:

- `codigo` (path, requerido): string
- `x-marca-token` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/impact/marcas`

Marcas

Respuestas documentadas:

- `200`: Successful Response

### `POST /api/impact/patrocinios`

Patrocinar

Cuerpo:

- `application/json`; esquema `#/components/schemas/PatrocinioIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `PATCH /api/impact/patrocinios/{pid}`

Estado Patrocinio

Parámetros:

- `pid` (path, requerido): integer
- `estado` (query, requerido): string
- `evidencia` (query, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/impact/perfil`

Mi Perfil

Parámetros:

- `authorization` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/impact/promociones`

Promociones

Parámetros:

- `marca_id` (query, opcional): 
- `costo_max` (query, opcional): 
- `lat` (query, opcional): 
- `lon` (query, opcional): 
- `radio_m` (query, opcional): number

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/impact/usuarios`

Obtener O Crear Usuario

Cuerpo:

- `application/json`; esquema `#/components/schemas/UsuarioAliasIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/impact/usuarios/{uid}`

Perfil

Parámetros:

- `uid` (path, requerido): integer
- `authorization` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/move/alertas`

Lista huecos graves y fallas de alumbrado activos

Parámetros:

- `bbox` (query, opcional): Caja opcional min_lon,min_lat,max_lon,max_lat.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/move/asistente`

Interpreta una solicitud de viaje y calcula la ruta

Cuerpo:

- `application/json`; esquema `#/components/schemas/AsistenteMOVEIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/move/ejemplo`

Recorrido de demostración nocturno

Respuestas documentadas:

- `200`: Successful Response

### `GET /api/move/lugares`

Busca lugares guardados localmente

Parámetros:

- `q` (query, requerido): Nombre de barrio, sitio, marca o calle.
- `limite` (query, opcional): integer

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/move/oasis-cercanos`

Encuentra parques y Oasis Aliados cercanos

Parámetros:

- `lat` (query, requerido): Latitud WGS84 en Cartago.
- `lon` (query, requerido): Longitud WGS84 en Cartago.
- `radio` (query, opcional): Radio de búsqueda en metros.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/move/ruta`

Compara la ruta rápida con la recomendada

Cuerpo:

- `application/json`; esquema `#/components/schemas/RutaMOVERequest`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/vision/acciones`

Lista las acciones propuestas para revisión administrativa

Parámetros:

- `estado` (query, opcional): string
- `limite` (query, opcional): integer
- `authorization` (header, opcional): 
- `x-admin-token` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `PATCH /api/vision/acciones/{accion_id}`

Aprueba o descarta una acción propuesta

Parámetros:

- `accion_id` (path, requerido): integer
- `authorization` (header, opcional): 
- `x-admin-token` (header, opcional): 

Cuerpo:

- `application/json`; esquema `#/components/schemas/EstadoAccionIn`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `DELETE /api/vision/demo/simular-luminaria`

Limpia el reporte de luminaria demo (administrador)

Parámetros:

- `authorization` (header, opcional): 
- `x-admin-token` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/vision/demo/simular-luminaria`

Simula el ciclo nocturno de una luminaria (administrador)

Parámetros:

- `authorization` (header, opcional): 
- `x-admin-token` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/vision/mapa`

Feed de reportes ciudadanos para el mapa

Parámetros:

- `categoria` (query, opcional): 
- `nivel` (query, opcional): 
- `estado` (query, opcional): 
- `bbox` (query, opcional): 
- `zoom` (query, opcional): integer
- `limite` (query, opcional): integer

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/vision/reportes`

Lista reportes con filtros y paginación

Parámetros:

- `estado` (query, opcional): 
- `categoria` (query, opcional): 
- `barrio` (query, opcional): 
- `bbox` (query, opcional): 
- `limite` (query, opcional): integer
- `offset` (query, opcional): integer

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/vision/reportes`

Crea reporte y clasifica evidencia visual

Parámetros:

- `authorization` (header, opcional): 

Cuerpo:

- `multipart/form-data`; esquema `#/components/schemas/Body_crear_reporte_api_vision_reportes_post`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `GET /api/vision/reportes/{reporte_id}`

Obtiene un reporte

Parámetros:

- `reporte_id` (path, requerido): integer

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/vision/reportes/{reporte_id}/confirmar`

Confirma un reporte ciudadano

Parámetros:

- `reporte_id` (path, requerido): integer
- `authorization` (header, opcional): 

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `PATCH /api/vision/reportes/{reporte_id}/estado`

Actualiza estado administrativo

Parámetros:

- `reporte_id` (path, requerido): integer
- `authorization` (header, opcional): 
- `x-admin-token` (header, opcional): 

Cuerpo:

- `application/x-www-form-urlencoded`; esquema `#/components/schemas/Body_cambiar_estado_api_vision_reportes__reporte_id__estado_patch`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error

### `POST /api/vision/reportes/{reporte_id}/resolucion`

Adjunta evidencia después y verifica reparación

Parámetros:

- `reporte_id` (path, requerido): integer

Cuerpo:

- `multipart/form-data`; esquema `#/components/schemas/Body_resolver_api_vision_reportes__reporte_id__resolucion_post`.

Respuestas documentadas:

- `200`: Successful Response
- `422`: Validation Error
