import { useEffect } from "react";
import { GeoJSON, ImageOverlay, MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import { CARTAGO_CENTER, routesAreIdentical, segmentColor } from "../../lib/moveMap";

const CARTAGO_LIMITS = L.latLngBounds([4.6, -76.05], [4.9, -75.75]);
const ROUTE_STYLE = { quick: { color: "#66736f", weight: 2.5, opacity: 0.8, dashArray: "7 8" }, recommended: { color: "#155653", weight: 7, opacity: 0.98 } };
const HEAT_COLOR = { fresco: "#2f8757", templado: "#8c9b2c", caliente: "#df8524", muy_caliente: "#c73e3f" };

function iconMarker(kind, icon) {
  return L.divIcon({
    className: `map-marker map-marker--${kind}`,
    html: `<span><i class="bi ${icon}" aria-hidden="true"></i></span>`,
    iconSize: [28, 32],
    iconAnchor: [14, 29],
    popupAnchor: [0, -28],
  });
}

function ViewportEvents({ onViewportChange, onPointSelect }) {
  const map = useMapEvents({
    moveend: () => onViewportChange?.(map.getBounds()),
    click: ({ latlng }) => onPointSelect?.({ lat: latlng.lat, lon: latlng.lng }),
  });
  useEffect(() => {
    onViewportChange?.(map.getBounds());
    const resize = window.setTimeout(() => map.invalidateSize(), 80);
    return () => window.clearTimeout(resize);
  }, [map, onViewportChange]);
  return null;
}

function FitRecommendedRoute({ geometry }) {
  const map = useMap();
  useEffect(() => {
    if (!geometry?.coordinates?.length) return;
    const bounds = L.geoJSON(geometry).getBounds();
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [70, 70], maxZoom: 17 });
  }, [geometry, map]);
  return null;
}

function FocusPoint({ point }) {
  const map = useMap();
  useEffect(() => {
    if (point?.lat == null || point?.lon == null) return;
    map.flyTo([point.lat, point.lon], Math.max(map.getZoom(), 16), { duration: 0.45 });
  }, [map, point]);
  return null;
}

function RouteSegments({ route, kind, highlightedStreet }) {
  if (!route?.segmentos?.length) return null;
  const data = { type: "FeatureCollection", features: route.segmentos };
  return (
    <GeoJSON
      data={data}
      style={(feature) => {
        if (kind === "quick") return ROUTE_STYLE.quick;
        const properties = feature?.properties || {};
        const heat = String(properties.nivel_calor || "").toLocaleLowerCase("es").replaceAll(" ", "_");
        const isHighlighted = highlightedStreet && properties.calle === highlightedStreet;
        return { color: HEAT_COLOR[heat] || segmentColor(properties.pct_sombra), weight: isHighlighted ? 11 : 7, opacity: isHighlighted ? 1 : 0.96 };
      }}
      eventHandlers={{ click: (event) => event.originalEvent?.stopPropagation() }}
    />
  );
}

function Pins({ origin, destination }) {
  return <>
    {origin?.lat != null && origin?.lon != null ? <Marker position={[origin.lat, origin.lon]} icon={iconMarker("origin", "bi-circle-fill")}><Popup><strong>Origen</strong><br />{origin.nombre || "Punto seleccionado"}</Popup></Marker> : null}
    {destination?.lat != null && destination?.lon != null ? <Marker position={[destination.lat, destination.lon]} icon={iconMarker("destination", "bi-geo-alt-fill")}><Popup><strong>Destino</strong><br />{destination.nombre || "Punto seleccionado"}</Popup></Marker> : null}
  </>;
}

function AlertMarkers({ alerts = [], selectedItem, onSelect }) {
  return alerts.filter((alert) => alert.lat != null && alert.lon != null).map((alert) => {
    const category = String(alert.categoria || "").toLocaleLowerCase("es");
    const isLight = category.includes("alumbr");
    const icon = isLight ? "bi-lightbulb-fill" : category.includes("basura") ? "bi-trash-fill" : category.includes("arbol") ? "bi-tree-fill" : "bi-cone-striped";
    const label = alert.categoria || (isLight ? "Alumbrado dañado" : "Reporte ciudadano");
    const level = String(alert.riesgo_nivel || alert.nivel || "medio").toLocaleLowerCase("es").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const riskKind = ["bajo", "medio", "alto", "critico"].includes(level) ? `map-marker--risk-${level}` : "map-marker--risk-medio";
    const selected = selectedItem?.id === alert.id;
    return <Marker key={alert.id} position={[alert.lat, alert.lon]} icon={iconMarker(`${isLight ? "light-alert" : "road-alert"} ${riskKind}${selected ? " map-marker--selected" : ""}`, icon)} eventHandlers={{ click: () => onSelect?.(alert) }}>
      <Popup><div className="map-popup"><strong>{label}</strong><span>{alert.descripcion || "Incidencia reportada"}</span><span>Estado: {alert.estado || "abierto"}</span>{alert.es_demo ? <small>Dato de demostración</small> : null}</div></Popup>
    </Marker>;
  });
}

function StopMarkers({ stops = [], selectedItem, onSelect }) {
  return stops.filter((stop) => stop.lat != null && stop.lon != null).map((stop, index) => {
    const selected = selectedItem?.nombre === stop.nombre;
    return <Marker key={`stop-${stop.nombre}-${index}`} position={[stop.lat, stop.lon]} icon={iconMarker(`way-stop${selected ? " map-marker--selected" : ""}`, "bi-tree-fill")} eventHandlers={{ click: () => onSelect?.(stop) }}>
      <Popup><div className="map-popup"><strong>{stop.nombre}</strong><span>{stop.tipo || "Parada cercana"}</span>{stop.promocion ? <span>{stop.promocion.nombre || stop.promocion}</span> : null}{stop.es_demo ? <small>Dato de demostración</small> : null}</div></Popup>
    </Marker>;
  });
}

function FitHighlightedStreet({ route, street }) {
  const map = useMap();
  useEffect(() => {
    if (!street || !route?.segmentos?.length) return;
    const features = route.segmentos.filter((feature) => feature?.properties?.calle === street);
    if (!features.length) return;
    const bounds = L.geoJSON({ type: "FeatureCollection", features }).getBounds();
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [55, 55], maxZoom: 18 });
  }, [map, route, street]);
  return null;
}

export function CartagoMap({ hour, shadows, heatLayer, vegetationLayers = [], alerts, stops = [], origin, destination, route, focusPoint, highlightedStreet, selectedItem, onAlertSelect, onViewportChange, onPointSelect, activeRoute = "recommended" }) {
  const sameRoute = routesAreIdentical(route?.ruta_rapida, route?.ruta_recomendada);
  return (
    <MapContainer className="cartago-map__leaflet" aria-label={`Mapa interactivo de Cartago, hora ${hour}`} center={CARTAGO_CENTER} zoom={15} minZoom={14} maxZoom={19} maxBounds={CARTAGO_LIMITS} maxBoundsViscosity={0.88} zoomControl={false} preferCanvas>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <ViewportEvents onViewportChange={onViewportChange} onPointSelect={onPointSelect} />
      <FocusPoint point={focusPoint} />
      {vegetationLayers.map((layer) => <ImageOverlay key={layer.url} url={layer.url} bounds={layer.bounds} opacity={0.58} interactive={false} />)}
      {heatLayer ? <ImageOverlay url={heatLayer.url} bounds={heatLayer.bounds} opacity={0.58} interactive={false} /> : null}
      {shadows?.features?.length ? <GeoJSON data={shadows} style={(feature) => ({
        color: "#155653",
        weight: feature?.properties?.tipo?.includes("arbol") ? 1 : 0.8,
        fillColor: "#155653",
        fillOpacity: feature?.properties?.tipo?.includes("arbol") ? 0.19 : 0.13,
      })} /> : null}
      {activeRoute !== "recommended" && !sameRoute ? <RouteSegments route={route?.ruta_rapida} kind="quick" /> : null}
      {activeRoute !== "quick" ? <RouteSegments route={route?.ruta_recomendada} kind="recommended" highlightedStreet={highlightedStreet} /> : null}
      <FitHighlightedStreet route={route?.ruta_recomendada} street={highlightedStreet} />
      <Pins origin={origin} destination={destination} />
      <AlertMarkers alerts={alerts} selectedItem={selectedItem} onSelect={onAlertSelect} />
      <StopMarkers stops={stops} selectedItem={selectedItem} onSelect={onAlertSelect} />
      <FitRecommendedRoute geometry={route?.ruta_recomendada?.geometry} />
    </MapContainer>
  );
}
