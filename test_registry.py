from backend.shoulder_backend.tools.registry import GLOBAL_TOOL_REGISTRY
import backend.shoulder_backend.tools.tools as tools_module

tools_json = GLOBAL_TOOL_REGISTRY.get_openai_tools()
print("REGISTERED TOOLS:")
for t in tools_json:
    print("-", t["function"]["name"])
