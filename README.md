# StayPulse | Hotel Operations Intelligence Platform

**An end-to-end hotel operations analytics and business intelligence portfolio project.**

StayPulse combines synthetic hospitality data, Python ETL,
PostgreSQL and Power BI to transform operational transactions
into meaningful business insights across revenue, inventory,
guest experience and digital operations.

> Project Status: Active Development | V2 Database and Power BI Model Completed

---

## Project at a Glance

| Metric | Scale |
|---|---:|
| Synthetic Dataset Records | 1,024,051 |
| Countries | 6 |
| Physical Hotels | 12 |
| Commercial Listings | 15 |
| Contracted Rooms | 815 |
| Bookings | 71,196 |
| Guests | 53,431 |
| PostgreSQL Database Size | 272 MB |
| Power BI DAX Measures | 174 |
| SQL Reporting Views | 10 |
| Validated Foreign Key Constraints | 43 |

All data is synthetic and generated for educational and portfolio
purposes. No real hotel or guest data is used.

## Business Problem

Hotel operations generate large amounts of fragmented data
across booking, payment, inventory, guest review, communication
and smart lock systems.

StayPulse demonstrates how these datasets can be integrated
into a unified analytical platform for:

- Revenue and financial performance monitoring.
- Demand forecasting readiness and occupancy analysis.
- Guest satisfaction and root cause analysis.
- Digital check-in adoption tracking.
- Guest communication performance monitoring.
- Smart lock health and maintenance SLA management.

## Architecture

```mermaid
flowchart LR
    A[Synthetic Data Generation] --> B[Python and Pandas ETL]
    B --> C[PostgreSQL - Neon Cloud]
    C --> D[SQL Reporting Views]
    D --> E[Power BI]
    D -.-> F[Excel Reporting]
    C -.-> G[Analytics and ML]
    C -.-> H[Web Application]
```

Solid connections represent the implemented core pipeline.
Dashed connections indicate planned or not fully verified modules.

## Technology Stack

| Layer | Technologies |
|---|---|
| Data Engineering | Python, Pandas, SQLAlchemy |
| Database | PostgreSQL, Neon Cloud |
| Database Design | Relational Schema, Constraints, Indexes, Views |
| Business Intelligence | Power BI, Power Query, DAX |
| Reporting | Excel, Python |
| Version Control | Git, GitHub |
| Planned Analytics | Sentiment Analysis, Anomaly Detection |
| Planned Application | Streamlit / Lovable |
| Planned CI/CD | GitHub Actions |

## Business Intelligence Metrics

The V2 synthetic dataset produces the following analytical snapshot:

| Business KPI | Value |
|---|---:|
| Total Revenue | USD 20.70M |
| Room Revenue | USD 19.39M |
| Ancillary Revenue | USD 1.31M |
| Occupancy | 87.07% |
| Average Daily Rate (ADR) | USD 77.15 |
| Revenue per Available Room (RevPAR) | USD 67.17 |
| Average Guest Rating | 7.60 / 10 |
| Overall Review Conversion | 39.77% |
| Review Conversion Within 72 Hours | 31.89% |
| Digital Check-in Adoption | 70.04% |
| Guest Communications | 236,274 |

These results demonstrate analytical capabilities using synthetic
data and are not real-world business achievements.

## Core Functional Modules

### 1. Bookings and Inventory

- Demand-driven synthetic booking generation.
- Multi-room bookings and dual property listings.
- Daily room-night and inventory reconciliation.
- Occupancy, cancellations and booking source analysis.

### 2. Revenue and Financial Analytics

- Room and ancillary revenue tracking.
- Payments, refunds and transaction analytics.
- Multi-currency reporting with USD conversion.
- ADR, RevPAR and TRevPAR calculations.

### 3. Guest Experience

- Review and rating normalization.
- Issue categorization and root cause analysis.
- Review conversion and response performance.
- Exact timestamp-based 72-hour review eligibility.

### 4. Digital Operations

- Digital pre-check-in eligibility and adoption.
- Identity and payment verification tracking.
- Guest communication delivery and failure analysis.

### 5. Smart Locks and Maintenance

- Smart lock battery and connectivity telemetry.
- Preventive and reactive maintenance tracking.
- Maintenance costs and SLA analysis.
- Bridge-level incident management.

## Data Engineering and Quality

The database rebuild is supported by reproducible generation
scripts, transactional ETL pipelines and reconciliation checks.

| Quality Check | Result |
|---|---|
| Final database table reconciliation | Passed |
| Booking revenue reconciliation | Zero mismatches |
| Foreign key validation | 43 validated |
| Power BI source reconciliation | Passed |
| DAX measures retained after V2 refresh | 174 |
| Missing room and ancillary revenue FX rates | Zero |
| 72-hour review classification reconciliation | Passed |

Testing evidence is available in
[docs/testing/test_results](docs/testing/test_results/).

## Power BI Report

The existing Power BI model contains 174 DAX measures and
has been refreshed using the V2 PostgreSQL development database.

The report file is available here:

[StayPulse Operations Dashboard (.pbix)](powerbi/StayPulse_Operations_Dashboard.pbix)

### Planned Report Pages

- [ ] Executive Overview - In Progress
- [ ] Revenue and Finance
- [ ] Bookings and Occupancy
- [ ] Guest Experience
- [ ] Digital Operations
- [ ] Smart Lock Operations

## Repository Structure

```text
staypulse-hotel-operations-intelligence/
|
|-- src/
|   |-- data_generation/
|   |-- etl/
|   |-- analytics/
|
|-- sql/
|   |-- schema/
|   |-- seeds/
|   |-- queries/
|   |-- views/
|
|-- powerbi/
|   |-- StayPulse_Operations_Dashboard.pbix
|
|-- docs/
|   |-- requirements/
|   |-- design/
|   |-- testing/
|   |-- DECISION_LOG.md
|
|-- app/
|-- tests/
|-- requirements.txt
|-- CHANGELOG.md
```

## Getting Started

Create a Python virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configure database credentials locally using the environment
variables documented in the project configuration.

The V2 rebuild scripts contain development database endpoint
guards and manual confirmations to prevent unintended changes
to existing databases.

A portable, automated database initialization workflow
is planned. The rebuild scripts should not be executed
against a production database.

Generated datasets and database credentials are excluded
from version control.

## Development Roadmap

| Milestone | Status |
|---|---|
| Project Requirements and Database Design | Implemented |
| Synthetic Data Generation V2 | Completed |
| PostgreSQL and Core ETL Rebuild | Completed |
| Database and SQL Validation | Completed |
| Power BI Data Model and Refresh | Completed |
| Power BI Dashboard Design | In Progress |
| Excel Reporting Automation | Script Available |
| Sentiment Analysis | Planned |
| Anomaly Detection | Planned |
| Web Application | Planned |
| Application Cloud Deployment | Planned |
| GitHub Actions and CI/CD | Planned |

Full end-to-end application testing has not yet been completed.

## Documentation

- [Decision Log](docs/DECISION_LOG.md)
- [Changelog](CHANGELOG.md)
- [Database Design](docs/design/)
- [Test Results](docs/testing/test_results/)

## About the Developer

**Kaveender Singh**

Computer Science Engineering graduate with experience in
business analysis, international hotel operations,
process automation and operational analytics.

StayPulse is an independent portfolio project inspired by
practical hospitality operations and business intelligence
use cases.

## License

MIT License. See [LICENSE](LICENSE) for details.
