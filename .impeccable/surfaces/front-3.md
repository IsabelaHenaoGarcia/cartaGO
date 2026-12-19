# FRONT 3 · SOMBRA VISION

Scope: citizen issue reports, city report discovery, report details and repair evidence. Mode: Operate.

Audience: Cartago residents and visitors who see an urban issue and want to report it quickly or confirm existing evidence. Primary task: send one photo with a usable location in three clear steps.

## Direction contract

THESIS: a civic field tool. Preserve the approved Cartografía para moverse identity, DM Sans, teal shade, warm amber, Bootstrap Icons, mobile navigation and familiar form controls. The photo is the main evidence; the map is a direct location control. No decorative city illustration or mock incident data.

FLOW: Foto → Ubicación → Enviar. Accept a camera capture or gallery photo, show a preview, allow a map tap or draggable marker, and request browser geolocation only after the user's action. Keep description optional and allow a clear back action.

RESULT: show category, urgency and confidence only from the VISION response. Explain a nearby duplicate as support and updated priority. Explain same-photo hash rejection separately. Never claim points when the server returns zero.

CITY: provide compact Estado/Categoría/Barrio filters, list/map switch, paginated results and a detail panel with before/after photos. A resolution photo must show the backend's accepted/rejected result and reason.

CONTRACT: creation is multipart `archivo`, `lat`, `lon`, optional `descripcion`, optional `usuario_id`; list uses `estado`, `categoria`, `barrio`, `bbox`, `limite`, `offset`; resolution is multipart `archivo`. The alias has no user endpoint mapping. Images are served from `/uploads` through the Vite proxy in development.

FINISH: lint, tests, build, and browser inspection at mobile and desktop sizes. Record anything blocked by local backend/browser availability in `frontend/PROGRESO.md`.
