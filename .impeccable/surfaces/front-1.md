Scope: FRONT 1, SOMBRA AI base, diseño y navegación. Mode: Operate.

Audience: residents and visitors in Cartago using a phone to find a civic service. Task: understand SOMBRA AI, choose an optional local alias, then find one of five modules. Proof: backend health fetched from the actual FastAPI service. Constraints: React 18/Vite, mobile-first, Tailwind, Bootstrap Icons, Spanish, WCAG AA, no invented API data, no browser Gemini key, alias only in localStorage until a backend user endpoint exists. Unknown: approved logo asset; use the brief's Bootstrap icon in the meantime.

## Direction contract

THESIS: Cartago reads as a connected public-service network; the five familiar destinations are clear from the first visit. Refuse decorative maps and route examples that could be mistaken for real backend data.

OWN-WORLD: User-selected challenger `wayfinding-cartography-signage-midnight-transit-diagram`, adapted to the brief's teal shade, amber sun, warm light ground, and dark text. A thin connector with clearly marked stops is the signature move. It connects standard navigation destinations; it never substitutes for standard mobile tabs, desktop links, or controls. Bootstrap Icons remain the only icon system.

STORY: A visitor recognizes Cartago, sees the live service status, learns what the app offers in a short three-step welcome, optionally enters an alias stored only on this device, and lands in the module they chose. On failure, status text explains how to restore the API.

FIRST VIEWPORT: At 375 px, show a compact SOMBRA AI header and backend status, one concise welcome statement, the current onboarding step with three-segment progress, one large primary action, and a secondary skip action; on the final step show the labeled alias field. After onboarding, show the active module title and one helpful empty state above a fixed five-item bottom bar. At desktop widths use a compact teal left rail with the same five destinations and connection state; content stays in a centered reading column.

FORM: Direction round selected by the user: `wayfinding-cartography-signage-midnight-transit-diagram`; catalog choice `Cartografía para moverse`; seed reference `seed:9c5af425517397d4`. Structure and navigation remain the standard responsive web form required by the brief.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
