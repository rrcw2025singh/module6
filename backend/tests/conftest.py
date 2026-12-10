import os
import sys
import json
import io
from pathlib import Path
from types import SimpleNamespace
from bson.objectid import ObjectId

import mongomock
import pytest

# Make backend application importable
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import app as app_module


# Configure Flask application for testing
@pytest.fixture
def flask_app():

    app_module.app.config.update(
        TESTING=True,
        SECRET_KEY="test_secret_key",
        MONGO_URI=os.environ.get(
            "MONGO_URI",
            "mongodb://localhost:27017/test_db?authSource=admin"
        ),
    )

    # Create an in-memory MongoDB database
    mock_client = mongomock.MongoClient()
    mock_db = mock_client["test_db"]

    app_module.mongo = SimpleNamespace(db=mock_db)

    yield app_module.app


# Create Flask test client
@pytest.fixture
def client(flask_app):

    with flask_app.test_client() as c:

        with flask_app.app_context():

            for name in list(
                app_module.mongo.db.list_collection_names()
            ):
                app_module.mongo.db[name].delete_many({})

        yield c


# Mock the Node.js transactions service
@pytest.fixture(autouse=True)
def mock_transactions_service(monkeypatch, flask_app):

    def mock_urlopen(url, timeout=10):

        user_id = url.rsplit('/', 1)[-1]

        user = app_module.mongo.db.users.find_one({
            '_id': ObjectId(user_id)
        })

        grouped = {}

        for tx in user.get('transactions', []):

            date = tx['date']
            key = (date.year, date.month)

            grouped.setdefault(key, []).append({
                'type': tx['type'],
                'amount': tx['amount'],
                'date': date.isoformat()
            })

        result = [
            {
                '_id': {
                    'year': year,
                    'month': month
                },
                'transactions': transactions
            }
            for (year, month), transactions
            in sorted(grouped.items(), reverse=True)
        ]

        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr(
        app_module,
        'urlopen',
        mock_urlopen
    )