# FRONT 5 · SOMBRA EXPLORE

## Surface

- Audience: residents and visitors planning a short Cartago outing.
- Core task: choose a budget, available time, interests and departure point, then review a backend-generated walking itinerary.
- Visual direction: “Cartografía para moverse”; carry the existing teal route language into a compact planning form and a numbered visit timeline.
- Primary action: “Crear mi recorrido”. On results, each stop offers “Ir a esta parada”.

## Interface decisions

- Budget shortcuts ($20.000, $40.000, $80.000), time chips (1 h, 2 h, 3 h, half day), interest choices, start time and a start location.
- Starting point can come from `/api/move/lugares`, an explicit geolocation action or a point selected on the map.
- Result uses Leaflet with the API's returned route geometries, stop coordinates, and Oasis markers. The timeline presents API arrival, cost, duration, shade, comfort and narration fields.
- Budget summary and alternatives are rendered from the API response. “Techado” is shown as a place attribute; the UI does not claim why the server selected it.
- The destination handoff to MOVE carries API coordinates and name. MOVE preloads the destination but leaves route submission to the user.

## States and constraints

- Loading, request error with retry, no-stop result with returned free alternatives, and populated itinerary are represented.
- The selected `gastronomía` interest is submitted as specified; the current local site catalog has no matching gastronomy stop.
- API checks and rendered mobile/desktop review were unavailable in the implementation environment; report actual build/lint/test results in `PROGRESO.md`.
