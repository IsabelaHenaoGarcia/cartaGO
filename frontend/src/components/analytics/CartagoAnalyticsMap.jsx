import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";

const CENTER = [4.7464, -75.9117];
const LIMITS = [[4.6, -76.05], [4.9, -75.75]];

function metricColor(value, layer) {
  if (layer === "stress") return value >= 70 ? "#b74336" : value >= 40 ? "#d99031" : "#28755f";
  return value >= 10 ? "#b74336" : value >= 4 ? "#d99031" : "#28755f";
}

export function CartagoAnalyticsMap({ features, layer }) {
  return <div className="analytics-map-canvas">
    <MapContainer center={CENTER} zoom={13} minZoom={12} maxZoom={18} maxBounds={LIMITS} maxBoundsViscosity={0.85} scrollWheelZoom={false}>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {features.map((feature, index) => {
        const [lon, lat] = feature.geometry?.coordinates || [];
        const props = feature.properties || {};
        if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
        const value = Number(layer === "stress" ? props.estres_termico : props.reportes) || 0;
        const color = metricColor(value, layer);
        return <CircleMarker key={`${props.barrio}-${index}`} center={[lat, lon]} radius={9} pathOptions={{ color: "#fff", weight: 2, fillColor: color, fillOpacity: 0.9 }}>
          <Popup><div className="analytics-map-popup"><strong>{props.barrio || "Barrio sin nombre"}</strong><span>{props.reportes ?? 0} reportes incluidos</span><span>Referencia de estrés: {props.estres_termico ?? "—"}/100</span><small>Dato de demostración</small></div></Popup>
        </CircleMarker>;
      })}
    </MapContainer>
    <div className="analytics-map-legend" aria-label={layer === "stress" ? "Leyenda de estrés térmico" : "Leyenda de reportes"}><strong>{layer === "stress" ? "Estrés térmico" : "Reportes"}</strong><span><i className="analytics-legend-dot analytics-legend-dot--low" />{layer === "stress" ? "0–39" : "1–3"}</span><span><i className="analytics-legend-dot analytics-legend-dot--mid" />{layer === "stress" ? "40–69" : "4–9"}</span><span><i className="analytics-legend-dot analytics-legend-dot--high" />{layer === "stress" ? "70+" : "10+"}</span></div>
  </div>;
}
