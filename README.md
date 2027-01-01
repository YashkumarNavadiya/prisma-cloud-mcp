# prisma-cloud-mcp

[![Prisma Cloud MCP server](https://mcprush.com/badge/prisma-cloud-mcp/card.svg)](https://mcprush.com/to/prisma-cloud-mcp?ref=badge)

[![PyPI](https://img.shields.io/pypi/v/prisma-cloud-mcp.svg)](https://pypi.org/project/prisma-cloud-mcp/) [![CI](https://github.com/YashkumarNavadiya/prisma-cloud-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/prisma-cloud-mcp/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![MCP Registry](https://img.shields.io/badge/MCP_Registry-Published-38bdf8.svg)](https://registry.modelcontextprotocol.io/)

Token-efficient, zero-dependency Model Context Protocol (MCP) server for Palo Alto Prisma Cloud CSPM & Compute CNAPP API

## Highlights

- **Zero runtime dependencies** — pure Python standard library (`urllib`, `json`, `subprocess`, `ssl`), minimal supply-chain footprint.
- **Token-efficient output** — compact structured JSON responses designed to conserve LLM context.
- **Dual transport** — `stdio` (default for desktop clients) and `--http` (Streamable HTTP on `127.0.0.1:8000/mcp`).
- **Token-first + optional Enterprise SSO** — works immediately with static API tokens, with optional OAuth 2.1 + PKCE (`0600` local token cache).

## Quickstart & Client Configuration

### Claude Desktop / Cursor / VS Code (`uvx`)

```json
{
  "mcpServers": {
    "prisma-cloud": {
      "command": "uvx",
      "args": [
        "prisma-cloud-mcp"
      ],
      "env": {
        "PRISMA_ACCESS_KEY": "your-prisma-access-key",
        "PRISMA_API_URL": "your-prisma-api-url"
      }
    }
  }
}
```

### CLI Usage (`pip` / `pipx`)

```bash
pip install prisma-cloud-mcp
prisma-cloud-mcp           # stdio (default)
prisma-cloud-mcp --http    # Streamable HTTP on 127.0.0.1:8000/mcp
```

## Tools (5)

| Tool | Description | Parameters |
|---|---|---|
| `prisma_status` | Authenticate and check Prisma Cloud API connectivity | — |
| `prisma_cspm` | CSPM ops: list_alerts, get_alert, dismiss_alerts, list_policies, list_compliance_standards, rql_search, list_cloud_accounts, asset_inventory | `action`*, `params` |
| `prisma_compute` | Compute/CWPP ops: list_vulnerabilities, list_containers, list_hosts, list_registry_images | `action`*, `params` |
| `prisma_batch` | Execute multiple prisma_cspm or prisma_compute steps in one MCP call | `steps`* |
| `prisma_oauth` | Manage optional OAuth 2.1 + PKCE SSO authentication for prisma-cloud-mcp (status, login, logout) | `action`*, `scope` |

*Parameters marked with `*` are required.*

## Environment Variables

| Variable | Required | Secret | Description |
|---|---|---|---|
| `PRISMA_ACCESS_KEY` | No | Yes | Configuration value for PRISMA_ACCESS_KEY |
| `PRISMA_API_URL` | No | No | Configuration value for PRISMA_API_URL |
| `PRISMA_COMPUTE_URL` | No | No | Configuration value for PRISMA_COMPUTE_URL |
| `PRISMA_SECRET_KEY` | No | Yes | Configuration value for PRISMA_SECRET_KEY |
| `PRISMA_TOKEN` | No | Yes | Configuration value for PRISMA_TOKEN |
| `PRISMA_VERIFY_SSL` | No | No | Configuration value for PRISMA_VERIFY_SSL |
| `PRISMA_OAUTH_CLIENT_ID` | No | No | OAuth 2.1 + PKCE client ID for optional SSO login |
| `PRISMA_OAUTH_AUTH_URL` | No | No | OAuth 2.1 authorization endpoint URL |
| `PRISMA_OAUTH_TOKEN_URL` | No | No | OAuth 2.1 token endpoint URL |
| `PRISMA_OAUTH_TOKEN` | No | Yes | Direct OAuth Bearer token (optional) |

## Enterprise SSO (OAuth 2.1 + PKCE) — Optional

Static API key / token auth remains the **default** — if you configure your standard API token env var, no OAuth setup is required.

For enterprise SSO (Okta, Microsoft Entra ID, Google Workspace, Ping, or native OIDC), configure:

```bash
export PRISMA_CLOUD_OAUTH_CLIENT_ID="your-public-client-id"
export PRISMA_CLOUD_OAUTH_AUTH_URL="https://sso.example.com/oauth2/authorize"
export PRISMA_CLOUD_OAUTH_TOKEN_URL="https://sso.example.com/oauth2/token"
export PRISMA_CLOUD_OAUTH_SCOPE="openid profile email"  # optional
```

Then invoke the `prisma_cloud_oauth` tool with `{"action": "login"}` to complete browser PKCE login (tokens are cached locally with `0600` permissions and auto-refreshed), or pass a gateway-issued token via `PRISMA_CLOUD_OAUTH_TOKEN`.

## Security & License

- Scanned with `bandit` and tested with `pytest` on every commit via GitHub Actions CI.
- Dependabot vulnerability alerts and automated security updates enabled.
- **License:** MIT — see [LICENSE](LICENSE).

<!-- mcp-name: io.github.YashkumarNavadiya/prisma-cloud-mcp -->
