import { useEffect, useState } from "react";
import { Outlet, Link, useLocation, useNavigate } from "react-router-dom";
import { EstadoBackend } from "./EstadoBackend";
import { NavegacionEscritorio, NavegacionMovil } from "./Navegacion";
import { useAuth } from "../hooks/useAuth";

export function AppShell({ alias }) {
  const { user, signOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [presentacion, setPresentacion] = useState(() => {
    const url = new URLSearchParams(window.location.search);
    if (url.get("presentacion") === "1") return true;
    try { return window.sessionStorage.getItem("sombra.presentacion") === "true"; } catch { return false; }
  });

  useEffect(() => {
    try { window.sessionStorage.setItem("sombra.presentacion", String(presentacion)); } catch { /* Solo dura en la sesión actual si el almacenamiento está disponible. */ }
  }, [presentacion]);

  useEffect(() => {
    function onKeyDown(event) {
      if (event.key?.toLowerCase() !== "p" || event.altKey || event.ctrlKey || event.metaKey) return;
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(target.tagName))) return;
      setPresentacion((value) => !value);
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    function onExpired() {
      navigate("/entrar", { state: { message: "Tu sesión venció. Vuelve a entrar para continuar." } });
    }
    window.addEventListener("sombra:session-expired", onExpired);
    return () => window.removeEventListener("sombra:session-expired", onExpired);
  }, [navigate]);

  function togglePresentation() {
    setPresentacion((value) => {
      const next = !value;
      if (!next) {
        const url = new URL(window.location.href);
        url.searchParams.delete("presentacion");
        window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}${url.hash}`);
      }
      return next;
    });
  }

  const steps = [{ path: "/ciudad", label: "Detectar" }, { path: "/mover", label: "Actuar" }, { path: "/aliados", label: "Recompensar" }, { path: "/impacto", label: "Medir" }];
  const currentPath = location.pathname === "/" ? "/ciudad" : location.pathname;
  return (
    <div className={`app-shell${presentacion ? " app-shell--presentation" : ""}`}>
      <aside className="desktop-rail">
        <Link className="brand-lockup brand-lockup--rail" to="/ciudad" aria-label="SOMBRA AI, ir a Ciudad">
          <span className="brand-lockup__mark"><i className="bi bi-brightness-alt-high" aria-hidden="true" /></span>
          <span>SOMBRA AI</span>
        </Link>
        <NavegacionEscritorio />
        <div className="desktop-rail__bottom">{user ? <><span className="session-identity"><strong>{user.nombre || user.email}</strong><small>{user.rol}</small></span><button type="button" onClick={signOut}>Cerrar sesión</button></> : <Link to="/entrar">Entrar</Link>}<button type="button" className="presentation-toggle" aria-pressed={presentacion} onClick={togglePresentation}><i className="bi bi-easel" aria-hidden="true" /><span>{presentacion ? "Salir de presentación" : "Modo presentación"}</span></button><EstadoBackend /></div>
      </aside>
      <div className="app-main">
        <header className="mobile-header">
          <Link className="brand-lockup" to="/ciudad" aria-label="SOMBRA AI, ir a Ciudad">
            <span className="brand-lockup__mark"><i className="bi bi-brightness-alt-high" aria-hidden="true" /></span>
            <span>SOMBRA AI</span>
          </Link>
          <button type="button" className="presentation-toggle presentation-toggle--mobile" aria-label={presentacion ? "Salir del modo presentación" : "Activar modo presentación"} aria-pressed={presentacion} onClick={togglePresentation}><i className="bi bi-easel" aria-hidden="true" /></button>
          <div className="mobile-session">{user ? <><span className="mobile-session__identity"><strong>{user.nombre || user.email}</strong><small>{user.rol}</small></span><button type="button" onClick={signOut} aria-label={`Cerrar sesión de ${user.nombre || user.email}`}><i className="bi bi-box-arrow-right" aria-hidden="true" /></button></> : <Link to="/entrar" aria-label="Entrar"><i className="bi bi-person" aria-hidden="true" /></Link>}<EstadoBackend compact /></div>
        </header>
        <main className="page-content"><Outlet context={{ alias, presentacion }} /></main>
        <NavegacionMovil />
        {presentacion ? <nav className="presentation-cycle" aria-label="Ciclo de SOMBRA AI">{steps.map((step) => <span key={step.path} aria-current={currentPath === step.path ? "step" : undefined} className={currentPath === step.path ? "is-current" : ""}>{step.label}</span>)}</nav> : null}
      </div>
    </div>
  );
}
