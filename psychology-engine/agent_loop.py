"""
Psychology Engine — Agent Loop

Runs continuously (every 30 seconds), reads ONLY NEW behavior heuristics
since the last evaluation from PostgreSQL, sends them to Ollama (Gemma) to
classify the cognitive state, then fires REAL HTTP calls to the RAG listener
on port 5001 for each state.

States and their actions:
  SKIMMING    → POST /mcp/tool_request_knowledge_check  → RAG generates a quiz popup
  CONFUSION   → POST /mcp/tool_summarize_on_dwell       → RAG generates a simplified explanation
  FATIGUE     → POST /mcp/tool_pomodoro_break           → Frontend shows Pomodoro break suggestion
  DISTRACTED  → POST /mcp/tool_reengage                 → Frontend shows Welcome Back + focus goal
  DEEP_WORK   → POST /mcp/tool_preservation_mode        → Frontend hides sidebars for focus
"""

import os
import time
import requests
from datetime import datetime, timezone
from app import create_app
from models import db, BehaviorHeuristic, FocusMilestone
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL   = os.getenv("OLLAMA_URL",   "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
RAG_BASE_URL = os.getenv("RAG_URL",      "http://localhost:5001")

LOOP_INTERVAL = 30  # seconds — non-overlapping evaluation windows


def evaluate_cognitive_state(heuristics):
    """
    Aggregate all heuristics since the last evaluation and ask the LLM to classify
    the student's cognitive state as one of:
    CONFUSION, SKIMMING, DISTRACTED, DEEP_WORK, or FATIGUE.
    """
    total_fast_scrolls = sum(h.fast_scroll_count      for h in heuristics)
    total_tab_blurs    = sum(h.tab_blur_count          for h in heuristics)
    total_high_dwells  = sum(h.high_dwell_count        for h in heuristics)
    total_rapid_mice   = sum(h.rapid_mouse_count       for h in heuristics)
    total_scroll_rev   = sum(h.scroll_reversal_count   for h in heuristics)
    total_text_selects = sum(h.text_select_count       for h in heuristics)
    total_idle         = sum(h.idle_count              for h in heuristics)
    total_off_task_s   = sum(h.off_task_duration_s     for h in heuristics)
    total_session_s    = sum(h.session_duration_s      for h in heuristics)

    avg_dwell = (
        sum(h.average_dwell_time for h in heuristics) / len(heuristics)
        if heuristics else 0.0
    )

    prompt = f"""You are an expert cognitive psychology AI monitoring a student's learning session.
Based on the following interaction data since the last check, determine their cognitive state.

Interaction Data:
- Fast Scrolls (skipping content): {total_fast_scrolls}
- Scroll Reversals (going back up to re-read): {total_scroll_rev}
- High Dwell Times (stuck on one paragraph >90s): {total_high_dwells}
- Tab Blurs (leaving the tab): {total_tab_blurs}
- Off-Task Duration (total seconds tab was hidden): {total_off_task_s:.0f}s
- Rapid/Erratic Mouse Movements (frustration): {total_rapid_mice}
- Idle Events (no input for >90s; AFK): {total_idle}
- Text Selections (highlighting text; deep engagement): {total_text_selects}
- Average Dwell Time per batch (seconds): {avg_dwell:.1f}
- Estimated Session Duration (seconds): {total_session_s:.0f}s

CRITICAL SCORING RULES:
1. CONFUSION: MUST have Scroll Reversals > 0 OR High Dwells > 0.
2. SKIMMING: MUST have Fast Scrolls > 0. (Do NOT classify as skimming just because session duration or dwell time is low; fast scrolls are required).
3. DISTRACTED: MUST have Tab Blurs > 0 OR Off-Task Duration > 0.
4. FATIGUE: MUST have Idle Events > 0 OR Session Duration > 2700s.
5. DEEP_WORK (Default): If none of the above explicit triggers (Fast scrolls, Tab blurs, Scroll reversals, Idle events, High dwells) are present > 0, you MUST default to DEEP_WORK. Text selections are a strong confirmation of DEEP_WORK.
6. If multiple triggers exist, choose the most prominent one.
Choose exactly one state from: [CONFUSION, SKIMMING, DISTRACTED, DEEP_WORK, FATIGUE]
Provide a single sentence of reasoning.

Respond in exactly this format:
STATE: <chosen state>
REASONING: <one sentence>
"""

    try:
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if not gemini_api_key:
            # Fallback to Ollama if no Gemini Key
            response = requests.post(OLLAMA_URL, json={
                "model":  OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            }, timeout=60)
            response.raise_for_status()
            output = response.json().get("response", "")
        else:
            # Use Gemini API for better reasoning
            from google import genai
            client = genai.Client(api_key=gemini_api_key)
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            output = response.text

        state     = "UNKNOWN"
        reasoning = output.strip()

        for line in output.split('\n'):
            line = line.strip()
            if line.upper().startswith("STATE:"):
                raw = line.split(":", 1)[1].strip().upper()
                for known in ("CONFUSION", "SKIMMING", "DISTRACTED", "DEEP_WORK", "FATIGUE"):
                    if known in raw:
                        state = known
                        break
            elif line.upper().startswith("REASONING:"):
                reasoning = line.split(":", 1)[1].strip()

        # Extra safety fallback just in case
        if state == "UNKNOWN" and "DEEP_WORK" in output.upper():
            state = "DEEP_WORK"

        return state, reasoning

    except Exception as e:
        print(f"  [ERROR] LLM inference failed: {e}")
        return "UNKNOWN", str(e)



def compute_confidence(state: str, heuristics) -> int:
    """
    State-aware confidence scoring.
    - DEEP_WORK: low aberrant signals + high engagement = high confidence (inverted)
    - Other states: high relevant signals = high confidence (forward)
    """
    total_aberrant = sum([
        sum(h.fast_scroll_count    for h in heuristics),
        sum(h.tab_blur_count       for h in heuristics),
        sum(h.high_dwell_count     for h in heuristics),
        sum(h.rapid_mouse_count    for h in heuristics),
        sum(h.idle_count           for h in heuristics),
    ])
    total_engagement = sum([
        sum(h.text_select_count    for h in heuristics),
        sum(h.scroll_reversal_count for h in heuristics),
    ])

    if state == "UNKNOWN":
        return 20
    elif state == "DEEP_WORK":
        # Fewer aberrant signals + more engagement = more confident in DEEP_WORK
        base = 85 - min(total_aberrant * 8, 35) + min(total_engagement * 5, 15)
        return max(50, min(95, base))
    else:
        # More signals relevant to the non-DEEP_WORK state = more confident
        return min(55 + (total_aberrant * 6), 95)


def trigger_intervention(state: str, reasoning: str, heuristics):
    """
    Fire the appropriate HTTP call to the RAG listener based on cognitive state.
    """
    print(f"\n  ─── AGENT ACTION: {state} ───")

    if state == "SKIMMING":
        # Quick knowledge check on the content they skipped
        payload = {
            "context_target": "the main topics the student is currently reading about",
            "reasoning": reasoning,
        }
        try:
            resp = requests.post(
                f"{RAG_BASE_URL}/mcp/tool_request_knowledge_check",
                json=payload, timeout=120,
            )
            if resp.status_code == 200:
                print(f"  [✓] Knowledge check quiz generated by RAG pipeline.")
            else:
                print(f"  [✗] RAG pipeline error {resp.status_code}: {resp.text[:200]}")
        except requests.exceptions.ConnectionError:
            print(f"  [✗] Cannot reach RAG listener at {RAG_BASE_URL} — is listener.py running?")
        except Exception as e:
            print(f"  [✗] Knowledge check call failed: {e}")

    elif state == "CONFUSION":
        # 'In a Nutshell' simplification of the stuck content
        payload = {
            "text_snippet": "the concept the student appears to be stuck on",
            "reasoning": reasoning,
        }
        try:
            resp = requests.post(
                f"{RAG_BASE_URL}/mcp/tool_summarize_on_dwell",
                json=payload, timeout=90,
            )
            if resp.status_code == 200:
                print(f"  [✓] 'In a Nutshell' simplification sent to frontend via RAG listener.")
            else:
                print(f"  [✗] RAG listener error {resp.status_code}: {resp.text[:200]}")
        except requests.exceptions.ConnectionError:
            print(f"  [✗] Cannot reach RAG listener at {RAG_BASE_URL} — is listener.py running?")
        except Exception as e:
            print(f"  [✗] Summarize on dwell call failed: {e}")

    elif state == "DISTRACTED":
        # Welcome Back re-engagement with summary + micro focus goal
        total_off_task = sum(h.off_task_duration_s for h in heuristics)
        payload = {
            "off_task_duration_s": round(total_off_task, 0),
            "focus_goal": "Finish the next section you were reading",
            "reasoning": reasoning,
        }
        try:
            resp = requests.post(
                f"{RAG_BASE_URL}/mcp/tool_reengage",
                json=payload, timeout=90,
            )
            if resp.status_code == 200:
                print(f"  [✓] Welcome Back re-engagement message sent to frontend.")
            else:
                print(f"  [✗] RAG listener error {resp.status_code}: {resp.text[:200]}")
        except requests.exceptions.ConnectionError:
            print(f"  [✗] Cannot reach RAG listener at {RAG_BASE_URL} — is listener.py running?")
        except Exception as e:
            print(f"  [✗] Re-engage call failed: {e}")

    elif state == "FATIGUE":
        # Proactive Pomodoro break suggestion
        total_session_s = sum(h.session_duration_s for h in heuristics)
        payload = {
            "session_duration_s": round(total_session_s, 0),
            "reasoning": reasoning,
        }
        try:
            resp = requests.post(
                f"{RAG_BASE_URL}/mcp/tool_pomodoro_break",
                json=payload, timeout=10,
            )
            if resp.status_code == 200:
                print(f"  [✓] Pomodoro break suggestion sent to frontend.")
            else:
                print(f"  [✗] RAG listener error {resp.status_code}: {resp.text[:200]}")
        except requests.exceptions.ConnectionError:
            print(f"  [✗] Cannot reach RAG listener at {RAG_BASE_URL} — is listener.py running?")
        except Exception as e:
            print(f"  [✗] Pomodoro break call failed: {e}")

    elif state == "DEEP_WORK":
        # Preservation Mode — hide sidebars/notifications for uninterrupted focus
        payload = {"reasoning": reasoning}
        try:
            resp = requests.post(
                f"{RAG_BASE_URL}/mcp/tool_preservation_mode",
                json=payload, timeout=10,
            )
            if resp.status_code == 200:
                print(f"  [✓] Preservation Mode activated — sidebars hidden for focus.")
            else:
                print(f"  [✗] Preservation mode error {resp.status_code}: {resp.text[:200]}")
        except requests.exceptions.ConnectionError:
            print(f"  [✗] Cannot reach RAG listener at {RAG_BASE_URL} — is listener.py running?")
        except Exception as e:
            print(f"  [✗] Preservation mode call failed: {e}")

    else:
        print(f"  [?] Unknown state '{state}' — no intervention triggered.")

    print(f"  Reasoning: {reasoning}")
    print(f"  ───────────────────────────────\n")


def run_agent_loop():
    app = create_app()
    with app.app_context():
        print("="*58)
        print(" Psychology Engine — Agent Loop Started")
        print(f" Model:    {OLLAMA_MODEL}")
        print(f" RAG URL:  {RAG_BASE_URL}")
        print(f" Interval: every {LOOP_INTERVAL}s (non-overlapping windows)")
        print(f" States:   CONFUSION | SKIMMING | DISTRACTED | DEEP_WORK | FATIGUE")
        print("="*58 + "\n")

        # Track last evaluation timestamp to prevent overlapping data windows
        last_evaluated_at = datetime.now(timezone.utc)

        while True:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Running cognitive evaluation…")
            now = datetime.now(timezone.utc)

            # Only read NEW heuristics since the last evaluation (no overlap)
            recent_heuristics = BehaviorHeuristic.query.filter(
                BehaviorHeuristic.timestamp >= last_evaluated_at
            ).all()

            if recent_heuristics:
                print(f"  Found {len(recent_heuristics)} new heuristic batch(es). Querying LLM…")
                state, reasoning = evaluate_cognitive_state(recent_heuristics)
                print(f"  Deduced State: [{state}] | {reasoning}")

                # State-aware confidence scoring
                confidence = compute_confidence(state, recent_heuristics)

                # Log milestone
                milestone = FocusMilestone(
                    session_id=recent_heuristics[-1].session_id,
                    cognitive_state=state,
                    llm_reasoning=reasoning,
                    confidence_score=confidence,
                )
                db.session.add(milestone)
                db.session.commit()
                print(f"  Milestone saved (confidence: {confidence}%)")

                # Fire intervention for all known states
                if state != "UNKNOWN":
                    trigger_intervention(state, reasoning, recent_heuristics)

            else:
                print("  No new behavioral data since last evaluation — waiting for frontend events.")

            # Advance the window to now so next cycle reads only fresh data
            last_evaluated_at = now
            time.sleep(LOOP_INTERVAL)


if __name__ == "__main__":
    run_agent_loop()
