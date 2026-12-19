import { useState } from "react";
import { Link } from "react-router-dom";
import { Boton } from "./Boton";
import { EstadoBackend } from "./EstadoBackend";

const STEPS = [
  {
    title: "Una ciudad más fresca empieza aquí.",
    text: "Encuentra sombra y conoce el clima de tu camino por Cartago.",
    icon: "bi-brightness-alt-high",
  },
  {
    title: "Tu voz también cuida la ciudad.",
    text: "Comparte problemas urbanos y sigue lo que cambia en tu comunidad.",
    icon: "bi-camera",
  },
  {
    title: "¿Cómo te llamamos?",
    text: "Elige un alias para personalizar tu experiencia. Se guarda solo en este dispositivo.",
    icon: "bi-person-circle",
  },
];

export function Bienvenida({ onComplete }) {
  const [step, setStep] = useState(0);
  const [alias, setAlias] = useState("");
  const current = STEPS[step];

  function finish() {
    onComplete(alias);
  }

  return (
    <main className="welcome-screen">
      <div className="welcome-screen__top">
        <Link className="brand-lockup" to="/" aria-label="SOMBRA AI, inicio">
          <span className="brand-lockup__mark"><i className="bi bi-brightness-alt-high" aria-hidden="true" /></span>
          <span>SOMBRA AI</span>
        </Link>
        <EstadoBackend compact />
      </div>

      <div className="welcome-screen__content">
        <div className="welcome-screen__symbol" aria-hidden="true">
          <i className={`bi ${current.icon}`} />
        </div>
        <div className="welcome-progress" role="progressbar" aria-valuemin={1} aria-valuemax={STEPS.length} aria-valuenow={step + 1} aria-valuetext={`Paso ${step + 1} de ${STEPS.length}`}>
          {STEPS.map((item, index) => (
            <span key={item.title} className={index <= step ? "welcome-progress__step is-active" : "welcome-progress__step"} />
          ))}
          <span className="sr-only">Paso {step + 1} de {STEPS.length}</span>
        </div>
        <h1>{current.title}</h1>
        <p className="welcome-screen__copy">{current.text}</p>

        {step === 2 ? (
          <div className="welcome-screen__field">
            <label htmlFor="alias">Tu alias</label>
            <input
              id="alias"
              name="alias"
              value={alias}
              onChange={(event) => setAlias(event.target.value)}
              maxLength={40}
              autoComplete="nickname"
              placeholder="Por ejemplo, Sol"
            />
            <span className="field-hint">No necesitas una cuenta.</span>
          </div>
        ) : null}

        <div className="welcome-screen__actions">
          {step > 0 ? <Boton variant="secondary" onClick={() => setStep((value) => value - 1)}>Atrás</Boton> : null}
          <Boton onClick={step === STEPS.length - 1 ? finish : () => setStep((value) => value + 1)} icon={step === 2 ? "bi-arrow-right" : undefined}>
            {step === 2 ? "Empezar" : "Continuar"}
          </Boton>
        </div>
        {step < 2 ? <button className="text-button" type="button" onClick={finish}>Omitir recorrido</button> : <button className="text-button" type="button" onClick={finish}>Continuar sin alias</button>}
      </div>

      <p className="welcome-screen__footnote">Información clara para recorrer y cuidar Cartago.</p>
    </main>
  );
}
