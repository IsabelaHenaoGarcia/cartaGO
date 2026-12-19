import { describe, expect, it } from "vitest";
import { boundsToBbox, hourLabel, routePayload, routesAreIdentical, segmentColor, timeLabel } from "./moveMap";

describe("helpers de SOMBRA MOVE", () => {
  it("serializa los puntos y el preset con el contrato del backend", () => {
    expect(routePayload({
      origin: { nombre: "Centro", lat: 4.74, lon: -75.91 },
      destination: { nombre: "Parque", lat: 4.75, lon: -75.92 },
      mode: "peaton", hour: "12:00", preset: "fresca", preference: null,
    })).toEqual({
      origen: { lat: 4.74, lon: -75.91, nombre: "Centro" },
      destino: { lat: 4.75, lon: -75.92, nombre: "Parque" },
      modo: "peaton", hora: "12:00", preset: "fresca", incluir_segura: false,
    });
  });

  it("usa el valor de sombra del servidor para el trazo por tramo", () => {
    expect(segmentColor(10)).toBe("#a94d00");
    expect(segmentColor(40)).toBe("#68751c");
    expect(segmentColor(80)).toBe("#155653");
  });

  it("detecta rutas iguales para evitar dibujarlas dos veces", () => {
    const route = { segmentos: [{ geometry: { coordinates: [[-75.91, 4.74], [-75.92, 4.75]] } }] };
    expect(routesAreIdentical(route, structuredClone(route))).toBe(true);
    expect(routesAreIdentical(route, { segmentos: [{ geometry: { coordinates: [[-75.91, 4.74], [-75.93, 4.75]] } }] })).toBe(false);
    expect(routesAreIdentical(null, route)).toBe(false);
  });

  it("formatea la hora del control sin alterar los datos recibidos", () => {
    expect(hourLabel(7)).toBe("07:00");
    expect(timeLabel(12 * 60 + 30)).toBe("12:30");
  });

  it("limita el bbox consultado al máximo permitido por el backend", () => {
    const bbox = boundsToBbox({ getWest: () => -76.05, getSouth: () => 4.6, getEast: () => -75.75, getNorth: () => 4.9 });
    const [west, south, east, north] = bbox.split(",").map(Number);
    expect((east - west) * (north - south)).toBeLessThanOrEqual(0.034001);
  });
});
