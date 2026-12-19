import { useMemo } from "react";
import L from "leaflet";
import { CircleMarker, MapContainer, Marker, Popup, TileLayer, useMapEvents } from "react-leaflet";

const CENTER = [4.7464, -75.9117];
const LIMITS = L.latLngBounds([4.6, -76.05], [4.9, -75.75]);

function markerIcon() {
  return L.divIcon({
    className: "vision-location-marker",
    html: '<span><i class="bi bi-geo-alt-fill" aria-hidden="true"></i></span>',
    iconSize: [40, 44],
    iconAnchor: [20, 40],
  });
}

function MapClick({ onChange }) {
  useMapEvents({ click: ({ latlng }) => onChange?.({ lat: latlng.lat, lon: latlng.lng }) });
  return null;
}

export function VisionLocationPicker({ point, onChange }) {
  const icon = useMemo(markerIcon, []);
  return (
    <div className="vision-map vision-map--picker">
      <MapContainer center={point ? [point.lat, point.lon] : CENTER} zoom={15} minZoom={13} maxZoom={19} maxBounds={LIMITS} maxBoundsViscosity={0.85} scrollWheelZoom={false}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <MapClick onChange={onChange} />
        {point ? <Marker position={[point.lat, point.lon]} icon={icon} draggable eventHandlers={{ dragend: (event) => { const { lat, lng } = event.target.getLatLng(); onChange?.({ lat, lon: lng }); } }} /> : null}
      </MapContainer>
      {!point ? <div className="vision-map-hint">Toca el mapa para ubicar el reporte</div> : null}
    </div>
  );
}

export function VisionReportsMap({ reports, onSelect }) {
  return (
    <div className="vision-map vision-map--reports">
      <MapContainer center={CENTER} zoom={14} minZoom={12} maxZoom={19} maxBounds={LIMITS} maxBoundsViscosity={0.85}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {reports.map((report) => <CircleMarker key={report.id} center={[report.lat, report.lon]} radius={9} pathOptions={{ color: "#fff", weight: 2, fillColor: report.urgencia === "critica" || report.urgencia === "alta" ? "#ae332e" : "#a94d00", fillOpacity: 0.95 }} eventHandlers={{ click: () => onSelect(report.id) }}><Popup><div className="vision-map-popup"><strong>{report.categoryLabel || report.categoria}</strong><span>{report.descripcion || "Sin descripción"}</span><button type="button" onClick={() => onSelect(report.id)}>Ver reporte</button></div></Popup></CircleMarker>)}
      </MapContainer>
    </div>
  );
}
