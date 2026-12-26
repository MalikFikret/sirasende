# SıraSende

A digital alternative to restaurant pagers. The restaurant creates an order and prints a receipt
with a QR code. The customer scans the code and follows the order on the phone, without an app or
an account. When the order is ready, the page plays a sound. A display board shows the numbers in
the restaurant, and managers see statistics.

CNG371 Software Engineering term project, Sivas University of Science and Technology.
Author: Malik ALHASAN.

| Restaurant panel | Statistics |
| --- | --- |
| ![Restaurant panel](docs/screenshots/panel.png) | ![Statistics](docs/screenshots/statistics.png) |

| Display board | Customer: preparing | Customer: ready |
| --- | --- | --- |
| ![Display board](docs/screenshots/display.png) | ![Customer page, preparing](docs/screenshots/customer-preparing.png) | ![Customer page, ready](docs/screenshots/customer-ready.png) |

## Architecture

A layered Django monolith (Model-View-Template) with one PostgreSQL database. The pages ask for
small HTML fragments every 4 to 5 seconds (HTMX polling).

```mermaid
flowchart TB
    subgraph clients [Browsers]
        panel[Restaurant panel]
        customer[Customer page]
        tv[Display board]
    end
    subgraph django [Django application on Gunicorn]
        mw["Middleware: HTTPS, CSP, CSRF, database errors"]
        accounts["accounts: login, roles, staff"]
        restaurants["restaurants: settings, screens"]
        orders["orders: orders, status changes"]
        tracking["tracking: public order page"]
        display["display: public board"]
        stats["stats: StatisticsService"]
        core["core: access rules, tokens, QR, log masking"]
    end
    db[(PostgreSQL)]
    panel & customer & tv -->|HTTPS| mw
    mw --> accounts & restaurants & orders & tracking & display & stats
    tracking & display & stats --> orders
    accounts & orders --> restaurants
    accounts & restaurants & orders --> core
    orders & accounts & restaurants -->|Django ORM| db
```

| Table | Content |
| --- | --- |
| `restaurant` | Restaurants (tenants) and their settings |
| `app_user` | Managers and staff, with hashed passwords |
| `customer_order` | Orders, daily numbers and tracking tokens |
| `order_status_history` | Every status change with time and user |
| `display_screen` | Display boards and their secret keys |

## Run it locally

Requirements: Python 3.12 or newer, and Docker.

On Windows, start Docker Desktop and run `start.bat`. It does all the steps below.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/create_env.py         # creates .env with random secrets
docker compose up -d --wait          # PostgreSQL on port 5433
python manage.py migrate
python manage.py createcachetable
python manage.py ensure_admin        # platform administrator, see .env
python manage.py seed_demo           # two demo restaurants with past orders
python manage.py runserver
```

Open <http://127.0.0.1:8000>. The demo manager is `kervan.yonetici`; the password is
`DEMO_PASSWORD` in `.env`. The platform administrator works at `/admin/`.

## Tests

```bash
pip install -r requirements-dev.txt
python manage.py test
ruff check .
```

The tests cover order numbering under concurrent requests, the status rules, tenant isolation
between two restaurants, SQL injection and XSS, rollback after a database error, and privacy.

## Security, safety and privacy

| Topic | Where to look |
| --- | --- |
| Server-side validation | `forms.py` of each app |
| Parameterised SQL | `python manage.py show_query "' OR '1'='1; DROP TABLE users;--"` |
| XSS protection | Template auto-escaping and `ContentSecurityPolicyMiddleware` |
| Secrets | Only in `.env` or in Render's environment variables; `.env` is in `.gitignore` |
| Database failure | `DatabaseUnavailableMiddleware` (503 page) and `transaction.atomic` |
| Fault injection | `python manage.py fault_demo`, then `docker stop db` and `docker start db` |
| Passwords | Salted PBKDF2 hashes, account locked after 5 failed logins |
| Log masking | `apps/core/logging.py` |
| Customers | No name, phone or account is collected |
| Account deletion | One click in the account page; the user row is removed |

## Deployment

`render.yaml` describes the web service and the database for Render. In the Render dashboard choose
**New > Blueprint**, select this repository, and enter `ALLOWED_HOSTS` (the custom domain),
`ADMIN_USERNAME`, `ADMIN_PASSWORD` and `DEMO_PASSWORD`. Every push to `main` deploys again. The first
deployment creates the demo restaurants; without `DEMO_PASSWORD` it creates none.

## Licences

HTMX (0BSD), Chart.js (MIT) and the Barlow fonts (SIL Open Font License) are included in `static/`.
