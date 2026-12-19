import { useId, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { Boton } from "../components/Boton";
import { Cargando, EstadoError, EstadoVacio } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { ItineraryMap } from "../components/explore/ItineraryMap";
import { useToast } from "../components/useToast";
import { createItinerary } from "../api/explore";
import { searchPlaces } from "../api/move";
import { formatCOP, formatMinutes } from "../lib/format";

const TIME_OPTIONS = [{ value: 60, label: "1 hora" }, { value: 120, label: "2 horas" }, { value: 180, label: "3 horas" }, { value: 360, label: "Medio día" }];
const BUDGET_OPTIONS = [20000, 40000, 80000];
const INTERESTS = [
  { value: "patrimonio", label: "Historia", icon: "bi-bank" },
  { value: "religioso", label: "Arquitectura religiosa", icon: "bi-building" },
  { value: "bordado", label: "Bordados", icon: "bi-brush" },
  { value: "gastronomía", label: "Gastronomía", icon: "bi-cup-hot" },
  { value: "parque", label: "Naturaleza", icon: "bi-tree" },
];
const CITY_TIME_ZONE = "America/Bogota";

function localStartTime() {
  const parts = new Intl.DateTimeFormat("en-CA", { timeZone: CITY_TIME_ZONE, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date());
  const value = (part) => parts.find((item) => item.type === part)?.value || "00";
  return `${value("year")}-${value("month")}-${value("day")}T${value("hour")}:${value("minute")}`;
}

function friendlyError(error) {
  if (error?.status === 422 && typeof error.detail === "string") return error.detail;
  if (error?.status === 503) return "No encontramos rutas disponibles con los caminos actuales. Cambia el punto de partida e inténtalo de nuevo.";
  return error?.message || "No pudimos crear el recorrido. Inténtalo de nuevo.";
}

function formattedArrival(value) {
  if (!value) return "Hora no disponible";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Hora no disponible";
  return new Intl.DateTimeFormat("es-CO", { hour: "2-digit", minute: "2-digit", timeZone: CITY_TIME_ZONE }).format(date);
}

function Narrative({ text }) {
  const [expanded, setExpanded] = useState(false);
  const narrative = text || "El backend no devolvió una descripción para esta parada.";
  const id = useId();
  const needsExpansion = narrative.length > 150;
  return <div className="explore-narrative"><p id={id} className={needsExpansion && !expanded ? "is-clamped" : ""}>{narrative}</p>{needsExpansion ? <button type="button" aria-expanded={expanded} aria-controls={id} onClick={() => setExpanded((value) => !value)}>{expanded ? "Leer menos" : "Leer más"}</button> : null}</div>;
}

function OasisSuggestions({ items, onGo }) {
  if (!items?.length) return null;
  return <section className="explore-oases" aria-labelledby="explore-oases-title"><div className="explore-section-title"><div><h2 id="explore-oases-title">Lugares para descansar</h2><p>Parques y espacios de descanso cerca del recorrido</p></div><i className="bi bi-tree" aria-hidden="true" /></div><div className="explore-oases__list">{items.map((item) => <article key={`${item.nombre}-${item.lat}-${item.lon}`} className="explore-oasis"><span className="explore-oasis__icon"><i className="bi bi-tree-fill" aria-hidden="true" /></span><div><strong>{item.nombre}</strong><small>{item.tipo}</small>{item.es_demo ? <Insignia type="demo" /> : null}</div><Boton variant="secondary" icon="bi-signpost-split" onClick={() => onGo(item)}>Ir a este lugar</Boton></article>)}</div></section>;
}

function FreeAlternatives({ items }) {
  if (!items?.length) return <p className="explore-free-empty">El backend no devolvió alternativas gratuitas para esta consulta.</p>;
  return <section className="explore-free-alternatives"><h3>Opciones gratuitas para considerar</h3><ul>{items.map((item) => <li key={`${item.nombre}-${item.categoria}`}><i className="bi bi-check2-circle" aria-hidden="true" /><span><strong>{item.nombre}</strong><small>{item.categoria}{item.es_demo ? " · Dato de demostración" : ""}</small></span><strong>{formatCOP(item.costo_cop)}</strong></li>)}</ul></section>;
}

function ItineraryResult({ itinerary, origin, onEdit, onGo }) {
  const stops = itinerary.paradas || [];
  const summary = itinerary.resumen || {};
  const narrationByStop = new Map((itinerary.narrativa?.pasos || []).map((step) => [Number(step.sitio_id), step.narrativa]));
  const spent = Number(summary.total_cop);
  const budget = Number(summary.presupuesto_cop);
  const progress = budget > 0 && Number.isFinite(spent) ? Math.min(100, Math.max(0, spent / budget * 100)) : 0;

  return <section className="explore-result" aria-labelledby="explore-result-title">
    <div className="explore-result__heading"><div><h2 id="explore-result-title">Tu recorrido por Cartago</h2><p>Paradas y tramos calculados por SOMBRA AI.</p></div><div className="explore-result__actions"><button type="button" className="explore-text-action" onClick={onEdit}><i className="bi bi-sliders" aria-hidden="true" /> Cambiar opciones</button>{itinerary.es_demo ? <Insignia type="demo" /> : null}</div></div>
    {itinerary.sin_resultados || stops.length === 0 ? <div className="explore-no-stops"><EstadoVacio icon="bi-compass" title="No encontramos paradas para esta búsqueda">Prueba con más tiempo, otro presupuesto o cambia tus intereses. Mostramos las opciones gratuitas que devolvió el backend.</EstadoVacio><FreeAlternatives items={itinerary.alternativas_gratuitas} /></div> : <>
      <div className="explore-map-layout"><div><ItineraryMap itinerary={itinerary} origin={origin} onOasisSelect={onGo} className="explore-map--result" /><div className="explore-map-legend"><span><i className="explore-legend-line" /> Tramo según la sombra devuelta por el backend</span><span><i className="explore-legend-stop">1</i> Parada</span><span><i className="explore-legend-oasis"><i className="bi bi-tree-fill" aria-hidden="true" /></i> Lugar de descanso</span></div></div>
        <aside className="explore-budget" aria-label="Resumen del recorrido"><div className="explore-budget__line"><span>Presupuesto</span><strong>{formatCOP(summary.presupuesto_cop)}</strong></div><div className="explore-budget__line"><span>Gasto estimado del backend</span><strong>{formatCOP(summary.total_cop)}</strong></div><div className="explore-budget__line explore-budget__line--remaining"><span>Te queda</span><strong>{formatCOP(summary.restante_cop)}</strong></div><div className="explore-budget-bar" role="progressbar" aria-label="Presupuesto utilizado" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(progress)}><span style={{ width: `${progress}%` }} /></div><p>{formatMinutes(summary.tiempo_total_min)} de {formatMinutes(summary.tiempo_max_min)} disponibles</p></aside>
      </div>
      <ol className="explore-timeline">{stops.map((stop, index) => {
        const leg = itinerary.tramos?.[index];
        const point = leg?.hasta;
        return <li key={stop.sitio_id} className="explore-stop"><div className="explore-stop__rail"><span>{index + 1}</span></div><article className="explore-stop__content">
          {leg ? <div className="explore-leg"><i className="bi bi-signpost-2" aria-hidden="true" /><div><strong>{index === 0 ? "Desde tu punto de partida" : "Caminata a esta parada"}</strong><span>{Math.round(Number(leg.pct_sombra) || 0)}% en sombra <b>·</b> comodidad {leg.comodidad ?? "—"}/100</span></div></div> : null}
          <div className="explore-stop__heading"><div><span className="explore-stop__arrival"><i className="bi bi-clock" aria-hidden="true" /> {formattedArrival(stop.llegada)}</span><h3>{stop.nombre}</h3><span className="explore-stop__category">{stop.categoria}</span></div>{stop.es_demo ? <Insignia type="demo" /> : null}</div>
          <div className="explore-stop__facts"><span><i className="bi bi-cash-coin" aria-hidden="true" />{formatCOP(stop.costo_cop)}</span><span><i className="bi bi-hourglass-split" aria-hidden="true" />{formatMinutes(stop.duracion_min)}</span>{stop.techado ? <span className="explore-covered"><i className="bi bi-house-door" aria-hidden="true" />Lugar techado</span> : null}{stop.sombra ? <span><i className="bi bi-tree" aria-hidden="true" />Con sombra</span> : null}</div>
          <Narrative text={narrationByStop.get(Number(stop.sitio_id)) || stop.descripcion_fuente} />
          {point ? <Boton variant="secondary" icon="bi-signpost-split" onClick={() => onGo({ nombre: stop.nombre, lat: point.lat, lon: point.lon, es_demo: stop.es_demo })}>Ir a esta parada</Boton> : <span className="explore-stop__missing-location">El backend no devolvió la ubicación de esta parada.</span>}
        </article></li>;
      })}</ol>
    </>}
    {itinerary.narrativa?.fuente === "gemini" ? <p className="explore-narrative-source"><i className="bi bi-stars" aria-hidden="true" /> Narrativa generada por Gemini</p> : itinerary.narrativa?.pasos?.length ? <p className="explore-narrative-source">Narrativa basada en la información del catálogo.</p> : null}
    {!itinerary.sin_resultados && stops.length > 0 ? <OasisSuggestions items={itinerary.sugerencias_oasis} onGo={onGo} /> : null}
  </section>;
}

export default function ExplorarPage() {
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [budgetChoice, setBudgetChoice] = useState(40000);
  const [customBudget, setCustomBudget] = useState("");
  const [duration, setDuration] = useState(180);
  const [interests, setInterests] = useState([]);
  const [startAt, setStartAt] = useState(localStartTime);
  const [originText, setOriginText] = useState("");
  const [origin, setOrigin] = useState(null);
  const [geoMessage, setGeoMessage] = useState("");
  const [itinerary, setItinerary] = useState(null);
  const [formError, setFormError] = useState("");

  const searchTerm = originText.trim();
  const placesQuery = useQuery({ queryKey: ["move", "places", "explore", searchTerm], queryFn: ({ signal }) => searchPlaces(searchTerm, { signal }), enabled: searchTerm.length >= 2 && (!origin || origin.nombre !== searchTerm), staleTime: 60000 });
  const places = placesQuery.data?.resultados || [];
  const budget = budgetChoice === "custom" ? Number(customBudget) : Number(budgetChoice);
  const validBudget = Number.isInteger(budget) && budget >= 0 && budget <= 100000000;
  const requestMutation = useMutation({ mutationFn: createItinerary, onMutate: () => { setFormError(""); setItinerary(null); }, onSuccess: (result) => { setItinerary(result); showToast(result.sin_resultados ? "No encontramos paradas para esos filtros." : "Tu recorrido ya está listo."); }, onError: (error) => { const message = friendlyError(error); setFormError(message); showToast(message, "error"); } });

  const resultOrigin = useMemo(() => origin ? { lat: origin.lat, lon: origin.lon, nombre: origin.nombre } : null, [origin]);

  function toggleInterest(value) {
    setInterests((current) => current.includes(value) ? current.filter((item) => item !== value) : [...current, value]);
  }

  function selectPlace(place) {
    setOrigin({ ...place, nombre: place.nombre }); setOriginText(place.nombre); setGeoMessage("");
  }

  function useMyLocation() {
    setGeoMessage("");
    if (!navigator.geolocation) { setGeoMessage("Este navegador no permite consultar tu ubicación. Toca el mapa o busca un punto en Cartago."); return; }
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      setOrigin({ lat: coords.latitude, lon: coords.longitude, nombre: "Mi ubicación" }); setOriginText("Mi ubicación");
      setGeoMessage("Punto de partida actualizado con tu ubicación.");
    }, (error) => setGeoMessage(error.code === error.PERMISSION_DENIED ? "No tenemos permiso para usar tu ubicación. Busca un lugar o toca el mapa." : "No pudimos obtener tu ubicación. Busca un lugar o toca el mapa."), { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 });
  }

  function createPlan(event) {
    event.preventDefault();
    if (!validBudget || !origin || !startAt) { setFormError("Elige un punto de partida y revisa presupuesto y hora de inicio."); return; }
    requestMutation.mutate({
      presupuesto_cop: budget,
      tiempo_min: duration,
      intereses: interests,
      hora_inicio: `${startAt}:00-05:00`,
      punto_inicio: { lat: origin.lat, lon: origin.lon },
      movilidad: "peaton",
    });
  }

  function goToMove(destination) {
    navigate("/mover", { state: { exploreDestination: { nombre: destination.nombre, lat: destination.lat, lon: destination.lon, es_demo: destination.es_demo } } });
  }

  return <main className="explore-page">
    <header className="explore-heading"><div><span className="explore-heading__icon"><i className="bi bi-compass" aria-hidden="true" /></span><div><h1>Explora Cartago</h1><p>Arma un recorrido que se ajuste a tu tiempo y presupuesto.</p></div></div></header>
    {itinerary ? <ItineraryResult itinerary={itinerary} origin={resultOrigin} onEdit={() => { setItinerary(null); setFormError(""); }} onGo={goToMove} /> : <form className="explore-form" onSubmit={createPlan}>
      <div className="explore-form__intro"><div><h2>Crea tu recorrido</h2><p>Elige lo que te interesa y cuándo quieres salir.</p></div><span className="explore-form__city"><i className="bi bi-geo-alt" aria-hidden="true" /> Cartago, Valle</span></div>
      <div className="explore-form__grid">
        <fieldset className="explore-fieldset"><legend>Presupuesto</legend><div className="explore-budget-options">{BUDGET_OPTIONS.map((amount) => <button key={amount} type="button" className={budgetChoice === amount ? "is-selected" : ""} aria-pressed={budgetChoice === amount} onClick={() => setBudgetChoice(amount)}>{formatCOP(amount)}</button>)}<button type="button" className={budgetChoice === "custom" ? "is-selected" : ""} aria-pressed={budgetChoice === "custom"} onClick={() => setBudgetChoice("custom")}>Otro valor</button></div>{budgetChoice === "custom" ? <label className="explore-input-label" htmlFor="explore-custom-budget">Tu presupuesto en pesos<input id="explore-custom-budget" type="number" min="0" max="100000000" step="1000" inputMode="numeric" placeholder="Ej. 50000" value={customBudget} onChange={(event) => setCustomBudget(event.target.value)} /></label> : null}</fieldset>
        <fieldset className="explore-fieldset"><legend>Tiempo disponible</legend><div className="explore-time-options">{TIME_OPTIONS.map((option) => <button key={option.value} type="button" className={duration === option.value ? "is-selected" : ""} aria-pressed={duration === option.value} onClick={() => setDuration(option.value)}>{option.label}</button>)}</div></fieldset>
      </div>
      <fieldset className="explore-fieldset explore-interest-field"><legend>¿Qué quieres conocer?</legend><div className="explore-interest-options">{INTERESTS.map((interest) => <button key={interest.value} type="button" className={interests.includes(interest.value) ? "is-selected" : ""} aria-pressed={interests.includes(interest.value)} onClick={() => toggleInterest(interest.value)}><i className={`bi ${interest.icon}`} aria-hidden="true" />{interest.label}</button>)}</div><small>Las paradas dependen de lo disponible en el catálogo local.</small></fieldset>
      <div className="explore-form__lower"><div className="explore-start-field"><label htmlFor="explore-start-time">Hora de inicio</label><input id="explore-start-time" type="datetime-local" value={startAt} onChange={(event) => setStartAt(event.target.value)} /></div>
        <div className="explore-origin-field"><label htmlFor="explore-origin">Punto de partida</label><div className="explore-origin-control"><i className="bi bi-geo-alt-fill" aria-hidden="true" /><input id="explore-origin" value={originText} onChange={(event) => { setOriginText(event.target.value); setOrigin(null); setGeoMessage(""); }} placeholder="Busca un lugar o toca el mapa" autoComplete="off" aria-autocomplete="list" aria-expanded={places.length > 0} />{origin ? <span className="explore-origin-check"><i className="bi bi-check-circle-fill" aria-hidden="true" /> Listo</span> : null}</div>
          {placesQuery.isFetching ? <small className="explore-hint">Buscando en Cartago…</small> : null}{placesQuery.isError ? <small className="explore-hint">No pudimos buscar ahora. Elige un punto desde el mapa.</small> : null}
          {searchTerm.length >= 2 && !placesQuery.isFetching && !placesQuery.isError && places.length === 0 && !origin ? <small className="explore-hint">Sin coincidencias. Toca el mapa para ubicar el punto.</small> : null}
          {places.length ? <ul className="explore-place-options" role="listbox" aria-label="Lugares en Cartago">{places.map((place, index) => <li key={`${place.nombre}-${index}`}><button type="button" role="option" aria-selected={origin?.nombre === place.nombre} onClick={() => selectPlace(place)}><strong>{place.nombre}</strong><small>{place.tipo}{place.es_demo ? " · Dato de demostración" : ""}</small></button></li>)}</ul> : null}
          <Boton variant="secondary" icon="bi-crosshair" onClick={useMyLocation}>Usar mi ubicación</Boton>{geoMessage ? <small className="explore-hint" role="status">{geoMessage}</small> : null}
        </div>
      </div>
      <div className="explore-origin-map"><div><strong>O toca el mapa para elegir el punto</strong><small>La ubicación del navegador solo se solicita si usas el botón.</small></div><ItineraryMap origin={origin} allowOriginSelect onOriginSelect={(point) => { setOrigin(point); setOriginText(point.nombre); setGeoMessage(""); }} className="explore-map--picker" /></div>
      {requestMutation.isPending ? <Cargando label="Estamos armando tu recorrido con las rutas disponibles…" /> : null}
      {requestMutation.isError ? <EstadoError title="No pudimos crear el recorrido" message={formError} onRetry={() => requestMutation.mutate(requestMutation.variables)} /> : formError ? <div className="explore-form-error" role="alert"><i className="bi bi-exclamation-circle" aria-hidden="true" /><span>{formError}</span></div> : null}
      <div className="explore-form__submit"><Boton type="submit" icon="bi-compass" loading={requestMutation.isPending} disabled={!validBudget || !origin}>Crear mi recorrido</Boton><small>El backend decide las paradas, costos y rutas con sus datos disponibles.</small></div>
    </form>}
  </main>;
}
