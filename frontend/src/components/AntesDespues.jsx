import { useRef, useState } from "react";
import "./AntesDespues.css";

function Foto({ src, alt, className, onLoad, onError }) {
  return <img className={className} src={src} alt={alt} onLoad={onLoad} onError={onError} draggable="false" />;
}

export function AntesDespues({ antes = "", despues = "", etiqueta = "Comparación de evidencia", valorInicial = 50 }) {
  const [valor, setValor] = useState(() => Math.max(0, Math.min(100, Number(valorInicial) || 0)));
  const [cargas, setCargas] = useState(0);
  const [error, setError] = useState(false);
  const marco = useRef(null);
  const tieneAmbas = Boolean(antes && despues);

  function actualizar(event) {
    if (!marco.current) return;
    const rect = marco.current.getBoundingClientRect();
    setValor(Math.max(0, Math.min(100, ((event.clientX - rect.left) / rect.width) * 100)));
  }
  function iniciar(event) {
    if (!tieneAmbas) return;
    event.currentTarget.setPointerCapture?.(event.pointerId);
    actualizar(event);
  }
  function cargar() { setCargas((count) => count + 1); }

  if (!antes && !despues) return <div className="before-after-empty" role="status"><i className="bi bi-image" aria-hidden="true" />Aún no hay fotos de evidencia.</div>;
  if (!tieneAmbas) {
    const src = antes || despues;
    return <div className="before-after-single" aria-label={etiqueta}>
      <Foto src={src} alt={antes ? "Foto antes de la reparación" : "Foto después de la reparación"} className="before-after__image" onLoad={cargar} onError={() => setError(true)} />
      {cargas === 0 && !error ? <div className="before-after__skeleton" aria-label="Cargando foto" /> : null}
      {error ? <div className="before-after__error" role="alert">No se pudo cargar la foto</div> : null}
      {!despues ? <span className="before-after__missing">Aún no hay foto de reparación</span> : !antes ? <span className="before-after__missing">Aún no hay foto inicial</span> : null}
      <span className="before-after__tag">{antes ? "Antes" : "Después"}</span>
    </div>;
  }

  return <div className="before-after" aria-label={etiqueta}>
    <div className="before-after__frame" ref={marco} onPointerDown={iniciar} onPointerMove={(event) => { if (event.buttons > 0) actualizar(event); }}>
      <Foto src={antes} alt="Antes de la reparación" className="before-after__image" onLoad={cargar} onError={() => setError(true)} />
      <div className="before-after__after" style={{ clipPath: `inset(0 0 0 ${valor}%)` }}>
        <Foto src={despues} alt="Después de la reparación" className="before-after__image" onLoad={cargar} onError={() => setError(true)} />
      </div>
      {cargas < 2 && !error ? <div className="before-after__skeleton" aria-label="Cargando fotos" /> : null}
      {error ? <div className="before-after__error" role="alert">No se pudo cargar la foto</div> : null}
      <span className="before-after__tag before-after__tag--before">Antes</span><span className="before-after__tag before-after__tag--after">Después</span>
      <div className="before-after__divider" style={{ left: `${valor}%` }} aria-hidden="true"><span><i className="bi bi-arrows" /></span></div>
      <input className="before-after__range" type="range" min="0" max="100" value={valor} aria-label="Comparar fotos antes y después" onChange={(event) => setValor(Number(event.target.value))} />
    </div>
  </div>;
}

