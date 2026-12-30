import asyncio
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import OIDC, SECRET, env


@dataclass(frozen=True)
class User:
    id: str
    role: str
    name: str


@lru_cache
def jwks():
    return jwt.PyJWKClient(
        env("JWKS_URL", OIDC + "/protocol/openid-connect/certs"), timeout=5
    )


async def identity(cred: HTTPAuthorizationCredentials = Depends(HTTPBearer())):
    token = cred.credentials
    try:
        if OIDC:
            key = await asyncio.to_thread(jwks().get_signing_key_from_jwt, token)
            body = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                issuer=OIDC,
                audience="returnguard-api",
                options={"require": ["exp", "sub", "iat"]},
            )
            roles = body["realm_access"]["roles"]
        else:
            body = jwt.decode(
                token,
                SECRET,
                algorithms=["HS256"],
                issuer="rg-web",
                audience="returnguard-api",
                options={"require": ["exp", "sub", "iat"]},
            )
            roles = [body["role"]]
        role = next(r for r in ("admin", "reviewer", "customer") if r in roles)
        return User(body["sub"], role, body.get("name", body["sub"])[:80])
    except (jwt.PyJWTError, KeyError, StopIteration, TypeError, ValueError):
        raise HTTPException(401, "Invalid or expired session")


def allow(*roles):
    async def check(user: User = Depends(identity)):
        if user.role not in roles:
            raise HTTPException(403, "This role cannot perform that action")
        return user

    return Depends(check)


customer = allow("customer")
reviewer = allow("reviewer", "admin")
admin = allow("admin")
