import os
import json
from datetime import datetime
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)

# --- CONFIGURATION ---
DB_USER = os.environ.get('DB_USER', 'heralding_user')
DB_PASSWORD = os.environ.get('DB_PASSWORD')
if not DB_PASSWORD:
    raise ValueError("No DB_PASSWORD set for Flask application")

DB_HOST = os.environ.get('DB_HOST', 'db')
DB_NAME = os.environ.get('DB_NAME', 'heralding')

# Use pymysql driver for MariaDB
app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}/{DB_NAME}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Load multiple tokens from comma-separated environment variable
AUTH_TOKENS_STR = os.environ.get('API_AUTH_TOKENS', '')
VALID_TOKENS = [t.strip() for t in AUTH_TOKENS_STR.split(',') if t.strip()]

if not VALID_TOKENS:
    raise ValueError("No API_AUTH_TOKENS set. Please provide a comma-separated list of tokens.")

# Load Rate Limit from env, default to 5000 per minute
RATE_LIMIT_VALUE = os.environ.get('RATE_LIMIT', '5000 per minute')
# ---------------------

# Funktion zum Extrahieren des Tokens für das Rate-Limiting
def get_rate_limit_key():
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith("Bearer "):
        # Nutze das Token als Schlüssel
        return auth_header.split(" ")[1]
    # Fallback auf IP-Adresse, wenn kein Token da ist
    return get_remote_address()

# Limiter initialisieren
limiter = Limiter(
    key_func=get_rate_limit_key,
    app=app,
    storage_uri="memory://", # Hinweis: Bei mehreren Gunicorn-Workern ist Redis besser
)

db = SQLAlchemy(app)

# --- DATABASE MODELS ---
class AuthLog(db.Model):
    __tablename__ = 'auth_log'
    id = db.Column(db.Integer, primary_key=True)
    received_at = db.Column(db.DateTime, default=datetime.utcnow)
    timestamp = db.Column(db.String(100))
    source_ip = db.Column(db.String(50))
    source_port = db.Column(db.Integer)
    destination_port = db.Column(db.Integer)
    protocol = db.Column(db.String(20))
    username = db.Column(db.String(255))
    password = db.Column(db.String(255))
    raw_data = db.Column(db.Text)

class SessionLog(db.Model):
    __tablename__ = 'session_log'
    id = db.Column(db.Integer, primary_key=True)
    received_at = db.Column(db.DateTime, default=datetime.utcnow)
    timestamp = db.Column(db.String(100))
    source_ip = db.Column(db.String(50))
    source_port = db.Column(db.Integer)
    destination_port = db.Column(db.Integer)
    protocol = db.Column(db.String(20))
    session_id = db.Column(db.String(100))
    duration = db.Column(db.Float)
    raw_data = db.Column(db.Text)

# --- INITIALIZATION ---
def init_db():
    """Check if tables exist, create them if not."""
    try:
        with app.app_context():
            db.create_all()
            print(f"[{datetime.now()}] Database tables checked/created successfully.", flush=True)
    except Exception as e:
        print(f"[{datetime.now()}] Error initializing database: {e}", flush=True)

@app.route('/api/logs', methods=['POST'])
@limiter.limit(RATE_LIMIT_VALUE)
def receive_logs():
    auth_header = request.headers.get('Authorization')
    
    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({"error": "Unauthorized"}), 401

    token = auth_header.split(" ")[1]
    
    if token not in VALID_TOKENS:
        return jsonify({"error": "Unauthorized"}), 401

    content = request.json
    if not content:
        return jsonify({"error": "No JSON data"}), 400

    log_type = content.get('log_type')
    data = content.get('data', {})

    try:
        if log_type == 'auth':
            entry = AuthLog(
                timestamp=str(data.get('timestamp', '')),
                source_ip=data.get('source_ip'),
                source_port=data.get('source_port'),
                destination_port=data.get('destination_port'),
                protocol=data.get('protocol'),
                username=data.get('username'),
                password=data.get('password'),
                raw_data=json.dumps(data)
            )
            db.session.add(entry)
        
        elif log_type == 'session':
            entry = SessionLog(
                timestamp=str(data.get('timestamp', '')),
                source_ip=data.get('source_ip'),
                source_port=data.get('source_port'),
                destination_port=data.get('destination_port'),
                protocol=data.get('protocol'),
                session_id=data.get('session_id'),
                duration=data.get('duration'),
                raw_data=json.dumps(data)
            )
            db.session.add(entry)

        db.session.commit()
        # Print to stdout so Docker logs capture it
        print(f"[{datetime.now()}] Logged {log_type} event from {data.get('source_ip')}", flush=True)
        return jsonify({"status": "success"}), 200

    except Exception as e:
        print(f"Error saving log: {e}", flush=True)
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # Initialize DB before starting server
    init_db()
    # Run on all interfaces
    app.run(host='0.0.0.0', port=5000)