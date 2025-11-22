#!/bin/sh

# 1. Run the database initialization script
python init_db.py

# 2. Start Gunicorn
# -b :5000          : Bind to port 5000
# --access-logfile -: Log access to stdout (docker logs)
# --error-logfile - : Log errors to stderr (docker logs)
# receiver_server:app : Module:Variable
exec gunicorn -b :5000 --access-logfile - --error-logfile - receiver_server:app