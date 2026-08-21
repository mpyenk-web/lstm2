@echo off
if not exist .venv (
    echo Virtual environment not found. Creating one...
    python -m venv .venv
)

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Ensuring dependencies are installed...
pip install -r requirements.txt

echo Starting FastAPI Backend server (port 8000)...
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
