import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import { useLocation, useNavigate } from "react-router-dom";
import L from "leaflet";
import { BottomSheet } from "../components/BottomSheet";
import { Boton } from "../components/Boton";
import { Cargando, EstadoError, EstadoVacio } from "../components/Estados";
import { Insignia } from "../components/Insignia";
import ReportarPage from "./ReportarPage";
import { confirmReport, getMapReports, getReport, visionAssetUrl } from "../api/vision";
import { ExplicacionRiesgo } from "../components/vision/ExplicacionRiesgo";
import { CARTAGO_CENTER } from "../lib/moveMap";
import { useAuth } from "../hooks/useAuth";
import { login, registerCitizen } from "../api/auth";

function SessionReportGate({onDone}) {
 const {signIn}=useAuth();const [register,setRegister]=useState(false);const [name,setName]=useState("");const [email,setEmail]=useState("");const [password,setPassword]=useState("");const [error,setError]=useState("");const [busy,setBusy]=useState(false);
 async function submit(event){event.preventDefault();setBusy(true);setError("");try{const session=register?await registerCitizen({nombre:name,email,password}):await login({email,password});signIn(session);onDone();}catch(err){setError(err.message||"No pudimos abrir tu cuenta.");}finally{setBusy(false);}}
 return <section className="report-session-gate"><i className="bi bi-person-lock" aria-hidden="true"/><h2>Entra para reportar y ganar puntos</h2><p>Tu sesión guarda tus reportes, puntos y canjes.</p><div className="report-session-gate__switch"><button type="button" aria-pressed={!register} onClick={()=>setRegister(false)}>Entrar</button><button type="button" aria-pressed={register} onClick={()=>setRegister(true)}>Crear cuenta</button></div><form onSubmit={submit}>{register?<label>Nombre<input required minLength={2} value={name} onChange={e=>setName(e.target.value)}/></label>:null}<label>Correo<input required type="email" autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label><label>Contraseña<input required type="password" minLength={register?8:1} autoComplete={register?"new-password":"current-password"} value={password} onChange={e=>setPassword(e.target.value)}/></label>{error?<p role="alert">{error}</p>:null}<button type="submit" disabled={busy}>{busy?"Un momento…":register?"Crear cuenta":"Entrar"}</button></form></section>;
}

const FILTERS = [{id:"",label:"Todos"},{id:"bache",label:"Huecos"},{id:"alumbrado",label:"Alumbrado"},{id:"basura",label:"Basura"},{id:"arbolado",label:"Árboles"}];
const COLOR = { bajo:"#2f8a57", medio:"#f0c419", alto:"#f06418", critico:"#cc2536" };
const ICON = { bache:"bi-cone-striped", alumbrado:"bi-lightbulb-fill", basura:"bi-trash-fill", arbolado:"bi-tree-fill", otro:"bi-exclamation-circle-fill" };
const LABEL = { bajo:"Bajo", medio:"Medio", alto:"Alto", critico:"Crítico" };

function pointIcon(report) {
  const color = COLOR[report.riesgo_nivel] || COLOR.bajo;
  return L.divIcon({className:`city-report-marker city-report-marker--${report.riesgo_nivel||"bajo"}`,html:`<span style="--risk-color:${color}"><i class="bi ${ICON[report.categoria] || ICON.otro}"></i></span>`,iconSize:[30,30],iconAnchor:[15,15],popupAnchor:[0,-15]});
}
function clusteredIcon(count, level) { return L.divIcon({className:"city-grid-cluster",html:`<span style="--risk-color:${COLOR[level]||COLOR.bajo}">${count}</span>`,iconSize:[38,38],iconAnchor:[19,19]}); }
function ZoomListener({onZoom}) { const map=useMap(); useEffect(()=>{const handler=()=>onZoom(map.getZoom());map.on("zoomend",handler);return()=>map.off("zoomend",handler);},[map,onZoom]); return null; }
function ClusterMarker({group,index}) { const map=useMap();const center=[group.reduce((s,r)=>s+r.lat,0)/group.length,group.reduce((s,r)=>s+r.lon,0)/group.length];const rank={bajo:0,medio:1,alto:2,critico:3};const level=group.reduce((best,r)=>(rank[r.riesgo_nivel]||0)>(rank[best]||0)?r.riesgo_nivel:best,"bajo");return <Marker key={`g-${index}`} position={center} icon={clusteredIcon(group.length,level)} eventHandlers={{click:()=>map.flyTo(center,Math.min(19,map.getZoom()+2),{duration:.35})}}><Popup>{group.length} reportes. Acércate para verlos.</Popup></Marker>; }
function groupByGrid(points, zoom) {
  const step = 360 / 2 ** (Math.max(1, zoom) + 1);
  const buckets = new Map();
  points.forEach((point) => { const key=`${Math.floor(point.lat/step)}:${Math.floor(point.lon/step)}`;const list=buckets.get(key)||[];list.push(point);buckets.set(key,list); });
  return [...buckets.values()];
}

export default function CiudadPage() {
  const location=useLocation();const navigate=useNavigate();
  const {user}=useAuth();
  const [category,setCategory]=useState("");const [zoom,setZoom]=useState(14);const [selected,setSelected]=useState(null);const [confirmFeedback,setConfirmFeedback]=useState(null);const [legend,setLegend]=useState(false);const [reportOpen,setReportOpen]=useState(false);
  useEffect(()=>{if(location.state?.openReport){setReportOpen(true);navigate(location.pathname,{replace:true,state:null});}},[location.key,location.pathname,location.state,navigate]);
  const qc=useQueryClient();
  const query=useQuery({queryKey:["city-reports",category],queryFn:({signal})=>getMapReports({categoria:category,zoom},{signal}),refetchInterval:60000});
  const detailQuery=useQuery({queryKey:["city-report-detail",selected],queryFn:({signal})=>getReport(selected,{signal}),enabled:selected!=null});
  const confirm=useMutation({mutationFn:(id)=>confirmReport(id),onSuccess:(result)=>{setConfirmFeedback(result);qc.invalidateQueries({queryKey:["city-reports"]});qc.invalidateQueries({queryKey:["city-report-detail",selected]});qc.invalidateQueries({queryKey:["vision-reports"]});}});
  const reports=useMemo(()=>query.data?.resultados||[],[query.data]);
  const groups=useMemo(()=>reports.length>20&&zoom<16?groupByGrid(reports,zoom):reports.map((r)=>[r]),[reports,zoom]);
  const selectedSummary=selected&&reports.find((r)=>r.id===selected);
  const selectedReport=detailQuery.data||selectedSummary;
  return <main className="city-page">
    <div className="city-map-frame">
      <MapContainer center={CARTAGO_CENTER} zoom={14} minZoom={11} maxZoom={19} className="city-map" zoomControl={false}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/><ZoomListener onZoom={setZoom}/>
        {groups.map((group,index)=>group.length>1?<ClusterMarker key={"cluster-"+index} group={group} index={index}/>:<Marker key={group[0].id} position={[group[0].lat,group[0].lon]} icon={pointIcon(group[0])} zIndexOffset={group[0].riesgo_nivel==="critico"?1000:0} eventHandlers={{click:()=>{setConfirmFeedback(null);setSelected(group[0].id);}}}><Popup>{group[0].categoria} · Riesgo {LABEL[group[0].riesgo_nivel]||group[0].riesgo_nivel}</Popup></Marker>)}
      </MapContainer>
      <div className="city-floating-tools"><div className="city-filter-row" role="group" aria-label="Filtrar reportes por categoría">{FILTERS.map((f)=><button key={f.id} type="button" className={category===f.id?"is-active":""} aria-pressed={category===f.id} onClick={()=>setCategory(f.id)}>{f.label}</button>)}</div><button className="city-report-button" type="button" onClick={()=>setReportOpen(true)}><i className="bi bi-camera-fill" aria-hidden="true"/>Reportar</button></div>
      <div className="city-map-count">{reports.length} reportes visibles{reports.some(r=>r.es_demo)?" · incluye datos de demostración":""}</div>
      <button className="city-legend-toggle" type="button" aria-expanded={legend} onClick={()=>setLegend((v)=>!v)}><i className="bi bi-info-circle"/> Leyenda</button>
      {legend?<div className="city-legend"><span><i style={{background:COLOR.bajo}}/>Bajo</span><span><i style={{background:COLOR.medio}}/>Medio</span><span><i style={{background:COLOR.alto}}/>Alto</span><span><i style={{background:COLOR.critico}}/>Crítico</span></div>:null}
      {query.isLoading?<div className="city-map-state"><Cargando label="Cargando reportes de Cartago"/></div>:null}
      {query.isError?<div className="city-map-state"><EstadoError message="No pudimos cargar el mapa de reportes." onRetry={()=>query.refetch()}/></div>:null}
      {!query.isLoading&&!query.isError&&!reports.length?<div className="city-map-state"><EstadoVacio title="No hay reportes en esta categoría" message="Prueba otro filtro o reporta un problema que hayas visto."/></div>:null}
    </div>
    <BottomSheet open={selected!=null} title={selectedReport?`${selectedReport.categoria} · ${LABEL[selectedReport.riesgo_nivel]||selectedReport.riesgo_nivel}`:"Detalle del reporte"} onClose={()=>{setSelected(null);setConfirmFeedback(null);}}>
      {detailQuery.isLoading&&!selectedReport?<div className="city-report-detail"><Cargando label="Cargando detalle del reporte"/></div>:null}
      {detailQuery.isError&&!selectedReport?<div className="city-report-detail"><EstadoError message="No pudimos cargar el detalle del reporte." onRetry={()=>detailQuery.refetch()}/></div>:null}
      {selectedReport?<article className="city-report-detail">{detailQuery.isLoading?<Cargando label="Cargando explicación del reporte"/>:null}{detailQuery.isError?<EstadoError message="No pudimos cargar toda la explicación del reporte." onRetry={()=>detailQuery.refetch()}/>:null}{(selectedReport.foto_antes||selectedReport.foto)?<img src={visionAssetUrl(selectedReport.foto_antes||selectedReport.foto)} alt={"Foto del reporte "+selectedReport.categoria}/>:null}<p><b>Riesgo:</b> {selectedReport.riesgo_puntaje}/100 · {LABEL[selectedReport.riesgo_nivel]||selectedReport.riesgo_nivel}</p><p><b>Estado:</b> {selectedReport.estado}</p><p>{selectedReport.descripcion}</p><ExplicacionRiesgo explicacion={selectedReport.explicacion} nivel={selectedReport.riesgo_nivel} puntaje={selectedReport.riesgo_puntaje}/>{selectedReport.es_demo?<Insignia type="demo"/>:null}{selectedReport.estado==="resuelto"?<p role="status">Este reporte ya fue resuelto; no necesita más confirmaciones.</p>:user?<Boton icon="bi-hand-thumbs-up" loading={confirm.isPending} onClick={()=>confirm.mutate(selectedReport.id)}>Yo también lo vi</Boton>:<p>Entra para confirmar que también viste este problema.</p>}{confirm.isError?<p role="alert">{confirm.error?.message||"No pudimos registrar tu confirmación."}</p>:null}{confirm.isSuccess&&confirmFeedback?.id===selectedReport.id?<p role="status">{Number(confirmFeedback.puntos_ganados)>0?"Confirmación registrada. Ganaste +"+confirmFeedback.puntos_ganados+" Puntos Sombra; tu saldo es "+confirmFeedback.puntos_saldo+".":confirmFeedback.motivo_puntos||"Confirmación registrada."}</p>:null}</article>:null}
    </BottomSheet>
    <BottomSheet open={reportOpen} title="Reportar un problema" onClose={()=>setReportOpen(false)}>{user?<ReportarPage/>:<SessionReportGate onDone={()=>{}}/>}</BottomSheet>
  </main>;
}
