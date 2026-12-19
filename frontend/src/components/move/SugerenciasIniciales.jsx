import "../../styles/asistente.css";

const FRASES = [
  "Voy con mi mamá al Parque Bolívar, hace sol",
  "Llévame a la Catedral en moto",
  "Quiero llegar rápido al hospital",
];

export default function SugerenciasIniciales({ visible, onElegir }) {
  if (!visible) return null;
  return <div className="move-assistant-examples" aria-label="Prueba una frase">
    {FRASES.map((frase) => <button key={frase} type="button" onClick={() => onElegir(frase)}>{frase}</button>)}
  </div>;
}
