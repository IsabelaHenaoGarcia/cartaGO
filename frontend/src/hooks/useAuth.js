import { useContext } from "react";
import { AuthContext } from "../components/authContextValue";

export function useAuth() {
  return useContext(AuthContext);
}
