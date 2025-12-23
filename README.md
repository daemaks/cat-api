# Spy Cat Agency API

This is a FastAPI application for managing spy cats, their missions, and targets.

## Requirements
- Python 3.10+
- SQLite (built-in, no separate installation needed)

## Installation
1. Clone the repository or save the code to `main.py`.
2. Create and activate a virtual environment:

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Mac/Linux
source venv/bin/activate
```

3. Install dependencies:

```bash
pip install fastapi uvicorn sqlalchemy httpx
```

## Running the application

```bash
uvicorn main:app --reload
```

- `main` — the name of your Python file without `.py`
- `app` — the FastAPI app object
- `--reload` — auto-reloads the server on code changes

After starting, the server will be available at:
```
http://127.0.0.1:8000
```

## Swagger UI
For interactive API testing, open:
```
http://127.0.0.1:8000/docs
```
