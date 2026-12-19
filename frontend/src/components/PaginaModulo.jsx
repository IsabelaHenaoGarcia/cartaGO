import { useOutletContext } from "react-router-dom";
import { Tarjeta } from "./Tarjeta";
import { EstadoVacio } from "./Estados";

export function PaginaModulo({ item }) {
  const { alias } = useOutletContext();
  return (
    <div className="module-page">
      <header className="module-heading">
        <div className="module-heading__icon"><i className={`bi ${item.icon}`} aria-hidden="true" /></div>
        <div>
          <p className="module-heading__context">{alias ? `Hola, ${alias}` : "Cartago, Valle del Cauca"}</p>
          <h1>{item.label}</h1>
        </div>
      </header>
      <Tarjeta className="module-intro">
        <EstadoVacio icon={item.icon} title={item.title}>
          Estamos preparando este espacio. Pronto podrás usar {item.label.toLocaleLowerCase("es")} desde aquí.
        </EstadoVacio>
      </Tarjeta>
    </div>
  );
}
