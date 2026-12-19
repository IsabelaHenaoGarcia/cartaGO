import { Fragment, useEffect, useId, useMemo, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useLocation, useNavigate, useOutletContext } from "react-router-dom";
import { Boton } from "../components/Boton";
import { Cargando, EstadoError } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { CartagoMap } from "../components/move/CartagoMap";
import AsistenteEntendido from "../components/move/AsistenteEntendido";
import { API_BASE_URL } from "../api/client";
import {
  explainComfort, getComfortPoint, askMoveAssistant,
  getRoute, getSolarPosition, getThermalLayers, getThermalLayerLimits, searchPlaces, simulateLuminaire, clearLuminaireSimulation,
} from "../api/move";
import { useToast } from "../components/useToast";
import { useAuth } from "../hooks/useAuth";
import { comfortColorForCategory } from "../lib/comfort";
import { routePayload, routesAreIdentical, timeLabel } from "../lib/moveMap";

const MODES = [
  { id: "peaton", label: "A pie", icon: "bi-person-walking" },
  { id: "moto", label: "Moto", icon: "bi-bicycle" },
  { id: "carro", label: "Carro", icon: "bi-car-front" },
];
const CARTAGO_DATE_PARTS = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Bogota", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date());
const TODAY = `${CARTAGO_DATE_PARTS.find((part) => part.type === "year")?.value}-${CARTAGO_DATE_PARTS.find((part) => part.type === "month")?.value}-${CARTAGO_DATE_PARTS.find((part) => part.type === "day")?.value}`;
const CURRENT_HOUR = Number(CARTAGO_DATE_PARTS.find((part) => part.type === "hour")?.value || 12);
const CURRENT_MINUTE = Number(CARTAGO_DATE_PARTS.find((part) => part.type === "minute")?.value || 0);
const INITIAL_TIME_MINUTES = CURRENT_HOUR * 60 + Math.floor(CURRENT_MINUTE / 30) * 30;

function TextoResaltado({ texto, fragmentos = [] }) {
  const text = String(texto || "");
  const highlights = [...new Set(fragmentos.filter((item) => typeof item === "string" && item.length))].sort((a, b) => b.length - a.length);
  if (!text || !highlights.length) return text;
  const nodes = [];
  let cursor = 0;
  while (cursor < text.length) {
    let found = null;
    for (const fragment of highlights) {
      const at = text.indexOf(fragment, cursor);
      if (at !== -1 && (!found || at < found.at || (at === found.at && fragment.length > found.fragment.length))) found = { at, fragment };
    }
    if (!found) { nodes.push(text.slice(cursor)); break; }
    if (found.at > cursor) nodes.push(text.slice(cursor, found.at));
    nodes.push(<strong key={`${found.at}-${found.fragment}`}>{found.fragment}</strong>);
    cursor = found.at + found.fragment.length;
  }
  return <>{nodes.map((node, index) => <Fragment key={typeof node === "string" ? `t-${index}` : node.key}>{node}</Fragment>)}</>;
}

function useDebounced(value, delay = 280) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timeout = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timeout);
  }, [value, delay]);
  return debounced;
}

function displayTime(value) {
  if (!value) return "—";
  const match = String(value).match(/(\d{1,2}):(\d{2})\s*(a\.?\s*m\.?|p\.?\s*m\.?)?/i);
  if (!match) return "—";
  let hours = Number(match[1]);
  const minutes = Number(match[2]);
  const suffix = match[3]?.toLocaleLowerCase("es").replaceAll(" ", "");
  if (!Number.isFinite(hours) || !Number.isFinite(minutes) || hours > 23 || minutes > 59) return "—";
  if (suffix?.startsWith("p") && hours < 12) hours += 12;
  if (suffix?.startsWith("a") && hours === 12) hours = 0;
  return `${String(hours % 12 || 12).padStart(2, "0")}:${String(minutes).padStart(2, "0")} ${hours < 12 ? "a. m." : "p. m."}`;
}

function minutesFromTime(value) {
  const match = String(value || "").match(/(\d{1,2}):(\d{2})\s*(a\.?\s*m\.?|p\.?\s*m\.?)?/i);
  if (!match) return null;
  let hour = Number(match[1]);
  const suffix = match[3]?.toLocaleLowerCase("es").replaceAll(" ", "");
  if (suffix?.startsWith("p") && hour < 12) hour += 12;
  if (suffix?.startsWith("a") && hour === 12) hour = 0;
  return hour >= 0 && hour <= 23 && Number(match[2]) <= 59 ? hour * 60 + Number(match[2]) : null;
}

function routeErrorMessage(error) {
  if (typeof error?.detail === "string" && error.detail.trim()) return error.detail;
  if (typeof error?.detail?.mensaje === "string") return error.detail.mensaje;
  return error?.message || "No encontramos una ruta. Revisa los puntos e inténtalo de nuevo.";
}

function esDireccionNumerica(texto) {
  return /\b(calle|cl\.?|carrera|cra\.?|avenida|av\.?|diagonal|diag\.?|transversal|trans\.?|manzana|mz\.?|casa)\b.*\d|#\s*\d/i.test(texto);
}

function esFraseAsistente(texto) {
  return !esDireccionNumerica(texto) && (texto.trim().split(/\s+/).length > 3 || /\b(voy|quiero|ll[eé]vame|con mi)\b/i.test(texto));
}

function PlaceField({ kind, label, value, selected, onChange, onSelect, onPickMap, onClear, onVoice, voiceSupported = false, listening = false, suppressNoResults = false }) {
  const id = useId();
  const query = useDebounced(value.trim(), 260);
  const isAssistantPhrase = esFraseAsistente(query);
  const { data, isFetching, error } = useQuery({
    queryKey: ["move", "places", query],
    queryFn: ({ signal }) => searchPlaces(query, { signal }),
    enabled: query.length >= 2 && !isAssistantPhrase && (!selected || selected.nombre !== query),
    staleTime: 60_000,
    retry: 1,
  });
  const places = data?.resultados || [];
  return (
    <div className={`place-field place-field--${kind}`}>
      <label htmlFor={id}>{label}</label>
      <div className="place-field__control">
        <i className={`bi ${kind === "origin" ? "bi-circle-fill" : "bi-geo-alt-fill"}`} aria-hidden="true" />
        <input id={id} value={value} onChange={(event) => onChange(event.target.value)} placeholder={kind === "origin" ? "Tu punto de partida" : "Busca un lugar de Cartago"} autoComplete="off" aria-autocomplete="list" aria-expanded={places.length > 0} />
        {kind === "destination" && voiceSupported ? <button type="button" className="icon-button" aria-label={listening ? "Escuchando" : "Dictar destino"} aria-pressed={listening} onClick={onVoice}><i className={`bi ${listening ? "bi-mic-fill" : "bi-mic"}`} aria-hidden="true" /></button> : null}
        {value ? <button type="button" className="icon-button place-field__clear" aria-label="Borrar búsqueda" onClick={onClear}><i className="bi bi-x-lg" aria-hidden="true" /></button> : null}
        <button type="button" className="icon-button place-field__map" aria-label={`Elegir ${label.toLocaleLowerCase("es")} en el mapa`} title="Elegir en el mapa" onClick={onPickMap}><i className="bi bi-crosshair" aria-hidden="true" /></button>
      </div>
      {selected?.lat != null ? <small className="place-field__selected"><i className="bi bi-check2-circle" aria-hidden="true" /> {selected.nombre || "Punto seleccionado"}{selected.es_demo ? <span className="place-field__demo">Dato de demostración</span> : selected.fuente === "aproximado" ? <span className="place-field__demo">Estimado</span> : null}</small> : null}
      {isFetching ? <small className="place-field__hint">Buscando en Cartago…</small> : null}
      {error ? <small className="place-field__hint">No pudimos buscar ahora; puedes elegir el punto en el mapa.</small> : null}
      {query.length >= 2 && !isFetching && !error && places.length === 0 && !selected && !suppressNoResults && !isAssistantPhrase ? <small className="place-field__hint">Sin coincidencias. Prueba con otro nombre o elige en el mapa.</small> : null}
      {places.length ? <ul className="place-suggestions" role="listbox" aria-label={`Resultados para ${label.toLocaleLowerCase("es")}`}>
        {places.map((place, index) => <li key={`${place.nombre}-${place.lat}-${index}`}>
          <button type="button" role="option" aria-selected={selected?.nombre === place.nombre} onClick={() => onSelect(place)}>
            <span className="place-suggestions__icon"><i className="bi bi-geo-alt" aria-hidden="true" /></span>
            <span className="place-suggestions__copy"><strong>{place.nombre}</strong><small>{place.tipo} · {place.fuente}</small></span>
            {place.es_demo ? <span className="place-suggestions__demo">Demo</span> : null}
          </button>
        </li>)}
      </ul> : null}
    </div>
  );
}

function RouteDetails({ title, route }) {
  if (!route) return null;
  return <details className="route-details">
    <summary><span>Indicaciones paso a paso</span><i className="bi bi-chevron-down" aria-hidden="true" /></summary>
    <ol className="route-steps">{(route.pasos || []).map((step) => <li key={`${title}-${step.orden}-${step.calle}`}><span>{step.instruccion}</span><small>{Math.round(step.distancia_m)} m</small></li>)}</ol>
  </details>;
}

const HEAT_COLORS = { fresco: "#2f8757", templado: "#8c9b2c", caliente: "#df8524", muy_caliente: "#c73e3f" };
const RISK_COLORS = { bajo: "#2f8a57", medio: "#d7aa00", alto: "#e76a1a", critico: "#c52c3a" };
const SUN_COLORS = { bajo: "#2f8757", medio: "#a0a32b", alto: "#df8524", extremo: "#c73e3f" };
const REPORT_ICONS = { bache: "bi-cone-striped", hueco: "bi-cone-striped", alumbrado: "bi-lightbulb-fill", basura: "bi-trash-fill", arbolado: "bi-tree-fill" };
const riskColor = (level) => RISK_COLORS[String(level || "").toLocaleLowerCase("es").normalize("NFD").replace(/[\u0300-\u036f]/g, "")] || "#7b8983";

function textoUtil(valor, respaldo = "") {
  const texto = String(valor ?? "").trim();
  return !texto || /^(nan|null|undefined)$/i.test(texto) ? respaldo : texto;
}

function formaPlural(cantidad, singular, plural) {
  return `${cantidad} ${cantidad === 1 ? singular : plural}`;
}

function capitalizarPrimera(valor, respaldo = "") {
  const texto = textoUtil(valor, respaldo);
  return texto ? texto[0].toLocaleUpperCase("es") + texto.slice(1) : "";
}

function RouteComparison({ route, destination, assistant, onStart, onNewSearch, reports = [], stops = [], onSelectItem, onSelectSegment, onSetHour, showQuickRoute, onToggleQuick, onReport, night, layer, onLayerChange, layerLoading, layerError, layerUnavailable, onRetryLayer }) {
  const { presentacion = false } = useOutletContext() || {};
  const [selectedSegment, setSelectedSegment] = useState(null);
  if (!route) return null;
  const fast = route.ruta_rapida;
  const recommended = route.ruta_recomendada;
  const sameRoute = routesAreIdentical(fast, recommended);
  const delta = route.diferencias || {};
  const localHour=Number(String(route.hora_local||"").slice(11,13));
  const isNight=night ?? (Number.isFinite(localHour)&&(localHour>=19||localHour<6));
  const summary = route.resumen_simple || {};
  const guide = route.guia_ruta || {};
  const segments = route.tramos_calor || [];
  const hotSegments = route.tramos_calientes || [];
  const minutes = summary.minutos ?? recommended?.duracion_min;
  const meters = summary.metros ?? recommended?.distancia_m;
  const sunLevel = summary.sol_nivel || "sin dato";
  const uniqueReports = [...new Map(reports.filter((item) => item && textoUtil(item.categoria) && textoUtil(item.riesgo_nivel)).map((item) => [item.id ?? `${item.lat}-${item.lon}-${textoUtil(item.calle)}-${textoUtil(item.categoria)}`, item])).values()];
  const validStops = stops.filter((item) => textoUtil(item.nombre) || textoUtil(item.tipo));
  const items = [
    ...uniqueReports.map((item) => ({ ...item, itemType: "report", advance: item.distancia_recorrida_m ?? item.avance_m })),
    ...validStops.map((item) => ({ ...item, itemType: "stop", advance: item.avance_m ?? item.distancia_recorrida_m })),
  ].sort((a, b) => (a.advance ?? Number.POSITIVE_INFINITY) - (b.advance ?? Number.POSITIVE_INFINITY)).slice(0, 4);
  const firstSelected = uniqueReports.length > 0;
  const title = textoUtil(route.titular || guide.titular || summary.frase, "Sigue la ruta recomendada");
  const destinationName = textoUtil(destination, "tu destino");
  const highlights = Array.isArray(guide.resaltar) ? guide.resaltar : [];
  const candidateTips = Array.isArray(route.consejos) ? route.consejos : guide.consejos;
  const reportTerms = uniqueReports.flatMap((item) => [item.calle, item.categoria]).map((value) => textoUtil(value).toLocaleLowerCase("es")).filter(Boolean);
  const tips = [...new Set((Array.isArray(candidateTips) ? candidateTips : []).map((tip) => textoUtil(tip)).filter(Boolean))]
    .filter((tip) => !reportTerms.some((term) => tip.toLocaleLowerCase("es").includes(term)))
    .slice(0, 2);
  const avoided = Number(route.problemas_evitados?.total ?? delta.problemas_evitados ?? 0);
  const extraMinutes = Number(delta.minutos_extra);
  const isShortTrip = meters != null && meters !== "" && Number.isFinite(Number(meters)) && Number(meters) < 400;
  const assistantTime = assistant?.hora_sugerida || assistant?.hora;
  const differenceLine = isShortTrip
    ? "Es un trayecto corto: casi no hay diferencia entre rutas."
    : avoided > 0
      ? `La ruta recomendada evita ${formaPlural(avoided, "reporte", "reportes")}${Number.isFinite(extraMinutes) && extraMinutes > 0 ? ` y suma ${extraMinutes.toFixed(1)} min` : ""}.`
      : "La ruta recomendada no reduce las alertas frente a la ruta rápida.";
  return <div className="route-comparison">
    <header className="route-result__heading"><h1>Hacia {destinationName}</h1><button type="button" aria-label="Cerrar resultado y buscar otro destino" onClick={onNewSearch}><i className="bi bi-x-lg" aria-hidden="true" /></button></header>
    {assistant ? <p className="route-assistant-summary"><span>Lo que entendí</span><strong>{[assistant.modo === "moto" ? "Moto" : assistant.modo === "carro" ? "Carro" : "A pie", ...(assistant.perfil || []).map((profile) => ({ adulto_mayor: "Con una persona mayor", ninos: "Con niños", calor: "Priorizar sombra", prisa: "Priorizar rapidez", carga: "Con carga", noche: "De noche" }[profile])).filter(Boolean), assistantTime ? displayTime(assistantTime) : ""].filter(Boolean).join(" · ")}</strong>{assistant.fuente === "gemini" ? <Insignia type="live">Asistido por IA</Insignia> : <small>Respuesta automática</small>}</p> : null}
    <h2 className="route-result__title"><TextoResaltado texto={title} fragmentos={highlights} /></h2>
    {route.es_demo ? <Insignia type="demo" /> : null}
    <div className="route-result__facts">
      <div><i className="bi bi-clock" aria-hidden="true"/><strong>{minutes != null && minutes !== "" && Number.isFinite(Number(minutes)) ? `${Number(minutes).toFixed(1)} min` : "Sin dato"}</strong><span>tiempo estimado</span></div>
      <div><i className="bi bi-signpost-2" aria-hidden="true"/><strong>{meters != null && meters !== "" && Number.isFinite(Number(meters)) ? `${(Number(meters) / 1000).toFixed(1)} km` : "Sin dato"}</strong><span>distancia</span></div>
      <div><i className={`bi ${isNight ? "bi-lightbulb" : "bi-sun"}`} aria-hidden="true"/><strong style={{ color: isNight ? "#155653" : SUN_COLORS[sunLevel] || "#52625f" }}>{isNight ? "Calles iluminadas" : `Sol: ${sunLevel.replaceAll("_", " ")}`}</strong><span>{isNight ? "de noche" : "en este recorrido"}</span></div>
    </div>
    {!sameRoute ? <section className="route-difference"><p>{differenceLine}</p><label><input type="checkbox" checked={showQuickRoute} onChange={onToggleQuick}/> Ver también la ruta rápida</label></section> : <p className="route-equal-message">Las dos rutas son casi iguales: puedes ir por la más corta.</p>}
    {!isNight && (segments.length || hotSegments.length) ? <details className="route-conditions"><summary>Ver condiciones de sol</summary>
      {segments.length ? <div className="route-thermometer__bar" role="group" aria-label="Tramos de la ruta">{segments.map((segment, index) => { const level = String(segment.nivel_calor || "").toLocaleLowerCase("es").replaceAll(" ", "_"); const color = HEAT_COLORS[level] || "#89958f"; return <button key={`${segment.calle || "tramo"}-${index}`} type="button" style={{ backgroundColor: color, flexGrow: Math.max(1, Number(segment.distancia_m) || 1) }} aria-label={`${segment.calle || `Tramo ${index + 1}`}: ${level || "temperatura sin dato"}`} aria-pressed={selectedSegment === segment} title={`${segment.calle || `Tramo ${index + 1}`} · ${level || "sin dato"}`} onClick={() => { setSelectedSegment(segment); onSelectSegment?.(segment); }} />; })}</div> : <p className="route-result__muted">No hay datos térmicos por tramo para esta ruta.</p>}
      {selectedSegment ? <p className="route-selected-street">{selectedSegment.calle || "Tramo de la ruta"} · {selectedSegment.nivel_calor || "temperatura sin dato"}</p> : null}
      {hotSegments.length ? <div className="route-thermometer__hot">{hotSegments.slice(0, 2).map((segment, index) => <button type="button" key={`${segment.calle}-${index}`} onClick={() => { setSelectedSegment(segment); onSelectSegment?.(segment); }}><i className="bi bi-thermometer-high" aria-hidden="true"/><span>{segment.calle || "Tramo caliente"}</span><strong>{segment.distancia_m != null ? `${Math.round(segment.distancia_m)} m` : ""}</strong></button>)}</div> : null}
    </details> : null}
    {layer !== "normal" ? <div className={`route-result__layer-legend ${layer === "trees" ? "is-trees" : ""}`}><span>{layer === "heat" ? "Fresco" : "Menos árboles"}</span><i/><span>{layer === "heat" ? "Caliente" : "Más árboles"}</span></div> : null}
    <section className="route-way-items"><h3>En tu camino</h3>{!firstSelected ? <p className="route-result__muted">Camino despejado: no hay reportes en tu ruta</p> : null}{items.length ? <ul>{items.map((item, index) => { const isReport = item.itemType === "report"; const category = textoUtil(item.categoria, "Reporte").toLocaleLowerCase("es"); const key = Object.keys(REPORT_ICONS).find((candidate) => category.includes(candidate)) || "bache"; const name = isReport ? `${capitalizarPrimera(item.calle, "Calle sin nombre")} · ${capitalizarPrimera(item.categoria, "Reporte")} · riesgo ${textoUtil(item.riesgo_nivel, "sin dato")}` : `${capitalizarPrimera(item.nombre) || capitalizarPrimera(item.tipo, "Parada cercana")}${item.distancia_m != null && Number.isFinite(Number(item.distancia_m)) ? ` · a ${Math.round(item.distancia_m)} m` : ""}`; return <li key={`${item.itemType}-${item.id || item.nombre || item.calle || index}`}><button type="button" onClick={() => onSelectItem?.(item)}><i className={`bi ${isReport ? REPORT_ICONS[key] : "bi-tree-fill"}`} style={{ color: isReport ? riskColor(item.riesgo_nivel) : "#28764f" }} aria-hidden="true"/><span>{name}{item.promocion ? <small>{item.promocion.nombre || item.promocion}</small> : null}</span></button></li>; })}</ul> : null}<button className="route-report-link" type="button" onClick={onReport}>Reportar algo en tu camino</button></section>
    {!isNight && route.mejor_hora ? <section className="route-best-time"><p>Si sales a las {displayTime(route.mejor_hora.hora)}, recibes {Math.round(route.mejor_hora.reduccion_pct)} % menos sol</p><button type="button" onClick={() => onSetHour?.(route.mejor_hora.hora)}>Usar esa hora</button></section> : null}
    {tips.length ? <section className="route-advice"><div className="route-section-title"><h3>{presentacion ? "Claves del recorrido" : "Consejos"}</h3>{(route.fuente === "gemini" || guide.generado_por_ia) && route.fuente !== "fallback" ? <Insignia type="live">Asistido por IA</Insignia> : route.fuente === "fallback" ? <small>Respuesta automática</small> : null}</div><ul>{tips.map((tip, index) => <li key={index}><TextoResaltado texto={tip} fragmentos={highlights} /></li>)}</ul></section> : null}
    <section className="route-result-layers"><strong>Mapa:</strong><div role="group" aria-label="Capa del mapa">{[{id:"normal",label:"Normal"},{id:"heat",label:"Calor"},{id:"trees",label:"Arbolado"}].map((option)=><button key={option.id} type="button" className={layer===option.id?"is-active":""} aria-pressed={layer===option.id} onClick={()=>onLayerChange?.(option.id)}>{option.label}</button>)}</div>{layer==="heat"?<small>Calor superficial por satélite; no es la temperatura del aire.</small>:null}{layer==="trees"?<small>Cobertura arbórea fija; no representa la sombra a esta hora.</small>:null}{layerLoading?<small role="status">Cargando capa…</small>:null}{layerError?<div role="alert"><span>No pudimos cargar la capa.</span><button type="button" onClick={onRetryLayer}>Reintentar</button></div>:null}{layerUnavailable?<small role="status">Esta capa no está disponible en el servidor.</small>:null}</section>
    <button className="move-start-route" type="button" onClick={onStart}><i className="bi bi-signpost-split" aria-hidden="true"/> Empezar</button>
    <button type="button" className="move-new-search" onClick={onNewSearch}>Nueva búsqueda</button>
    <RouteDetails title="recorrido" route={recommended} />
  </div>;
}

export default function MoverPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdministrator = user?.rol === "administrador";
  const { showToast } = useToast();
  const [originText, setOriginText] = useState("Mi ubicación");
  const [destinationText, setDestinationText] = useState("");
  const [assistantResult, setAssistantResult] = useState(null);
  const [valoresEditados, setValoresEditados] = useState(null);
  const [assistantRoute, setAssistantRoute] = useState(null);
  const [voiceListening, setVoiceListening] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const speechSupported = typeof window !== "undefined" && Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
  const [origin, setOrigin] = useState(null);
  const [destination, setDestination] = useState(null);
  const [mapTarget, setMapTarget] = useState(null);
  const [mode, setMode] = useState("peaton");
  const [preset, setPreset] = useState(CURRENT_HOUR >= 19 || CURRENT_HOUR < 6 ? "segura" : "fresca");
  const [timeMinutes, setTimeMinutes] = useState(INITIAL_TIME_MINUTES);
  const [layer, setLayer] = useState("normal");
  const [showTimePicker, setShowTimePicker] = useState(false);
  const [showOriginEditor, setShowOriginEditor] = useState(false);
  const [activeRoute, setActiveRoute] = useState("recommended");
  const [expandedOptions, setExpandedOptions] = useState(false);
  const [selectedPoint, setSelectedPoint] = useState(null);
  const [focusPoint, setFocusPoint] = useState(null);
  const [routeRequest, setRouteRequest] = useState(null);
  const [sheet, setSheet] = useState(null);
  const [geoError, setGeoError] = useState("");
  const [demoResult, setDemoResult] = useState(null);
  const [comfortDetailsOpen, setComfortDetailsOpen] = useState(false);
  const [selectedAlert, setSelectedAlert] = useState(null);
  const [highlightedStreet, setHighlightedStreet] = useState(null);
  const [panelHeight, setPanelHeight] = useState("medium");
  const panelDragStart = useRef(null);

  useEffect(() => {
    const target = location.state?.exploreDestination;
    if (!target || target.lat == null || target.lon == null) return;
    setDestination(target);
    setDestinationText(target.nombre || "Destino del recorrido");
    setRouteRequest(null);
    setFocusPoint({ lat: target.lat, lon: target.lon, nonce: Date.now() });
    showToast(`Destino cargado: ${target.nombre || "parada del recorrido"}.`);
    navigate(location.pathname, { replace: true, state: null });
  }, [location.key, location.pathname, location.state, navigate, showToast]);
  const selectedHour = timeLabel(timeMinutes);
  const selectedHourNumber = Math.floor(timeMinutes / 60);
  const queryHour = useDebounced(selectedHour, 180);
  const timeInputId = useId();

  const solarQuery = useQuery({
    queryKey: ["move", "solar", TODAY, queryHour],
    queryFn: ({ signal }) => getSolarPosition(TODAY, queryHour, { signal }),
    staleTime: 30 * 60_000,
  });
  const layersQuery = useQuery({
    queryKey: ["move", "biomap-layers"],
    queryFn: ({ signal }) => getThermalLayers({ signal }),
    staleTime: 30 * 60_000,
    retry: 1,
  });
  const heatLayerMeta = layersQuery.data?.capas?.find((layer) => layer.id === "calor");
  const canopyMeta = layersQuery.data?.capas?.find((layer) => layer.id === "arbolado");
  const heatLimitsQuery = useQuery({
    queryKey: ["move", "biomap-limits", "calor"],
    queryFn: ({ signal }) => getThermalLayerLimits("calor", { signal }),
    enabled: layer === "heat" && Boolean(heatLayerMeta), staleTime: 30 * 60_000, retry: 1,
  });
  const canopyLimitsQuery = useQuery({
    queryKey: ["move", "biomap-limits", "arbolado"],
    queryFn: ({ signal }) => getThermalLayerLimits("arbolado", { signal }),
    enabled: layer === "trees" && Boolean(canopyMeta), staleTime: 30 * 60_000, retry: 1,
  });
  useEffect(() => {
    if (solarQuery.data) setPreset(solarQuery.data.es_de_noche ? "segura" : "fresca");
  }, [solarQuery.data]);
  const routeQuery = useQuery({
    queryKey: ["move", "route", routeRequest],
    queryFn: ({ signal }) => getRoute(routeRequest, { signal }),
    enabled: Boolean(routeRequest),
    retry: false,
  });
  const assistantMutation = useMutation({ mutationFn: (input) => askMoveAssistant({ texto: typeof input === "string" ? input : input.texto, ubicacion: typeof input === "string" ? (origin?.lat != null ? { lat: origin.lat, lon: origin.lon } : undefined) : input.ubicacion || (origin?.lat != null ? { lat: origin.lat, lon: origin.lon } : undefined), hora: typeof input === "string" ? queryHour : input.hora }), onSuccess: (data) => {
    setAssistantResult(data);
    setValoresEditados(data.entendido ? { ...data.entendido, hora: data.entendido.hora_sugerida || data.entendido.hora || "", fuente: data.fuente } : null);
    const suggestedMinutes = minutesFromTime(data.entendido?.hora_sugerida || data.entendido?.hora);
    if (suggestedMinutes != null) setTimeMinutes(suggestedMinutes);
    if (data.opciones?.length) return;
    if (data.ruta_recomendada) { setAssistantRoute(data); setMode(data.entendido?.modo || "peaton"); setRouteRequest(null); setSheet(null); setActiveRoute("recommended"); }
  } });
  const pointQuery = useQuery({
    queryKey: ["move", "comfort", selectedPoint?.lat, selectedPoint?.lon, queryHour],
    queryFn: ({ signal }) => getComfortPoint(selectedPoint.lat, selectedPoint.lon, queryHour, { signal }),
    enabled: Boolean(selectedPoint),
    staleTime: 60_000,
  });
  const explanationMutation = useMutation({ mutationFn: ({ climate, result }) => explainComfort(climate, result) });
  const simulateMutation = useMutation({ mutationFn: () => simulateLuminaire(), onSuccess: (data) => {
    setDemoResult(data);setActiveRoute("recommended");setLayer("normal");
  }});
  const clearSimulationMutation = useMutation({ mutationFn: () => clearLuminaireSimulation(), onSuccess: () => { setDemoResult(null); routeQuery.refetch(); } });

  useEffect(() => {
    if (!routeRequest) return;
    setRouteRequest((current) => {
      if (!current) return current;
      const next = { ...current, hora: queryHour };
      next.preset = preset;
      next.incluir_segura = preset === "segura";
      return next.hora === current.hora && next.preset === current.preset && next.incluir_segura === current.incluir_segura ? current : next;
    });
  }, [queryHour, routeRequest, preset]);

  const isNight = selectedHourNumber >= 19 || selectedHourNumber < 6;
  const layerUrl = (layer) => layer?.imagen_url ? `${API_BASE_URL}${layer.imagen_url}` : null;
  const overlayFor = (layer, query) => layerUrl(layer) && query.data?.limites
    ? { url: layerUrl(layer), bounds: query.data.limites }
    : null;
  const heatOverlay = layer === "heat" ? overlayFor(heatLayerMeta, heatLimitsQuery) : null;
  const vegetationOverlays = layer === "trees" ? [overlayFor(canopyMeta, canopyLimitsQuery)].filter(Boolean) : [];
  const activeLayerLoading = layer === "heat"
    ? layersQuery.isLoading || heatLimitsQuery.isLoading
    : layer === "trees" && (layersQuery.isLoading || canopyLimitsQuery.isLoading);
  const activeLayerError = layer === "heat"
    ? layersQuery.isError || heatLimitsQuery.isError
    : layer === "trees" && (layersQuery.isError || canopyLimitsQuery.isError);
  const activeLayerUnavailable = layersQuery.isSuccess && (
    (layer === "heat" && !heatLayerMeta) || (layer === "trees" && !canopyMeta)
  );
  const routeData = useMemo(() => demoResult
    ? { ...demoResult, ruta_rapida: demoResult.ruta_antes || demoResult.ruta_rapida, ruta_recomendada: demoResult.ruta_despues || demoResult.ruta_recomendada, diferencias: demoResult.diferencias || {}, es_demo: true }
    : assistantRoute || routeQuery.data, [demoResult, assistantRoute, routeQuery.data]);
  const alerts = useMemo(() => {
    const items = [...(routeData?.reportes_en_camino || []), ...(routeData?.ruta_recomendada?.alertas || [])];
    if (demoResult?.reporte) items.push(demoResult.reporte);
    return [...new Map(items.map((alert, index) => [alert.id ?? `${alert.lat}-${alert.lon}-${index}`, alert])).values()];
  }, [routeData, demoResult]);
  const stops = routeData?.paradas_en_camino || [];
  const displayedRoute = demoResult
    ? { ruta_rapida: demoResult.ruta_antes, ruta_recomendada: demoResult.ruta_despues }
    : assistantRoute || routeQuery.data;

  const choosePlace = (kind, place) => {
    const point = { nombre: place.nombre, lat: place.lat, lon: place.lon, es_demo: place.es_demo, fuente: place.fuente };
    if (kind === "origin") { setOrigin(point); setOriginText(place.nombre); setShowOriginEditor(false); }
    else { setDestination(point); setDestinationText(place.nombre); }
    setFocusPoint(point);
    setMapTarget(null);
    setRouteRequest(null);
    setAssistantRoute(null);
    setAssistantResult(null);
    setSheet(null);
  };

  const changeText = (kind, value) => {
    if (kind === "origin") { setOriginText(value); setOrigin(null); }
    else { setDestinationText(value); setDestination(null); }
    setRouteRequest(null);
    setAssistantRoute(null);
    setAssistantResult(null);
    setSheet(null);
  };

  const selectMapPoint = ({ lat, lon }) => {
    const point = { lat, lon, nombre: "Punto seleccionado en el mapa" };
    if (mapTarget === "origin") { setOrigin(point); setOriginText(point.nombre); setMapTarget(null); setRouteRequest(null); }
    else if (mapTarget === "destination") { setDestination(point); setDestinationText(point.nombre); setMapTarget(null); setRouteRequest(null); }
    setSelectedPoint(point);
    setComfortDetailsOpen(false);
    setSheet("comfort");
  };

  const locateUser = (onLocated) => {
    setGeoError("");
    if (!navigator.geolocation) { setGeoError("Este dispositivo no ofrece ubicación. Escribe tu punto de partida o elígelo en el mapa."); setShowOriginEditor(true); setOriginText(""); return; }
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      const point = { lat: coords.latitude, lon: coords.longitude, nombre: "Mi ubicación" };
      setOrigin(point);
      setOriginText(point.nombre);
      setFocusPoint(point);
      setMapTarget(null);
      setRouteRequest(null);
      setGeoError("");
      onLocated?.(point);
    }, (error) => {
      const message = error.code === error.PERMISSION_DENIED
        ? "No tenemos permiso para ver tu ubicación. Escribe tu punto de partida o elígelo en el mapa."
        : "No pudimos obtener tu ubicación. Escribe tu punto de partida o inténtalo otra vez.";
      setGeoError(message);
      setShowOriginEditor(true);
      setOriginText("");
    }, { enableHighAccuracy: true, timeout: 9000, maximumAge: 60_000 });
  };

  const submitAssistantPhrase = (phrase) => {
    setAssistantRoute(null);
    setAssistantResult(null);
    setRouteRequest(null);
    if (origin?.lat != null) assistantMutation.mutate(phrase);
    else if (showOriginEditor && originText.trim() && originText !== "Mi ubicación") assistantMutation.mutate(`Desde ${originText.trim()}, ${phrase}`);
    else locateUser((point) => assistantMutation.mutate({ texto: phrase, ubicacion: { lat: point.lat, lon: point.lon }, hora: queryHour }));
  };

  const submitRoute = (event) => {
    event.preventDefault();
    const raw = destinationText.trim();
    if (esFraseAsistente(raw)) { submitAssistantPhrase(raw); return; }
    const to = destination || (destinationText.trim().length >= 2 ? { nombre: destinationText.trim() } : null);
    if (!to) { showToast("Escribe o elige a dónde quieres ir.", "error"); return; }
  const requestRoute = (from) => {
      const body = routePayload({ origin: from, destination: to, mode, hour: queryHour, preset, preference: null });
      setAssistantRoute(null);
      setAssistantResult(null);
      setActiveRoute("recommended");
      setSheet(null);
      setRouteRequest(body);
    };
    if (origin?.lat != null) requestRoute(origin);
    else if (showOriginEditor && originText.trim().length >= 2) requestRoute(origin || { nombre: originText.trim() });
    else locateUser(requestRoute);
  };

  const updateAssistantRoute = () => {
    if (!valoresEditados?.destino?.trim()) return;
    const profileText = (valoresEditados.perfil || []).map((profile) => ({ adulto_mayor: "con una persona mayor", ninos: "con niños", calor: "prioriza sombra por el calor", prisa: "prioriza rapidez", carga: "con carga", noche: "de noche" }[profile])).filter(Boolean).join(" ");
    const modeText = { peaton: "a pie", moto: "en moto", carro: "en carro" }[valoresEditados.modo] || "a pie";
    const phrase = [valoresEditados.destino.trim(), modeText, profileText].filter(Boolean).join(" ");
    setDestinationText(valoresEditados.destino.trim());
    setDestination(null);
    setMode(valoresEditados.modo || "peaton");
    const editedMinutes = minutesFromTime(valoresEditados.hora);
    if (editedMinutes != null) setTimeMinutes(editedMinutes);
    setAssistantRoute(null);
    setAssistantResult(null);
    setRouteRequest(null);
    assistantMutation.mutate({ texto: phrase, hora: valoresEditados.hora || queryHour });
  };

  const startVoiceSearch = () => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return;
    const recognition = new Recognition();
    recognition.lang = "es-CO";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    setVoiceError("");
    setVoiceListening(true);
    recognition.onresult = (event) => {
      const phrase = event.results?.[0]?.[0]?.transcript?.trim();
      if (!phrase) return;
      setDestinationText(phrase);
      setDestination(null);
      submitAssistantPhrase(phrase);
    };
    recognition.onerror = (event) => {
      const denied = event.error === "not-allowed" || event.error === "service-not-allowed";
      setVoiceError(denied ? "No tenemos permiso para usar el micrófono. Puedes escribir tu destino." : "No entendimos el audio. Inténtalo otra vez o escribe tu destino.");
      setVoiceListening(false);
    };
    recognition.onend = () => setVoiceListening(false);
    try { recognition.start(); }
    catch { setVoiceListening(false); setVoiceError("No pudimos iniciar el micrófono. Puedes escribir tu destino."); }
  };

  const startRecommended = () => {
    setActiveRoute("recommended");
    setSheet(null);
  };
  const startQuick = () => { setActiveRoute("quick"); setSheet(null); };
  const newSearch = () => { setRouteRequest(null); setDemoResult(null); setAssistantRoute(null); setAssistantResult(null); setValoresEditados(null); setDestination(null); setDestinationText(""); setActiveRoute("both"); setSheet(null); setSelectedAlert(null); };
  const setHourShortcut = (hour, minute = 0) => { setTimeMinutes(hour * 60 + minute); setShowTimePicker(false); };
  const selectWayItem = (item) => {
    if (item.lat != null && item.lon != null) setFocusPoint({ lat: item.lat, lon: item.lon, nonce: Date.now() });
    setSelectedAlert(item);
    setSheet(null);
  };
  const selectHeatSegment = (segment) => {
    setHighlightedStreet(segment.calle || null);
    if (segment.lat != null && segment.lon != null) setFocusPoint({ lat: segment.lat, lon: segment.lon, nonce: Date.now() });
  };
  const selectLayer = (nextLayer) => {
    setLayer(nextLayer);
  };
  const setSuggestedHour = (value) => {
    const minutes = minutesFromTime(value);
    if (minutes != null) setTimeMinutes(minutes);
  };

  const explainPoint = () => {
    if (pointQuery.data) explanationMutation.mutate({ climate: pointQuery.data.clima || {}, result: pointQuery.data });
  };

  return <div className="move-page">
    <div className="move-map-frame">
      <CartagoMap
        hour={selectedHour}
        shadows={null}
        heatLayer={heatOverlay}
        vegetationLayers={vegetationOverlays}
        alerts={alerts}
        stops={stops}
        origin={origin}
        destination={destination}
        route={displayedRoute}
        activeRoute={activeRoute}
        focusPoint={focusPoint}
        highlightedStreet={highlightedStreet}
        selectedItem={selectedAlert}
        onAlertSelect={selectWayItem}
        onPointSelect={selectMapPoint}
      />
      <div className={`move-planner move-planner--${panelHeight} ${sheet === "comfort" ? "is-folded" : ""}`} aria-label="Planifica tu ruta">
        <button type="button" className="move-sheet-handle" aria-label="Arrastra para cambiar la altura del panel" onKeyDown={(event) => { if (event.key === "ArrowUp") setPanelHeight("full"); else if (event.key === "ArrowDown") setPanelHeight("minimal"); else if (event.key === "Enter" || event.key === " ") setPanelHeight(panelHeight === "minimal" ? "medium" : panelHeight === "medium" ? "full" : "minimal"); }} onPointerDown={(event) => { panelDragStart.current = event.clientY; event.currentTarget.setPointerCapture(event.pointerId); }} onPointerUp={(event) => { const delta = (panelDragStart.current ?? event.clientY) - event.clientY; setPanelHeight(delta > 45 ? "full" : delta < -45 ? "minimal" : panelHeight === "minimal" ? "medium" : panelHeight === "medium" ? "full" : "minimal"); panelDragStart.current = null; }}><span /></button>
        {routeQuery.data || assistantRoute || demoResult ? <>
          <RouteComparison route={routeData} destination={destination?.nombre || assistantRoute?.entendido?.destino || destinationText} assistant={assistantRoute?.entendido ? { ...assistantRoute.entendido, fuente: assistantRoute.fuente } : null} onStart={activeRoute === "quick" ? startQuick : startRecommended} onNewSearch={newSearch} reports={alerts} stops={stops} onSelectItem={selectWayItem} onSelectSegment={selectHeatSegment} onSetHour={setSuggestedHour} showQuickRoute={activeRoute !== "recommended"} onToggleQuick={(event) => setActiveRoute(event.target.checked ? "both" : "recommended")} onReport={() => navigate("/ciudad", { state: { openReport: true } })} night={isNight} layer={layer} onLayerChange={selectLayer} layerLoading={activeLayerLoading} layerError={activeLayerError} layerUnavailable={activeLayerUnavailable} onRetryLayer={() => { if (layersQuery.isError) layersQuery.refetch(); if (layer === "heat") heatLimitsQuery.refetch(); else if (layer === "trees") canopyLimitsQuery.refetch(); }} />
        </> : <>
          <div className="move-planner__top"><div><h1>Planea tu recorrido</h1><p className="move-planner__intro">Elige el destino. Te guiaremos por calles con menos reportes y te avisaremos dónde tener cuidado.</p></div></div>
          <form onSubmit={submitRoute}>
            <PlaceField kind="destination" label="Destino" value={destinationText} selected={destination} onChange={(value) => changeText("destination", value)} onClear={() => changeText("destination", "")} onSelect={(place) => choosePlace("destination", place)} onPickMap={() => { setMapTarget("destination"); showToast("Toca el mapa para elegir tu destino."); }} onVoice={startVoiceSearch} voiceSupported={speechSupported} listening={voiceListening} suppressNoResults={Boolean(assistantResult?.mensaje)} />
            {voiceListening ? <small role="status">Escuchando…</small> : null}{voiceError ? <small role="alert">{voiceError}</small> : null}
            {assistantMutation.isPending ? <div className="move-route-loading" role="status"><Cargando label="Entendiendo tu frase…" /></div> : null}
            {assistantResult?.opciones?.length ? <section className="move-assistant-suggestions" aria-label="Elige el destino"><p>Encontré varios lugares. Elige el que buscas:</p>{assistantResult.opciones.slice(0,4).map((option)=><button key={`${option.nombre}-${option.lat}`} type="button" onClick={()=>{setDestinationText(option.nombre);setAssistantResult(null);submitAssistantPhrase(`Ir a ${option.nombre}`);}}>{option.nombre}</button>)}</section> : null}
            {assistantResult?.mensaje && !assistantResult.ruta_recomendada ? <section className="move-assistant-suggestions" role="status"><p>{assistantResult.mensaje}</p><div className="move-assistant-suggestions__choices">{(assistantResult.sugerencias || ["Parque Bolívar", "Catedral", "Hospital"]).slice(0,3).map((example)=><button type="button" key={example} onClick={()=>{setDestinationText(example);submitAssistantPhrase(example);}}>{example}</button>)}</div></section> : null}
            {assistantResult?.entendido?.destino && !assistantResult.mensaje ? <AsistenteEntendido intencion={{ ...assistantResult.entendido, hora: assistantResult.entendido.hora_sugerida || assistantResult.entendido.hora || "", fuente: assistantResult.fuente }} valores={valoresEditados} onCambiar={(campo, valor) => setValoresEditados((v) => ({ ...v, [campo]: valor }))} onActualizar={updateAssistantRoute} /> : null}
            <div className="move-origin-control"><span>Desde</span><button type="button" className="move-context-chip" onClick={() => setShowOriginEditor((value) => !value)}><i className="bi bi-crosshair" aria-hidden="true"/><span>{origin?.nombre || "Mi ubicación"}</span><i className="bi bi-pencil" aria-hidden="true"/></button></div>
            <div className="move-chip-row"><button type="button" className="move-context-chip" onClick={() => setShowTimePicker((value) => !value)} aria-expanded={showTimePicker}><i className={`bi ${isNight ? "bi-moon-stars" : "bi-sun"}`} aria-hidden="true"/><span>{selectedHour === timeLabel(INITIAL_TIME_MINUTES) ? `Ahora, ${displayTime(selectedHour)}` : selectedHour === "12:30" ? `Mediodía, ${displayTime(selectedHour)}` : selectedHour === "16:00" ? `Tarde, ${displayTime(selectedHour)}` : selectedHour === "20:00" ? `Noche, ${displayTime(selectedHour)}` : displayTime(selectedHour)}</span></button></div>
            {showOriginEditor ? <PlaceField kind="origin" label="Punto de partida" value={originText === "Mi ubicación" ? "" : originText} selected={origin} onChange={(value) => changeText("origin", value)} onClear={() => { setOrigin(null); setOriginText(""); }} onSelect={(place) => choosePlace("origin", place)} onPickMap={() => { setMapTarget("origin"); showToast("Toca el mapa para elegir el punto de partida."); }} /> : null}
            <div className="move-planner__actions"><Boton type="submit" icon="bi-arrow-right" loading={routeQuery.isFetching} disabled={routeQuery.isFetching}>Buscar ruta</Boton></div>
          </form>
          {geoError ? <div className="move-geolocation-error" role="status">{geoError}</div> : null}
          {routeQuery.isError ? <div className="move-route-error" role="alert"><span>{routeErrorMessage(routeQuery.error)}</span><button type="button" onClick={() => routeQuery.refetch()}>Reintentar</button></div> : null}
          {routeQuery.isFetching ? <div className="move-route-loading"><Cargando label="Buscando una ruta para ti" /></div> : null}
          <div className="move-planner__footer"><button type="button" className="move-options-trigger" aria-expanded={expandedOptions} onClick={() => setExpandedOptions((value) => !value)}><i className="bi bi-sliders" aria-hidden="true"/> Opciones</button></div>
          {showTimePicker ? <section className="move-time-picker" aria-label="Cambiar hora"><div className="move-time-shortcuts"><button type="button" onClick={() => setHourShortcut(CURRENT_HOUR, CURRENT_MINUTE)}>Ahora</button><button type="button" onClick={() => setHourShortcut(12, 30)}>Mediodía · 12:30 p. m.</button><button type="button" onClick={() => setHourShortcut(16)}>Tarde · 4:00 p. m.</button><button type="button" onClick={() => setHourShortcut(20)}>Noche · 8:00 p. m.</button></div><label className="sr-only" htmlFor={timeInputId}>Hora para la ruta</label><input id={timeInputId} className="move-hour-slider" type="range" min="0" max="1410" step="30" value={timeMinutes} onChange={(event) => setTimeMinutes(Number(event.target.value))} /><div className="move-time-control__ends"><span>12:00 a. m.</span><strong>{displayTime(selectedHour)}</strong><span>11:30 p. m.</span></div></section> : null}
          {expandedOptions ? <section className="move-options-popover" aria-label="Opciones de viaje"><strong>Cómo te mueves</strong><div className="move-mode" role="group" aria-label="Medio de transporte">{MODES.map((option) => <button key={option.id} type="button" className={mode === option.id ? "is-selected" : ""} aria-pressed={mode === option.id} onClick={() => { setMode(option.id); setRouteRequest(null); }}><i className={`bi ${option.icon}`} aria-hidden="true"/><span>{option.label}</span></button>)}</div></section> : null}
        </>}
        {isAdministrator ? <div className="move-demo-tools"><Insignia type="demo">Demostración</Insignia><button type="button" onClick={() => simulateMutation.mutate()} disabled={simulateMutation.isPending || !routeQuery.data}>{simulateMutation.isPending ? "Simulando…" : "Simular luminaria dañada"}</button><button type="button" onClick={() => clearSimulationMutation.mutate()} disabled={clearSimulationMutation.isPending}>{clearSimulationMutation.isPending ? "Limpiando…" : "Limpiar simulación"}</button>{simulateMutation.error || clearSimulationMutation.error ? <p role="alert">{(simulateMutation.error || clearSimulationMutation.error).message}</p> : null}</div> : null}
      </div>
      {showTimePicker && solarQuery.data ? <div className="move-sun-times move-sun-times--floating"><span><i className="bi bi-sunrise" aria-hidden="true" /> Amanecer {displayTime(solarQuery.data.amanecer)}</span><span><i className="bi bi-sunset" aria-hidden="true" /> Atardecer {displayTime(solarQuery.data.atardecer)}</span></div> : null}
    </div>
    {sheet === "comfort" ? <aside className="move-comfort-panel" aria-label="Comodidad de este punto">
      <button type="button" className="move-comfort-close" aria-label="Cerrar detalle de comodidad" onClick={() => setSheet(null)}><i className="bi bi-x-lg" aria-hidden="true" /></button>
      {pointQuery.isLoading ? <Cargando label="Consultando comodidad" /> : null}
      {pointQuery.isError ? <EstadoError message={routeErrorMessage(pointQuery.error)} onRetry={() => pointQuery.refetch()} /> : null}
      {pointQuery.data ? <div className="point-comfort">
        <div className="point-comfort__headline"><strong style={{ color: pointQuery.data.color || comfortColorForCategory(pointQuery.data.categoria) }}>{pointQuery.data.indice ?? "—"}</strong><div><h2>{pointQuery.data.categoria || "Comodidad estimada"}</h2><p>{selectedPoint?.nombre || pointQuery.data.explicacion || `Comodidad a las ${selectedHour}`}</p></div></div>
        <p className="point-comfort__summary">{pointQuery.data.explicacion || pointQuery.data.mensaje || (pointQuery.data.es_de_noche ? "Sin exposición solar a esta hora." : pointQuery.data.en_sombra ? "Este punto está en sombra." : "Este punto está expuesto al sol.")}</p>
        {pointQuery.data.es_demo ? <Insignia type="demo" /> : pointQuery.data.fuente === "estimado" ? <Insignia type="estimated" /> : null}
        <Boton icon="bi-stars" loading={explanationMutation.isPending} disabled={explanationMutation.isPending} onClick={explainPoint}>Explicar</Boton>
        <button type="button" className="move-comfort-detail-toggle" aria-expanded={comfortDetailsOpen} onClick={() => setComfortDetailsOpen((value) => !value)}>Ver detalle <i className={`bi ${comfortDetailsOpen ? "bi-chevron-up" : "bi-chevron-down"}`} aria-hidden="true" /></button>
        {comfortDetailsOpen ? <div className="comfort-breakdown">{Object.entries(pointQuery.data.desglose?.subindices || {}).map(([key, value]) => { const names = { estres_termico: "Temperatura", carga_radiacion: "Radiación", carga_uv: "UV", humedad: "Humedad", viento: "Viento" }; const label = names[key.toLocaleLowerCase("es")] || key.replaceAll("_", " "); return <div className="comfort-breakdown__row" key={key}><span>{label}</span><div><span style={{ width: `${Math.max(0, Math.min(100, Number(value)))}%`, backgroundColor: comfortColorForCategory(pointQuery.data.categoria) }} /></div><strong>{value}</strong></div>; })}</div> : null}
        {explanationMutation.isError ? <EstadoError title="No pudimos preparar la explicación" message={explanationMutation.error?.message} onRetry={explainPoint} /> : null}
        {explanationMutation.data ? <div className="point-explanation"><p>{explanationMutation.data.texto}</p>{explanationMutation.data.generado_por_ia ? <Insignia type="live">Asistido por IA</Insignia> : null}</div> : null}
      </div> : null}
    </aside> : null}
    {selectedAlert ? <aside className="move-alert-detail"><button type="button" aria-label="Cerrar detalle" onClick={() => setSelectedAlert(null)}><i className="bi bi-x-lg" aria-hidden="true" /></button><strong>{selectedAlert.nombre || selectedAlert.categoria || "Reporte"}</strong><span>{selectedAlert.nombre ? `${selectedAlert.tipo || "Parada cercana"}${selectedAlert.distancia_m != null ? ` · a ${Math.round(selectedAlert.distancia_m)} m` : ""}` : `Riesgo ${selectedAlert.riesgo_nivel || selectedAlert.nivel || "reportado"} · ${selectedAlert.calle || selectedAlert.nombre_calle || "cerca de la ruta"}`}</span>{selectedAlert.promocion ? <span>{selectedAlert.promocion.nombre || selectedAlert.promocion}</span> : null}{!selectedAlert.nombre ? <button type="button" className="move-alert-city-link" onClick={() => navigate("/ciudad", { state: { reportId: selectedAlert.id } })}>Ver en Ciudad</button> : null}</aside> : null}
  </div>;
}
