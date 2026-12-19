import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getProposedActions, getRecentReports, reviewAction, setReportStatus } from "../api/admin";
import { clearLuminaireSimulation, simulateLuminaire } from "../api/move";
import { Cargando, EstadoError, EstadoVacio } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { useToast } from "../components/useToast";

const STATUS_LABELS = { pendiente: "Pendiente", en_proceso: "En proceso", resuelto: "Resuelto" };

export default function AdminPage() {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const actions = useQuery({ queryKey: ["admin", "actions"], queryFn: ({ signal }) => getProposedActions({ signal }), retry: 1 });
  const reports = useQuery({ queryKey: ["admin", "reports"], queryFn: ({ signal }) => getRecentReports({ signal }), retry: 1 });
  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ["admin", "actions"] }),
    queryClient.invalidateQueries({ queryKey: ["admin", "reports"] }),
  ]);
  const actionMutation = useMutation({ mutationFn: ({ id, estado }) => reviewAction(id, estado), onSuccess: (_, vars) => { showToast(vars.estado === "aprobada" ? "Acción aprobada." : "Acción descartada."); refresh(); } });
  const statusMutation = useMutation({ mutationFn: ({ id, estado }) => setReportStatus(id, estado), onSuccess: () => { showToast("Estado del reporte actualizado."); refresh(); } });
  const simulateMutation = useMutation({ mutationFn: () => simulateLuminaire(), onSuccess: (data) => showToast(data.cambio ? `Simulación lista: ${data.calle_evitada || "la ruta se actualizó"}.` : "La simulación no encontró una ruta distinta.") });
  const clearMutation = useMutation({ mutationFn: () => clearLuminaireSimulation(), onSuccess: () => showToast("Simulación eliminada.") });

  return <div className="admin-page">
    <header className="admin-heading"><span><i className="bi bi-shield-lock" aria-hidden="true" /> Administración</span><h1>Revisión de la ciudad</h1><p>Aprueba borradores y mantén al día los reportes de Cartago.</p></header>
    <section className="admin-section" aria-labelledby="admin-actions-title">
      <div className="admin-section__heading"><div><h2 id="admin-actions-title">Acciones propuestas</h2><p>Los borradores esperan revisión antes de usarse.</p></div><span>{actions.data?.resultados?.length ?? "—"}</span></div>
      {actions.isLoading ? <Cargando label="Cargando acciones propuestas" /> : actions.isError ? <EstadoError message={actions.error.message} onRetry={() => actions.refetch()} /> : actions.data?.resultados?.length ? <div className="admin-list">{actions.data.resultados.map((action) => <article className="admin-action" key={action.id}><div className="admin-action__meta"><Insignia type={action.nivel === "critico" ? "danger" : action.nivel === "alto" ? "warning" : "live"}>{action.nivel}</Insignia>{action.es_demo ? <Insignia type="demo">Demostración</Insignia> : null}<span>Reporte #{action.reporte_id}</span></div><p>{action.texto}</p><div className="admin-action__buttons"><button type="button" onClick={() => actionMutation.mutate({ id: action.id, estado: "aprobada" })} disabled={actionMutation.isPending}>Aprobar</button><button type="button" className="admin-secondary" onClick={() => actionMutation.mutate({ id: action.id, estado: "descartada" })} disabled={actionMutation.isPending}>Descartar</button></div></article>)}</div> : <EstadoVacio title="No hay acciones pendientes">Las propuestas nuevas aparecerán aquí.</EstadoVacio>}
      {actionMutation.error ? <p className="admin-error" role="alert">{actionMutation.error.message}</p> : null}
    </section>
    <section className="admin-section" aria-labelledby="admin-reports-title">
      <div className="admin-section__heading"><div><h2 id="admin-reports-title">Reportes recientes</h2><p>Cambia el estado cuando avance la atención.</p></div></div>
      {reports.isLoading ? <Cargando label="Cargando reportes recientes" /> : reports.isError ? <EstadoError message={reports.error.message} onRetry={() => reports.refetch()} /> : reports.data?.resultados?.length ? <div className="admin-reports">{reports.data.resultados.map((report) => <article className="admin-report-row" key={report.id}><div><strong>{report.categoria}</strong><span>#{report.id} · Riesgo {report.riesgo_nivel || "sin calcular"}</span>{report.es_demo ? <Insignia type="demo">Demostración</Insignia> : null}</div><label><span className="sr-only">Estado del reporte {report.id}</span><select value={report.estado} onChange={(event) => statusMutation.mutate({ id: report.id, estado: event.target.value })} disabled={statusMutation.isPending}>{Object.entries(STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label></article>)}</div> : <EstadoVacio title="Aún no hay reportes">Los reportes recientes aparecerán aquí.</EstadoVacio>}
      {statusMutation.error ? <p className="admin-error" role="alert">{statusMutation.error.message}</p> : null}
    </section>
    <section className="admin-section admin-demo" aria-labelledby="admin-demo-title"><div><h2 id="admin-demo-title">Herramientas de demostración</h2><p>Prueba el cambio de ruta por una luminaria dañada.</p></div><Insignia type="demo">Demostración</Insignia><div className="admin-action__buttons"><button type="button" onClick={() => simulateMutation.mutate()} disabled={simulateMutation.isPending}>{simulateMutation.isPending ? "Simulando…" : "Simular luminaria dañada"}</button><button type="button" className="admin-secondary" onClick={() => clearMutation.mutate()} disabled={clearMutation.isPending}>{clearMutation.isPending ? "Limpiando…" : "Limpiar simulación"}</button></div>{simulateMutation.error || clearMutation.error ? <p className="admin-error" role="alert">{(simulateMutation.error || clearMutation.error).message}</p> : null}</section>
  </div>;
}
