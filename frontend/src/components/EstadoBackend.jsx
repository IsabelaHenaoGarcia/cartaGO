import { useQuery } from "@tanstack/react-query";
import { getHealth } from "../api/health";
import { Boton } from "./Boton";
import { Skeleton } from "./Estados";

export function EstadoBackend({ compact = false }) {
  const query = useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => getHealth({ signal }),
    staleTime: 30_000,
    refetchInterval: 60_000,
    retry: 1,
  });

  if (query.isLoading) {
    return <div className="backend-status backend-status--loading"><Skeleton className="skeleton--dot" label="Comprobando el backend" /><span>Comprobando conexión</span></div>;
  }

  if (query.isError || (query.data?.estado && query.data.estado !== "ok")) {
    return (
      <div className="backend-status backend-status--error" role="status" aria-live="polite">
        <span className="backend-status__label"><i className="bi bi-exclamation-circle" aria-hidden="true" /> Sin conexión</span>
        {!compact ? <span className="backend-status__help">Inicia el backend en <code>localhost:8000</code> y vuelve a intentar.</span> : null}
        <Boton variant="quiet" icon="bi-arrow-clockwise" onClick={() => query.refetch()}>
          Reintentar
        </Boton>
      </div>
    );
  }

  if (!query.data?.estado) {
    return (
      <div className="backend-status" role="status" aria-live="polite">
        <span className="backend-status__label"><i className="bi bi-question-circle" aria-hidden="true" /> Estado no disponible</span>
        <Boton variant="quiet" icon="bi-arrow-clockwise" onClick={() => query.refetch()}>Reintentar</Boton>
      </div>
    );
  }

  return (
    <div className="backend-status backend-status--ok" role="status" aria-live="polite">
      <span className="backend-status__label"><i className="bi bi-check-circle" aria-hidden="true" /> Backend conectado</span>
      {!compact && query.data?.gemini?.configurada === false ? <span className="backend-status__help">Las respuestas automáticas no están configuradas.</span> : null}
    </div>
  );
}
