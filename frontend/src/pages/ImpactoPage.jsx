import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from "recharts";
import { getAnalyticsHeatmap, getAnalyticsKpis, getAnalyticsSeries, getResolvedComparisons, generateAnalyticsReport, exportAnalyticsCsv } from "../api/analytics";
import { EstadoError, EstadoVacio, Cargando } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { visionAssetUrl } from "../api/vision";
import { useToast } from "../components/useToast";
import { CartagoAnalyticsMap } from "../components/analytics/CartagoAnalyticsMap";
import { AntesDespues } from "../components/AntesDespues";

const CATEGORIES = [
  { value: "bache", label: "Bache" },
  { value: "alumbrado", label: "Alumbrado" },
  { value: "basura", label: "Basura" },
  { value: "arbolado", label: "Arbolado" },
  { value: "otro", label: "Otro" },
];
const CHART_COLORS = ["#17665f", "#df9b39", "#b1493d", "#698c55", "#6b7e89", "#9672a7"];
const EMPTY_FILTERS = { desde: "", hasta: "", barrio: "", categoria: "" };

function FilterForm({ draft, setDraft, neighborhoods, onApply, onClear, hasDateError, hasAppliedFilters }) {
  return <form className="analytics-filters" onSubmit={onApply} aria-label="Filtros del tablero">
    <div className="analytics-filters__title"><div><h2>Filtrar datos</h2><p>Elige un periodo, barrio o tipo de reporte.</p></div><i className="bi bi-sliders" aria-hidden="true" /></div>
    <div className="analytics-filters__fields">
      <label>Desde<input type="date" value={draft.desde} max={draft.hasta || undefined} onChange={(event) => setDraft((current) => ({ ...current, desde: event.target.value }))} /></label>
      <label>Hasta<input type="date" value={draft.hasta} min={draft.desde || undefined} onChange={(event) => setDraft((current) => ({ ...current, hasta: event.target.value }))} /></label>
      <label>Barrio<input type="search" list="analytics-neighborhood-options" placeholder="Todos los barrios" value={draft.barrio} onChange={(event) => setDraft((current) => ({ ...current, barrio: event.target.value }))} /><datalist id="analytics-neighborhood-options">{neighborhoods.map((item) => <option key={item.barrio} value={item.barrio} />)}</datalist></label>
      <label>Categoría<select value={draft.categoria} onChange={(event) => setDraft((current) => ({ ...current, categoria: event.target.value }))}><option value="">Todas</option>{CATEGORIES.map((category) => <option key={category.value} value={category.value}>{category.label}</option>)}</select></label>
    </div>
    {hasDateError ? <p className="analytics-filter-error" role="alert">La fecha inicial debe ser anterior o igual a la fecha final.</p> : null}
    <div className="analytics-filters__actions"><button type="submit" className="analytics-button"><i className="bi bi-check2" aria-hidden="true" />Aplicar filtros</button><button type="button" className="analytics-button analytics-button--quiet" onClick={onClear}>Limpiar</button><span>{hasAppliedFilters ? "Filtros aplicados" : "Mostrando todo el periodo"}</span></div>
  </form>;
}

function MetricCard({ icon, label, value, note, tooltip, badge }) {
  return <article className="analytics-metric">
    <span className="analytics-metric__icon"><i className={`bi ${icon}`} aria-hidden="true" /></span>
    <div className="analytics-metric__copy"><span>{label}</span><strong>{value}</strong><small>{note}</small></div>
    {badge ? <Insignia type={badge.type}>{badge.label}</Insignia> : null}
    {tooltip ? <details className="analytics-method"><summary aria-label={`Metodología: ${label}`}><i className="bi bi-info-circle" aria-hidden="true" /></summary><p>{tooltip}</p></details> : null}
  </article>;
}

function DataPanel({ title, description, loading, error, empty, onRetry, children, className = "" }) {
  return <section className={`analytics-panel ${className}`}>
    <div className="analytics-panel__heading"><div><h2>{title}</h2><p>{description}</p></div></div>
    {loading ? <div className="analytics-chart-state"><Cargando label="Cargando datos…" /></div> : error ? <div className="analytics-chart-state"><EstadoError message="No pudimos cargar este bloque. Los demás datos siguen disponibles." onRetry={onRetry} /></div> : empty ? <div className="analytics-chart-state"><EstadoVacio icon="bi-bar-chart" title="Aún no hay datos para mostrar">Prueba con otros filtros o vuelve cuando haya nuevos registros.</EstadoVacio></div> : children}
  </section>;
}

function ReportChart({ data, loading, error, refetch }) {
  const rows = useMemo(() => Object.entries(data?.distribucion_categoria || {}).map(([name, value]) => ({ name: CATEGORIES.find((item) => item.value === name)?.label || name, value })), [data]);
  return <DataPanel title="Reportes por categoría" description="Casos incluidos en los filtros actuales." loading={loading} error={error} empty={!rows.length} onRetry={refetch}>
    <div className="analytics-chart analytics-chart--pie"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={rows} dataKey="value" nameKey="name" innerRadius="54%" outerRadius="78%" paddingAngle={3}>{rows.map((entry, index) => <Cell key={entry.name} fill={CHART_COLORS[index % CHART_COLORS.length]} />)}</Pie><Tooltip formatter={(value) => [value, "Reportes"]} /><Legend verticalAlign="bottom" height={36} /></PieChart></ResponsiveContainer></div>
  </DataPanel>;
}

function MonthlyChart({ data, loading, error, refetch }) {
  const rows = data?.evolucion_mensual || [];
  return <DataPanel title="Evolución mensual" description="Agrupado por mes de creación; “con resolución” indica reportes que ya tienen fecha de cierre." loading={loading} error={error} empty={!rows.length} onRetry={refetch}>
    <div className="analytics-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows} margin={{ top: 12, right: 12, bottom: 4, left: -14 }}><CartesianGrid stroke="#e7eeeb" vertical={false} /><XAxis dataKey="mes" tick={{ fill: "#6d7c78", fontSize: 11 }} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={{ fill: "#6d7c78", fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip /><Legend /><Bar dataKey="nuevos" name="Creados" fill="#17665f" radius={[5, 5, 0, 0]} /><Bar dataKey="resueltos" name="Con fecha de resolución" fill="#df9b39" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div>
  </DataPanel>;
}

function NeighborhoodChart({ data, loading, error, refetch, metric = "reports" }) {
  const rows = [...(data?.barrios || [])].sort((a, b) => metric === "reports" ? b.reportes - a.reportes : b.estres_termico - a.estres_termico).slice(0, 10);
  const isStress = metric === "stress";
  return <DataPanel title={isStress ? "Referencia de estrés térmico" : "Reportes por barrio"} description={isStress ? data?.metodologia_estres || "Referencia del índice de comodidad actual." : "Barrios con reportes dentro del periodo seleccionado."} loading={loading} error={error} empty={!rows.length} onRetry={refetch}>
    <div className="analytics-chart analytics-chart--neighborhood"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows} layout="vertical" margin={{ top: 6, right: 20, bottom: 0, left: 20 }}><CartesianGrid stroke="#e7eeeb" horizontal={false} /><XAxis type="number" domain={[0, "dataMax"]} tick={{ fill: "#6d7c78", fontSize: 10 }} tickLine={false} axisLine={false} /><YAxis type="category" dataKey="barrio" width={110} tick={{ fill: "#52645f", fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip formatter={(value) => [isStress ? `${value}/100` : value, isStress ? "Índice de estrés" : "Reportes"]} /><Bar dataKey={isStress ? "estres_termico" : "reportes"} name={isStress ? "Referencia" : "Reportes"} fill={isStress ? "#c36b42" : "#17665f"} radius={[0, 5, 5, 0]} /></BarChart></ResponsiveContainer></div>
  </DataPanel>;
}

function PhotoComparison({ report }) {
  const before = report.foto_antes ? visionAssetUrl(report.foto_antes) : "";
  const after = report.foto_despues ? visionAssetUrl(report.foto_despues) : "";
  return <article className="analytics-comparison">
    <div className="analytics-comparison__header"><div><h3>{report.categoria} <span>#{report.id}</span></h3><p>{report.barrio || "Barrio no informado"}</p></div>{report.es_demo ? <Insignia type="demo" /> : null}</div>
    <AntesDespues antes={before} despues={after} etiqueta={`Comparar fotos del reporte ${report.id}`} />
    <div className="analytics-comparison__verification"><i className="bi bi-clipboard-check" aria-hidden="true" /><span><strong>Verificación {report.verificacion?.verificado === true ? "aceptada" : report.verificacion?.verificado === false ? "no confirmada" : "pendiente"}</strong>{report.verificacion?.motivo || "No hay verificación de Gemini registrada."}{report.verificacion?.generado_por_ia ? <Insignia type="live">Asistido por IA</Insignia> : null}</span></div>
    {report.patrocinador ? <p className="analytics-comparison__sponsor"><i className="bi bi-patch-check-fill" aria-hidden="true" /> Reparado con apoyo de {report.patrocinador.nombre}</p> : null}
    {report.creado_en ? <small className="analytics-comparison__date">Creado {new Intl.DateTimeFormat("es-CO", { dateStyle: "medium" }).format(new Date(report.creado_en))}{report.resuelto_en ? ` · Resuelto ${new Intl.DateTimeFormat("es-CO", { dateStyle: "medium" }).format(new Date(report.resuelto_en))}` : ""}</small> : null}
  </article>;
}

function markdownFromReport(report, filters) {
  const list = (items) => items?.length ? items.map((item) => `- ${item}`).join("\n") : "- Sin información devuelta";
  return [
    "# Informe de gestión · SOMBRA AI",
    "",
    `Fuente: ${report.fuente === "gemini" ? "Gemini" : "plantilla del backend"}${report.es_demo ? " · Dato de demostración" : ""}`,
    `Filtros: ${Object.entries(filters).filter(([, value]) => value).map(([key, value]) => `${key}=${value}`).join(", ") || "sin filtros"}`,
    "",
    "## Resumen ejecutivo",
    report.resumen_ejecutivo || "Sin resumen disponible.",
    "",
    "## Hallazgos", list(report.hallazgos),
    "",
    "## Barrios críticos", list(report.barrios_criticos),
    "",
    "## Recomendaciones", list(report.recomendaciones),
    "",
    "## Riesgos", list(report.riesgos),
    "",
  ].join("\n");
}

function downloadText(content, name, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function reportError(error) {
  if (error?.status === 422) return "Revisa las fechas y los filtros antes de generar el informe.";
  return error?.message || "No pudimos generar el informe. Inténtalo de nuevo.";
}

export default function ImpactoPage() {
  const { showToast } = useToast();
  const [draft, setDraft] = useState(EMPTY_FILTERS);
  const [applied, setApplied] = useState(EMPTY_FILTERS);
  const [layer, setLayer] = useState("reports");
  const [downloadPending, setDownloadPending] = useState("");
  const [visibleComparisons, setVisibleComparisons] = useState(6);
  const dateError = Boolean(draft.desde && draft.hasta && draft.desde > draft.hasta);
  const filters = useMemo(() => Object.fromEntries(Object.entries(applied).filter(([, value]) => value)), [applied]);
  const kpis = useQuery({ queryKey: ["analytics", "kpis", filters], queryFn: ({ signal }) => getAnalyticsKpis(filters, { signal }), staleTime: 60_000 });
  const series = useQuery({ queryKey: ["analytics", "series", filters], queryFn: ({ signal }) => getAnalyticsSeries(filters, { signal }), staleTime: 60_000 });
  const heatmap = useQuery({ queryKey: ["analytics", "heatmap", filters], queryFn: ({ signal }) => getAnalyticsHeatmap(filters, { signal }), staleTime: 60_000 });
  const comparisons = useQuery({ queryKey: ["analytics", "before-after", filters], queryFn: ({ signal }) => getResolvedComparisons(filters, { signal }), staleTime: 60_000 });
  const reportMutation = useMutation({ mutationFn: generateAnalyticsReport, onSuccess: () => showToast("El informe está listo."), onError: (error) => showToast(reportError(error), "error") });

  const report = reportMutation.data && JSON.stringify(reportMutation.variables) === JSON.stringify(filters) ? reportMutation.data : null;
  const chartBarrios = series.data?.barrios || [];
  const totalResolved = kpis.data?.estados?.resuelto;
  const reduction = kpis.data?.estimacion_calor_reducido_c;
  const demo = Boolean(kpis.data?.es_demo);

  function applyFilters(event) {
    event.preventDefault();
    if (dateError) return;
    setApplied({ ...draft });
  }

  function clearFilters() {
    setDraft({ ...EMPTY_FILTERS });
    setApplied({ ...EMPTY_FILTERS });
  }

  async function downloadCsv(kind) {
    setDownloadPending(kind);
    try {
      const csv = await exportAnalyticsCsv(kind, filters);
      downloadText(csv.startsWith("\uFEFF") ? csv : `\uFEFF${csv}`, kind === "reportes" ? "reportes-sombra-ai.csv" : "indicadores-sombra-ai.csv", "text/csv;charset=utf-8");
      showToast("La descarga está lista.");
    } catch (error) {
      showToast(error?.message || "No pudimos descargar el archivo.", "error");
    } finally { setDownloadPending(""); }
  }

  return <main className="analytics-page">
    <header className="analytics-heading"><div className="analytics-heading__mark"><i className="bi bi-graph-up-arrow" aria-hidden="true" /></div><div><p>Transparencia urbana · Cartago</p><h1>El impacto, a la vista</h1><span>Reportes ciudadanos, mejoras y bienestar en la ciudad.</span></div>{demo ? <Insignia type="demo" /> : null}</header>

    <FilterForm draft={draft} setDraft={setDraft} neighborhoods={chartBarrios} onApply={applyFilters} onClear={clearFilters} hasDateError={dateError} hasAppliedFilters={Object.values(applied).some(Boolean)} />
    {kpis.isError ? <div className="analytics-global-error"><EstadoError message="No pudimos cargar los indicadores. Intenta nuevamente." onRetry={() => kpis.refetch()} /></div> : null}
    {kpis.isLoading ? <div className="analytics-metrics analytics-metrics--loading">{Array.from({ length: 6 }, (_, index) => <div className="analytics-metric-skeleton" key={index} />)}</div> : kpis.data ? <>
      <section className="analytics-metrics" aria-label="Indicadores de la ciudad">
        <MetricCard icon="bi-camera" label="Reportes recibidos" value={kpis.data.total_reportes ?? "—"} note="Con los filtros aplicados" />
        <MetricCard icon="bi-check2-circle" label="Reportes resueltos" value={`${totalResolved?.porcentaje ?? 0}%`} note={`${totalResolved?.cantidad ?? 0} reportes`} />
        <MetricCard icon="bi-clock-history" label="Tiempo promedio de solución" value={Number.isFinite(kpis.data.tiempo_promedio_resolucion_horas) ? `${kpis.data.tiempo_promedio_resolucion_horas} h` : "Sin datos"} note="Entre creación y resolución" />
        <MetricCard icon="bi-tree" label="Árboles patrocinados" value={kpis.data.arboles_patrocinados_completados ?? "—"} note="Acumulado global" />
        <MetricCard icon="bi-gift" label="Canjes realizados" value={kpis.data.canjes_realizados ?? "—"} note="Acumulado global" />
        <MetricCard icon="bi-thermometer-sun" label="Calor reducido estimado" value={`${reduction?.valor ?? "—"} °C`} note="Referencia, no medición" badge={reduction?.es_estimacion ? { type: "estimated", label: "Estimado" } : null} tooltip={reduction?.metodologia || "El backend no devolvió una metodología."} />
      </section>
      <p className="analytics-scope-note"><i className="bi bi-info-circle" aria-hidden="true" /> Reportes y resolución responden a los filtros. Árboles, canjes y la estimación térmica son acumulados globales según el contrato actual.</p>
    </> : null}

    <section className="analytics-chart-grid" aria-label="Gráficas de actividad">
      <ReportChart data={series.data} loading={series.isLoading} error={series.isError} refetch={series.refetch} />
      <MonthlyChart data={series.data} loading={series.isLoading} error={series.isError} refetch={series.refetch} />
      <NeighborhoodChart data={series.data} loading={series.isLoading} error={series.isError} refetch={series.refetch} />
      <NeighborhoodChart data={series.data} loading={series.isLoading} error={series.isError} refetch={series.refetch} metric="stress" />
    </section>

    <section className="analytics-panel analytics-map-panel"><div className="analytics-panel__heading"><div><h2>Mapa de reportes y calor</h2><p>Los círculos son puntos representativos; las zonas de barrio no son polígonos.</p></div><div className="analytics-layer-switch" role="group" aria-label="Capa del mapa"><button type="button" className={layer === "reports" ? "is-active" : ""} aria-pressed={layer === "reports"} onClick={() => setLayer("reports")}><i className="bi bi-camera" aria-hidden="true" />Reportes</button><button type="button" className={layer === "stress" ? "is-active" : ""} aria-pressed={layer === "stress"} onClick={() => setLayer("stress")}><i className="bi bi-thermometer-half" aria-hidden="true" />Estrés térmico</button></div></div>
      {heatmap.isLoading ? <div className="analytics-map-state"><Cargando label="Cargando mapa…" /></div> : heatmap.isError ? <div className="analytics-map-state"><EstadoError message="No pudimos cargar el mapa." onRetry={() => heatmap.refetch()} /></div> : !heatmap.data?.features?.length ? <div className="analytics-map-state"><EstadoVacio icon="bi-map" title="No hay puntos para mostrar">Prueba con otros filtros o vuelve más tarde.</EstadoVacio></div> : <><CartagoAnalyticsMap features={heatmap.data.features} layer={layer} /><div className="analytics-map-foot"><Insignia type="demo" /><span>{layer === "stress" ? heatmap.data.metodologia : "Puntos representativos por barrio; cada círculo se basa en datos de demostración."}</span></div></>}
    </section>

    <section className="analytics-panel analytics-before-after"><div className="analytics-panel__heading"><div><h2>Cuando un problema se resuelve</h2><p>Compara la evidencia antes y después de los reportes cerrados.</p></div></div>
      {comparisons.isLoading ? <Cargando label="Cargando reportes resueltos…" /> : comparisons.isError ? <EstadoError message="No pudimos cargar las comparaciones." onRetry={() => comparisons.refetch()} /> : !comparisons.data?.resultados?.length ? <EstadoVacio icon="bi-images" title="Aún no hay reportes resueltos">Las comparaciones aparecerán cuando haya cierres con evidencia disponible.</EstadoVacio> : <><div className="analytics-comparison-grid">{comparisons.data.resultados.slice(0, visibleComparisons).map((item) => <PhotoComparison report={item} key={item.id} />)}</div>{comparisons.data.resultados.length > visibleComparisons ? <button type="button" className="analytics-button analytics-button--quiet analytics-show-more" onClick={() => setVisibleComparisons((count) => count + 6)}>Mostrar más comparaciones</button> : null}<p className="analytics-verification-note"><i className="bi bi-info-circle" aria-hidden="true" /> La API entrega el estado de cierre, pero no expone aquí el resultado de verificación de Gemini.</p></>}
    </section>

    <section className="analytics-report-section"><div className="analytics-report-intro"><span className="analytics-report-intro__icon"><i className="bi bi-file-earmark-bar-graph" aria-hidden="true" /></span><div><h2>Informe de gestión</h2><p>Genera un resumen a partir de los datos y filtros actuales.</p></div><button className="analytics-button" type="button" disabled={reportMutation.isPending || kpis.isLoading} onClick={() => reportMutation.mutate(filters)}><i className="bi bi-stars" aria-hidden="true" />{reportMutation.isPending ? "Preparando informe…" : "Generar informe"}</button></div>
      {reportMutation.isError && !report ? <EstadoError title="No se pudo generar el informe" message={reportError(reportMutation.error)} onRetry={() => reportMutation.mutate(filters)} /> : null}
      {report ? <article className="analytics-report"><div className="analytics-report__top"><div><h3>Lectura de los datos</h3><p>{report.fuente === "gemini" ? "Gemini" : "Plantilla del backend"}{report.cache_hit ? " · Resultado en caché" : ""}</p></div><div className="analytics-report__badges">{report.fuente === "gemini" ? <Insignia type="live">Gemini</Insignia> : <Insignia>Plantilla</Insignia>}{report.es_demo ? <Insignia type="demo" /> : null}</div></div><p className="analytics-report__summary">{report.resumen_ejecutivo}</p><div className="analytics-report__sections">{[["Hallazgos", report.hallazgos], ["Barrios críticos", report.barrios_criticos], ["Recomendaciones", report.recomendaciones], ["Riesgos y límites", report.riesgos]].map(([title, items]) => <section key={title}><h4>{title}</h4>{items?.length ? <ul>{items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}</ul> : <p>El backend no devolvió elementos para esta sección.</p>}</section>)}</div><div className="analytics-download-actions"><button className="analytics-button analytics-button--secondary" type="button" onClick={() => downloadText(markdownFromReport(report, filters), "informe-sombra-ai.md", "text/markdown;charset=utf-8")}><i className="bi bi-download" aria-hidden="true" />Descargar informe Markdown</button><button className="analytics-button analytics-button--secondary" type="button" disabled={Boolean(downloadPending)} onClick={() => downloadCsv("reportes")}><i className="bi bi-filetype-csv" aria-hidden="true" />{downloadPending === "reportes" ? "Preparando CSV…" : "Exportar reportes CSV"}</button><button className="analytics-button analytics-button--secondary" type="button" disabled={Boolean(downloadPending)} onClick={() => downloadCsv("kpis")}><i className="bi bi-filetype-csv" aria-hidden="true" />{downloadPending === "kpis" ? "Preparando CSV…" : "Exportar indicadores CSV"}</button></div></article> : null}
    </section>
  </main>;
}
