import os
from flask import Flask, request, jsonify
from models import db, RawEvent, BehaviorHeuristic, FocusMilestone
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

def create_app():
    app = Flask(__name__)
    CORS(app)  # Enable CORS for all origins (frontend dev server)
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/cognitive_tutor_db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    with app.app_context():
        db.create_all()

    @app.route('/api/events/batch', methods=['POST'])
    def receive_events_batch():
        data = request.json
        if not data:
            return jsonify({"error": "No JSON payload provided"}), 400

        session_id = data.get('session_id', 'unknown_session')
        events = data.get('events', [])

        # 1. Store raw events
        raw = RawEvent(session_id=session_id, event_data=events)
        db.session.add(raw)

        # 2. Heuristics — fixed extraction with all signals
        fast_scroll_count = 0
        tab_blur_count = 0
        high_dwell_count = 0
        rapid_mouse_count = 0
        idle_count = 0              # FIX: was wrongly merged into rapid_mouse_count
        scroll_reversals = 0        # FIX: now persisted (was computed but discarded)
        text_selects = 0            # FIX: now persisted (was computed but discarded)
        dwell_times = []
        reading_speeds = []
        off_task_duration_s = 0.0   # FIX: computed from TAB_BLUR→TAB_FOCUS gaps
        session_duration_s = 0.0
        blur_at_ts = {}             # track per-session blur timestamps for gap computation

        # Estimate session duration from event timestamps in this batch
        timestamps = []
        for evt in events:
            ts_str = evt.get('timestamp')
            if ts_str:
                try:
                    from datetime import datetime as _dt
                    ts = _dt.fromisoformat(ts_str.replace('Z', '+00:00'))
                    timestamps.append(ts)
                except Exception:
                    pass
        if len(timestamps) >= 2:
            session_duration_s = (max(timestamps) - min(timestamps)).total_seconds()

        for evt in events:
            # Support both legacy 'type' and new 'event_type' field names
            evt_type = (evt.get('event_type') or evt.get('type') or '').upper()
            metadata = evt.get('metadata', {})

            if evt_type in ('FAST_SCROLL', 'SCROLL'):
                velocity = metadata.get('velocity') or evt.get('velocity', 0)
                # FIX: align threshold with frontend (frontend sends events already filtered at 1000+ px/s)
                if float(velocity) > 1000:
                    fast_scroll_count += 1

            elif evt_type == 'TAB_BLUR':
                # FIX: only count real blur events (removed dead VISIBILITY_CHANGE alias)
                tab_blur_count += 1
                ts_str = evt.get('timestamp') or metadata.get('hidden_at')
                if ts_str:
                    blur_at_ts[session_id] = ts_str

            elif evt_type == 'TAB_FOCUS':
                # FIX: handle TAB_FOCUS to compute off-task duration (was silently ignored)
                ts_str = evt.get('timestamp') or metadata.get('returned_at')
                if ts_str and session_id in blur_at_ts:
                    try:
                        from datetime import datetime as _dt
                        blur_t = _dt.fromisoformat(blur_at_ts[session_id].replace('Z', '+00:00'))
                        focus_t = _dt.fromisoformat(ts_str.replace('Z', '+00:00'))
                        gap = (focus_t - blur_t).total_seconds()
                        if gap > 0:
                            off_task_duration_s += gap
                        del blur_at_ts[session_id]
                    except Exception:
                        pass

            elif evt_type in ('HIGH_DWELL', 'DWELL'):
                duration_s = metadata.get('duration_s') or (evt.get('duration_ms', 0) / 1000.0)
                dwell_times.append(float(duration_s))
                # FIX: aligned threshold to 30s (consistent with 90s frontend timer; every event is >=90s anyway)
                if float(duration_s) >= 30.0:
                    high_dwell_count += 1

            elif evt_type in ('RAPID_MOUSE',):
                rapid_mouse_count += 1

            elif evt_type == 'IDLE':
                # FIX: IDLE → idle_count, NOT rapid_mouse_count (student AFK ≠ erratic movement)
                idle_count += 1

            elif evt_type == 'READING_SPEED':
                wpm = metadata.get('wpm', 0)
                if wpm:
                    reading_speeds.append(float(wpm))

            elif evt_type == 'SCROLL_REVERSAL':
                # FIX: now counted; was extracted before but count thrown away
                scroll_reversals += 1

            elif evt_type == 'TEXT_SELECT':
                # FIX: now counted; was extracted before but count thrown away
                text_selects += 1

        avg_dwell = sum(dwell_times) / len(dwell_times) if dwell_times else 0.0

        heuristic = BehaviorHeuristic(
            session_id=session_id,
            fast_scroll_count=fast_scroll_count,
            tab_blur_count=tab_blur_count,
            high_dwell_count=high_dwell_count,
            rapid_mouse_count=rapid_mouse_count,
            average_dwell_time=avg_dwell,
            # FIX: all new signals now persisted
            scroll_reversal_count=scroll_reversals,
            text_select_count=text_selects,
            idle_count=idle_count,
            off_task_duration_s=off_task_duration_s,
            session_duration_s=session_duration_s,
        )
        db.session.add(heuristic)
        db.session.commit()

        return jsonify({
            "status": "success",
            "processed_events": len(events),
            "heuristics": {
                "fast_scroll": fast_scroll_count,
                "tab_blur": tab_blur_count,
                "high_dwell": high_dwell_count,
                "rapid_mouse": rapid_mouse_count,
                "scroll_reversals": scroll_reversals,
                "text_selects": text_selects,
                "idle_count": idle_count,
                "off_task_duration_s": round(off_task_duration_s, 1),
                "session_duration_s": round(session_duration_s, 1),
                "avg_reading_wpm": round(sum(reading_speeds) / len(reading_speeds), 1) if reading_speeds else None,
            }
        }), 200


    @app.route('/api/status', methods=['GET'])
    def get_status():
        """
        Returns the latest cognitive state deduced by the agent loop.
        Polled by the frontend every 15 seconds to update the state badge.
        """
        latest = FocusMilestone.query.order_by(FocusMilestone.timestamp.desc()).first()
        if not latest:
            return jsonify({
                "cognitive_state": "UNKNOWN",
                "reasoning": "No data yet — agent loop has not run.",
                "confidence": None,
                "timestamp": None,
            }), 200

        return jsonify({
            "cognitive_state": latest.cognitive_state,
            "reasoning": latest.llm_reasoning,
            "confidence": latest.confidence_score,
            "timestamp": latest.timestamp.isoformat(),
        }), 200

    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({"status": "healthy", "service": "psychology-engine", "port": 5000}), 200

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
