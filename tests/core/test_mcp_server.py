import asyncio
import json
from council_manager.mcp_server import mcp


EXPECTED_TOOLS = {
    "list_projects",
    "init_project",
    "get_context",
    "list_teams",
    "upsert_team",
    "add_standard",
    "list_standards",
    "remove_standard",
    "create_proposal",
    "record_deliberation",
    "ratify_proposal",
    "list_proposals",
    "get_proposal",
    "list_decisions",
    "list_roadmap",
    "update_roadmap",
    "import_csv",
    "export_csv",
}


def test_mcp_tools_registered():
    tools = asyncio.run(mcp.list_tools())
    tool_names = {t.name for t in tools}
    assert EXPECTED_TOOLS.issubset(tool_names)


def test_mcp_tool_execution_flow():
    init_res = asyncio.run(
        mcp.call_tool("init_project", {"project_name": "mcp_demo", "template": "software"})
    )
    assert not getattr(init_res, "is_error", False)

    std_res = asyncio.run(
        mcp.call_tool(
            "add_standard",
            {
                "project_name": "mcp_demo",
                "title": "Zero Warnings",
                "rule": "Code must emit zero deprecation warnings.",
                "category": "quality",
                "severity": "MUST",
            },
        )
    )
    assert not getattr(std_res, "is_error", False)

    ctx_res = asyncio.run(mcp.call_tool("get_context", {"project_name": "mcp_demo"}))
    ctx_text = "".join(
        getattr(block, "text", str(block)) for block in ctx_res.content
    )
    assert "Zero Warnings" in ctx_text
    assert "Team G (Contrarians" in ctx_text

    prop_res = asyncio.run(
        mcp.call_tool(
            "create_proposal",
            {
                "project_name": "mcp_demo",
                "topic": "Logging Format",
                "description": "Select logging format",
                "options": ["Structured JSON", "Plain text (Contrarian)"],
            },
        )
    )
    prop_payload = json.loads(prop_res.content[0].text)
    assert prop_payload["id"] == "DEC-001"
    assert prop_payload["status"] == "DELIBERATION_PENDING"

    delib_res = asyncio.run(
        mcp.call_tool(
            "record_deliberation",
            {
                "project_name": "mcp_demo",
                "proposal_id": "DEC-001",
                "rationales": [
                    {
                        "team_id": "G",
                        "stance": "Plain text (Contrarian)",
                        "motivation": "Easier for humans to read locally",
                        "suggestion": "Plain text by default",
                    }
                ],
                "votes": [
                    {
                        "team_id": "G",
                        "vote": "Plain text (Contrarian)",
                        "rationale": "Simplicity",
                    }
                ],
                "mode": "single_agent",
            },
        )
    )
    delib_payload = json.loads(delib_res.content[0].text)
    assert delib_payload["status"] == "RATIFICATION_PENDING"

    ratify_res = asyncio.run(
        mcp.call_tool(
            "ratify_proposal",
            {
                "project_name": "mcp_demo",
                "proposal_id": "DEC-001",
                "decision_option": "Plain text (Contrarian)",
                "human_ratified": True,
            },
        )
    )
    ratify_payload = json.loads(ratify_res.content[0].text)
    assert ratify_payload["status"] == "RATIFIED"
