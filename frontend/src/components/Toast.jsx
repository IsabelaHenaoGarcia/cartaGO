import { useCallback, useEffect, useMemo, useState } from "react";
import { ToastContext } from "./ToastContext";

export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null);
  const showToast = useCallback((message, type = "success") => {
    setToast({ id: Date.now(), message, type });
  }, []);

  useEffect(() => {
    if (!toast) return undefined;
    const timeout = window.setTimeout(() => setToast(null), 3600);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  const value = useMemo(() => ({ showToast }), [showToast]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      {toast ? (
        <div className={`toast toast--${toast.type}`} role={toast.type === "error" ? "alert" : "status"}>
          <i className={`bi ${toast.type === "error" ? "bi-exclamation-circle" : "bi-check-circle"}`} aria-hidden="true" />
          <span>{toast.message}</span>
          <button className="icon-button" type="button" onClick={() => setToast(null)} aria-label="Cerrar aviso">
            <i className="bi bi-x" aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </ToastContext.Provider>
  );
}
