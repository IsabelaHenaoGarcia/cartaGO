import { useState } from "react";
import { Insignia } from "../Insignia";
import "../../styles/asistente.css";

const MODOS = [["peaton", "A pie"], ["moto", "Moto"], ["carro", "Carro"]];
const PERFILES = [["", "Normal"], ["adulto_mayor", "Con mi mamá"], ["ninos", "Con niños"], ["calor", "Hace sol"], ["prisa", "Tengo prisa"], ["noche", "De noche"]];
const normalize = (value) => JSON.stringify({ destino: value?.destino || "", modo: value?.modo || "peaton", perfil: value?.perfil?.[0] || "", hora: value?.hora || "" });

export default function AsistenteEntendido({ intencion, valores, onCambiar, onActualizar }) {
  const [editing, setEditing] = useState("");
  if (!intencion || !valores) return null;
  const changed = normalize(intencion) !== normalize(valores);
  const perfil = valores.perfil?.[0] || "";
  const change = (field, value) => onCambiar(field, field === "perfil" ? (value ? [value] : []) : value);
  return <section className="move-understood" aria-label="Lo que entendí">
    <div className="move-understood__chips">
      <button type="button" className="move-understood__chip" onClick={() => setEditing(editing === "destino" ? "" : "destino")}><span>Destino</span><strong>{valores.destino || "Sin definir"}</strong></button>
      <button type="button" className="move-understood__chip" onClick={() => setEditing(editing === "modo" ? "" : "modo")}><span>Modo</span><strong>{MODOS.find(([id]) => id === valores.modo)?.[1] || "A pie"}</strong></button>
      <button type="button" className="move-understood__chip" onClick={() => setEditing(editing === "perfil" ? "" : "perfil")}><span>Con quién</span><strong>{PERFILES.find(([id]) => id === perfil)?.[1] || "Normal"}</strong></button>
      <button type="button" className="move-understood__chip" onClick={() => setEditing(editing === "hora" ? "" : "hora")}><span>Hora</span><strong>{valores.hora || "Ahora"}</strong></button>
    </div>
    {editing === "destino" ? <label className="move-understood__editor">Destino<input autoFocus value={valores.destino || ""} onChange={(event) => change("destino", event.target.value)} /></label> : null}
    {editing === "modo" ? <label className="move-understood__editor">Modo<select autoFocus value={valores.modo || "peaton"} onChange={(event) => change("modo", event.target.value)}>{MODOS.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label> : null}
    {editing === "perfil" ? <label className="move-understood__editor">Con quién<select autoFocus value={perfil} onChange={(event) => change("perfil", event.target.value)}>{PERFILES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label> : null}
    {editing === "hora" ? <label className="move-understood__editor">Hora<input autoFocus type="time" value={valores.hora || ""} onChange={(event) => change("hora", event.target.value)} /></label> : null}
    <div className="move-understood__footer">{changed ? <button className="move-understood__update" type="button" onClick={onActualizar}>Actualizar ruta</button> : null}{valores.fuente === "gemini" || intencion.fuente === "gemini" ? <Insignia type="live">Asistido por IA</Insignia> : <small className="move-understood__fallback">Respuesta automática</small>}</div>
  </section>;
}
