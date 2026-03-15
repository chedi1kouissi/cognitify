from app import create_app
from models import db
from sqlalchemy import text

def upgrade_db():
    app = create_app()
    with app.app_context():
        with db.engine.connect() as conn:
            # Adding new columns to behavior_heuristics
            try:
                conn.execute(text("ALTER TABLE behavior_heuristics ADD COLUMN IF NOT EXISTS scroll_reversal_count INTEGER DEFAULT 0"))
                conn.execute(text("ALTER TABLE behavior_heuristics ADD COLUMN IF NOT EXISTS text_select_count INTEGER DEFAULT 0"))
                conn.execute(text("ALTER TABLE behavior_heuristics ADD COLUMN IF NOT EXISTS idle_count INTEGER DEFAULT 0"))
                conn.execute(text("ALTER TABLE behavior_heuristics ADD COLUMN IF NOT EXISTS off_task_duration_s FLOAT DEFAULT 0.0"))
                conn.execute(text("ALTER TABLE behavior_heuristics ADD COLUMN IF NOT EXISTS session_duration_s FLOAT DEFAULT 0.0"))
                conn.commit()
                print("Database migrated successfully: Added 5 new columns to behavior_heuristics.")
            except Exception as e:
                print(f"Error during migration: {e}")

if __name__ == '__main__':
    upgrade_db()
