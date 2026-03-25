import json
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "customers.json"

app = Flask(__name__)


def load_customers() -> list[dict[str, Any]]:
    try:
        with DATA_FILE.open("r", encoding="utf-8") as file:
            customers = json.load(file)
    except FileNotFoundError:
        raise RuntimeError(f"Customer data file not found: {DATA_FILE}")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Invalid JSON in customer data file: {exc}") from exc

    if not isinstance(customers, list):
        raise RuntimeError("Customer data must be a list of objects.")

    return customers


@app.errorhandler(404)
def handle_not_found(error: Exception):
    return jsonify({"detail": "Resource not found"}), 404


@app.errorhandler(500)
def handle_internal_error(error: Exception):
    return jsonify({"detail": "Internal server error"}), 500


@app.get("/api/health")
def health_check():
    return jsonify({"status": "ok"})


@app.get("/api/customers")
def get_customers():
    try:
        page = max(int(request.args.get("page", 1)), 1)
        limit = max(min(int(request.args.get("limit", 10)), 100), 1)
        customers = load_customers()
    except ValueError:
        return jsonify({"detail": "page and limit must be integers"}), 400
    except RuntimeError as exc:
        app.logger.exception("Failed to load customers")
        return jsonify({"detail": str(exc)}), 500

    total = len(customers)
    start = (page - 1) * limit
    end = start + limit

    return jsonify(
        {
            "data": customers[start:end],
            "total": total,
            "page": page,
            "limit": limit,
        }
    )


@app.get("/api/customers/<customer_id>")
def get_customer(customer_id: str):
    try:
        customers = load_customers()
    except RuntimeError as exc:
        app.logger.exception("Failed to load customers")
        return jsonify({"detail": str(exc)}), 500

    customer = next((item for item in customers if item["customer_id"] == customer_id), None)
    if customer is None:
        return jsonify({"detail": "Customer not found"}), 404

    return jsonify(customer)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
