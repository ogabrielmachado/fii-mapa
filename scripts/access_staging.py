"""Provisiona somente o Access da homologação. Não envia mensagens de login."""
import getpass
import os
import re

import requests

HOST = "mapafiis.com"
HOSTS = (HOST, "www." + HOST, "fii-mapa-v2-staging.gabrielmachado.workers.dev")
PATHS = {host + path for host in HOSTS for path in ("/admin", "/api/admin")}
NAME = "Mapa FIIs Admin Homologação"


def api(path, payload=None):
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    response = requests.request(
        "POST" if payload else "GET",
        f"https://api.cloudflare.com/client/v4/accounts/{account}/access/{path}",
        headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]},
        json=payload, timeout=20, allow_redirects=False)
    if response.status_code != 200 and response.status_code != 201:
        raise RuntimeError(f"{path.split('/')[0]} HTTP {response.status_code}")
    body = response.json()
    if not body.get("success") or (body.get("result_info") or {}).get("total_pages", 1) > 1:
        raise RuntimeError("Resposta incompleta. Revise o inventário antes de continuar.")
    return body["result"]


def provision(email, call=api):
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("E-mail inválido")
    for app in call("apps"):
        targets = [app.get("domain") or ""] + [d.get("uri","") for d in app.get("destinations",[])]
        if app["name"] == NAME or any(t.startswith(HOSTS) or "*" in t for t in targets):
            raise RuntimeError("Aplicação existente ou sobreposta. Confira as regras manualmente.")
    otp = next((p for p in call("identity_providers") if p["type"] == "onetimepin"), None)
    if not otp:
        otp = call("identity_providers", {"name":"Código por e-mail","type":"onetimepin","config":{}})
    include = [{"email":{"email":email}}]
    app = call("apps", {
        "name":NAME, "type":"self_hosted", "domain":HOST+"/admin",
        "destinations":[{"type":"public","uri":uri} for uri in sorted(PATHS)],
        "allowed_idps":[otp["id"]], "session_duration":"1h", "app_launcher_visible":False,
        "policies":[{"name":"Administrador da homologação","decision":"allow",
                     "precedence":1,"include":include}]
    })
    saved = call("apps/"+app["id"])
    rules = call("apps/"+app["id"]+"/policies")
    if ({d["uri"] for d in saved["destinations"]} != PATHS or
            saved.get("allowed_idps") != [otp["id"]] or len(rules) != 1 or
            rules[0]["decision"] != "allow" or rules[0]["include"] != include):
        raise RuntimeError("Revise a aplicação criada antes de liberar o painel.")


if __name__ == "__main__":
    provision(getpass.getpass("E-mail do administrador: ").strip().lower())
    print("Aplicação e política conferidas. Valide a sessão no navegador.")
