from app import create_app
from models import db, BehaviorHeuristic

def clear_db():
    app = create_app()
    with app.app_context():
        try:
            num_deleted = db.session.query(BehaviorHeuristic).delete()
            db.session.commit()
            print(f"Successfully deleted {num_deleted} old records from behavior_heuristics.")
        except Exception as e:
            db.session.rollback()
            print(f"Error clearing database: {e}")

if __name__ == '__main__':
    clear_db()
