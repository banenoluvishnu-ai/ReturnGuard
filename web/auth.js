import NextAuth from "next-auth";
import Keycloak from "next-auth/providers/keycloak";
import { customFetch } from "@auth/core";
const issuer = process.env.OIDC_ISSUER;
export const { handlers, signIn, signOut } = NextAuth({
  trustHost: true,
  secret: process.env.RG_SECRET,
  providers: issuer
    ? [
        Keycloak({
          issuer,
          clientId: "rg-web",
          clientSecret: process.env.KEYCLOAK_SECRET,
          checks: ["pkce", "state"],
          authorization: { params: { prompt: "login" } },
          [customFetch](url, init) {
            return fetch(
              String(url).replace(issuer, process.env.OIDC_INTERNAL || issuer),
              init,
            );
          },
        }),
      ]
    : [],
  session: { strategy: "jwt", maxAge: 3600 },
  callbacks: {
    jwt({ token, account }) {
      if (account) token.access = account.access_token;
      return token;
    },
  },
});
