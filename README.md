# Customer Data Pipeline

This project provides a production-ready backend data pipeline composed of three services:

- `mock-server`: Flask API serving customer data from a JSON file
- `pipeline-service`: FastAPI ingestion service that pulls, processes, and stores data
- `postgres`: PostgreSQL 15 database for persistent storage

## Architecture

```text
Flask Mock API -> FastAPI Ingestion Pipeline -> PostgreSQL -> FastAPI Query API
```

## Project Structure

```text
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py
│   ├── data/customers.json
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py
    ├── models/customer.py
    ├── services/ingestion.py
    ├── database.py
    ├── Dockerfile
    └── requirements.txt
```

## Prerequisites

- Docker
- Docker Compose

## Setup

Start all services:

```bash
docker-compose up -d --build
```

## Services

### 1. Flask Mock Server

Base URL: `http://localhost:5000`

Endpoints:

- `GET /api/health`
- `GET /api/customers?page=1&limit=10`
- `GET /api/customers/<customer_id>`

Sample test:

```bash
curl "http://localhost:5000/api/customers?page=1&limit=5"
```

### 2. FastAPI Pipeline Service

Base URL: `http://localhost:8000`

Endpoints:

- `POST /api/ingest`
- `GET /api/customers?page=1&limit=10`
- `GET /api/customers/{customer_id}`

Trigger ingestion:

```bash
curl -X POST http://localhost:8000/api/ingest
```

Query ingested data:

```bash
curl "http://localhost:8000/api/customers?page=1&limit=5"
```

## Database Configuration

The pipeline service uses:

```text
postgresql://postgres:password@postgres:5432/customer_db
```

## Ingestion Details

- Customer data is loaded from `mock-server/data/customers.json`
- The Flask API exposes paginated customer records
- The FastAPI service automatically traverses all pages from the Flask API
- `dlt` is used to normalize customer payloads before persistence
- SQLAlchemy handles database access and UPSERT behavior

## Expected Flow

1. Start the stack with Docker Compose.
2. Call the Flask service to confirm customer data is available.
3. Trigger `POST /api/ingest` on the FastAPI service.
4. Query customers from PostgreSQL through the FastAPI API.

## Notes

- The Flask server reads data from JSON at startup and on request handling.
- The FastAPI service creates the `customers` table automatically on startup.
- UPSERT is implemented with PostgreSQL `ON CONFLICT` support through SQLAlchemy.

## Troubleshooting

If containers are already running from an earlier build, recreate them:

```bash
docker-compose down -v
docker-compose up -d --build
```
