# FRONT 4 · IMPACT & REWARDS

Scope: partner promotions, points account, redemption and citizen sponsorship proposals. Mode: Operate.

Audience: Cartago residents using a local alias to find partner offers, track civic contributions and support urban improvements. Preserve the approved Cartografía para moverse identity, DM Sans, teal shade, warm amber, Bootstrap Icons and existing app navigation.

## Direction contract

CATALOG: query partner brands and available promotions from the backend. Show exact point cost, stock, expiration, Oasis status, demo status and backend distance only when supplied. Use backend filters for brand, cost and radius; ask for geolocation only after a direct action.

ACCOUNT: never invent a balance, level, report history, redemption, or coupon. The backend account and redemption routes need a numeric user ID, and no API resolves the browser alias to that ID. Explain this in the account area and keep redemption disabled until the contract supports an actual user link. Do not use the seed account's presumed ID.

SPONSORSHIPS: the API can accept a proposal but cannot list existing proposals. Allow a real proposal with partner, description, tree count and map location; display the returned status and label saved proposals as local to this device. Do not imply this is the city's global sponsorship list.

CONTRACT: `GET /api/impact/marcas`; `GET /api/impact/promociones`; `POST /api/impact/canjear` needs `{usuario_id,promocion_id}`; `GET /api/impact/usuarios/{uid}`; `POST /api/impact/patrocinios` needs `{marca_id,descripcion,arboles,lat,lon}`. `PATCH` status actions and coupon-use tokens are not citizen actions.

FINISH: lint, tests, build, backend integration and browser review. Keep API identity and sponsorship-list gaps visible in `frontend/PROGRESO.md`.
