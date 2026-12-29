---
name: yandex-market-api
description: 'Use for seller integrations with Yandex Market (Яндекс Маркет): catalog, prices, stocks, orders, warehouses, returns, reports, and buyer communication. Triggers include "Yandex Market API", "API Яндекс Маркета", "остатки на Маркете", businessId, campaignId, and api.partner.market.yandex.ru.'
---

# Yandex Market Partner API

This skill helps you call the Yandex Market Partner API (`https://api.partner.market.yandex.ru`). It bundles the full OpenAPI 3.0 spec from the **official repository** (`github.com/yandex-market/yandex-market-partner-api`) — 167 paths / 177 operations (2026-12-29).

The spec is large. Don't read it whole — use the helpers described below to pull only what you need.

## Authentication — Api-Key header

The primary (and recommended) auth is a single header:

```http
Api-Key: <ключ>
```

The user creates keys in the seller cabinet: **иконка аккаунта → Настройки → API и модули → Авторизация через Api-Key**. Each key gets an access scope at creation (read-only / full / по разделам) — a read-only key gets `403` on mutating methods.

The spec also lists an **OAuth** scheme (scope `market:partner-api`) for apps acting on behalf of sellers — Yandex has been phasing it out in favor of Api-Key; only go there if the user explicitly builds a multi-seller app, and check the current official docs (`yandex.ru/dev/market/partner-api/doc/`) for the flow.

There is no sandbox host — this is the live cabinet. Test orders exist as a feature (`fake` order flags), but mutating calls hit the real store.

## businessId vs campaignId — the #1 source of confusion

Two different identifiers route every request:

- **`businessId`** — the cabinet («бизнес»). Paths like `/v2/businesses/{businessId}/...` operate on the shared catalog: offer-mappings (карточки), prices for all stores, promos, feedback, Q&A.
- **`campaignId`** — one store = one placement model inside the cabinet. Paths like `/v2/campaigns/{campaignId}/...` operate per store (orders, stock reads, shipments, outlets). New stock and price writes use a business path with the target in each item.

Get both from `GET /v2/campaigns` (each campaign carries its `business.id`). **`campaignId` is NOT the «номер магазина» shown in the cabinet UI** — the cabinet shows it under Настройки → API и модули → «Идентификатор кампании». Passing a shop number where a campaignId is expected yields 404/403.

### Stock, price and report migrations

- **Write stocks (FBS, DBS, Express):** `POST /v4/businesses/{businessId}/offers/stocks/update` replaces both campaign-level v2 PUT and business-level v3 POST. Send 1–2,000 `offers`; each has the exact string `offerId` (preserve leading zeroes), a non-negative `count` and **one** target. For a standalone warehouse, use `partnerWarehouseId` from `POST /v3/businesses/{businessId}/warehouses` → `result.warehouses[].id`. For a group use the `campaignId` of **one** member store, not `groupInfo.id`. This changes stock across the group. A grouped warehouse ID causes `GROUPED_WAREHOUSE`. Do not send duplicate SKU/target pairs, even via different stores of the same group. If supplied, `updatedAt` must be ISO 8601 with offset, no more than 24 hours in the past or one hour in the future.
- **Read stocks:** the distinction remains. Without groups use `POST /v3/businesses/{businessId}/offers/stocks` for partner warehouses. With groups, inspect `POST /v2/businesses/{businessId}/warehouses` and read `POST /v2/campaigns/{campaignId}/offers/stocks`. The latter also covers FBY and LaaS; do not use v4 to write their stock.
- **Write prices:** `POST /v3/businesses/{businessId}/offer-prices/update` replaces the two deprecated v2 `offer-prices/updates` calls. In `offers`, omit `campaignId` for the shared price or set it for a specific store.
- **Check partial failure:** both new write methods can return HTTP 200 with rejected items in `result.rejectedOffers`. Match errors to the SKU and target; accepted entries are not listed. Do not replay an entire batch after a partial rejection.
- **Report status:** use `POST /v3/businesses/{businessId}/reports/info` with 1–20 unique `reportIds` instead of `GET /v2/reports/info/{reportId}`. Match results by ID, not array order, and check each report's status or error. Do not start new exports for deprecated goods-turnover or sales-geography reports.

## How to find the right endpoint — DO THIS FIRST

```bash
# 1) See all sections with endpoint counts
python3 scripts/lookup_endpoint.py tags

# 2) Find endpoints by keyword (matches path, summary, tag — case-insensitive,
#    auto-falls-back to a shorter stem so Russian inflections work)
python3 scripts/lookup_endpoint.py search остатки
python3 scripts/lookup_endpoint.py search /offer-mappings
python3 scripts/lookup_endpoint.py search --tag orders

# 3) Get full operation details (parameters, request/response schemas, deprecation)
python3 scripts/lookup_endpoint.py show /v1/businesses/{businessId}/orders --method post
python3 scripts/lookup_endpoint.py show /v2/businesses/{businessId}/offer-mappings --method post
```

`show` resolves top-level `$ref` for readability but leaves nested refs alone — for a deeper schema, read `references/yandex-market-openapi.json` directly with `jq`:

```bash
jq '.components.schemas.UpdateOfferMappingDTO' references/yandex-market-openapi.json
```

For a category overview, browse [references/index.md](references/index.md) — a flat per-section list of all paths with the placement models each method applies to.

**Why this matters:** many methods exist in `/v1` and `/v2` variants, several are deprecated with successors named only in the description (e.g. `GET /v2/campaigns/{campaignId}/orders` is deprecated → `POST /v1/businesses/{businessId}/orders`), and method applicability depends on the placement model. Guessing leads to 404s or calling endpoints that don't apply to the user's store model.

## Placement models

Every order/stock/shipment method is tagged with the models it applies to — shown in `search` output, `show` tags, and `index.md` brackets:

- **FBY** — fulfillment by Yandex (склад Маркета);
- **FBS** — fulfillment by seller (свой склад, доставка Маркетом);
- **DBS** — delivery by seller (свой склад и своя доставка);
- **Express** — FBS с экспресс-доставкой;
- **laas** — logistics-as-a-service (отдельная логистика Маркета);
- **trai** — additional upstream tag on selected order methods. Check the exact method's applicability; do not infer support from other order methods.

Before suggesting an endpoint for orders/stocks/shipments, confirm which model the user's store runs — a DBS-only method 404s/403s on an FBY campaign.

## Calling pattern

```bash
# example: list campaigns (the first call to make — gives campaignId + businessId)
curl -s "https://api.partner.market.yandex.ru/v2/campaigns" \
  -H "Api-Key: $YM_API_KEY" | jq .

# example: catalog cards (business-level, POST with filters + cursor pagination)
curl -s -X POST "https://api.partner.market.yandex.ru/v2/businesses/$BUSINESS_ID/offer-mappings?limit=50" \
  -H "Api-Key: $YM_API_KEY" -H "Content-Type: application/json" \
  -d '{}' | jq .

# inspect the stock update contract offline before any write
python3 scripts/lookup_endpoint.py show '/v4/businesses/{businessId}/offers/stocks/update' --method post
```

Example v4 request body (standalone warehouse and a separate group). Replace
both targets with verified IDs; never send sample inventory to a live account:

```json
{"offers":[{"offerId":"0557722","partnerWarehouseId":789,"count":4},{"offerId":"SKU-2","campaignId":123456,"count":12}]}
```

For Python, use `requests`/`httpx` with the same header. No SDK needed — every endpoint is a plain JSON HTTP call.

## Conventions and gotchas

- **Base URL** is `https://api.partner.market.yandex.ru` (no trailing slash). Paths from the spec are appended directly.
- **Mixed HTTP verbs**: 125 POST / 35 GET / 15 PUT / 2 DELETE. Many reads are POST because filters go in the body. Check the method with `show`, don't assume.
- **Pagination is cursor-based**: query params `pageToken` + `limit`, response carries `paging.nextPageToken`. The older `page`/`pageSize` params are deprecated — don't use them in new code. `limit` often has **no default**: omitting it can change response shape or return everything.
- **`sku` here means the seller's own offer ID** (ваш SKU/артикул), not a marketplace-generated ID. Market's own card ID is `marketSku` where it appears.
- **Deprecated methods** are flagged in `search`/`show`/`index.md`; check the `description` for a successor or retirement notice. Several high-traffic paths are deprecated (orders listing per campaign → business-level `POST /v1/businesses/{businessId}/orders`), so check before reusing old integration patterns.
- **Descriptions contain Yandex docs-platform markup** (`{% include ... %}`, `{% note %}`, `{#T}`, `{{ limit-param-description }}`) — these are unresolved includes from the source repo. In particular, **per-method rate limits live in those includes and are NOT visible in the spec**; the real limits are on the docs site. Treat `420 LIMIT` responses as authoritative.
- **Dates** are mostly `DD-MM-YYYY` in query params (старый стиль) and ISO 8601 in newer JSON bodies — check the field's `format`/`example` in the schema, this API mixes both.
- **Orders older than 30 days** (delivered/cancelled) disappear from the campaign orders method — use business-level orders or stats methods for history.

## Errors

Error wrapper is consistent across the API:

```json
{"status": "ERROR", "errors": [{"code": "...", "message": "..."}]}
```

- `400` — validation: re-read the request schema with `show`.
- `401` — missing/bad Api-Key.
- `403` — key scope doesn't allow this method, or the campaign belongs to another business.
- `404` — wrong path, wrong campaignId/businessId, or method not applicable to this placement model.
- `420` — **rate limit** (Yandex uses 420, not 429): back off, halve the request rate, retry with exponential backoff.
- `423` — method locked for this campaign (e.g. model mismatch or feature disabled).
- `500` — retry reads with bounded backoff. For writes, check the resulting state before retrying.

When you report an error to the user, include the HTTP status and relevant error codes; redact credentials and buyer data.

## Sections at a glance

See [references/index.md](references/index.md) for all functional sections, model tags and deprecated operations. For new catalog workflows look up `/v1/businesses/{businessId}/offers/documents` (documents and their create/update/delete methods) or `/v2/businesses/{businessId}/size-tables` (selection, charts, creation and updates).

## Working with the user

- If the user's request maps to one obvious endpoint, look it up, show them the call you're about to make (URL, method, body), and execute when they confirm.
- If the request is ambiguous (e.g. "обнови цены" — business-level for all stores or campaign-level for one?), `search` first and ask which they mean.
- Start sessions with `GET /v2/campaigns` when IDs are unknown — it resolves both campaignId and businessId and shows the placement model of each store.
- Before stock or partner-warehouse operations for FBS/DBS/Express, establish whether warehouse groups exist; that determines the read method and the target field for a v4 stock update.
- When credentials are missing, ask the user to configure `YM_API_KEY` locally and explain where to get it (кабинет → Настройки → API и модули). Don't fabricate test calls without credentials — prepare the curl/python command and let the user run it.
- Watch out for endpoints that mutate state (цены, остатки, статусы заказов, отгрузки). Confirm with the user before sending — there is no sandbox.
