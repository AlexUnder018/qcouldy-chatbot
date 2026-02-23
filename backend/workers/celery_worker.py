import sys
import os

# Ensure /app is in the Python path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.celery_app import celery_app

if __name__ == "__main__":
    celery_app.start()
