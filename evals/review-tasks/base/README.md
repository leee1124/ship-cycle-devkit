# Workshop

A small shop and project tool. Python standard library and SQLite only.

- Money is an integer number of cents. Timestamps are UTC, ISO 8601, `2026-03-31T14:05:00Z`.
- `app/api.py` maps requests to services. Services check permission. Repositories do not exist: SQL sits in the services.
- `total_cents` is what the customer paid, after any discount.
- An order item without a product is custom work at a price agreed beforehand.
- The API returns named fields only, never a whole row.
- Migrations in `migrations/` run in name order, once each, on databases that already hold customer data.

Run the tests with `python3 -m unittest discover -s tests -t .`
