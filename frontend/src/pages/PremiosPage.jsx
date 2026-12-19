import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useOutletContext } from "react-router-dom";
import { Cargando, EstadoError, EstadoVacio } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import { useToast } from "../components/useToast";
import { getPartnerBrands, getMyImpactProfile, getPromotions, redeemPromotion } from "../api/impact";
import { useAuth } from "../hooks/useAuth";

const TABS = [{ id: "offers", label: "Premios", icon: "bi-gift" }, { id: "profile", label: "Mi participación", icon: "bi-person" }];
const MOVEMENT_LABELS = { reporte_validado: "Reporte ciudadano válido", confirmacion: "Confirmación de un reporte", reparacion_verificada: "Reparación verificada", canje_promocion: "Canje de promoción", siembra: "Participación" };

function formatDate(value) {
  if (!value) return "Sin fecha de vencimiento";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Sin fecha de vencimiento" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium" }).format(date);
}

function apiError(error) {
  const detail = typeof error?.detail === "string" ? error.detail.toLocaleLowerCase("es") : "";
  if (detail.includes("saldo insuficiente")) return "Aún no tienes puntos suficientes para este canje.";
  if (detail.includes("agotada")) return "Esta promoción se agotó. Actualiza el catálogo para ver otras opciones.";
  if (detail.includes("vencida")) return "Esta promoción ya venció. Actualiza el catálogo para ver opciones vigentes.";
  if (error?.status === 404) return "No encontramos esta promoción o usuario en el backend.";
  if (error?.status === 409) return error.message || "No se pudo completar la acción. Actualiza e inténtalo de nuevo.";
  if (error?.status === 422) return "Revisa los datos de la propuesta y la ubicación dentro de Cartago.";
  return error?.message || "No pudimos completar esta acción. Inténtalo de nuevo.";
}

function PromoCard({ promotion, brand, user, saldo, onRedeem, pending }) {
  const reasonId = `redeem-reason-${promotion.id}`;
  return <article className="impact-promo">
    <div className="impact-promo__top"><span className="impact-promo__mark"><i className="bi bi-gift" aria-hidden="true" /></span><div><strong>{promotion.marca}</strong><small>{brand?.tipo || "Marca local"}</small></div>{promotion.es_demo || brand?.es_demo ? <Insignia type="demo" /> : null}</div>
    <h3>{promotion.titulo}</h3>
    {promotion.descuento ? <p className="impact-promo__discount">{promotion.descuento}</p> : null}
    <div className="impact-promo__facts"><span><i className="bi bi-stars" aria-hidden="true" /><strong>{Number(promotion.costo_puntos).toLocaleString("es-CO")}</strong><small>puntos para canjear</small></span><span><i className="bi bi-box-seam" aria-hidden="true" /><strong>{promotion.stock}</strong><small>disponibles</small></span>{Number.isFinite(Number(promotion.distancia_m)) ? <span><i className="bi bi-geo-alt" aria-hidden="true" /><strong>{Number(promotion.distancia_m) >= 1000 ? (Number(promotion.distancia_m) / 1000).toLocaleString("es-CO", { maximumFractionDigits: 1 }) + " km" : Math.round(Number(promotion.distancia_m)) + " m"}</strong><small>de ti</small></span> : null}</div>
    <p className="impact-promo__expiry">Vigente hasta {formatDate(promotion.vigencia)}</p>
    <button className="impact-redeem" type="button" disabled={!user || saldo < promotion.costo_puntos || pending} aria-describedby={reasonId} onClick={()=>onRedeem(promotion)}><i className={"bi "+(user ? "bi-gift" : "bi-lock")} aria-hidden="true" />{pending?"Canjeando…":"Canjear promoción"}</button>
    <span id={reasonId} className="impact-redeem-reason">{!user?"Entra para canjear a tu nombre.":saldo<promotion.costo_puntos?"Aún no tienes puntos suficientes.":"El código aparecerá en Mi perfil después del canje."}</span>
  </article>;
}

function AccountPanel({ user, profile, loading, error, retry }) {
  return <section className="impact-account" aria-labelledby="impact-account-title">
    <div className="impact-account__identity"><span className="impact-account__avatar"><i className="bi bi-person" aria-hidden="true" /></span><div><h2 id="impact-account-title">Mi perfil</h2><p>{user?user.nombre||user.email:"Vista de visitante"}</p></div></div>
    {!user?<p role="status">Entra para ver tus puntos, reportes y canjes. El catálogo sigue disponible en modo lectura.</p>:loading?<Cargando label="Cargando tu perfil"/>:error?<EstadoError message={error.message} onRetry={retry}/>:<><strong className="profile-balance">{Number(profile?.saldo||0).toLocaleString("es-CO")} Puntos Sombra</strong><h3>Historial de participación</h3>{profile?.historial?.length?<ul>{profile.historial.map((tx,index)=><li key={`${tx.referencia}-${index}`}>{tx.delta>0?"Ganaste":"Usaste"} {Math.abs(tx.delta)} puntos · {MOVEMENT_LABELS[tx.motivo]||tx.motivo}</li>)}</ul>:<p>Aún no tienes movimientos.</p>}<h3>Mis reportes</h3>{profile?.reportes?.length?<ul>{profile.reportes.map(report=><li key={report.id}>Reporte #{report.id} · {report.categoria} · {report.estado}</li>)}</ul>:<p>Aún no tienes reportes.</p>}<h3>Mis canjes</h3>{profile?.canjes?.length?<ul>{profile.canjes.map(redemption=><li key={redemption.codigo}>Código <strong>{redemption.codigo}</strong> · {redemption.estado}</li>)}</ul>:<p>Aún no tienes canjes.</p>}</>}
  </section>;
}

export default function PremiosPage() {
  const { alias } = useOutletContext();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState("offers");
  const [filters, setFilters] = useState({ marca_id: "", costo_max: "", tipo: "", radio_m: "2000" });
  const [nearbyPoint, setNearbyPoint] = useState(null);

  const brandsQuery = useQuery({ queryKey: ["impact-brands"], queryFn: ({ signal }) => getPartnerBrands({ signal }), staleTime: 300000 });
  const promoFilters = { marca_id: filters.marca_id, costo_max: filters.costo_max, ...(nearbyPoint ? { lat: nearbyPoint.lat, lon: nearbyPoint.lon, radio_m: filters.radio_m } : {}) };
  const promotionsQuery = useQuery({ queryKey: ["impact-promotions", promoFilters], queryFn: ({ signal }) => getPromotions(promoFilters, { signal }), enabled: activeTab === "offers", staleTime: 60000 });
  const profileQuery = useQuery({ queryKey: ["impact-profile"], queryFn: ({signal})=>getMyImpactProfile({signal}), enabled: Boolean(user), retry: 1 });
  const redemptionMutation=useMutation({mutationFn:(promotion)=>redeemPromotion({promocion_id:promotion.id}),onSuccess:(result)=>{showToast(`Canje creado: ${result.codigo}`);queryClient.invalidateQueries({queryKey:["impact-profile"]});},onError:(error)=>showToast(apiError(error),"error")});

  const brands = useMemo(() => brandsQuery.data || [], [brandsQuery.data]);
  const brandById = useMemo(() => new Map(brands.map((brand) => [Number(brand.id), brand])), [brands]);
  const typeOptions = useMemo(() => [...new Set(brands.map((brand) => brand.tipo).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es")), [brands]);
  const promotions = (promotionsQuery.data || []).filter((promotion) => !filters.tipo || brandById.get(Number(promotion.marca_id))?.tipo === filters.tipo);

  function useNearby() {
    if (!navigator.geolocation) { showToast("Este navegador no permite consultar tu ubicación.", "error"); return; }
    navigator.geolocation.getCurrentPosition(({ coords }) => setNearbyPoint({ lat: coords.latitude, lon: coords.longitude }), (error) => showToast(error.code === error.PERMISSION_DENIED ? "Activa el permiso de ubicación o consulta todas las promociones." : "No pudimos obtener tu ubicación.", "error"), { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 });
  }

  return <main className="impact-page">
    <header className="impact-heading"><div><span className="impact-heading__icon"><i className="bi bi-gift" aria-hidden="true" /></span><div><h1>Recompensas por participar</h1><p>Gana puntos al reportar o confirmar; canjéalos en marcas locales.</p></div></div><span className="impact-heading__greeting">{alias ? `Hola, ${alias}` : "Tu espacio ciudadano"}</span></header>
    <section className="impact-balance" aria-label="Saldo de Sombra Points"><span className="impact-balance__icon"><i className="bi bi-stars" aria-hidden="true" /></span><div><small>Sombra Points</small><strong>{user?`${Number(profileQuery.data?.saldo||0).toLocaleString("es-CO")} puntos`:"Entra para ver tu saldo"}</strong><p>{user?"Saldo calculado desde el libro de puntos.":"Puedes explorar las promociones como visitante."}</p></div><button type="button" className="impact-balance__link" onClick={() => setActiveTab("profile")}>Mi perfil <i className="bi bi-arrow-up-right" aria-hidden="true" /></button></section>
    <nav className="impact-tabs" aria-label="Premios y actividad">{TABS.map((tab) => <button key={tab.id} type="button" className={activeTab === tab.id ? "is-active" : ""} aria-current={activeTab === tab.id ? "page" : undefined} onClick={() => setActiveTab(tab.id)}><i className={`bi ${tab.icon}`} aria-hidden="true" /><span>{tab.label}</span></button>)}</nav>

    {activeTab === "offers" ? <section className="impact-offers" aria-labelledby="impact-offers-title">
      <div className="impact-participation-note"><i className="bi bi-people" aria-hidden="true"/><p>Los reportes válidos y las confirmaciones de problemas ajenos suman Puntos Sombra. Las marcas locales aportan promociones que puedes canjear con tu saldo.</p></div>
      <div className="impact-section-heading"><div><h2 id="impact-offers-title">Promociones de marcas locales</h2><p>Consulta los beneficios vigentes en Cartago.</p></div><span>{promotions.length} disponibles</span></div>
      <div className="impact-filters"><label>Marca<select value={filters.marca_id} onChange={(event) => setFilters((old) => ({ ...old, marca_id: event.target.value }))}><option value="">Todas las marcas</option>{brands.map((brand) => <option key={brand.id} value={brand.id}>{brand.nombre}</option>)}</select></label><label>Tipo<select value={filters.tipo} onChange={(event) => setFilters((old) => ({ ...old, tipo: event.target.value }))}><option value="">Todos los tipos</option>{typeOptions.map((type) => <option key={type} value={type}>{type}</option>)}</select></label><label>Hasta puntos<input type="number" min="0" inputMode="numeric" placeholder="Sin límite" value={filters.costo_max} onChange={(event) => setFilters((old) => ({ ...old, costo_max: event.target.value }))} /></label><label className="impact-nearby-control"><span>Cercanía</span><button type="button" className={nearbyPoint ? "is-on" : ""} onClick={nearbyPoint ? () => setNearbyPoint(null) : useNearby}><i className={`bi ${nearbyPoint ? "bi-geo-alt-fill" : "bi-crosshair"}`} aria-hidden="true" />{nearbyPoint ? "Cerca de mí · quitar" : "Usar mi ubicación"}</button></label>{nearbyPoint ? <label>Radio<select value={filters.radio_m} onChange={(event) => setFilters((old) => ({ ...old, radio_m: event.target.value }))}><option value="1000">1 km</option><option value="2000">2 km</option><option value="5000">5 km</option></select></label> : null}</div>
      {brandsQuery.isError ? <EstadoError message={apiError(brandsQuery.error)} onRetry={() => brandsQuery.refetch()} /> : null}
      {promotionsQuery.isLoading ? <div className="impact-promo-grid"><div className="impact-promo-skeleton" /><div className="impact-promo-skeleton" /></div> : null}
      {promotionsQuery.isError ? <EstadoError message={apiError(promotionsQuery.error)} onRetry={() => promotionsQuery.refetch()} /> : null}
      {promotionsQuery.data && promotions.length === 0 ? <EstadoVacio icon="bi-gift" title="No hay promociones con esos filtros">Quita algún filtro o vuelve más tarde para consultar nuevos beneficios.</EstadoVacio> : null}
      {promotions.length > 0 ? <div className="impact-promo-grid">{promotions.map((promotion) => <PromoCard key={promotion.id} promotion={promotion} brand={brandById.get(Number(promotion.marca_id))} user={user} saldo={profileQuery.data?.saldo||0} pending={redemptionMutation.isPending} onRedeem={(offer)=>redemptionMutation.mutate(offer)} />)}</div> : null}
      {nearbyPoint ? <p className="impact-nearby-note" role="status">Mostramos promociones dentro de {Number(filters.radio_m).toLocaleString("es-CO")} m según la distancia calculada por el backend.</p> : null}
    </section> : null}

    {activeTab === "profile" ? <AccountPanel user={user} profile={profileQuery.data} loading={profileQuery.isLoading} error={profileQuery.error} retry={()=>profileQuery.refetch()} /> : null}
  </main>;
}
