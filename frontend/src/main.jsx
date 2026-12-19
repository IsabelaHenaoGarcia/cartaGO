import React from "react";
import ReactDOM from "react-dom/client";
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/500.css";
import "@fontsource/dm-sans/600.css";
import "@fontsource/dm-sans/700.css";
import "bootstrap-icons/font/bootstrap-icons.css";
import "leaflet/dist/leaflet.css";
import "./styles/index.css";
import App from "./App.jsx";

class AppErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error) {
    console.error("SOMBRA AI no pudo renderizar la pantalla:", error);
  }

  render() {
    if (this.state.error) {
      return <main role="alert" style={{ maxWidth: 640, margin: "12vh auto", padding: 24, color: "#20302f", fontFamily: "sans-serif" }}>
        <h1>No pudimos abrir SOMBRA AI</h1>
        <p>La página encontró un error al iniciar. Copia este detalle para corregirlo:</p>
        <pre style={{ overflowWrap: "anywhere", whiteSpace: "pre-wrap", padding: 16, background: "#f1f3ef", borderRadius: 10 }}>{this.state.error?.message || String(this.state.error)}</pre>
        <button type="button" onClick={() => window.location.reload()}>Volver a cargar</button>
      </main>;
    }
    return this.props.children;
  }
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode><AppErrorBoundary><App /></AppErrorBoundary></React.StrictMode>,
);
