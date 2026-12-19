import { useId } from "react";
import { Insignia } from "../Insignia";

const RISK_LABELS = { bajo: "Riesgo bajo", medio: "Riesgo medio", alto: "Riesgo alto", critico: "Riesgo crítico" };
const RISK_COLORS = { bajo: "#2f8057", medio: "#9a7600", alto: "#c45113", critico: "#b32d3b" };

function factorLabel(factor) {
  return typeof factor === "string" ? factor : factor?.etiqueta || factor?.label || "Factor de riesgo";
}

function factorPercent(factor) {
  const value = Number(typeof factor === "object" ? factor.porcentaje : NaN);
  return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : null;
}

export function ExplicacionRiesgo({ explicacion, nivel, puntaje, duplicate = false }) {
  const calculationId = useId();
  if (!explicacion) return null;

  const detected = Array.isArray(explicacion.detectado) ? explicacion.detectado.filter(Boolean) : [];
  const context = Array.isArray(explicacion.contexto) ? explicacion.contexto.filter(Boolean) : [];
  const score = explicacion.puntaje ?? puntaje;
  const finalLevel = explicacion.conclusion || RISK_LABELS[nivel] || "Riesgo calculado";
  const iaAssisted = explicacion.generado_por_ia === true;
  const color = RISK_COLORS[nivel] || RISK_COLORS.bajo;

  return <section className="risk-explanation" aria-labelledby={`${calculationId}-title`}>
    <div className="risk-explanation__heading">
      <h3 id={`${calculationId}-title`}>{iaAssisted ? "Cómo lo decidió la IA" : "Cómo se calculó el riesgo"}</h3>
      {iaAssisted ? <Insignia type="live">Asistido por IA</Insignia> : null}
    </div>
    {duplicate && score != null ? <p className="risk-explanation__reason">Ya estaba reportado: sumaste tu apoyo, el riesgo sube a {score}/100.</p> : explicacion.razon ? <p className="risk-explanation__reason">{explicacion.razon}</p> : null}
    <div className="risk-explanation__chain" aria-label="Elementos y contexto considerados para el riesgo">
      {detected.length ? <div className="risk-explanation__group risk-explanation__group--detected">
        <span className="risk-explanation__caption"><i className="bi bi-eye" aria-hidden="true" /> Detectado</span>
        <div className="risk-explanation__chips">{detected.map((item, index) => <span className="risk-explanation__chip" style={{ "--reveal-order": index }} key={`${item}-${index}`}>{item}</span>)}</div>
      </div> : null}
      {context.length ? <>
        {detected.length ? <i className="bi bi-plus-lg risk-explanation__join" aria-hidden="true" /> : null}
        <div className="risk-explanation__group risk-explanation__group--context">
          <span className="risk-explanation__caption"><i className="bi bi-map" aria-hidden="true" /> Contexto</span>
          <div className="risk-explanation__chips">{context.map((item, index) => <span className="risk-explanation__chip" style={{ "--reveal-order": detected.length + index }} key={`${factorLabel(item)}-${index}`}>{factorLabel(item)}</span>)}</div>
        </div>
      </> : null}
      {(detected.length || context.length) ? <i className="bi bi-arrow-right risk-explanation__arrow" aria-hidden="true" /> : null}
      <span className="risk-explanation__risk" style={{ "--risk-color": color }}><i className="bi bi-shield-check" aria-hidden="true" />{finalLevel}</span>
    </div>
    {context.length ? <details className="risk-explanation__calculation">
      <summary aria-controls={calculationId}><i className="bi bi-calculator" aria-hidden="true" /> Ver el cálculo</summary>
      <div className="risk-explanation__factor-list" id={calculationId}>
        {context.map((factor, index) => <div className="risk-explanation__factor" key={`${factorLabel(factor)}-${index}`}>
          <div><span>{factorLabel(factor)}</span>{typeof factor === "object" && factor.peso != null ? <small>{factor.peso > 0 ? "+" : ""}{factor.peso} puntos</small> : null}</div>
          {factorPercent(factor) !== null ? <div className="risk-explanation__bar" role="meter" aria-label={`Peso de ${factorLabel(factor)}`} aria-valuemin="0" aria-valuemax="100" aria-valuenow={factorPercent(factor)}><span style={{ width: `${factorPercent(factor)}%` }} /></div> : null}
        </div>)}
      </div>
    </details> : null}
  </section>;
}
