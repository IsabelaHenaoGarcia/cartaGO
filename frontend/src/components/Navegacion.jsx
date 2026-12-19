import { NavLink } from "react-router-dom";
import { NAV_ITEMS } from "../lib/navigation";
import { useAuth } from "../hooks/useAuth";

function NavigationLinks({ onNavigate }) {
  const { user } = useAuth();
  const items = user?.rol === "administrador" ? [...NAV_ITEMS, { path: "/admin", label: "Admin", icon: "bi-shield-lock", title: "Administración" }] : NAV_ITEMS;
  return items.map((item) => (
    <NavLink
      key={item.path}
      to={item.path}
      onClick={onNavigate}
      className={({ isActive }) => `navigation-link${isActive ? " is-active" : ""}`}
      aria-label={item.label}
    >
      <i className={`bi ${item.icon}`} aria-hidden="true" />
      <span>{item.label}</span>
    </NavLink>
  ));
}

export function NavegacionMovil() {
  const { user } = useAuth();
  return <nav className={`mobile-navigation${user?.rol === "administrador" ? " mobile-navigation--admin" : ""}`} aria-label="Navegación principal"><NavigationLinks /></nav>;
}

export function NavegacionEscritorio() {
  return <nav className="desktop-navigation" aria-label="Navegación principal"><NavigationLinks /></nav>;
}
