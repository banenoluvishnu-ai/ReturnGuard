import { NextResponse } from "next/server";
import { getToken } from "next-auth/jwt";
import { SignJWT, jwtVerify } from "jose";
const demos = {
  reviewer: ["reviewer01", "Nisha Kapoor"],
  customer: ["buyer", "Aarav Rao"],
  admin: ["admin01", "Dev Malhotra"],
};
const fail = (detail, status) => NextResponse.json({ detail }, { status });
async function handle(req, ctx) {
  const path = (await ctx.params).path.join("/"),
    writing = req.method === "POST",
    origin = process.env.WEB_ORIGIN || "http://localhost:3000";
  if (
    writing &&
    (req.headers.get("origin") !== origin || req.headers.get("x-rg") !== "1")
  )
    return fail("Origin check failed", 403);
  if (!process.env.RG_SECRET || process.env.RG_SECRET.length < 32)
    return fail("Missing RG_SECRET", 503);
  let access;
  if (process.env.OIDC_ISSUER) {
    const token = await getToken({
      req,
      secret: process.env.RG_SECRET,
      secureCookie: origin.startsWith("https:"),
    });
    if (!token?.access) return fail("Sign in", 401);
    access = token.access;
  } else {
    const secret = new TextEncoder().encode(process.env.RG_SECRET);
    let role = "reviewer";
    const existing = req.cookies.get("rg-demo")?.value;
    if (existing) {
      try {
        role = (
          await jwtVerify(existing, secret, {
            algorithms: ["HS256"],
            audience: "rg-demo",
          })
        ).payload.role;
      } catch {}
    }
    if (path === "switch" && writing) {
      role = (await req.json()).role;
      if (!Object.hasOwn(demos, role)) return fail("Unknown role", 400);
      const res = NextResponse.json({ role });
      const cookie = await new SignJWT({ role })
        .setProtectedHeader({ alg: "HS256" })
        .setAudience("rg-demo")
        .setExpirationTime("8h")
        .sign(secret);
      res.cookies.set("rg-demo", cookie, {
        httpOnly: true,
        sameSite: "strict",
        path: "/",
        secure: origin.startsWith("https:"),
      });
      return res;
    }
    const [id, name] = demos[role];
    access = await new SignJWT({ role, name })
      .setProtectedHeader({ alg: "HS256" })
      .setSubject(id)
      .setIssuer("rg-web")
      .setAudience("returnguard-api")
      .setIssuedAt()
      .setExpirationTime("90s")
      .sign(secret);
  }
  if (
    !/^(desk|orders|returns|ticket|ledger|returns\/RG-[A-F0-9]+\/(photo|audit|decision))$/.test(
      path,
    )
  )
    return fail("Unknown endpoint", 404);
  if (Number(req.headers.get("content-length")) > 4210000)
    return fail("File too large", 413);
  const body = writing ? await req.text() : undefined;
  if (body?.length > 4210000) return fail("File too large", 413);
  try {
    const upstream = await fetch(
      (process.env.API_BASE || "http://127.0.0.1:8000") + "/v1/" + path,
      {
        method: req.method,
        headers: {
          authorization: "Bearer " + access,
          "content-type": "application/json",
        },
        body,
        cache: "no-store",
      },
    );
    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "content-type":
          upstream.headers.get("content-type") || "application/json",
        "cache-control": "private, no-store",
      },
    });
  } catch {
    return fail("The API is starting. Please retry.", 503);
  }
}
export { handle as GET, handle as POST };
