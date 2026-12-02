import importlib.util
from pathlib import Path
from google.adk.tools.mcp_tool import MCPToolset, StreamableHTTPConnectionParams

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ADK_APP_PATH = PROJECT_ROOT / (
    "adk-service/app.py" 
    if (PROJECT_ROOT / "adk-service/app.py").exists() 
    else "adk_service/app.py"
)

spec = importlib.util.spec_from_file_location("happy_math_adk_app", ADK_APP_PATH)
assert spec and spec.loader
adk_app_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adk_app_mod)

toolset = MCPToolset(
    connection_params=StreamableHTTPConnectionParams(url=adk_app_mod.MCP_SERVER_URL)
)
root_agent = adk_app_mod.build_multi_agent_system(toolset)