import Desk from "./Desk";
import { signIn, signOut } from "../auth";
export const dynamic = "force-dynamic";
export default function Page() {
  async function login() {
    "use server";
    await signIn("keycloak", { redirectTo: "/" });
  }
  async function logout() {
    "use server";
    await signOut({ redirectTo: "/" });
  }
  return (
    <Desk
      login={login}
      logout={logout}
      wsUrl={process.env.WS_URL || "ws://127.0.0.1:8000/ws/returns"}
    />
  );
}
