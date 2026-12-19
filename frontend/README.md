# SOMBRA AI · Frontend

Interfaz móvil primero para SOMBRA AI, construida con React 18 y Vite. Los cálculos y datos urbanos pertenecen al backend FastAPI; esta app solo los consulta y presenta.

## Requisitos

- Node.js 20 o posterior y npm.
- Backend SOMBRA AI disponible en `http://localhost:8000` para comprobar el estado del servicio.

## Instalar y ejecutar

### Windows PowerShell

```powershell
cd "C:\Users\ASUS\Downloads\HACKATON #1G\frontend"
npm install
Copy-Item .env.example .env
npm run dev
```

### Linux o macOS

```bash
cd "HACKATON #1G/frontend"
npm install
cp .env.example .env
npm run dev
```

Vite sirve la app en `http://127.0.0.1:5173`. El proxy de desarrollo dirige `/api` a `VITE_API_URL` (por defecto, `http://localhost:8000`) para evitar CORS. Cambia esa variable si el backend escucha en otro host.

Inicia el backend desde otra terminal:

```powershell
cd "C:\Users\ASUS\Downloads\HACKATON #1G\backend"
python -m uvicorn app.main:app --reload --port 8000
```

## Verificaciones

```bash
npm run lint
npm test
npm run build
```

## FRONT 1

La cabecera consulta `GET /api/health` y muestra conexión, comprobación, error o ausencia de estado, con reintento. Las otras cuatro páginas son esqueletos de navegación; sus módulos aún no consultan endpoints.

La bienvenida permite guardar un alias en `localStorage`. El contrato actual no contiene endpoint para crear ni recuperar usuarios, así que el alias es local a este dispositivo. La clave de Gemini no se usa ni se guarda en el frontend.

## FRONT 2 · SOMBRA MOVE

Mover usa Leaflet y teselas de OpenStreetMap para Cartago. Consume los contratos reales de `/api/move/lugares`, `/api/move/ruta`, `/api/move/alertas`, `/api/move/oasis-cercanos` y los endpoints `/api/core/` de sombras, comodidad, timeline, cuadrícula de calor, sol y explicación. En `/api/core/comodidad/mapa`, el backend entrega una cuadrícula fija y no acepta `bbox`; se consulta solo al activar la capa y se recortan visualmente los puntos a la vista actual.

Origen y destino se pueden buscar, seleccionar en el mapa o establecer con geolocalización. La ubicación solo se solicita tras tocar “Mi ubicación”. La hora seleccionada refresca las capas y una ruta ya calculada. Las rutas y métricas siguen siendo datos del backend.

## FRONT 3 · SOMBRA VISION

El flujo guiado usa `POST /api/vision/reportes` con multipart `archivo`, `lat`, `lon` y `descripcion` opcional. La lista consume `GET /api/vision/reportes` con filtros y páginas de 50; el detalle usa `GET /api/vision/reportes/{id}`. “Ya lo repararon” envía una foto a `POST /api/vision/reportes/{id}/resolucion`. Las fotos devueltas por el backend usan `/uploads`, que también se enruta mediante el proxy de Vite.

La API no ofrece crear/obtener usuario ni vincular el alias local con un ID. Como `usuario_id` es opcional, los reportes se envían sin identidad ciudadana; no se inventan IDs. El backend actualmente devuelve cero puntos y marca la recompensa deshabilitada, así que el frontend no promete puntos ganados. El frontend acepta JPEG, PNG y WEBP hasta 8 MB; aunque el backend admite MP4 si cuenta con ffmpeg/ffprobe, este flujo se limita a fotos.

## FRONT 4 · Impact & Rewards

El catálogo consulta `GET /api/impact/marcas` y `GET /api/impact/promociones`; filtros y distancia usan sus parámetros reales. Las propuestas urbanas se envían con `POST /api/impact/patrocinios` y se guardan localmente en el dispositivo a partir de la respuesta confirmada. El backend no tiene una ruta GET para patrocinios.

El perfil `GET /api/impact/usuarios/{uid}` y el canje `POST /api/impact/canjear` necesitan un ID numérico. El contrato no permite resolverlo desde el alias local ni crear un usuario, así que saldo, historial, reportes, canjes y código no se inventan; el canje está deshabilitado hasta que el backend permita vincular la identidad.

## FRONT 5 · SOMBRA EXPLORE

El asistente consulta `/api/move/lugares` para buscar el punto de partida y envía el presupuesto, duración, intereses, hora y coordenadas a `POST /api/explore/itinerario`. Mapa, paradas, tramos, comodidad, gasto, narrativa, alternativas gratuitas y Oasis se representan desde la respuesta del backend. “Ir a esta parada” carga el destino en MOVE para que se pueda continuar la navegación.

La categoría Gastronomía se envía como interés al servidor, pero el catálogo local actual no contiene un sitio gastronómico. El resultado depende de los sitios que devuelva el backend; el frontend muestra las alternativas gratuitas de su respuesta si no encuentra paradas.

## FRONT 6 · SOMBRA ANALYTICS & TRANSPARENCY

El tablero consulta `/api/analytics/kpis`, `/series`, `/mapa-calor` y `/antes-despues`; todos aceptan filtros de fecha, barrio y categoría. El informe se genera con `POST /api/analytics/informe`. Los CSV se descargan desde `/api/analytics/exportar/reportes.csv` y `/exportar/kpis.csv`; el archivo Markdown se compone con todos los campos de la respuesta del informe.

El backend no filtra árboles, canjes ni la estimación térmica del KPI. Los puntos del mapa y la referencia de estrés se identifican como demostración/referencia; no son polígonos ni mediciones por barrio. El endpoint antes/después entrega el estado de cierre, no la respuesta de verificación de Gemini.
