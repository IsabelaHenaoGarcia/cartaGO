# FRONT 6 · SOMBRA ANALYTICS & TRANSPARENCY

## Surface

- Audience: residents, city teams and sponsors reviewing the visible impact of reports and urban work in Cartago.
- Core task: filter civic data, understand progress and download a management summary.
- Mode: Operate. The surface prioritizes scanability, clear chart labels, responsive filters, honest methodology and retryable data states.
- Visual direction: “Cartografía para moverse” extended as civic evidence: compact impact metrics, restrained charts, representative map points and before/after photos.

## Data decisions

- The date, neighborhood and category filters are sent to every analytics query and report request.
- API limitations are stated in the UI: sponsorship tree counts, redemptions and thermal reduction KPI are global; the current thermal index is repeated across neighborhoods; map locations are demo points, not polygons or centroids.
- Monthly “resolved” counts group reports by creation month when they have a resolution date. The chart caption explains this instead of implying closure month.
- Before/after records expose a textual closure status but not Gemini's resolution-verification response. The gallery shows the status without calling it Gemini verification.
- Management Markdown is formatted from the complete `POST /informe` response because the separate Markdown export omits recommendations and critical neighborhoods. CSV files use the two matching filtered backend exports.

## Interface

- Six KPIs, category and monthly charts, neighborhood report/stress charts, map layer selector, progressive photo gallery, and report generation/download actions.
- Each independent data block exposes loading, error/retry, empty and populated states.
- Mobile uses two-column metrics and single-column charts and comparison cards.
