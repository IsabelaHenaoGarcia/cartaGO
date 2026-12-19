export function Boton({ children, icon, variant = "primary", className = "", loading = false, type = "button", ...props }) {
  return (
    <button type={type} className={`button button--${variant} ${className}`.trim()} {...props} aria-busy={loading || undefined}>
      {loading ? <span className="button__loading" aria-hidden="true" /> : null}
      {icon && !loading ? <i className={`bi ${icon}`} aria-hidden="true" /> : null}
      <span>{children}</span>
    </button>
  );
}
