# eCommerce API

Base URLs  
- Dev: `http://127.0.0.1:8000/`  
- Prod: `https://your-domain/`

All endpoints return JSON. Some timestamps are formatted for readability (see notes).

---

## Table of Contents

- [Authentication](#authentication)
- [Conventions](#conventions)
- [Endpoints](#endpoints)
  - [List vendor stores](#1-list-a-vendors-stores)
  - [List store products](#2-list-products-in-a-store)
  - [List product reviews](#3-list-reviews-for-a-product)
  - [Create store](#4-create-a-store--auth-required)
  - [Create product](#5-create-a-product-in-a-store--auth--ownership-required)
  - [Notes / Future Enhancements](#notes--future-enhancements)
- [Schemas](#schemas)
- [Examples](#examples)
- [Status Codes](#status-codes)

---

## Authentication

**Public (no auth)**
- Read reviews for a product

**Authenticated (DRF `IsAuthenticated`)**
- Create store
- Create product (caller must **own** the target store)

Auth mechanism depends on your DRF settings (session or token). For token auth:

```http
Authorization: Token <your-token>
```

---

## Conventions

- Requests with bodies use `Content-Type: application/json`.
- Typical error payload:
```json
{ "detail": "Message here" }
```
- IDs are integers unless otherwise noted (e.g., `slug`, `sku`).

---

## Endpoints

### 1) List a vendor’s stores

**GET** `/api/vendors/{vendor_name}/stores`  
Returns stores for the vendor (sorted by name).

**Path params**
- `vendor_name` — vendor’s display name (case-insensitive match)

**Response 200**
```json
[
  {
    "id": 1,
    "name": "My Store",
    "slug": "my-store",
    "description": "Optional text",
    "opening_date": "2025-07-01",
    "is_active": true,
    "vendor_id": 42,
    "vendor_name": "Acme Inc."
  }
]
```

---

### 2) List products in a store

**GET** `/api/stores/{store_slug}/products`  
Returns all products for a store (sorted by name).

**Path params**
- `store_slug` — slug of the store

**Response 200**
```json
[
  {
    "id": 123,
    "name": "Widget",
    "description": "Text",
    "price": "19.99",
    "stock": 50,
    "sku": "WID-001",
    "is_active": true
  }
]
```

---

### 3) List reviews for a product

**GET** `/api/products/{store_slug}/reviews/{sku}/`  
Newest first.

**Path params**
- `store_slug` — store slug  
- `sku` — product SKU

**Response 200**
```json
[
  {
    "rating": 5,
    "comment": "Loved it",
    "verified": true,
    "created_at": "18 Sep 2025, 03:17 PM",
    "author": "Alex Smith"
  }
]
```

**Notes**
- `author` resolves to full name, then username, else `"Anonymous"`.
- `created_at` is a localized, human-readable string.

---

### 4) Create a store  *(auth required)*

**POST** `/api/stores/create/`  
The vendor is inferred from the authenticated user; you do **not** send a vendor ID.

**Body (example)**
```json
{
  "name": "New Store",
  "slug": "new-store",
  "description": "Short description",
  "opening_date": "2025-09-18",
  "is_active": true
}
```

**Response 201**
```json
{
  "id": 2,
  "name": "New Store",
  "slug": "new-store",
  "description": "Short description",
  "opening_date": "2025-09-18",
  "is_active": true,
  "vendor_id": 42,
  "vendor_name": "Acme Inc."
}
```

**Errors**
- `400 Bad Request` — validation issues

**Side effects**
- May announce on X (Twitter) if the vendor enabled it.

---

### 5) Create a product in a store  *(auth + ownership required)*

**POST** `/api/stores/{store_slug}/products/create/`  
You must be authenticated **and** own the store.

**Path params**
- `store_slug` — slug of the target store

**Body (example)**
```json
{
  "name": "Widget",
  "description": "Text",
  "price": "19.99",
  "stock": 50,
  "sku": "WID-001",
  "is_active": true
}
```

**Response 201**
```json
{
  "id": 124,
  "name": "Widget",
  "description": "Text",
  "price": "19.99",
  "stock": 50,
  "sku": "WID-001",
  "is_active": true
}
```

**Errors**
- `400 Bad Request` — duplicate SKU within the same store or other validation error  
  Example:
  ```json
  { "detail": "Product with this SKU already exists in store." }
  ```
- `403 Forbidden` — user doesn’t own the store
- `404 Not Found` — store slug not found

**Notes**
- May announce on X (with media if a primary image exists and posting is enabled).

---

### Notes / Future Enhancements

- Pagination not yet implemented; large lists will return all rows.
- Rate limiting not yet in place; consider adding for write endpoints.
- Product creation may trigger best effort tweet; failure does not affect response.
- Review list is unauthenticated read; creation of reviews occurs via HTML views, not this JSON API at present.

---

## Schemas

### Store
```json
{
  "id": 1,
  "name": "My Store",
  "slug": "my-store",
  "description": "Optional text",
  "opening_date": "2025-07-01",
  "is_active": true,
  "vendor_id": 42,
  "vendor_name": "Acme Inc."
}
```

### Product
```json
{
  "id": 123,
  "name": "Widget",
  "description": "Text",
  "price": "19.99",
  "stock": 50,
  "sku": "WID-001",
  "is_active": true
}
```

### Review
```json
{
  "rating": 5,
  "comment": "Loved it",
  "verified": true,
  "created_at": "18 Sep 2025, 03:17 PM",
  "author": "Alex Smith"
}
```

---

## Examples

List products for a store
```bash
curl -s http://127.0.0.1:8000/api/stores/my-store/products
```

Create a store (session or token auth)
```bash
curl -X POST http://127.0.0.1:8000/api/stores/create/ \
  -H "Content-Type: application/json" \
  -H "Authorization: <your-credentials>" \
  -d '{"name":"New Store","slug":"new-store","description":"Short","is_active":true}'
```

Create a product you own
```bash
curl -X POST http://127.0.0.1:8000/api/stores/my-store/products/create/ \
  -H "Content-Type: application/json" \
  -H "Authorization: <your-credentials>" \
  -d '{"name":"Widget","description":"Text","price":"19.99","stock":50,"sku":"WID-001","is_active":true}'
```

---

## Status Codes

- `200 OK` — successful read
- `201 Created` — resource created
- `400 Bad Request` — validation errors (e.g., duplicate SKU)
- `403 Forbidden` — not owner or not authenticated
- `404 Not Found` — store or product not found
