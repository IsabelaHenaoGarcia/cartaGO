import { useEffect, useMemo, useState } from "react";
import { setApiSessionToken } from "../api/client";
import { logout } from "../api/auth";
import { clearSession, readSession, saveSession } from "../lib/authSession";
import { AuthContext } from "./authContextValue";
const initialSession=readSession();
setApiSessionToken(initialSession?.token);
export function AuthProvider({children}) {
 const [session,setSession]=useState(initialSession);
 useEffect(()=>{setApiSessionToken(session?.token);},[session]);
 useEffect(()=>{const expire=()=>{clearSession();setSession(null);};globalThis.addEventListener?.("sombra:session-expired",expire);return()=>globalThis.removeEventListener?.("sombra:session-expired",expire);},[]);
 const value=useMemo(()=>({session,user:session?.usuario||null,signIn(data){saveSession(data);setSession(data);},async signOut(){try{await logout();}catch{/* Se cierra la sesión local aunque el backend no responda. */}finally{clearSession();setApiSessionToken("");setSession(null);}}}),[session]);
 return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
