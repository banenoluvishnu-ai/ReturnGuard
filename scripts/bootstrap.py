import json
import secrets
from pathlib import Path


def configure():
    output = Path(".generated")
    output.mkdir(exist_ok=True)
    path = Path(".stack.env")
    if not path.exists():
        names = [
            "RG_SECRET",
            "PG_PASSWORD",
            "S3_PASSWORD",
            "KC_PASSWORD",
            "KEYCLOAK_SECRET",
            "VAULT_TOKEN",
            "GRAFANA_PASSWORD",
            "LF_AUTH",
            "LF_SALT",
            "LF_ENCRYPT",
            "LF_PUBLIC",
            "LF_SECRET",
            "CF_SECRET",
        ]
        path.write_text(
            "".join(f"{key}={secrets.token_hex(32)}\n" for key in names)
            + "DEMO_PASSWORD=Rg-"
            + secrets.token_urlsafe(11)
            + "!4\n",
            encoding="utf8",
        )
    env = dict(
        line.split("=", 1)
        for line in path.read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    accounts = [
        ("customer", "Aarav", "Rao", "buyer"),
        ("reviewer", "Nisha", "Kapoor", "reviewer01"),
        ("admin", "Dev", "Malhotra", "admin01"),
    ]
    users = [
        dict(
            id=uid,
            username=role,
            firstName=first,
            lastName=last,
            email=role + "@returnguard.test",
            emailVerified=True,
            enabled=True,
            realmRoles=[role],
            credentials=[
                dict(type="password", value=env["DEMO_PASSWORD"], temporary=False)
            ],
        )
        for role, first, last, uid in accounts
    ]
    client = dict(
        clientId="rg-web",
        enabled=True,
        secret=env["KEYCLOAK_SECRET"],
        protocol="openid-connect",
        publicClient=False,
        standardFlowEnabled=True,
        directAccessGrantsEnabled=False,
        redirectUris=["http://localhost:3000/api/auth/callback/keycloak"],
        webOrigins=["http://localhost:3000"],
        attributes={"pkce.code.challenge.method": "S256"},
        defaultClientScopes=["roles", "profile", "email", "web-origins"],
        protocolMappers=[
            dict(
                name="api-audience",
                protocol="openid-connect",
                protocolMapper="oidc-audience-mapper",
                config={
                    "included.custom.audience": "returnguard-api",
                    "access.token.claim": "true",
                    "id.token.claim": "false",
                },
            )
        ],
    )
    realm = dict(
        realm="returnguard",
        enabled=True,
        sslRequired="none",
        registrationAllowed=False,
        accessTokenLifespan=3600,
        roles={"realm": [{"name": role} for role, *_ in accounts]},
        users=users,
        clients=[client],
    )
    (output / "realm.json").write_text(json.dumps(realm, indent=2))
    print(
        "Local demo only. Login as customer, reviewer or admin. See DEMO_PASSWORD in .stack.env."
    )
