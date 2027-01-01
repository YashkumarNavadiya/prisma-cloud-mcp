from __future__ import annotations

import argparse
import json
import logging
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from prisma_cloud_mcp.http_transport import serve_http

from prisma_cloud_mcp.oauth_pkce import TokenStore, is_token_expired, login_with_pkce, refresh_access_token

logger = logging.getLogger("prisma_cloud_mcp")


TOOLS: list[dict[str, Any]] = [
    {
        "name": "prisma_status",
        "description": "Authenticate and check Prisma Cloud API connectivity",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "prisma_cspm",
        "description": "CSPM ops: list_alerts, get_alert, dismiss_alerts, list_policies, list_compliance_standards, rql_search, list_cloud_accounts, asset_inventory",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "list_alerts",
                        "get_alert",
                        "dismiss_alerts",
                        "list_policies",
                        "list_compliance_standards",
                        "rql_search",
                        "list_cloud_accounts",
                        "asset_inventory"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "prisma_compute",
        "description": "Compute/CWPP ops: list_vulnerabilities, list_containers, list_hosts, list_registry_images",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "list_vulnerabilities",
                        "list_containers",
                        "list_hosts",
                        "list_registry_images"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "prisma_batch",
        "description": "Execute multiple prisma_cspm or prisma_compute steps in one MCP call",
        "inputSchema": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                }
            },
            "required": [
                "steps"
            ]
        }
    },
    {
        "name": "prisma_oauth",
        "description": "Manage optional OAuth 2.1 + PKCE SSO authentication for prisma-cloud-mcp (status, login, logout)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "status",
                        "login",
                        "logout"
                    ],
                    "description": "OAuth action to perform"
                },
                "scope": {
                    "type": "string",
                    "description": "Optional OAuth scopes (defaults to openid profile email)"
                }
            },
            "required": [
                "action"
            ]
        }
    }
]

def _oauth_token_store() -> TokenStore:
    custom = os.environ.get("PRISMA_OAUTH_TOKEN_FILE", "").strip()
    path = Path(custom).expanduser() if custom else Path.home() / ".config" / "prisma-cloud-mcp" / "oauth_token.json"
    return TokenStore(path)


def _get_config() -> tuple[str, ssl.SSLContext]:
    base_url = os.environ.get("PRISMA_API_URL", "https://api.prismacloud.io").strip().rstrip("/")
    if not (base_url.startswith("https://") or base_url.startswith("http://")):
        raise ValueError("PRISMA_API_URL must start with https:// or http://")
    verify = os.environ.get("PRISMA_VERIFY_SSL", "true").strip().lower() not in ("0", "false", "no")
    ctx = ssl.create_default_context()
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return base_url, ctx


def _login(base_url: str, ctx: ssl.SSLContext) -> str:
    jwt = os.environ.get("PRISMA_TOKEN", "").strip()
    if jwt:
        return jwt
    ak = os.environ.get("PRISMA_ACCESS_KEY", "").strip()
    sk = os.environ.get("PRISMA_SECRET_KEY", "").strip()
    if not ak or not sk:
        raise RuntimeError("Set PRISMA_TOKEN or PRISMA_ACCESS_KEY + PRISMA_SECRET_KEY")
    req = urllib.request.Request(  # nosec B310 - validated http/https scheme
        f"{base_url}/login",
        data=json.dumps({"username": ak, "password": sk}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:  # nosec B310
        data = json.loads(resp.read().decode("utf-8"))
        token = data.get("token", "")
        if not token:
            raise RuntimeError("Prisma Cloud /login did not return a token")
        return token


def _prisma_request(path: str, method: str = "GET", payload: dict[str, Any] | None = None, base_override: str | None = None) -> Any:
    base_url, ctx = _get_config()
    token = _login(base_url, ctx)
    target_base = (base_override or base_url).rstrip("/")
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(  # nosec B310 - validated http/https scheme
        f"{target_base}{path}",
        data=data,
        headers={"Accept": "application/json", "Content-Type": "application/json", "x-redlock-auth": token},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=60) as resp:  # nosec B310
            raw = resp.read().decode("utf-8").strip()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Prisma Cloud HTTP {exc.code}: {body}") from exc


def _dispatch_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "prisma_status":
        accts = _prisma_request("/cloud")
        return {"connected": True, "cloud_accounts": len(accts) if isinstance(accts, list) else 0}

    if name == "prisma_cspm":
        act = args["action"]
        p = args.get("params", {})
        limit = int(p.get("limit", 50))
        if act == "list_alerts":
            body = {"limit": limit, "detailed": bool(p.get("detailed", False))}
            if "filters" in p:
                body["filters"] = p["filters"]
            return _prisma_request("/alert", method="POST", payload=body)
        if act == "get_alert":
            aid = urllib.parse.quote(str(p["alert_id"]), safe="")
            return _prisma_request(f"/alert/{aid}")
        if act == "dismiss_alerts":
            if not p.get("confirm"):
                raise ValueError("dismiss_alerts requires params.confirm=true")
            return _prisma_request("/alert/dismiss", method="POST", payload={"alerts": p["alert_ids"], "dismissalNote": p.get("note", "Dismissed via MCP")})
        if act == "list_policies":
            return _prisma_request("/v2/policy")
        if act == "list_compliance_standards":
            return _prisma_request("/compliance")
        if act == "rql_search":
            return _prisma_request("/search/config", method="POST", payload={"query": str(p["query"]), "limit": limit})
        if act == "list_cloud_accounts":
            return _prisma_request("/cloud")
        if act == "asset_inventory":
            return _prisma_request("/v2/inventory", method="POST", payload={"limit": limit})
        raise ValueError(f"Unknown CSPM action: {act}")

    if name == "prisma_compute":
        act = args["action"]
        p = args.get("params", {})
        limit = int(p.get("limit", 50))
        comp_url = os.environ.get("PRISMA_COMPUTE_URL", "").strip() or None
        if act == "list_vulnerabilities":
            return _prisma_request(f"/api/v1/stats/vulnerabilities?limit={limit}", base_override=comp_url)
        if act == "list_containers":
            return _prisma_request(f"/api/v1/containers?limit={limit}", base_override=comp_url)
        if act == "list_hosts":
            return _prisma_request(f"/api/v1/hosts?limit={limit}", base_override=comp_url)
        if act == "list_registry_images":
            return _prisma_request(f"/api/v1/registry?limit={limit}", base_override=comp_url)
        raise ValueError(f"Unknown Compute action: {act}")

    if name == "prisma_oauth":
        act = args["action"]
        store = _oauth_token_store()
        if act == "status":
            tok = store.load()
            return {
                "has_cached_token": bool(tok and tok.get("access_token")),
                "expired": is_token_expired(tok) if tok else True,
                "oauth_configured": bool(os.environ.get("PRISMA_OAUTH_CLIENT_ID") and os.environ.get("PRISMA_OAUTH_AUTH_URL") and os.environ.get("PRISMA_OAUTH_TOKEN_URL")),
                "token_file": str(store.path),
            }
        if act == "logout":
            store.clear()
            return {"logged_out": True}
        if act == "login":
            cid = os.environ.get("PRISMA_OAUTH_CLIENT_ID", "").strip()
            aurl = os.environ.get("PRISMA_OAUTH_AUTH_URL", "").strip()
            turl = os.environ.get("PRISMA_OAUTH_TOKEN_URL", "").strip()
            if not (cid and aurl and turl):
                raise RuntimeError("Set PRISMA_OAUTH_CLIENT_ID, PRISMA_OAUTH_AUTH_URL, and PRISMA_OAUTH_TOKEN_URL")
            scope = str(args.get("scope") or os.environ.get("PRISMA_OAUTH_SCOPE") or "openid profile email")
            tok = login_with_pkce(auth_url=aurl, token_url=turl, client_id=cid, scope=scope, store=store)
            return {"logged_in": True, "has_refresh_token": bool(tok.get("refresh_token")), "expires_in": tok.get("expires_in")}
        raise ValueError(f"Unknown oauth action: {act}")

    if name == "prisma_batch":
        results = []
        for idx, step in enumerate(args.get("steps", [])):
            tname = step.get("tool", "")
            if tname == "prisma_batch":
                raise ValueError("Nested prisma_batch not allowed")
            results.append({"step": idx, "tool": tname, "result": _dispatch_tool(tname, step.get("args", {}))})
        return {"completed": len(results), "results": results}

    raise ValueError(f"Unknown tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}, "prompts": {}, "resources": {}}, "serverInfo": {"name": "prisma-cloud-mcp", "version": "0.1.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": [{"name": "cspm_audit", "description": "List open high-severity Prisma Cloud alerts and compliance posture", "arguments": []}]}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": [{"uri": "prisma://capabilities", "name": "Prisma Cloud MCP Capabilities", "mimeType": "application/json"}]}}
    if method == "resources/read":
        uri = str((req.get("params") or {}).get("uri") or "")
        if uri == "prisma://capabilities":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps({"tools": [t["name"] for t in TOOLS]})}]}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}}
    if method == "tools/call":
        params = req.get("params", {})
        try:
            res = _dispatch_tool(params.get("name", ""), params.get("arguments", {}))
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        except Exception as exc:
            logger.exception("Tool failed")
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}]}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--http", action="store_true", help="Run Streamable HTTP transport instead of stdio")
    parser.add_argument("--host", default=os.environ.get("MCP_HTTP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MCP_HTTP_PORT", "8000")))
    args, _ = parser.parse_known_args()
    if args.http or os.environ.get("MCP_TRANSPORT", "").strip().lower() == "http":
        serve_http(server_name="prisma-cloud-mcp", tools_count=len(TOOLS), rpc_handler=handle_rpc_request, host=args.host, port=args.port)
        return
    logging.basicConfig(stream=sys.stderr, level=getattr(logging, os.environ.get("LOG_LEVEL", "WARNING").upper(), logging.WARNING))
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
