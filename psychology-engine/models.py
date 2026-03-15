from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class RawEvent(db.Model):
    __tablename__ = 'raw_events'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    event_data = db.Column(db.JSON, nullable=False) # Stores the raw batch

class BehaviorHeuristic(db.Model):
    __tablename__ = 'behavior_heuristics'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    fast_scroll_count = db.Column(db.Integer, default=0)
    tab_blur_count = db.Column(db.Integer, default=0)
    high_dwell_count = db.Column(db.Integer, default=0)
    rapid_mouse_count = db.Column(db.Integer, default=0)
    average_dwell_time = db.Column(db.Float, default=0.0)
    # ── New fields (previously missing, causing inaccurate analysis) ──────────
    scroll_reversal_count = db.Column(db.Integer, default=0)  # back-up scrolls = confusion signal
    text_select_count = db.Column(db.Integer, default=0)      # text highlighting = deep engagement
    idle_count = db.Column(db.Integer, default=0)             # AFK >90s = fatigue (was wrongly counted as rapid_mouse)
    off_task_duration_s = db.Column(db.Float, default=0.0)    # total seconds away from tab = distracted signal
    session_duration_s = db.Column(db.Float, default=0.0)     # cumulative session time = fatigue over time

class FocusMilestone(db.Model):
    __tablename__ = 'focus_milestones'
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(100), nullable=False)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    cognitive_state = db.Column(db.String(50), nullable=False) # DEEP_WORK, FATIGUE, SKIMMING, CONFUSION, DISTRACTED
    confidence_score = db.Column(db.Integer, nullable=True) # 0-100
    llm_reasoning = db.Column(db.Text, nullable=True)

