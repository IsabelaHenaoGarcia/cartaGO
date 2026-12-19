import { useEffect } from "react";
import L from "leaflet";
import { GeoJSON, MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from "react-leaflet";
import { CARTAGO_CENTER, segmentColor } from "../../lib/moveMap";

const LIMITS = L.latLngBounds([4.6, -76.05], [4.9, -75.75]);

function stopIcon(index) {
  return L.divIcon({
    className: "explore-stop-marker",
    html: `<span>${index + 1}</span>`,
    iconSize: [32, 36],
    iconAnchor: [16, 32],
    popupAnchor: [0, -30],
  });
}

function MapPicker({ onSelect }) {
  useMapEvents({ click: ({ latlng }) => onSelect?.({ lat: latlng.lat, lon: latlng.lng, nombre: "Punto en Cartago" }) });
  return null;
}

function FocusOrigin({ point }) {
  const map = useMap();
  useEffect(() => {
    if (point?.lat == null || point?.lon == null) return;
    map.flyTo([point.lat, point.lon], Math.max(map.getZoom(), 15), { duration: 0.35 });
  }, [map, point?.lat, point?.lon]);
  return null;
}

function FitItinerary({ itinerary, origin }) {
  const map = useMap();
  useEffect(() => {
    const points = [];
    if (origin?.lat != null && origin?.lon != null) points.push([origin.lat, origin.lon]);
    (itinerary?.tramos || []).forEach((segment) => {
      if (Array.isArray(segment.desde)) points.push(segment.desde);
      else if (segment.desde) points.push([segment.desde.lat, segment.desde.lon]);
      if (segment.hasta) points.push([segment.hasta.lat, segment.hasta.lon]);
    });
    if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [36, 36], maxZoom: 16 });
    else if (points.length === 1) map.setView(points[0], 15);
  }, [map, itinerary, origin]);
  return null;
}

function RouteFeatures({ segments = [] }) {
  return segments.map((segment, index) => {
    const route = segment.ruta;
    if (route?.segmentos?.length) {
      return <GeoJSON key={`route-${index}`} data={{ type: "FeatureCollection", features: route.segmentos }} style={(feature) => ({ color: segmentColor(feature?.properties?.pct_sombra ?? segment.pct_sombra), weight: 6, opacity: 0.92 })} />;
    }
    if (route?.geometry?.coordinates?.length) {
      return <GeoJSON key={`route-${index}`} data={{ type: "Feature", geometry: route.geometry, properties: {} }} style={{ color: segmentColor(segment.pct_sombra), weight: 6, opacity: 0.92 }} />;
    }
    return null;
  });
}

function ItineraryStops({ itinerary, origin, onOasisSelect }) {
  const icons = (itinerary?.paradas || []).map((stop, index) => {
    const coords = itinerary?.tramos?.[index]?.hasta;
    if (!coords) return null;
    return <Marker key={stop.sitio_id} position={[coords.lat, coords.lon]} icon={stopIcon(index)}><Popup><div className="explore-map-popup"><strong>{stop.nombre}</strong><span>{stop.categoria}</span><span>{stop.llegada ? new Intl.DateTimeFormat("es-CO", { hour: "2-digit", minute: "2-digit", timeZone: "America/Bogota" }).format(new Date(stop.llegada)) : "Hora no disponible"}</span></div></Popup></Marker>;
  });
  return <>
    {origin?.lat != null && origin?.lon != null ? <Marker position={[origin.lat, origin.lon]}><Popup><strong>Punto de partida</strong></Popup></Marker> : null}
    {icons}
    {(itinerary?.sugerencias_oasis || []).map((oasis, index) => <Marker key={`oasis-${oasis.nombre}-${index}`} position={[oasis.lat, oasis.lon]} icon={L.divIcon({ className: "explore-oasis-marker", html: '<span><i class="bi bi-tree-fill" aria-hidden="true"></i></span>', iconSize: [34, 38], iconAnchor: [17, 36] })} eventHandlers={{ click: () => onOasisSelect?.(oasis) }}><Popup><div className="explore-map-popup"><strong>{oasis.nombre}</strong><span>{oasis.tipo}</span>{oasis.es_demo ? <small>Dato de demostración</small> : null}<button type="button" onClick={() => onOasisSelect?.(oasis)}>Ir a este lugar</button></div></Popup></Marker>)}
  </>;
}

export function ItineraryMap({ itinerary, origin, onOriginSelect, onOasisSelect, allowOriginSelect = false, className = "" }) {
  return <div className={`explore-map ${className}`}>
    <MapContainer aria-label="Mapa del recorrido de Cartago" center={origin ? [origin.lat, origin.lon] : CARTAGO_CENTER} zoom={15} minZoom={12} maxZoom={19} maxBounds={LIMITS} maxBoundsViscosity={0.88} scrollWheelZoom={false}>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {allowOriginSelect ? <MapPicker onSelect={onOriginSelect} /> : null}
      <FocusOrigin point={origin} />
      {itinerary ? <><RouteFeatures segments={itinerary.tramos} /><ItineraryStops itinerary={itinerary} origin={origin} onOasisSelect={onOasisSelect} /><FitItinerary itinerary={itinerary} origin={origin} /></> : null}
      {allowOriginSelect && origin ? <Marker position={[origin.lat, origin.lon]}><Popup><strong>{origin.nombre || "Punto de partida"}</strong></Popup></Marker> : null}
    </MapContainer>
  </div>;
}
