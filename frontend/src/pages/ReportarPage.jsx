import { useEffect, useId, useMemo, useState } from "react";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { BottomSheet } from "../components/BottomSheet";
import { Boton } from "../components/Boton";
import { Cargando, EstadoError, EstadoVacio } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { useToast } from "../components/useToast";
import { createReport, getReport, getReports, submitResolution, visionAssetUrl } from "../api/vision";
import { useAuth } from "../hooks/useAuth";
import { VisionLocationPicker, VisionReportsMap } from "../components/vision/VisionMap";
import { ExplicacionRiesgo } from "../components/vision/ExplicacionRiesgo";
import { AntesDespues } from "../components/AntesDespues";

const MAX_PHOTO_BYTES = 8 * 1024 * 1024;
const CATEGORIES = ["bache", "alumbrado", "basura", "arbolado", "otro"];
const CATEGORY_ICONS = { bache: "bi-cone-striped", alumbrado: "bi-lightbulb", basura: "bi-trash", arbolado: "bi-tree", otro: "bi-exclamation-circle" };
const CATEGORY_LABELS = { bache: "Bache", alumbrado: "Alumbrado", basura: "Basura", arbolado: "Arbolado", otro: "Otro problema" };
const STATUS_LABELS = { pendiente: "Pendiente", en_proceso: "En proceso", resuelto: "Resuelto" };
const URGENCY_LABELS = { baja: "Baja", media: "Media", alta: "Alta", critica: "Crítica" };

function friendlyError(error) {
  if (error?.status === 409) return "Esta foto ya se usó en un reporte abierto. Elige otra imagen para continuar.";
  if (error?.status === 413) return "La foto supera el límite de 8 MB. Elige una imagen más liviana.";
  if (error?.status === 415) return "Ese archivo no es una imagen válida. Usa JPG, PNG o WEBP.";
  if (error?.status === 422) {
    const detail = typeof error.detail === "string" ? error.detail.toLocaleLowerCase("es") : "";
    if (detail.includes("dentro del área de cartago")) return "El punto está fuera de Cartago. Ajusta el marcador dentro de la ciudad.";
    if (detail.includes("no muestra un problema urbano")) return "La foto no muestra un problema urbano reportable. Elige otra imagen.";
    return error.message || "Revisa la ubicación y la foto antes de volver a enviar.";
  }
  if (error?.status === 503) return "No pudimos procesar ese archivo. Prueba con una foto JPG, PNG o WEBP.";
  return error?.message || "No pudimos completar esta acción. Inténtalo de nuevo.";
}

function categoryLabel(value) { return CATEGORY_LABELS[value] || value || "Problema urbano"; }
function dateLabel(value) {
  if (!value) return "Fecha no disponible";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Fecha no disponible" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function ContadorPuntos({ valor }) {
  const [actual, setActual] = useState(0);
  useEffect(() => {
    const total = Math.max(0, Number(valor) || 0);
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) { setActual(total); return undefined; }
    let frame; const inicio = performance.now();
    const tick = (ahora) => { const progreso = Math.min(1, (ahora - inicio) / 520); setActual(Math.round(total * progreso)); if (progreso < 1) frame = requestAnimationFrame(tick); };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [valor]);
  return <>{actual}</>;
}

function ReportPhoto({ src, alt, className = "" }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) return <div className={`vision-photo-placeholder ${className}`} aria-label="Foto no disponible"><i className="bi bi-image" aria-hidden="true" /><span>Foto no disponible</span></div>;
  return <img className={className} src={visionAssetUrl(src)} alt={alt} onError={() => setFailed(true)} loading="lazy" />;
}

function ReportCard({ report, onSelect }) {
  return <button type="button" className="vision-report-card" onClick={() => onSelect(report.id)}>
    {report.foto_antes ? <ReportPhoto src={report.foto_antes} alt={`Evidencia de ${categoryLabel(report.categoria)}`} className="vision-report-card__photo" /> : <span className="vision-report-card__icon"><i className={`bi ${CATEGORY_ICONS[report.categoria] || CATEGORY_ICONS.otro}`} aria-hidden="true" /></span>}
    <span className="vision-report-card__body">
      <span className="vision-report-card__title">{categoryLabel(report.categoria)} <span>#{report.id}</span></span>
      <span className="vision-report-card__description">{report.descripcion || "Sin descripción"}</span>
      <span className="vision-report-card__meta"><span className={`vision-status vision-status--${report.estado}`}>{STATUS_LABELS[report.estado] || report.estado}</span><span className={`vision-urgency vision-urgency--${report.urgencia}`}>Urgencia {URGENCY_LABELS[report.urgencia] || report.urgencia}</span></span>
      <span className="vision-report-card__meta vision-report-card__meta--subtle">{report.barrio || "Cartago"} · {dateLabel(report.creado_en)}</span>
    </span>
    {report.es_demo ? <span className="vision-report-card__demo"><Insignia type="demo" /></span> : null}
  </button>;
}

function ResultSummary({ result, onOpenReport, onNewReport, onAllies }) {
  const classification = result.clasificacion || {};
  const duplicate = result.duplicado;
  const label = categoryLabel(classification.categoria || result.categoria);
  return <section className={`vision-result ${duplicate ? "vision-result--duplicate" : ""}`} aria-live="polite">
    <div className="vision-result__mark"><i className={`bi ${duplicate ? "bi-check2-circle" : CATEGORY_ICONS[classification.categoria] || CATEGORY_ICONS.otro}`} aria-hidden="true" /></div>
    <h2>{duplicate ? "Ya fue reportado, sumaste tu apoyo" : "Reporte enviado"}</h2>
    <p>{duplicate ? `Este ${label.toLocaleLowerCase("es")} ya estaba en seguimiento. Tu confirmación elevó su prioridad.` : "Gracias por ayudar a cuidar Cartago. Esto fue lo que detectamos en tu foto."}</p>
    <div className="vision-result__facts">
      <span><small>Problema</small><strong>{label}</strong></span>
      <span><small>Urgencia</small><strong>{URGENCY_LABELS[classification.urgencia || result.urgencia] || "Pendiente"}</strong></span>
      {classification.confianza !== undefined && classification.confianza !== null && Number.isFinite(Number(classification.confianza)) ? <span><small>Confianza</small><strong>{Math.round(Number(classification.confianza) * 100)}%</strong></span> : null}
      {duplicate ? <span><small>Prioridad actualizada</small><strong>{result.prioridad ?? "—"}</strong></span> : null}
      {Number(result.puntos_otorgados) > 0 ? <span><small>Puntos ganados</small><strong>{result.puntos_otorgados}</strong></span> : null}
    </div>
    <section className="vision-reward-card" aria-live="polite">
      {Number(result.puntos_ganados) > 0 ? <h3>¡Gracias! Ganaste +<ContadorPuntos valor={result.puntos_ganados} /> Puntos Sombra</h3> : <h3>No se sumaron puntos en esta ocasión</h3>}
      {Number(result.puntos_ganados) === 0 ? <p>{result.motivo_puntos || "El reporte no cumplió las condiciones para recibir puntos."}</p> : null}
      {result.impacto_estimado ? <p>Tu reporte ayuda a proteger a unas <strong>{result.impacto_estimado.personas_aprox}</strong> personas {result.impacto_estimado.franja}. <Insignia type="estimated">Estimación</Insignia></p> : null}
      {result.impacto_estimado?.metodo ? <details><summary>¿Cómo se calcula?</summary><p>{result.impacto_estimado.metodo}</p></details> : null}
      {result.siguiente_premio ? <p>Te faltan {result.siguiente_premio.puntos_faltantes} puntos para {result.siguiente_premio.promocion} en {result.siguiente_premio.marca}.</p> : null}
      <div className="vision-reward-progress"><p>{result.siguiente_premio ? "Explora los beneficios disponibles." : "Mira los premios disponibles con tus puntos."}</p><button type="button" className="text-button" onClick={onAllies}>Ver premios <i className="bi bi-arrow-right" aria-hidden="true" /></button></div>
    </section>
    {classification.fuente === "pendiente_clasificacion" || classification.fuente === "estimado" || classification.descripcion?.toLocaleLowerCase("es").includes("pendiente de clasificación") ? <Insignia type="estimated">Clasificación pendiente</Insignia> : null}
    {result.es_demo ? <Insignia type="demo" /> : null}
    <ExplicacionRiesgo explicacion={result.explicacion} nivel={result.riesgo_nivel} puntaje={result.riesgo_puntaje} duplicate={duplicate} />
    <div className="vision-result__actions"><Boton icon="bi-file-earmark-text" onClick={() => onOpenReport(result.id)}>Ver reporte</Boton><Boton variant="secondary" icon="bi-plus-lg" onClick={onNewReport}>Hacer otro reporte</Boton></div>
  </section>;
}

function ReportDetail({ report, onClose, resolutionMutation, resolutionMessage, onResolutionFile }) {
  const resolutionId = useId();
  const beforeUrl = report.foto_antes;
  const afterUrl = report.foto_despues;
  return <BottomSheet open title={`${categoryLabel(report.categoria)} · #${report.id}`} onClose={onClose}>
    <div className="vision-detail">
      <div className="vision-detail__status"><span className={`vision-status vision-status--${report.estado}`}>{STATUS_LABELS[report.estado] || report.estado}</span><span className={`vision-urgency vision-urgency--${report.urgencia}`}>Urgencia {URGENCY_LABELS[report.urgencia] || report.urgencia}</span>{report.es_demo ? <Insignia type="demo" /> : null}</div>
      <p className="vision-detail__description">{report.descripcion || "Este reporte no tiene descripción adicional."}</p>
      <p className="vision-detail__place"><i className="bi bi-geo-alt" aria-hidden="true" /> {report.barrio || "Cartago"} · {Number(report.lat).toFixed(5)}, {Number(report.lon).toFixed(5)}</p>
      <p className="vision-detail__date">Reportado {dateLabel(report.creado_en)}{report.resuelto_en ? ` · Resuelto ${dateLabel(report.resuelto_en)}` : ""}</p>
      {report.estado === "resuelto" ? <AntesDespues antes={beforeUrl ? visionAssetUrl(beforeUrl) : ""} despues={afterUrl ? visionAssetUrl(afterUrl) : ""} etiqueta={`Comparar evidencia del reporte ${report.id}`} /> : <div className="vision-evidence"><figure><figcaption>Antes</figcaption><ReportPhoto src={beforeUrl} alt="Foto inicial del reporte" /></figure></div>}
      {report.patrocinador ? <section className="vision-sponsor-stamp"><strong><i className="bi bi-patch-check-fill" aria-hidden="true" /> Reparado con apoyo de {typeof report.patrocinador === "string" ? report.patrocinador : report.patrocinador.nombre}</strong>{report.verificacion?.motivo ? <p>{report.verificacion.motivo} {report.verificacion.generado_por_ia ? <Insignia type="live">Asistido por IA</Insignia> : null}</p> : null}</section> : null}
      <div className="vision-confirmations"><i className="bi bi-people" aria-hidden="true" /><span>{report.confirmaciones || 0} {Number(report.confirmaciones) === 1 ? "persona confirmó" : "personas confirmaron"} este problema</span></div>
      <ExplicacionRiesgo explicacion={report.explicacion} nivel={report.riesgo_nivel} puntaje={report.riesgo_puntaje} />
      {resolutionMessage ? <div className={`vision-verification ${resolutionMessage.accepted ? "is-accepted" : "is-rejected"}`} role="status"><strong><i className={`bi ${resolutionMessage.accepted ? "bi-check-circle" : "bi-exclamation-circle"}`} aria-hidden="true" /> {resolutionMessage.accepted ? "Reparación verificada" : "Aún no se pudo confirmar la reparación"}</strong><span>{resolutionMessage.description || "La evidencia fue revisada por el sistema."}</span>{Number.isFinite(Number(resolutionMessage.confidence)) ? <small>Confianza {Math.round(Number(resolutionMessage.confidence) * 100)}%</small> : null}</div> : null}
      {report.estado !== "resuelto" ? <div className="vision-resolution">
        <div><h3>¿Ya lo repararon?</h3><p>Compararemos una foto nueva con la evidencia inicial.</p></div>
        <label className="vision-file-control" htmlFor={resolutionId}><i className="bi bi-camera" aria-hidden="true" /> Elegir foto después</label>
        <input id={resolutionId} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => { const file = event.target.files?.[0]; if (file) onResolutionFile(file); event.target.value = ""; }} />
        {resolutionMutation.isPending ? <Cargando label="Verificando la reparación" /> : null}
        {resolutionMutation.isError ? <p className="vision-inline-error" role="alert">{friendlyError(resolutionMutation.error)}</p> : null}
      </div> : null}
    </div>
  </BottomSheet>;
}

export default function ReportarPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const { user } = useAuth();
  const fileInputId = useId();
  const [activeView, setActiveView] = useState("new");
  const [step, setStep] = useState(0);
  const [photo, setPhoto] = useState(null);
  const [photoError, setPhotoError] = useState("");
  const [point, setPoint] = useState(null);
  const [locationMessage, setLocationMessage] = useState("");
  const [description, setDescription] = useState("");
  const [createdReport, setCreatedReport] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [resolutionMessage, setResolutionMessage] = useState(null);
  const [filters, setFilters] = useState({ estado: "", categoria: "", barrio: "" });
  const [displayMode, setDisplayMode] = useState("list");

  const photoPreview = useMemo(() => photo ? URL.createObjectURL(photo) : "", [photo]);
  useEffect(() => () => { if (photoPreview) URL.revokeObjectURL(photoPreview); }, [photoPreview]);

  const reportsQuery = useInfiniteQuery({
    queryKey: ["vision-reports", filters],
    initialPageParam: 0,
    queryFn: ({ signal, pageParam }) => getReports({ ...filters, limite: 50, offset: pageParam }, { signal }),
    getNextPageParam: (lastPage) => lastPage.offset + lastPage.limite < lastPage.total ? lastPage.offset + lastPage.limite : undefined,
    enabled: activeView === "city",
  });
  const detailQuery = useQuery({ queryKey: ["vision-report", selectedId], queryFn: ({ signal }) => getReport(selectedId, { signal }), enabled: selectedId != null });
  const createMutation = useMutation({ mutationFn: createReport, onSuccess: (result) => { setCreatedReport(result); setStep(0); queryClient.invalidateQueries({ queryKey: ["vision-reports"] }); queryClient.invalidateQueries({ queryKey: ["impact-profile"] }); showToast(result.duplicado ? "Sumaste tu apoyo a un reporte existente." : "Tu reporte quedó registrado."); }, onError: (error) => showToast(friendlyError(error), "error") });
  const resolutionMutation = useMutation({ mutationFn: ({ id, file }) => submitResolution(id, file), onSuccess: (result) => { const detail = result.verificacion || {}; setResolutionMessage({ accepted: result.resolucion_verificada, description: detail.descripcion, confidence: detail.confianza }); queryClient.invalidateQueries({ queryKey: ["vision-report", selectedId] }); queryClient.invalidateQueries({ queryKey: ["vision-reports"] }); showToast(result.resolucion_verificada ? "La reparación quedó verificada." : "Guardamos la evidencia para revisión."); }, onError: (error) => showToast(friendlyError(error), "error") });

  function choosePhoto(file) {
    if (!file) return;
    if (!file.type.startsWith("image/") || !["image/jpeg", "image/png", "image/webp"].includes(file.type)) { setPhoto(null); setPhotoError("Usa una foto JPG, PNG o WEBP."); return; }
    if (file.size > MAX_PHOTO_BYTES) { setPhoto(null); setPhotoError("La foto supera el límite de 8 MB. Elige una imagen más liviana."); return; }
    setPhoto(file); setPhotoError(""); setCreatedReport(null);
  }

  function useMyLocation() {
    setLocationMessage("");
    if (!navigator.geolocation) { setLocationMessage("Este navegador no permite consultar tu ubicación. Toca el mapa para elegirla."); return; }
    navigator.geolocation.getCurrentPosition(({ coords }) => { setPoint({ lat: coords.latitude, lon: coords.longitude }); setLocationMessage("Ubicación encontrada. Puedes mover el marcador para ajustarla."); }, (error) => setLocationMessage(error.code === error.PERMISSION_DENIED ? "No tenemos permiso para usar tu ubicación. Toca el mapa y fija el punto manualmente." : "No pudimos obtener tu ubicación. Toca el mapa para elegirla."), { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 });
  }

  function openReport(id) {
    setSelectedId(id); setResolutionMessage(null); setActiveView("city");
  }

  function sendReport() {
    if (!photo || !point) return;
    createMutation.mutate({ archivo: photo, lat: point.lat, lon: point.lon, descripcion: description });
  }

  const reportPages = reportsQuery.data?.pages || [];
  const reports = reportPages.flatMap((page) => page.resultados || []);
  const selectedReport = detailQuery.data;

  return <main className="vision-page">
    <header className="vision-heading"><div><span className="vision-heading__icon"><i className="bi bi-camera" aria-hidden="true" /></span><div><h1>Reportes de la ciudad</h1><p>Una foto puede ayudar a que Cartago mejore.</p></div></div>
      <div className="vision-tabs" role="tablist" aria-label="Sección de reportes"><button type="button" role="tab" aria-selected={activeView === "new"} className={activeView === "new" ? "is-active" : ""} onClick={() => setActiveView("new")}><i className="bi bi-plus-circle" aria-hidden="true" /> Reportar</button><button type="button" role="tab" aria-selected={activeView === "city"} className={activeView === "city" ? "is-active" : ""} onClick={() => setActiveView("city")}><i className="bi bi-map" aria-hidden="true" /> Ver reportes</button></div>
    </header>

    {activeView === "new" ? <section className="vision-compose" aria-labelledby="vision-compose-title">
      <div className="vision-compose__intro"><h2 id="vision-compose-title">Reporta un problema en tres pasos</h2><span>Foto · Ubicación · Enviar</span></div>
      <ol className="vision-progress" aria-label={`Paso ${step + 1} de 3`}>
        {["Foto", "Ubicación", "Enviar"].map((label, index) => <li key={label} className={`${index === step ? "is-current" : ""} ${index < step ? "is-done" : ""}`}><span>{index < step ? <i className="bi bi-check2" aria-hidden="true" /> : index + 1}</span><strong>{label}</strong></li>)}
      </ol>
      {createdReport ? <ResultSummary result={createdReport} onOpenReport={openReport} onAllies={() => navigate("/aliados")} onNewReport={() => { setCreatedReport(null); setPhoto(null); setPoint(null); setDescription(""); setStep(0); }} /> : <>
        {step === 0 ? <div className="vision-step">
          <div className="vision-step__copy"><h3>¿Qué problema encontraste?</h3><p>Toma una foto clara del bache, alumbrado, basura o árbol que necesita atención.</p></div>
          {photoPreview ? <div className="vision-photo-preview"><img src={photoPreview} alt="Vista previa de la foto seleccionada" /><div><strong>{photo.name}</strong><span>{(photo.size / 1024 / 1024).toFixed(1)} MB · lista para enviar</span></div><button className="icon-button" type="button" aria-label="Quitar foto" onClick={() => { setPhoto(null); setPhotoError(""); }}><i className="bi bi-trash" aria-hidden="true" /></button></div> : <div className="vision-photo-prompt"><i className="bi bi-camera" aria-hidden="true" /><strong>Agrega una foto del problema</strong><span>JPG, PNG o WEBP · máximo 8 MB</span></div>}
          <div className="vision-photo-actions"><label className="button button--primary" htmlFor={fileInputId}><i className="bi bi-camera" aria-hidden="true" /> Tomar foto</label><label className="button button--secondary" htmlFor={`${fileInputId}-gallery`}><i className="bi bi-images" aria-hidden="true" /> Elegir de galería</label></div>
          <input id={fileInputId} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={(event) => { choosePhoto(event.target.files?.[0]); event.target.value = ""; }} />
          <input id={`${fileInputId}-gallery`} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => { choosePhoto(event.target.files?.[0]); event.target.value = ""; }} />
          {photoError ? <p className="vision-inline-error" role="alert">{photoError}</p> : null}
          <div className="vision-step__actions"><Boton onClick={() => setStep(1)} disabled={!photo}>Continuar a ubicación</Boton></div>
        </div> : null}
        {step === 1 ? <div className="vision-step">
          <div className="vision-step__copy"><h3>¿Dónde está el problema?</h3><p>Elige tu ubicación o toca el mapa para colocar el marcador.</p></div>
          <VisionLocationPicker point={point} onChange={(next) => { setPoint(next); setLocationMessage(""); }} />
          <div className="vision-location-actions"><Boton variant="secondary" icon="bi-crosshair" onClick={useMyLocation}>Usar mi ubicación</Boton>{point ? <span><i className="bi bi-geo-alt-fill" aria-hidden="true" /> {point.lat.toFixed(5)}, {point.lon.toFixed(5)}</span> : null}</div>
          {locationMessage ? <p className="vision-location-note" role="status">{locationMessage}</p> : null}
          <div className="vision-step__actions"><Boton variant="secondary" onClick={() => setStep(0)}>Volver</Boton><Boton onClick={() => setStep(2)} disabled={!point}>Continuar</Boton></div>
        </div> : null}
        {step === 2 ? <div className="vision-step">
          <div className="vision-step__copy"><h3>Un último detalle</h3><p>La descripción es opcional. Revisaremos la foto y la ubicación antes de guardar el reporte.</p></div>
          <div className="vision-review"><img src={photoPreview} alt="Foto para enviar" /><span><strong>Ubicación seleccionada</strong><small>{point?.lat.toFixed(5)}, {point?.lon.toFixed(5)}</small></span><button className="text-button" type="button" onClick={() => setStep(1)}>Cambiar</button></div>
          <label className="vision-field" htmlFor={`${fileInputId}-description`}>Descripción (opcional)<textarea id={`${fileInputId}-description`} rows="3" maxLength="500" placeholder="Por ejemplo: está frente al parque del barrio…" value={description} onChange={(event) => setDescription(event.target.value)} /></label>
          {createMutation.isError ? <div className="vision-inline-error" role="alert">{friendlyError(createMutation.error)}{createMutation.error?.status === 409 ? <button type="button" className="text-button" onClick={() => setStep(0)}>Elegir otra foto</button> : null}</div> : null}
          <div className="vision-step__actions"><Boton variant="secondary" onClick={() => setStep(1)}>Volver</Boton><Boton icon="bi-send" loading={createMutation.isPending} disabled={!photo || !point || !user} onClick={sendReport}>Enviar reporte</Boton></div>
        </div> : null}
      </>}
    </section> : <section className="vision-city" aria-label="Reportes de la ciudad">
      <div className="vision-city__toolbar"><div><h2>Reportes de la ciudad</h2><span>{reportPages.length ? `${reportPages[0].total} reportes` : "Consulta los problemas registrados"}</span></div><div className="vision-view-toggle" role="group" aria-label="Vista de reportes"><button type="button" aria-pressed={displayMode === "list"} className={displayMode === "list" ? "is-selected" : ""} onClick={() => setDisplayMode("list")}><i className="bi bi-list-ul" aria-hidden="true" /> Lista</button><button type="button" aria-pressed={displayMode === "map"} className={displayMode === "map" ? "is-selected" : ""} onClick={() => setDisplayMode("map")}><i className="bi bi-map" aria-hidden="true" /> Mapa</button></div></div>
      <div className="vision-filters"><label>Estado<select value={filters.estado} onChange={(event) => setFilters((old) => ({ ...old, estado: event.target.value }))}><option value="">Todos</option><option value="pendiente">Pendiente</option><option value="en_proceso">En proceso</option><option value="resuelto">Resuelto</option></select></label><label>Problema<select value={filters.categoria} onChange={(event) => setFilters((old) => ({ ...old, categoria: event.target.value }))}><option value="">Todas las categorías</option>{CATEGORIES.map((category) => <option key={category} value={category}>{categoryLabel(category)}</option>)}</select></label><label>Barrio<input value={filters.barrio} onChange={(event) => setFilters((old) => ({ ...old, barrio: event.target.value }))} placeholder="Buscar barrio" /></label></div>
      {reportsQuery.isLoading ? <div className="vision-list-loading"><Cargando label="Cargando reportes de Cartago" /><div className="vision-list-skeleton" /><div className="vision-list-skeleton" /></div> : null}
      {reportsQuery.isError ? <EstadoError message={friendlyError(reportsQuery.error)} onRetry={() => reportsQuery.refetch()} /> : null}
      {reportsQuery.data && reports.length === 0 ? <EstadoVacio icon="bi-camera" title="Aún no hay reportes con estos filtros">Prueba otra categoría o barrio. También puedes quitar los filtros para ver todos los reportes de Cartago.</EstadoVacio> : null}
      {reportsQuery.data && reports.length > 0 && displayMode === "list" ? <div className="vision-report-list">{reports.map((report) => <ReportCard key={report.id} report={report} onSelect={openReport} />)}</div> : null}
      {reportsQuery.data && reports.length > 0 && displayMode === "map" ? <VisionReportsMap reports={reports.map((report) => ({ ...report, categoryLabel: categoryLabel(report.categoria) }))} onSelect={openReport} /> : null}
      {reportsQuery.hasNextPage ? <div className="vision-load-more"><Boton variant="secondary" icon="bi-arrow-down-circle" loading={reportsQuery.isFetchingNextPage} onClick={() => reportsQuery.fetchNextPage()}>Cargar más reportes</Boton><span>Mostrando {reports.length} de {reportPages[0]?.total ?? reports.length}</span></div> : null}
      {reportsQuery.isFetchNextPageError ? <EstadoError message={friendlyError(reportsQuery.error)} onRetry={() => reportsQuery.fetchNextPage()} /> : null}
    </section>}

    {selectedId != null ? selectedReport ? <ReportDetail report={selectedReport} onClose={() => { setSelectedId(null); setResolutionMessage(null); }} resolutionMutation={resolutionMutation} resolutionMessage={resolutionMessage} onResolutionFile={(file) => { if (file.size > MAX_PHOTO_BYTES) { showToast("La foto supera el límite de 8 MB.", "error"); return; } if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) { showToast("Usa una foto JPG, PNG o WEBP.", "error"); return; } resolutionMutation.mutate({ id: selectedId, file }); }} /> : <BottomSheet open title="Reporte" onClose={() => setSelectedId(null)}>{detailQuery.isLoading ? <Cargando label="Cargando detalle del reporte" /> : <EstadoError message={friendlyError(detailQuery.error)} onRetry={() => detailQuery.refetch()} />}</BottomSheet> : null}
  </main>;
}
