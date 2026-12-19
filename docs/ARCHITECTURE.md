# Architecture

> This document describes the planned architecture and will evolve with the project.

This document describes how Fake Discount Detector is structured, how data
flows through it, and why key design decisions were made.

## Overview

The system is a **modular monolith**: a single application split into
clearly separated modules. It has three flows:

- **Write flow (daily, automatic):** collects product prices and stores them.
- **Notification flow (daily, after collection):** checks favorited products
  for newly started discounts and emails the users who follow them.
- **Read flow (on request):** analyzes stored price history and returns a
  discount verdict through the API.

![Architecture diagram](architecture.drawio.png)

All flows access the database only through the **Repository**.

> Note: the diagram shows the core write and read flows. The Auth and
> Notifier modules are described below and will be added to the diagram later.

## Components

| Component | Responsibility | Does NOT know about |
|---|---|---|
| **Scheduler** | Triggers the write flow once a day, then the notification flow | Which sites or products exist |
| **Collector** | Downloads product pages (`fetcher.py`) after checking robots.txt (`robots.py`); applies delays, timeouts and retries; adds `recorded_at`; isolates failures per product | Where the price is on the page |
| **Site Adapters (Parser)** | Extract price, displayed original price, stock and campaign info; one adapter per site, all with the same output format | How data is stored |
| **Repository** | The only module that talks to the database | Business rules or scoring |
| **Analysis Engine** | Takes a price history, applies rules, returns a score, category and reasons | HTTP, scraping or SQL |
| **Notifier** | Sends one email per user per newly started discount | How prices are collected |
| **Auth** | Registration, login, password hashing, JWT tokens | Prices or products |
| **API (FastAPI)** | Receives requests, calls the right modules, returns JSON | How the score is calculated |

## Target Site

The first adapter targets **DeFacto** (defacto.com.tr).

Why DeFacto:
- Discounts are shown on the product page (strikethrough price), which is
  exactly what the system analyzes.
- Prices are present in the initial page source; no browser automation needed.
- Campaign data includes a start date, so the 30-day rule can be applied
  against the real discount start.
- Single seller (no marketplace), and no member-only product prices.
- robots.txt allows product pages.

Where the data is: the page source contains a script that sets
`window.VIEWED_PRODUCT = {...}`. This value is valid JSON. Other scripts on
the page hold similar data as JavaScript objects (not valid JSON), so they
are not used.

Fields used from `VIEWED_PRODUCT` (verified on saved pages):

| Field | Meaning |
|---|---|
| `ProductVariantIndex` | Product (color variant) ID, same as the number at the end of the URL |
| `ProductPriceInclTax` | Regular price, tax included |
| `ProductVariantDiscountedPriceInclTax` | Product-level discounted price |
| `CampaignBadge` | Campaign data, or `null` when there is no campaign |
| `CampaignBadge.DiscountPrice` | Campaign price shown on the page |
| `CampaignBadge.StartDate` / `EndDate` | Campaign start and end (no time zone; assumed Turkey time) |
| `TotalProductStock` | Total stock across all sizes |

Fields deliberately not used: `DiscountSalePrice` (a display text such as
`"3149,99"`, empty when there is no discount; the numeric
`CampaignBadge.DiscountPrice` is used instead) and installment prices.

Color variants: each color has its own ID (`ProductVariantIndex`), and
the number at the end of the product URL is that ID. Opening the URL with
another color's ID shows that color. So each color is tracked as a
separate product. The adapter reads only the data whose
`ProductVariantIndex` matches the number in the URL.

Adapter logic (`src/parsers/defacto.py`):
- `CampaignBadge` is not null → `price` = `CampaignBadge.DiscountPrice`,
  `displayed_original_price` = `ProductPriceInclTax`
- No campaign but `ProductVariantDiscountedPriceInclTax` <
  `ProductPriceInclTax` → that discounted price, with the regular price as
  the original. This case has not been seen yet, so the adapter also logs a
  warning asking for the page to be saved as a new fixture.
- Otherwise → `price` = `ProductPriceInclTax`, `displayed_original_price` = NULL
- `in_stock` = `TotalProductStock` > 0
- Prices are read as `Decimal` (exact decimal numbers), never as `float`.

## Module Contracts

### Site Adapter → Repository
The adapter receives the page HTML and the expected product ID, and
returns only what it can read from the page:
- `variant_id`, `price`, `displayed_original_price` (NULL if no
  strikethrough price), `in_stock`, campaign start date (if any)

If the product ID on the page does not match the expected ID, the adapter
raises an error instead of returning data.

The Collector adds `recorded_at` (the moment it downloaded the page),
because the adapter only sees HTML and does not know when it was
downloaded. This keeps the adapter predictable: the same HTML always gives
the same result. The Repository adds `product_id` and `recorded_date`
(calculated in Europe/Istanbul time). The database generates `id`.

If the current price cannot be found, the adapter sends **no record** and
raises an error. The Collector logs the error with its reason and continues
with the next product. Temporary errors (timeouts, connection problems) are
retried first.

### Analysis Engine → API
- `score` (0–100): used for testing and tuning, not shown to users
- `category`: `real`, `suspicious`, `fake` or `insufficient_data`
- `reasons`: codes with numbers (for example: price spike, 7 days before,
  from 500 to 900). The presentation layer turns them into sentences.
- If there is not enough history, `score` is NULL, `category` is
  `insufficient_data`, and the result includes how many days of data exist
  and how many are needed.

## API Endpoints

| # | Action | Endpoint |
|---|---|---|
| 1 | Register | `POST /auth/register` |
| 2 | Log in | `POST /auth/login` |
| 3 | Add a favorite | `POST /favorites` |
| 4 | List my favorites | `GET /favorites` |
| 5 | Remove a favorite | `DELETE /favorites/{product_id}` |
| 6 | Turn email notifications on/off | `PATCH /favorites/{product_id}` |
| 7 | Get price history | `GET /products/{id}/prices` |
| 8 | Get discount analysis | `GET /products/{id}/analysis` |

The current user is identified from the JWT token, never from the URL.

## Data Model

![Data model diagram](data-model.drawio.png)

- `users`: id (PK), email (UNIQUE), password_hash, name, created_at
- `products`: id (PK), site, external_id, name, url, created_at
  - UNIQUE (`site`, `external_id`)
- `favorites`: user_id + product_id (composite PK), notify (default true),
  created_at
- `price_records`: id (PK), product_id (FK), price (NUMERIC), 
  displayed_original_price (NUMERIC, nullable), in_stock, recorded_date,
  recorded_at
  - UNIQUE (`product_id`, `recorded_date`)
- `notifications`: id (PK), user_id (FK), product_id (FK),
  discount_start_date, category, sent_at
  - UNIQUE (`user_id`, `product_id`, `discount_start_date`)

Only **raw facts** are stored. Scores are never stored; they are derived
from the price history.

## Scoring Rules (initial)

1. **30-day rule:** Is the displayed original price higher than the lowest
   price in the 30 days before the discount started? (Based on Turkish
   price labeling regulations.)
2. **Pre-sale price spike:** Did the price increase sharply in the days
   before the discount?
3. **Statistical anomaly:** Is the pre-discount price an outlier
   (z-score) compared to the product's normal price range?

Initial category thresholds (to be tuned with real data):
- 70–100 → `real`
- 40–69 → `suspicious`
- 0–39 → `fake`

## Notifications

- After each daily collection, the Analysis Engine checks favorited products.
- A discount is considered newly started when `displayed_original_price`
  changes from NULL to a value (or when a new campaign start date appears).
- Each user receives **one** email per discount, including its category.
  The `notifications` table prevents duplicates.
- If the product does not have enough history yet, the email says the
  discount cannot be evaluated yet.

## Configuration

Non-secret settings (config file):
- Collection time (09:00) and time zone (Europe/Istanbul)
- Delay between requests (7 seconds), request timeout (15 seconds),
  retry count (3)
- Maximum tracked products (50)
- User-Agent string with the project link (the repository page explains
  the project and how to reach the owner)
- Minimum history for analysis (14 days)
- Score thresholds (70 / 40)
- Sender email address

Secret settings (`.env`, never committed):
- `DATABASE_URL`, `JWT_SECRET`, `EMAIL_PASSWORD`

## Key Design Decisions

### 1. Modular monolith instead of microservices
- **Why:** Single developer, small scale. Microservices would add network,
  deployment and debugging complexity with no benefit.
- **Trade-off:** All modules scale together. Acceptable at this size;
  modules are separated so one can be extracted later if needed.

### 2. On-demand scoring
- **Decision:** The score is calculated when a user requests it, not
  precomputed. (The notification flow also calls the same engine.)
- **Why:** Always up to date; scoring rules can change without
  recalculating stored data.
- **Trade-off:** Slightly slower responses than reading a precomputed value.

### 3. One record per product per day (idempotency)
- **Decision:** A unique constraint on (`product_id`, `recorded_date`).
- **Why:** Running the job again on the same day never creates duplicates.

### 4. Failure isolation
- **Decision:** Each product is collected independently. Failures are
  logged with their reason and skipped.
- **Why:** One broken page or adapter never stops the whole job.

### 5. External configuration
- **Decision:** Settings live outside the code; secrets live in `.env`.
- **Why:** Behavior can change without editing code; secrets never reach
  the repository. (The product list is no longer config: users add
  products through the API, so it lives in the database.)

### 6. Site adapters (Adapter pattern)
- **Why:** Adding a new site means writing one new adapter; nothing else
  changes.

### 7. Shared products, personal favorites
- **Decision:** Each product is stored and collected once; `favorites`
  links users to products (many-to-many).
- **Why:** Two users following the same product do not double the requests.

### 8. NULL for missing original price
- **Decision:** If there is no strikethrough price,
  `displayed_original_price` is NULL, not a copy of the current price.
- **Why:** Stores only what the page shows, makes "was there a discount?"
  a simple check, and does not hide adapter failures.

### 9. No seller column (for now)
- **Decision:** No `seller` column in `price_records`.
- **Why:** DeFacto is a single-seller store (YAGNI). Needed only if a
  marketplace such as Trendyol or Hepsiburada is added later.

### 10. Product page price only
- **Decision:** The system tracks the price shown on the product page.
  Conditional cart campaigns (coupon codes, minimum basket amounts) are
  out of scope.
- **Why:** Those prices differ per user and are not visible on the page.

### 11. Products identified by site ID, not URL
- **Decision:** Each product has an `external_id` (the product's number on
  the site, for example the number at the end of a DeFacto URL).
  Uniqueness is (`site`, `external_id`), not `url`.
- **Why:** DeFacto finds a product only by the number at the end of the
  URL, so the same product can be opened with different URLs. Using the
  number prevents duplicate products and duplicate requests.

### 12. robots.txt checked in code with Protego
- **Decision:** Before downloading a page, the Collector checks the site's
  robots.txt with the `protego` library. Each site's robots.txt is
  downloaded once per run. If robots.txt is missing (4xx), everything is
  allowed; if it cannot be read (5xx or network error), nothing is allowed.
- **Why:** Python's built-in robots.txt parser does not support wildcard
  rules such as `*--*`, which DeFacto uses. When the rules are unknown,
  not downloading is the safe choice.

### 13. Polite fetching
- **Decision:** Every request sends an honest User-Agent with the project
  link and has a timeout. Timeouts, connection errors and 5xx errors are
  retried with growing waits (5, 10, 20 seconds). 403 and 429 stop
  requests to that site immediately, without retrying. 404 means the
  product may have been removed.
- **Why:** Retrying temporary problems makes collection reliable, while
  never retrying a refusal respects the site's decision.

## Folder Structure

```
fake-discount-detector/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── architecture.drawio.png
│   └── data-model.drawio.png
├── scripts/
│   └── explore_defacto.py   # one-off script used to find the page data
├── src/
│   ├── config.py            # non-secret settings
│   ├── collector/
│   │   ├── fetcher.py       # polite page downloads
│   │   └── robots.py        # robots.txt checks
│   ├── parsers/
│   │   └── defacto.py       # DeFacto adapter
│   ├── scheduler/           # planned
│   ├── repository/          # planned
│   ├── analysis/            # planned
│   ├── notifier/            # planned
│   ├── auth/                # planned
│   └── api/                 # planned
├── tests/
│   ├── fixtures/            # saved pages, not committed
│   ├── helpers.py           # fake responses and sessions for tests
│   ├── test_defacto_parser.py
│   ├── test_fetcher.py
│   └── test_robots.py
├── pyproject.toml           # pytest settings
├── requirements.txt
├── .env.example
└── README.md
```

Tests run with `pytest` and never send real requests. Tests that need the
saved DeFacto pages are skipped when those pages are not present.

## Scraping Policy

- Store only price, displayed original price, stock, campaign dates,
  product name and URL. No images, descriptions or reviews.
- Check robots.txt before adding a product.
- At most one request per product per day, with delays between requests.
- Identify the bot with an honest User-Agent that links to this repository.
- On 403, 429 or a CAPTCHA, stop requests to that site for the day.
  Never try to bypass blocking.
- Do not publish collected data or saved pages.
- Non-commercial, personal use only; not deployed publicly without the
  site owner's permission.
- If a site owner asks, stop collection and delete the collected data.

## Open Questions

- **Product-level discount:** No DeFacto product with a discount but no
  campaign has been found yet. The adapter handles this case and logs a
  warning if it appears.
- **Campaign time zone:** Campaign dates have no time zone. They are
  assumed to be Turkey time.
