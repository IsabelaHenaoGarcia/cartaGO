import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { login, getDemoAccounts } from "../api/auth";
import { useAuth } from "../hooks/useAuth";
import { Cargando } from "../components/Estados";

export default function EntrarPage(){
 const [email,setEmail]=useState("");const [password,setPassword]=useState("");const [visible,setVisible]=useState(false);const [error,setError]=useState("");const [busy,setBusy]=useState(false);
 const {signIn}=useAuth();const nav=useNavigate();const loc=useLocation();
 const [notice]=useState(loc.state?.message || "");
 const demos=useQuery({queryKey:["demo-accounts"],queryFn:()=>getDemoAccounts(),retry:false});
 async function submit(e){e.preventDefault();setBusy(true);setError("");try{const data=await login({email,password});signIn(data);nav(loc.state?.from||"/ciudad",{replace:true});}catch(err){setError(err.message||"No pudimos iniciar sesión.");}finally{setBusy(false);}}
 return <main className="login-page"><section className="login-panel"><span className="login-mark"><i className="bi bi-brightness-alt-high" aria-hidden="true"/></span><h1>Entrar a SOMBRA AI</h1><p>Accede a tu cuenta para continuar.</p>{notice?<p className="login-notice" role="status" aria-live="polite">{notice}</p>:null}<form onSubmit={submit}><label htmlFor="login-email">Correo</label><input id="login-email" type="email" autoComplete="username" required value={email} onChange={e=>setEmail(e.target.value)}/><label htmlFor="login-password">Contraseña</label><div className="login-password"><input id="login-password" type={visible?"text":"password"} autoComplete="current-password" required value={password} onChange={e=>setPassword(e.target.value)}/><button type="button" aria-label={visible?"Ocultar contraseña":"Mostrar contraseña"} onClick={()=>setVisible(x=>!x)}><i className={`bi ${visible?"bi-eye-slash":"bi-eye"}`} aria-hidden="true"/></button></div>{error?<p role="alert" aria-live="polite">{error}</p>:null}<button className="button button--primary" type="submit" disabled={busy}>{busy?"Entrando…":"Entrar"}</button></form>{demos.data?.length?<section className="demo-accounts"><h2>Cuentas de demostración</h2>{demos.data.map(account=><button key={account.correo} type="button" onClick={()=>setEmail(account.correo)}><strong>{account.nombre}</strong><span>{account.rol}</span></button>)}</section>:null}{demos.isLoading?<Cargando label="Consultando cuentas demo"/>:null}<button className="text-button" type="button" onClick={()=>nav("/ciudad")}>Continuar sin cuenta</button></section></main>;
}
