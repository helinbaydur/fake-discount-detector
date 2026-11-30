# Fake Discount Detector

Tracks e-commerce product prices daily and scores whether advertised discounts are real, based on price history and anomaly detection.

Some e-commerce sites raise prices a few days before a sale and then advertise a big "discount". This project tracks product prices every day, analyzes their history, and gives each discount a "how real is it?" score.

## Planned Features
- Daily price scraping for selected products
- Price history storage in PostgreSQL
- Discount scoring based on the 30-day lowest price rule
- Anomaly detection for suspicious price jumps
- REST API with FastAPI

## Architecture

![Architecture diagram](docs/architecture.drawio.png)

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, data flow and key design decisions.

## Status
