export const CARTAGO_CENTER = [4.7464, -75.9117];

export function boundsToBbox(bounds, maxArea = 0.034) {
  if (!bounds) return "";
  const west = Math.max(-76.05, bounds.getWest());
  const south = Math.max(4.6, bounds.getSouth());
  const east = Math.min(-75.75, bounds.getEast());
  const north = Math.min(4.9, bounds.getNorth());
  if (west >= east || south >= north) return "";
  const centerLon = (west + east) / 2;
  const centerLat = (south + north) / 2;
  let lonSpan = east - west;
  let latSpan = north - south;
  const area = lonSpan * latSpan;
  if (area > maxArea) {
    const scale = Math.sqrt(maxArea / area);
    lonSpan *= scale;
    latSpan *= scale;
  }
  return [centerLon - lonSpan / 2, centerLat - latSpan / 2, centerLon + lonSpan / 2, centerLat + latSpan / 2]
    .map((value) => value.toFixed(6)).join(",");
}

export function segmentColor(pctSombra) {
  const value = Number(pctSombra);
  if (!Number.isFinite(value)) return "#52625f";
  if (value >= 60) return "#155653";
  if (value >= 25) return "#68751c";
  return "#a94d00";
}

export function routesAreIdentical(first, second) {
  const signature = (route) => {
    const segments = route?.segmentos;
    if (!Array.isArray(segments) || segments.length === 0) return null;
    return segments.map((segment) => {
      const coordinates = segment?.geometry?.coordinates;
      if (!Array.isArray(coordinates)) return "";
      return coordinates.map((point) => point.map((value) => Number(value).toFixed(6)).join(",")).join(";");
    }).join("|");
  };
  const firstSignature = signature(first);
  const secondSignature = signature(second);
  return firstSignature !== null && secondSignature !== null && firstSignature === secondSignature;
}

export function withinBounds(feature, bounds) {
  const coordinates = feature?.geometry?.coordinates;
  if (!bounds || !Array.isArray(coordinates)) return false;
  const point = feature.geometry.type === "Point" ? coordinates : null;
  return point ? bounds.contains([point[1], point[0]]) : false;
}

export function routePayload({ origin, destination, mode, hour, preset, preference }) {
  const point = (value) => value?.lat != null && value?.lon != null
    ? { lat: value.lat, lon: value.lon, nombre: value.nombre }
    : { nombre: value?.nombre };
  return {
    origen: point(origin),
    destino: point(destination),
    modo: mode,
    hora: hour,
    ...(preference == null ? { preset } : { preferencia: preference }),
    incluir_segura: preset === "segura",
  };
}

export function hourLabel(value) {
  return `${String(value).padStart(2, "0")}:00`;
}

export function timeLabel(minutes) {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}

export function hourOf(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? null : date.getHours();
}
