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

## Disclaimer

This is a personal, non-commercial project built for educational purposes.

- It is not affiliated with, endorsed by, or connected to DeFacto or any other retailer. All trademarks belong to their respective owners.
- It collects only publicly visible price, stock and campaign information. Product images, descriptions and other content are not stored or redistributed.
- It follows each site's robots.txt rules, sends at most one request per product per day, and identifies itself with an honest User-Agent.
- Collected data is kept locally and is not published.
- If a site owner asks for collection to stop, it will be stopped and the collected data will be deleted.