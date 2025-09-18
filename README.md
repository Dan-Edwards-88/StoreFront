# Django eCommerce

A compact eCommerce platform: vendor administration, multi-image products, theming, and optional X (Twitter) announcements.

---

## Features (Current)

- Vendor onboarding / upgrade flow (user → vendor)
- Store creation with automatic theme scaffold and slug de-duplication
- Product CRUD with multiple images and one primary image enforcement
- Session cart per store, atomic checkout (stock lock + update)
- Orders with recalculated monetary totals and simple tax placeholder
- Reviews (one per user per product) with automatic verified flag based on shipped/completed orders
- Theming: palette, fonts, radii, container size, presets + custom CSS override
- Password reset token workflow (custom lightweight flow)
- X (Twitter) announcement hooks (new store, new product)
- Management command `setup` for first run bootstrap (env, DB, groups, optional admin)
- Basic JSON API (vendor stores, store products, product reviews, create store/product)

---

## Requirements

- Python 3.11+ (3.12/3.13 fine)
- pip, virtualenv
- One of:
  - **SQLite** (default, zero-config)
  - **MySQL/MariaDB** (+ client library: `PyMySQL` *or* `mysqlclient`)
- Node is **not** required
- Git (recommended)

---

## Quick Start (Dev, SQLite)

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
python manage.py setup
python manage.py runserver
```

Browse: http://127.0.0.1:8000/

---

## One-Command Setup

`python manage.py setup` bootstraps the app end-to-end:

- Writes `.env` with **database** settings
- **Tests** MySQL/MariaDB connectivity if you choose it
- Creates **SECRET_KEY** once (never regenerated or overwritten)
- Optionally stores global **X_CONSUMER_KEY / X_CONSUMER_SECRET** defaults
- Runs **makemigrations** and **migrate**
- Optionally creates a **superuser**
- Runs **init_groups** to seed roles/permissions

### Dev / Default (interactive)

```bash
python manage.py setup
```

- Choose **SQLite** (dev) or **MySQL/MariaDB**
- If `.env` lacks `DJANGO_SECRET_KEY`, one is generated and saved
- You can provide optional X defaults (vendors can still use their own app creds later in UI)

### Production Mode

```bash
python manage.py setup --prod
```

Prompts and writes extra hardening into `.env`:

- `DEBUG=0`
- `ALLOWED_HOSTS` (required)
- `CSRF_TRUSTED_ORIGINS`
- `SITE_URL`
- `SECURE_SSL_REDIRECT=1`
- HSTS (`SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`)
- Cookie security (`SESSION_COOKIE_SECURE=1`, `CSRF_COOKIE_SECURE=1`)
- Optional proxy hints: `SECURE_PROXY_SSL_HEADER` and `USE_X_FORWARDED_HOST=1`

**Non-interactive example (MySQL + prod):**
```bash
python manage.py setup --non-interactive --prod \
  --db mysql --db-host 127.0.0.1 --db-port 3306 \
  --db-name ecommerce --db-user app --db-password 'secret' \
  --allowed-hosts 'example.com,www.example.com' \
  --csrf-trusted-origins 'https://example.com,https://www.example.com' \
  --site-url 'https://example.com'
```

> **SECRET_KEY policy:** The setup command writes `DJANGO_SECRET_KEY` only if missing and will never overwrite it afterward. Rotate manually by editing `.env` (advanced).

---

## Environment Variables (excerpt)

- `DJANGO_SECRET_KEY` — auto-generated on first setup (create-once)
- `DEBUG` — `1` for dev, `0` for prod
- **Database**
  - `DB_ENGINE` — `django.db.backends.sqlite3` or `django.db.backends.mysql`
  - `DB_NAME` — path (SQLite) or DB name (MySQL)
  - `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` (MySQL)
- **Security / Prod**
  - `ALLOWED_HOSTS` — comma-separated hostnames
  - `CSRF_TRUSTED_ORIGINS` — comma-separated origins incl. scheme (e.g. `https://…`)
  - `SITE_URL` — canonical site URL
  - `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`
  - `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`
  - `SECURE_PROXY_SSL_HEADER`, `USE_X_FORWARDED_HOST`
- **X (Twitter) Defaults (optional)**
  - `X_CONSUMER_KEY`, `X_CONSUMER_SECRET`

---

### Full Environment Reference

| Variable | Purpose | Example | Notes |
|----------|---------|---------|-------|
| `DJANGO_SECRET_KEY` | Django cryptographic key | auto-generated | Never overwritten by `setup` |
| `DEBUG` | Debug mode flag | `1` | Set to `0` in prod |
| `DB_ENGINE` | Django DB backend | `django.db.backends.sqlite3` | MySQL via `django.db.backends.mysql` |
| `DB_NAME` | DB name or path | `db.sqlite3` | Path for SQLite |
| `DB_HOST` | DB host (MySQL) | `127.0.0.1` | Only for MySQL |
| `DB_PORT` | Port (MySQL) | `3306` | Optional if default |
| `DB_USER` | DB user (MySQL) | `app` |  |
| `DB_PASSWORD` | DB password | `...` |  |
| `ALLOWED_HOSTS` | Host whitelist | `example.com,www.example.com` | Required in prod |
| `CSRF_TRUSTED_ORIGINS` | CSRF origins | `https://example.com` | Include scheme |
| `SITE_URL` | Canonical absolute URL | `https://example.com` | Used in emails/links |
| `SECURE_SSL_REDIRECT` | Force HTTPS | `1` | Prod recommended |
| `SECURE_HSTS_SECONDS` | HSTS policy seconds | `31536000` | Long duration prod |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | HSTS subdomains | `1` |  |
| `SECURE_HSTS_PRELOAD` | HSTS preload | `0` | Enable after audit |
| `SESSION_COOKIE_SECURE` | Secure session cookie | `1` | Prod |
| `CSRF_COOKIE_SECURE` | Secure CSRF cookie | `1` | Prod |
| `SECURE_PROXY_SSL_HEADER` | Proxy header tuple | `HTTP_X_FORWARDED_PROTO,https` | With reverse proxy |
| `USE_X_FORWARDED_HOST` | Honor forwarded host | `1` | Set with proxy header |
| `X_CONSUMER_KEY` | Global X API key | _empty_ | Optional |
| `X_CONSUMER_SECRET` | Global X API secret | _empty_ | Optional |

---

## X (Twitter) Integration

### What it does
- Vendors can enable X integration in **Vendor → X Settings**
- When enabled, the app can announce:
  - **New store** creation
  - **New product** creation (optionally with the primary image)

### Credentials model
- Two levels of credentials:
  1) **Global defaults** in `.env` (`X_CONSUMER_KEY` / `X_CONSUMER_SECRET`)
  2) **Per-vendor app credentials** (encrypted at rest), supplied via UI  
     Vendors can bring their own API keys without exposing yours.

### Auth flow options

1) **Recommended: OAuth 2.0 (User context)**  
   - Scopes typically needed:  
     `tweet.read tweet.write users.read offline.access media.write`
   - Connect flow in the UI requests consent; app stores the tokens (with refresh) per vendor.
   - Tweets are posted using **Bearer** tokens; media is uploaded with v2 media endpoints.

2) **Legacy: OAuth 1.0a PIN (fallback)**  
   - Uses a request token → user enters PIN → app stores access token/secret.
   - Media upload uses v1.1 upload endpoint; tweet uses v2 tweets (or v1.1 if configured).
   - This path may be constrained by account/app level—prefer OAuth2 when available.

### Operational notes
- After you change `SECRET_KEY`, previously encrypted vendor credentials may become unreadable.
  `SECRET_KEY` is not updated if setup is run again for this reason.
- Vendors can store/update/delete their app creds from the same page without affecting toggle settings.
- Product images: on **create**, if a primary image exists and upload succeeds the tweet attaches it; failures fall back to text only.

---

## Development Tips

- Run tests: `python manage.py test`
- Collect static (prod): `python manage.py collectstatic`
- Admin: `/admin/` (create via setup or `createsuperuser`)
- Logs: check console output when media uploads/tweets are attempted for informative responses.

---

## Architecture Overview

```
User ─1─1→ Vendor (profile)
Vendor ─1─*→ Store ─1─1→ StoreTheme
Store ─1─*→ Product ─1─*→ ProductImage (one primary)
User ─1─*→ Order ─1─*→ OrderItem ─*─1→ Product
User ─1─*→ Review ─*─1→ Product
VendorSettings (1:1 User) encrypted X credentials
ResetToken ─*─1→ User (password reset)
```

### Notable Behaviors
- Auto slug generation with collision suffixes.
- Theme auto-created via post-save signal on store creation.
- Product SKU uniqueness per store (DB constraint) and normalized upper case.
- Verified review flag recalculated each save based on shipped/completed orders.
- Checkout uses `select_for_update` row locking to avoid overselling.
- Primary product image guaranteed (fallback picks first if none set).
- Tweet hooks never block persistence.

---

## Testing

Run all tests:
```bash
python manage.py test
```

Run a specific test class:
```bash
python manage.py test stores.tests.TestProductForms
```

### Future Test Targets
- Slug collision resolution for stores.
- Review verified flag transitions when order status changes.
- Checkout concurrency (simulate two carts).
- Product image primary fallback logic.
- Theme signal idempotence.

---

## Limitations / Known Gaps

- No real payment capture; orders auto-marked paid.
- No pagination on large product/review lists.
- Shipping, tax calculation minimal (tax hard coded zero).
- Custom password reset lacks rate limiting and email templates Hardening.
- No rate limiting for login/reset endpoints.
- Limited analytics/reporting and no audit log of stock movements.
- Synchronous media processing (no background queue).

---

## Roadmap Ideas

- Payment integration (Stripe, etc.).
- Pagination + filtering (vendor admin and API endpoints).
- Review moderation workflow and soft delete.
- Denormalized/cached rating aggregates.
- Sales dashboards and exportable reports.
- Celery task queue for async tweets/emails.
- Inventory movement and low stock alerts.
- Site-wide search (Postgres full text or external service).

---

## API Overview (Summary)

See `API.md` for complete schemas and examples.

| Purpose | Method | Path |
|---------|--------|------|
| List vendor stores | GET | `/api/vendors/<vendor_name>/stores/` |
| List store products | GET | `/api/stores/<store_slug>/products/` |
| List product reviews | GET | `/api/products/<store_slug>/reviews/<sku>/` |
| Create store | POST | `/api/stores/create/` |
| Create product | POST | `/api/stores/<store_slug>/products/create/` |

---

## Contributing

1. Fork and create a feature branch.
2. Keep docstrings ≤73 chars, code ≤80 chars.
3. Add/update tests for new behavior.
4. Run test suite before opening PR.
5. Explain rationale and any migration steps.

---

## License

For educational use.

