from mcp.server.fastmcp import FastMCP
from app import create_app
from models import db, FocusMilestone

mcp = FastMCP("Psychology Engine")

@mcp.tool()
def tool_adjust_ui(mode: str) -> str:
    """
    Sends a request to the frontend to change visibility. 
    Modes: focus_mode (darker, minimalist), relax_mode.
    """
    print(f"MCP tool_adjust_ui triggers: Adjusting UI to {mode}")
    return f"UI successfully triggered update to {mode}"

@mcp.tool()
def tool_request_knowledge_check(context_target: str) -> str:
    """
    Signals the RAG pipeline to generate a lightweight 1-question popup because the user is skimming.
    """
    print(f"MCP tool_request_knowledge_check triggers: Focus on {context_target}")
    return f"Knowledge check generation requested for {context_target}"

@mcp.tool()
def tool_log_focus_milestone(score: int, state: str) -> str:
    """
    Internal hook to save a 'Peak Performance' tag to the PostgreSQL focus_milestones table.
    """
    app = create_app()
    with app.app_context():
        milestone = FocusMilestone(
            session_id="agent_triggered",
            cognitive_state=state,
            confidence_score=score,
            llm_reasoning="Triggered automatically by MCP tool call"
        )
        db.session.add(milestone)
        db.session.commit()
        print(f"MCP tool_log_focus_milestone triggers: Logged {state} with score {score}")
    return f"Milestone logged: {state} ({score})"

@mcp.tool()
def tool_summarize_on_dwell(text_snippet: str) -> str:
    """
    Fetches a simplified explanation of text when high dwell time logic determines the user is 'stuck'.
    """
    print(f"MCP tool_summarize_on_dwell triggers. Summarizing snippet: {text_snippet[:30]}...")
    return f"Summary placeholder for snippet constraint."

if __name__ == "__main__":
    mcp.run()
