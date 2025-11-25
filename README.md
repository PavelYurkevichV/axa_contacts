## Contacts CSV Upload Demo

This repository contains a small FastAPI + PostgreSQL backend and a minimal HTML/JavaScript/React frontend to:

- **Upload a CSV of contacts** (`email`, `name`) and store them in PostgreSQL.
- **Return a summary** of how many rows were **created**, **updated**, and which rows failed validation.
- **List contacts with search and pagination**, searchable by name or email.
- **Validate inputs, sanitize displayed text, and log key actions** (upload stats, queries).

The implementation is intentionally small and self-contained so it is easy to run and reason about.

### Project layout

- **`contacts/csv_upload/backend/app.py`**: FastAPI app, PostgreSQL persistence (via SQLAlchemy), CSV upload logic, logging, and REST endpoints.
- **`contacts/csv_upload/frontend/`**: React SPA built with Vite, implementing the CSV upload and contacts list UI.
- **`contacts/csv_upload/backend/requirements.txt`**: Python dependencies for the backend and backend tests.
- **`pyproject.toml`**: Tooling configuration for Black and mypy.
- **`docker-compose.yml`** and **`docker/postgres-init.sql`**: Local PostgreSQL setup for the app (`contacts_db`) and tests (`contacts_test`).
- **`.github/workflows/ci.yml`**: GitHub Actions workflow running backend linting/tests (Black, Ruff, mypy, pytest) and React frontend tests (Vitest).

### Running the backend

1. **Create and activate a virtual environment, install dependencies**:

   ```bash
   cd contacts/csv_upload
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   cd backend
   pip install -r requirements.txt
   ```

2. **Start or create PostgreSQL databases**:

   **Option A – Docker Compose (recommended for local development):**

   ```bash
   docker compose up -d postgres
   ```

   This starts a `postgres:16` container and runs `docker/postgres-init.sql`, which creates two databases:
   - `contacts_db` – main database for the application.
   - `contacts_test` – separate database for the pytest suite.

   **Option B – Local PostgreSQL without Docker (macOS/Linux):**

   ```bash
   createdb contacts_db
   createdb contacts_test
   ```

3. **Configure the database connection** via environment variables:

   You can either export them manually:

   ```bash
   export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/contacts_db"
   export TEST_DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/contacts_test"
   ```

   or create a `.env` file based on `example.env` and load it in your shell:

   ```bash
   cp example.env .env
   set -a
   source .env
   set +a
   ```

   FastAPI itself reads these values from the process environment; `uvicorn` is started
   with whatever variables are currently exported in your shell.

4. **Start the FastAPI server** (from the backend directory):

   ```bash
   cd contacts/csv_upload/backend
   uvicorn app:app --reload
   ```

### Running the React frontend

The React implementation lives in `contacts/csv_upload/frontend` and talks to the same FastAPI API.

1. **Install Node dependencies**:

   ```bash
   cd contacts/csv_upload/frontend
   npm install
   ```

2. **Run the dev server**:

   ```bash
   npm run dev
   ```

   By default Vite will serve the React app on `http://127.0.0.1:5173`.  
   API requests go to the relative path `/api`, which in dev mode is proxied by Vite to `http://127.0.0.1:8000`, and in production is handled by nginx → backend.

3. **Production build served by FastAPI**:

   To build the production bundle:

   ```bash
   cd contacts/csv_upload/frontend
   npm run build
   ```

### Dockerized production setup with Nginx

For a more production-like deployment, you can run the stack via `docker-compose`:

```bash
docker compose up --build
```

This will start:

- `postgres` – PostgreSQL 16 with `contacts_db` and `contacts_test`.
- `backend` – FastAPI app served by Gunicorn with Uvicorn workers, talking to Postgres.
- `nginx` – Nginx serving the **built React frontend** and proxying API requests.

The Nginx config (`docker/nginx.conf`) is set up so that:

- Static React bundle is served at `/` (e.g. `http://localhost:8080/`).
- API requests under `/api/` are proxied to the backend service (`backend:8000`).

In this mode you access the app at `http://localhost:8080/`, and Nginx terminates HTTP and fronts the Python backend.

### Running backend tests (pytest)

Backend tests use **pytest** and FastAPI’s `TestClient`:

```bash
cd contacts/csv_upload/backend
pytest
```

The tests expect a **separate PostgreSQL test database**, provided via the `TEST_DATABASE_URL`
environment variable. Example:

```bash
export TEST_DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/contacts_test"
cd contacts/csv_upload/backend
pytest
```

If `TEST_DATABASE_URL` is not set, the backend tests are **skipped**. The test suite recreates
the schema on this test database for each run, mimicking a production-like setup with isolated
test data.

### Running frontend tests (Vitest)

1. Install Node dependencies:

   ```bash
   cd contacts/csv_upload/frontend
   npm install
   ```

2. Run the frontend tests:

   ```bash
   npm test
   ```

### Logging, validation, and sanitization

- **Logging**: The backend configures Python’s `logging` module and logs:
  - Database initialization.
  - Per-upload summary (`created`, `updated`, `errors` counts).
  - Contact list queries (search term, page, page size, and returned counts).
- **Validation**:
  - CSV rows are validated with Pydantic (`EmailStr` for emails, trimmed and length-constrained names).
  - Malformed rows are skipped and recorded in the upload summary.
- **Sanitization**:
  - The React frontend renders user-visible strings as plain text via DOM APIs, which protects against XSS when displaying API responses.



