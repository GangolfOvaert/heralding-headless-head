import time
import sys
from sqlalchemy.exc import OperationalError
from receiver_server import app, db

def init_database():
    """Waits for the database to be available and creates tables."""
    max_retries = 30
    wait_seconds = 2

    with app.app_context():
        print("Initializing database connection...", flush=True)
        for i in range(max_retries):
            try:
                # Try to create tables. This checks connectivity implicitly.
                db.create_all()
                print("Database connected and tables created successfully.", flush=True)
                return
            except OperationalError as e:
                print(f"Database not ready yet (Attempt {i+1}/{max_retries}). Waiting...", flush=True)
                time.sleep(wait_seconds)
            except Exception as e:
                print(f"Unexpected error during DB init: {e}", flush=True)
                time.sleep(wait_seconds)
        
        print("Could not connect to database after multiple retries. Exiting.", flush=True)
        sys.exit(1)

if __name__ == "__main__":
    init_database()