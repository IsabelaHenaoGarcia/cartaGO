# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React 18, Vite, JavaScript, Tailwind CSS, Bootstrap Icons, React Leaflet/Leaflet, Recharts, React Router, and TanStack Query, as specified in the project brief.

## Users

Residents and visitors in Cartago, Valle del Cauca, Colombia, primarily using a mobile phone and needing clear, everyday guidance.

## Product Purpose

SOMBRA AI helps people move through Cartago with shade-aware routes and comfort information, report urban issues, explore local places, and see civic impact. Success means a first-time visitor can understand what to do quickly and the screens show live backend data honestly.

## Positioning

The product combines urban shade and comfort information with routes and civic reports for Cartago; route and comfort calculations come from its backend.

## Operating Context

The first web surface is mobile-first and must remain usable at a 375 px viewport and on desktop. The API is FastAPI at `http://localhost:8000` by default. No login is provided; a citizen alias is kept in browser `localStorage`.

## Capabilities and Constraints

- The seven planned modules are MOVE, EXPLORE, VISION, IMPACT & REWARDS, ANALYTICS & TRANSPARENCY, plus shared navigation and final polish.
- The brief requires backend-driven business values, readable Spanish, responsive navigation, keyboard use, visible focus, reduced motion, and WCAG AA contrast.
- The Gemini credential stays on the backend; browser code must never contain it.
- API health is read through `GET /api/health`. `POST /api/impact/usuarios` obtains or creates the demonstration account associated with an alias; alias and user ID are cached in browser storage. This is not authentication and must not be treated as secure identity.
- The product is city-specific to Cartago; do not present illustrative values as live data.

## Brand Commitments

The name is SOMBRA AI. The stated concept is “sombra fresca bajo el sol de Cartago”: warm, bright, civic, clear, and trustworthy, using deep teal for shade and amber/orange for sun. Interface language is Spanish and conversational.

## Evidence on Hand

- The backend API contract is `backend/docs/API_CONTRATO.md`.
- The brief provides Cartago's approximate center (4.7464, -75.9117) and concrete module requirements.
- No approved logo or brand image asset was found during frontend discovery; use the requested Bootstrap Icon mark until a real asset is supplied.

## Product Principles

- Make the next useful action obvious to a first-time user.
- Use backend data for calculations and civic records.
- Show when information is demo, estimated, unavailable, or live.
- Keep mobile touch interactions and map use central.
- Protect citizen privacy and keep secrets out of the browser.

## Accessibility & Inclusion

Use WCAG AA contrast, keyboard navigation, visible focus, accessible names for icon-only controls, touch targets of at least 44 px, Spanish copy, and honor `prefers-reduced-motion`.
