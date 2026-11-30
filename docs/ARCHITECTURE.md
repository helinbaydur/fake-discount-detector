# Architecture

> This document describes the planned architecture and will evolve with the project.

This document describes how Fake Discount Detector is structured, how data
flows through it, and why key design decisions were made.

## Overview

The system is a **modular monolith**: a single application split into
clearly separated modules. It has two independent flows:

- **Write flow (daily, automatic):** collects product prices and stores them.
- **Read flow (on request):** analyzes stored price history and returns a
  discount score.

![Architecture diagram](architecture.drawio.png)

Both flows access the database only through the **Repository**.

## Components

| Component | Responsibility | Does NOT know about |
|---|---|---|
| **Scheduler** | Triggers the write flow once a day | Which sites or products exist |
| **Collector** | Downloads product pages; handles delays, retries and robots.txt checks | Where the price is on the page |
| **Site Adapters (Parser)** | Extracts price, original price and stock info; one adapter per site, all with the same output format | How data is stored |
| **Repository** | The only module that talks to the database | Business rules or scoring |
| **Analysis engine** | Takes a price history, applies rules, returns a score with reasons | HTTP, scraping or SQL |
| **API (FastAPI)** | Receives requests, calls the analysis engine, returns JSON | How the score is calculated |

## Data Model (initial)

- `products`: id, name, url, site, created_at
- `price_records`: id, product_id, price, displayed_original_price,
  in_stock, recorded_date, recorded_at
  - Unique constraint on (`product_id`, `recorded_date`)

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

Each rule contributes a weighted part of the final score (0–100), and the
API returns the reasons alongside the score.

## Key Design Decisions

### 1. Modular monolith instead of microservices
- **Why:** Single developer, small scale. Microservices would add network,
  deployment and debugging complexity with no benefit.
- **Trade-off:** All modules scale together. Acceptable at this size;
  modules are separated so one can be extracted later if needed.

### 2. On-demand scoring
- **Decision:** The score is calculated when a user requests it, not
  precomputed.
- **Why:** Always up to date; scoring rules can change without
  recalculating stored data. Data volume is small, so calculation is fast.
- **Trade-off:** Slightly slower responses than reading a precomputed
  value. Can add caching later if needed.

### 3. One record per product per day (idempotency)
- **Decision:** A unique constraint on (`product_id`, `recorded_date`).
- **Why:** If the scheduler runs twice on the same day, no duplicate
  records are created. Running the job again is always safe.

### 4. Failure isolation
- **Decision:** Each site and each product is collected independently.
  Failures are logged and skipped.
- **Why:** If one site changes its layout or goes down, other sites are
  still collected. A broken adapter never stops the whole job.

### 5. External configuration
- **Decision:** Product list, request delays and database URL live outside
  the code (config file and `.env`).
- **Why:** Behavior can be changed without editing code; secrets never end
  up in the repository.

### 6. Site adapters (Adapter pattern)
- **Decision:** Each e-commerce site has its own adapter with a shared
  output format.
- **Why:** Adding a new site means writing one new adapter; nothing else
  changes.

## Planned Folder Structure

```
fake-discount-detector/
├── docs/
│   ├── ARCHITECTURE.md
│   └── architecture.drawio.png
├── src/
│   ├── scheduler/
│   ├── collector/
│   ├── parsers/        # one adapter per site
│   ├── repository/
│   ├── analysis/
│   └── api/
├── tests/
├── config/
├── .env.example
└── README.md
```

## Scraping Ethics

- Respect each site's `robots.txt` and terms of service.
- Limit request rate with delays between requests.
- Use an honest User-Agent.
- Collect only public product price data.
