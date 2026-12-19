import { Boton } from "./Boton";

export function Skeleton({ className = "", label = "Cargando información" }) {
  return <span className={`skeleton ${className}`.trim()} role="status" aria-label={label} />;
}

export function Cargando({ label = "Cargando" }) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <Skeleton className="skeleton--dot" label={label} />
      <span>{label}</span>
    </div>
  );
}

export function EstadoVacio({ icon = "bi-sun", title, children, action }) {
  return (
    <section className="empty-state" aria-labelledby="empty-state-title">
      <span className="empty-state__mark"><i className={`bi ${icon}`} aria-hidden="true" /></span>
      <h2 id="empty-state-title">{title}</h2>
      <p>{children}</p>
      {action ? <Boton onClick={action.onClick} icon={action.icon}>{action.label}</Boton> : null}
    </section>
  );
}

export function EstadoError({ title = "No pudimos cargar esta información", message, onRetry }) {
  return (
    <section className="error-state" role="alert">
      <i className="bi bi-cloud-slash" aria-hidden="true" />
      <div>
        <h2>{title}</h2>
        <p>{message}</p>
        {onRetry ? <Boton variant="secondary" icon="bi-arrow-clockwise" onClick={onRetry}>Reintentar</Boton> : null}
      </div>
    </section>
  );
}
