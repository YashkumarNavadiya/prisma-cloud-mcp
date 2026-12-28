import json
import os
from unittest.mock import MagicMock, patch
from prisma_cloud_mcp.server import TOOLS, handle_rpc_request


def test_prisma_mocked():
    assert len(TOOLS) == 4
    os.environ["PRISMA_TOKEN"] = "jwt-token"
    mock_resp = MagicMock()
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.read.return_value = json.dumps([{"accountId": "123", "name": "prod-aws"}]).encode("utf-8")
    with patch("prisma_cloud_mcp.server.urllib.request.urlopen", return_value=mock_resp):
        res = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "prisma_cspm", "arguments": {"action": "list_cloud_accounts"}}})
        assert json.loads(res["result"]["content"][0]["text"])[0]["name"] == "prod-aws"
