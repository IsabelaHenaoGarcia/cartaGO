# FRONT 2 · SOMBRA MOVE

Scope: interactive map, hourly comfort, place search, route comparison, point comfort and explanation. Mode: Operate.

Audience: residents and visitors moving around Cartago on foot, motorcycle or car. Task: choose a real origin and destination, compare the fastest route with the backend recommendation, and understand the route at the chosen hour.

## Direction contract

THESIS: the map is the working surface; controls remain familiar map and form controls. The selected Cartografía para moverse world enters through teal/amber palette, restrained wayfinding density, and a transit-line signature: the recommended route is the strong connected line while the fast route is a thinner dashed trace.

OWN-WORLD: preserve the existing user-selected wayfinding cartography identity and tokens in DESIGN.md. Do not restyle shell navigation or make fictitious route examples. Use real OSM tiles and only display geometry or values returned by the API.

STORY: a user sees Cartago, selects both endpoints by local search, location or map tap, chooses mode and route preference, adjusts time, then compares the API's fast and recommended routes. A map tap opens the point's comfort result and a server-generated explanation. Failed requests keep the map and form available with a clear retry.

FIRST VIEWPORT: mobile shows the map between the existing SOMBRA header and bottom navigation, a compact endpoint planner above the map and an hourly comfort/layer strip near its bottom. Desktop uses a wide map with a compact planner at its left edge. Route comparison is progressive: summary first, alerts and directions after expansion; mobile uses one bottom sheet at a time.

FORM: endpoint search consumes `/api/move/lugares`; route POST uses exact `peaton|moto|carro` and preset names. Timeline uses `/api/core/comodidad/linea-tiempo`; shadows use visible `bbox`; heat uses the fixed-grid `/api/core/comodidad/mapa` only on activation and filters points to current bounds client-side. No client-side metric calculation. Comfort and explanation values come from CORE endpoints.

FINISH: test interactions and request cancellation, build and lint; inspect a mobile and desktop render if the available browser permits. Record every unverified backend or visual check in PROGRESO.md.
