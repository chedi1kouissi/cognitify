"""
RAG Pipeline — Web Listener (Port 5001)

Serves as the RAG HTTP API consumed by the frontend AND receives
intervention webhooks from the Psychology Engine agent loop.

Endpoints:
  POST /ingest                         — Ingest a PDF file
  POST /ask                            — Answer a question
  POST /summarize                      — Summarize ingested documents
  POST /quiz                           — Generate a quiz
  POST /mcp/tool_request_knowledge_check — Webhook from Psychology Engine (SKIMMING)
  POST /mcp/tool_summarize_on_dwell      — Webhook from Psychology Engine (CONFUSION)
  POST /mcp/tool_adjust_ui              — Webhook from Psychology Engine (FATIGUE/RELAX)
  GET  /mcp/latest_intervention         — Frontend polls this to get pending intervention
"""

import os
import argparse
import json
import tempfile
from flask import Flask, request, jsonify
from flask_cors import CORS
from rich.console import Console
from rich.panel import Panel
from app.pipeline import RAGPipeline

app = Flask(__name__)
CORS(app)  # Allow all origins (frontend dev server on 5173)
console = Console()

# Global pipeline instance (initialized at startup)
pipeline: RAGPipeline = None

# ── Latest intervention state (consumed by frontend via polling) ──────────────
# Stored in memory. Expires after 5 minutes to prevent stale replays on page refresh.
_latest_intervention = {
    "intervention": None,    # "knowledge_check" | "summarize_on_dwell" | "reengage" | "preservation_mode" | "pomodoro_break"
    "quiz": None,            # Quiz JSON or explanation string or None
    "intervention_id": None, # Unique ID to prevent duplicate consumption
    "reasoning": None,       # LLM reasoning (for debugging)
    "set_at": None,          # UTC timestamp — used for 5-minute expiry (FIX: Issue 8)
}

import uuid as _uuid
from datetime import datetime as _dt, timezone as _tz

INTERVENTION_TTL_SECONDS = 300  # 5 minutes


def _set_intervention(intervention_type: str, payload=None, reasoning=None):
    """Store a new intervention for the frontend to pick up."""
    _latest_intervention["intervention"] = intervention_type
    _latest_intervention["quiz"] = payload
    _latest_intervention["intervention_id"] = str(_uuid.uuid4())
    _latest_intervention["reasoning"] = reasoning
    _latest_intervention["set_at"] = _dt.now(_tz.utc).isoformat()
    console.print(f"\n[bold magenta]⚡ Intervention set:[/bold magenta] {intervention_type} (id={_latest_intervention['intervention_id'][:8]}…)")


# ── RAG Endpoints (called by Frontend) ───────────────────────────────────────

@app.route('/ingest', methods=['POST'])
def ingest():
    """Ingest a PDF file uploaded via multipart/form-data."""
    if 'file' not in request.files:
        return jsonify({"error": "No file provided. Send as multipart/form-data with key 'file'."}), 400

    f = request.files['file']
    if not f.filename.lower().endswith('.pdf'):
        return jsonify({"error": "Only PDF files are supported."}), 400

    # Save to temp file (pipeline reads from disk)
    suffix = os.path.splitext(f.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        f.save(tmp.name)
        tmp_path = tmp.name

    try:
        count = pipeline.ingest(pdf_path=tmp_path)
        console.print(f"[green]Ingested {count} chunks from {f.filename}[/green]")
        return jsonify({"status": "success", "chunks": count, "filename": f.filename}), 200
    except Exception as e:
        console.print(f"[red]Ingest error:[/red] {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        os.unlink(tmp_path)


@app.route('/ask', methods=['POST'])
def ask():
    """Answer a question using the RAG pipeline."""
    data = request.json or {}
    question = data.get('question', '').strip()
    if not question:
        return jsonify({"error": "No question provided."}), 400

    try:
        answer = pipeline.ask(question)
        return jsonify({"answer": answer}), 200
    except Exception as e:
        console.print(f"[red]Ask error:[/red] {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/summarize', methods=['POST'])
def summarize():
    """Summarize ingested document content."""
    data = request.json or {}
    query = data.get('query', 'Summarize the key topics in this document')
    detail = data.get('detail_level', 'detailed')

    try:
        summary = pipeline.summarize(query=query, detail_level=detail)
        return jsonify({"summary": summary}), 200
    except Exception as e:
        console.print(f"[red]Summarize error:[/red] {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/quiz', methods=['POST'])
def quiz():
    """Generate quiz questions from ingested documents."""
    data = request.json or {}
    topic = data.get('topic', 'the main topics in this document')
    num = data.get('num_questions', 3)

    try:
        quiz_text = pipeline.generate_quiz(topic=topic, num_questions=num)
        return jsonify({"quiz": quiz_text}), 200
    except Exception as e:
        console.print(f"[red]Quiz error:[/red] {e}")
        return jsonify({"error": str(e)}), 500


# ── MCP Webhook Endpoints (called by Psychology Engine agent_loop.py) ─────────

@app.route('/mcp/tool_request_knowledge_check', methods=['POST'])
def handle_knowledge_check():
    """
    Triggered by agent_loop when SKIMMING is detected.
    Generates a 1-question quiz (Quick Knowledge Check) and stores it as the latest intervention.
    """
    data = request.json or {}
    context_target = data.get("context_target", "the main topics in this document")
    reasoning = data.get("reasoning", "")

    console.print(f"\n[bold yellow]⚡ SKIMMING — Knowledge Check ⚡[/bold yellow]")
    console.print(f"[yellow]Topic: {context_target}[/yellow]")

    try:
        quiz_text = pipeline.generate_quiz(topic=context_target, num_questions=1)
        console.print(Panel(quiz_text, title="Intervention Quiz", border_style="cyan"))
        _set_intervention("knowledge_check", quiz_text, reasoning=reasoning)
        return jsonify({"status": "success", "message": "Quiz generated", "quiz": quiz_text}), 200
    except Exception as e:
        console.print(f"[bold red]Quiz generation failed:[/bold red] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/mcp/tool_summarize_on_dwell', methods=['POST'])
def handle_summarize_on_dwell():
    """
    Triggered by agent_loop when CONFUSION is detected.
    Generates a 1-sentence 'In a Nutshell' simplification of the stuck content.
    """
    data = request.json or {}
    text_snippet = data.get("text_snippet", "")
    reasoning = data.get("reasoning", "")

    console.print(f"\n[bold orange]🤔 CONFUSION — 'In a Nutshell' Simplification[/bold orange]")
    console.print(f"Content: {text_snippet[:60]}…")

    try:
        if text_snippet:
            question = f"In one sentence, explain this concept simply for a student: {text_snippet}"
        else:
            question = "What is the most complex concept in this document? Explain it in one sentence as simply as possible."

        explanation = pipeline.ask(question)
        _set_intervention("summarize_on_dwell", explanation, reasoning=reasoning)
        return jsonify({"status": "success", "explanation": explanation}), 200
    except Exception as e:
        console.print(f"[bold red]Summarize on dwell failed:[/bold red] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/mcp/tool_reengage', methods=['POST'])
def handle_reengage():
    """
    Triggered by agent_loop when DISTRACTED is detected.
    Generates a 'Welcome Back' summary and a micro focus goal.
    """
    data = request.json or {}
    off_task_s = data.get("off_task_duration_s", 0)
    focus_goal = data.get("focus_goal", "Continue where you left off")
    reasoning  = data.get("reasoning", "")

    mins_away = int(off_task_s // 60)
    console.print(f"\n[bold cyan]🔄 DISTRACTED — Re-engagement (away {mins_away}m)[/bold cyan]")

    try:
        question = "In 2 sentences, summarize the key idea from the last section of this document, as a reminder for a returning student."
        welcome_back_summary = pipeline.ask(question)
        payload = {
            "welcome_back": welcome_back_summary,
            "focus_goal": focus_goal,
            "away_minutes": mins_away,
        }
        _set_intervention("reengage", payload, reasoning=reasoning)
        return jsonify({"status": "success", "payload": payload}), 200
    except Exception as e:
        console.print(f"[bold red]Re-engage failed:[/bold red] {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/mcp/tool_preservation_mode', methods=['POST'])
def handle_preservation_mode():
    """
    Triggered by agent_loop when DEEP_WORK is detected.
    Signals the frontend to hide sidebars and non-essential UI.
    """
    data = request.json or {}
    reasoning = data.get("reasoning", "")

    console.print(f"\n[bold green]🎯 DEEP_WORK — Preservation Mode activated[/bold green]")
    _set_intervention("preservation_mode", None, reasoning=reasoning)
    return jsonify({"status": "success", "mode": "preservation_mode"}), 200


@app.route('/mcp/tool_pomodoro_break', methods=['POST'])
def handle_pomodoro_break():
    """
    Triggered by agent_loop when FATIGUE is detected.
    Signals the frontend to suggest a 5-minute Pomodoro break.
    """
    data = request.json or {}
    session_s = data.get("session_duration_s", 0)
    reasoning = data.get("reasoning", "")

    mins_studied = int(session_s // 60)
    console.print(f"\n[bold blue]😴 FATIGUE — Pomodoro Break (studied {mins_studied}m)[/bold blue]")
    payload = {"session_minutes": mins_studied, "break_minutes": 5}
    _set_intervention("pomodoro_break", payload, reasoning=reasoning)
    return jsonify({"status": "success", "payload": payload}), 200


# Keep legacy endpoint for backward compatibility
@app.route('/mcp/tool_adjust_ui', methods=['POST'])
def handle_adjust_ui():
    """
    Legacy FATIGUE endpoint — now delegates to pomodoro_break logic.
    Kept for backward compatibility with older agent_loop versions.
    """
    data = request.json or {}
    mode = data.get("mode", "relax_mode")
    reasoning = data.get("reasoning", "")
    _set_intervention(mode, None, reasoning=reasoning)
    return jsonify({"status": "success", "mode": mode}), 200


@app.route('/mcp/latest_intervention', methods=['GET'])
def get_latest_intervention():
    """
    Polled by the frontend every 15 seconds.
    Returns the latest pending intervention. Auto-expires after 5 minutes.
    Frontend deduplicates by intervention_id to avoid replaying on page refresh.
    """
    # FIX: expire interventions older than TTL to prevent stale replays (Issue 8)
    if _latest_intervention["set_at"]:
        try:
            age_s = (_dt.now(_tz.utc) - _dt.fromisoformat(_latest_intervention["set_at"])).total_seconds()
            if age_s > INTERVENTION_TTL_SECONDS:
                # Return an empty response — intervention has expired
                return jsonify({"intervention": None, "quiz": None, "intervention_id": None, "reasoning": None, "set_at": None}), 200
        except Exception:
            pass
    return jsonify(_latest_intervention), 200


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "service": "rag-listener", "port": 5001}), 200


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="RAG Pipeline Web Listener")
    parser.add_argument("--model", type=str, default="gemma3:4b", help="Ollama model name")
    parser.add_argument("--db", type=str, default="./db", help="ChromaDB directory")
    args = parser.parse_args()

    console.print("[bold blue]Starting RAG Pipeline Web Listener on port 5001…[/bold blue]")
    console.print(f"  > Model: {args.model}")
    console.print(f"  > DB:    {args.db}")

    pipeline = RAGPipeline(
        model_path=args.model,
        persist_dir=args.db,
        collection_name="documents"
    )

    console.print("\n[bold green]✓ Pipeline ready. Listening for requests…[/bold green]\n")
    app.run(host='0.0.0.0', port=5001, debug=False)
