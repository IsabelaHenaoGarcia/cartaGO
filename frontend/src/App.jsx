import { lazy, Suspense, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes, useNavigate, useLocation } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { Bienvenida } from "./components/Bienvenida";
import { Cargando } from "./components/Estados";
import { ToastProvider } from "./components/Toast";
import { completeWelcome, hasCompletedWelcome, readAlias, saveAlias } from "./lib/storage";
import { AuthProvider } from "./components/AuthContext";
import { useAuth } from "./hooks/useAuth";

const MoverPage = lazy(() => import("./pages/MoverPage"));
const CiudadPage = lazy(() => import("./pages/CiudadPage"));
const AliadosPage = lazy(() => import("./pages/AliadosPage"));
const ImpactoPage = lazy(() => import("./pages/ImpactoPage"));
const EntrarPage = lazy(() => import("./pages/EntrarPage"));
const AdminPage = lazy(() => import("./pages/AdminPage"));

function AdminGate(){const {user}=useAuth();return user?.rol==="administrador"?<AdminPage/>:<section className="admin-denied"><i className="bi bi-shield-lock" aria-hidden="true"/><h1>No tienes permiso</h1><p>Esta área es solo para administración.</p></section>;}
function ProtectedAdmin(){const {session}=useAuth();const location=useLocation();return session?<AdminGate/>:<Navigate to="/entrar" replace state={{from:location.pathname}}/>;}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { refetchOnWindowFocus: false, retry: 1 },
  },
});

function AppContent() {
  const navigate = useNavigate();
  const [welcomeComplete, setWelcomeComplete] = useState(hasCompletedWelcome);
  const [alias, setAlias] = useState(readAlias);

  function finishWelcome(value) {
    const savedAlias = saveAlias(value);
    completeWelcome();
    setAlias(savedAlias);
    setWelcomeComplete(true);
    navigate("/ciudad", { replace: true });
  }

  if (!welcomeComplete) return <Bienvenida onComplete={finishWelcome} />;

  return (
    <Suspense fallback={<Cargando label="Abriendo SOMBRA AI" />}>
      <Routes>
        <Route element={<AppShell alias={alias} />}>
          <Route path="/entrar" element={<EntrarPage />} />
          <Route path="/" element={<Navigate to="/ciudad" replace />} />
          <Route path="/ciudad" element={<CiudadPage />} />
          <Route path="/aliados" element={<AliadosPage />} />
          <Route path="/mover" element={<MoverPage />} />
          <Route path="/explorar" element={<Navigate to="/mover" replace />} />
          <Route path="/reportar" element={<Navigate to="/ciudad" replace />} />
          <Route path="/premios" element={<Navigate to="/aliados" replace />} />
          <Route path="/impacto" element={<ImpactoPage />} />
          <Route path="/admin" element={<ProtectedAdmin />} />
          <Route path="*" element={<Navigate to="/ciudad" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter><AuthProvider><AppContent /></AuthProvider></BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
}
