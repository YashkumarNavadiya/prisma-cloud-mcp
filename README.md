# prisma-cloud-mcp

[![Prisma Cloud MCP server](https://mcprush.com/badge/prisma-cloud-mcp/card.svg)](https://mcprush.com/to/prisma-cloud-mcp?ref=badge)

[![CI](https://github.com/YashkumarNavadiya/prisma-cloud-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/prisma-cloud-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Token-efficient, zero-dependency **MCP server for Palo Alto Prisma Cloud** — query CSPM alerts, RQL config search, compliance standards, cloud accounts, and Compute container/host vulnerabilities.

## Installation
```json
{
  "mcpServers": {
    "prisma-cloud": {
      "command": "uvx",
      "args": ["prisma-cloud-mcp"],
      "env": {
        "PRISMA_API_URL": "https://api.prismacloud.io",
        "PRISMA_ACCESS_KEY": "your-access-key",
        "PRISMA_SECRET_KEY": "your-secret-key"
      }
    }
  }
}
```

## License
MIT — see [LICENSE](LICENSE).

---

*Independent community MCP server; not affiliated with Palo Alto Networks.*

<!-- mcp-name: io.github.YashkumarNavadiya/prisma-cloud-mcp -->
