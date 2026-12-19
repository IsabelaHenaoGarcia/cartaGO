import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./client", async (loadOriginal) => ({ ...(await loadOriginal()), request: vi.fn() }));

import { request } from "./client";
import {
  exportAnalyticsCsv,
  generateAnalyticsReport,
  getAnalyticsHeatmap,
  getAnalyticsKpis,
  getAnalyticsSeries,
  getResolvedComparisons,
} from "./analytics";

afterEach(() => vi.clearAllMocks());

describe("adaptador de SOMBRA ANALYTICS", () => {
  it("aplica los filtros en cada consulta GET del tablero", async () => {
    request.mockResolvedValue({});
    const filters = { desde: "2026-01-01", hasta: "2026-01-31", barrio: "Centro", categoria: "bache" };
    await getAnalyticsKpis(filters);
    await getAnalyticsSeries(filters);
    await getAnalyticsHeatmap(filters);
    await getResolvedComparisons(filters);
    expect(request.mock.calls.map(([url]) => url)).toEqual([
      "/api/analytics/kpis?desde=2026-01-01&hasta=2026-01-31&barrio=Centro&categoria=bache",
      "/api/analytics/series?desde=2026-01-01&hasta=2026-01-31&barrio=Centro&categoria=bache",
      "/api/analytics/mapa-calor?desde=2026-01-01&hasta=2026-01-31&barrio=Centro&categoria=bache",
      "/api/analytics/antes-despues?desde=2026-01-01&hasta=2026-01-31&barrio=Centro&categoria=bache",
    ]);
  });

  it("envía filtros y usa los endpoints de descarga CSV exactos", async () => {
    request.mockResolvedValue("csv");
    const filters = { desde: "2026-01-01", barrio: "Centro" };
    await generateAnalyticsReport(filters);
    await exportAnalyticsCsv("reportes", filters);
    await exportAnalyticsCsv("kpis", filters);
    expect(JSON.parse(request.mock.calls[0][1].body)).toEqual({ filtros: filters });
    expect(request.mock.calls.slice(1).map(([url]) => url)).toEqual([
      "/api/analytics/exportar/reportes.csv?desde=2026-01-01&barrio=Centro",
      "/api/analytics/exportar/kpis.csv?desde=2026-01-01&barrio=Centro",
    ]);
  });
});
