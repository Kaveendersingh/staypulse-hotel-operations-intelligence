# StayPulse — Project Decision Log

## 1. Purpose

This document records significant business, technical, architectural and implementation decisions made throughout the StayPulse project lifecycle.

## 2. Decision Register

| ID | Decision | Rationale | Status |
|---|---|---|---|
| DEC-001 | Use synthetic hotel data exclusively | Protect guest privacy and confidential business information | Accepted |
| DEC-002 | Use PostgreSQL as the primary database | Support relational modelling, constraints and analytical SQL | Accepted |
| DEC-003 | Separate physical properties from property listings | Support multiple listings for the same physical hotel | Accepted |
| DEC-004 | Maintain inventory at physical property level | Prevent inventory duplication and double-selling across listings | Accepted |
| DEC-005 | Maintain fixed CRN at physical property level | Represent contracted room capacity consistently | Accepted |
| DEC-006 | Maintain daily SRN, BRN and URN | Enable daily inventory, demand and occupancy analysis | Accepted |
| DEC-007 | Use numeric booking IDs | Maintain consistent booking identification | Accepted |
| DEC-008 | Assign one unique alphanumeric invoice number per booking | Ensure invoice traceability and uniqueness | Accepted |
| DEC-009 | Separate payment and refund transactions from bookings | Support multiple financial transactions per booking | Accepted |
| DEC-010 | Use Python for synthetic data generation and ETL | Enable reproducible and automated data processing | Accepted |
| DEC-011 | Use a public GitHub repository with MIT License | Enable portfolio visibility and open-source collaboration | Accepted |
| DEC-012 | Maintain an isolated Python virtual environment | Prevent dependency conflicts between projects | Implemented |
| DEC-013 | Maintain pinned dependencies in requirements.txt | Improve environment reproducibility | Implemented |
| DEC-014 | Store credentials in local environment variables | Prevent exposure of sensitive configuration | Partially implemented |
| DEC-015 | Exclude generated datasets and reports from Git | Reduce repository size and unnecessary version tracking | Implemented |
| DEC-016 | Maintain separate documentation and executable test directories | Improve SDLC traceability and testing organization | Implemented |
| DEC-017 | Use .gitkeep files to preserve empty directories | Maintain consistent repository structure | Implemented |
| DEC-018 | Maintain Markdown-based change and decision logs alongside Word documents | Improve readability and version tracking on GitHub | Implemented |
| DEC-019 | Install dependencies incrementally by development phase | Avoid unnecessary dependencies and simplify troubleshooting | Accepted |
| DEC-020 | Use a fixed random seed for synthetic data generation | Support reproducible datasets and testing | Planned |

## 3. Business Rules

### BR-001 — Shared Physical Inventory

Multiple property listings may represent the same physical hotel. Room availability must be managed at the physical property level.

A room blocked or occupied through one listing must not be independently available through another listing.

### BR-002 — Daily Inventory Metrics

- CRN: Contracted Rooms.
- SRN: Sellable Rooms.
- BRN: Booked Rooms per Night.
- URN: Used Rooms per Night.

CRN remains fixed for each physical property, while SRN, BRN and URN are maintained daily.

### BR-003 — Booking Identification

Each booking must have a unique numeric booking ID and one unique alphanumeric invoice number.

## 4. Technical Environment

| Component | Configuration |
|---|---|
| Operating System | Windows |
| Development IDE | Visual Studio Code |
| Python Version | 3.13.9 |
| Version Control | Git |
| Remote Repository | GitHub |
| Virtual Environment | .venv |
| Dependency Management | pip and requirements.txt |
| Database | PostgreSQL — implementation pending |
| License | MIT |

## 5. Resolved Technical Issues

### ISS-001 — Git Not Detected in VS Code

Resolution: Installed Git for Windows and verified the installation using git --version.

### ISS-002 — Python Interpreter Detection

Resolution: Identified the existing Anaconda Python installation and created a project-specific virtual environment. Terminal interpreter verified; VS Code editor interpreter selection requires confirmation.

### ISS-003 — PowerShell Execution Policy

Resolution: Applied RemoteSigned execution policy at process scope and successfully activated the virtual environment.

### ISS-004 — Dependency Verification

Resolution: Verified dependency consistency using pip check and successfully imported all initial project libraries.

## 6. Pending Decisions and Validations

- PostgreSQL version and deployment configuration.
- Database schema execution and constraint validation.
- Synthetic dataset size and historical date range.
- Property and room distribution.
- Booking demand and seasonality patterns.
- Data quality thresholds.
- KPI calculation and aggregation validation.
- Cloud deployment configuration.
- CI/CD workflow design.

## 7. Revision History

| Version | Date | Description |
|---|---|---|
| 1.0 | 2026-11-26 | Initial decision register and implementation records |
## Implementation Decision Log — Database v1.1

**Recorded on:** 03 December 2026

| Decision ID | Area | Decision | Rationale | Status |
|---|---|---|---|---|
| IMP-001 | Database Infrastructure | Use Neon cloud-hosted PostgreSQL | Local PostgreSQL installation is restricted on the development laptop | Implemented |
| IMP-002 | Database Connectivity | Use SQLAlchemy with Psycopg | Maintain reusable Python database connectivity | Implemented |
| IMP-003 | Security | Store database credentials in an ignored .env file | Prevent credentials from being committed to GitHub | Implemented |
| IMP-004 | Database Versioning | Preserve schema v1.0 and develop modular schema v1.1 | Maintain historical design and improve maintainability | Implemented |
| IMP-005 | Database Namespace | Use a dedicated staypulse schema | Separate project objects from other database objects | Implemented |
| IMP-006 | Primary Keys | Use automatically generated identity columns for country identifiers | Ensure unique internal identifiers without manual assignment | Implemented |
| IMP-007 | Data Integrity | Enforce primary key, unique, NOT NULL and check constraints | Prevent invalid and duplicate master data | Implemented |
| IMP-008 | Timestamp Management | Use TIMESTAMPTZ for audit timestamps | Support operations across multiple timezones | Implemented |
| IMP-009 | Audit Automation | Use a reusable timestamp update function and table-level triggers | Standardize record modification tracking | Implemented |
| IMP-010 | Master Data | Initialize six operational countries | Support the initial geographical scope of StayPulse | Implemented |
| IMP-011 | Seed Management | Use ON CONFLICT DO NOTHING for country seeds | Prevent duplicate records during repeated seed execution | Implemented |
| IMP-012 | Testing Strategy | Perform positive, negative and data quality testing | Validate database functionality and constraint enforcement | Implemented |
| IMP-013 | Testing Safety | Use transactions and rollback for temporary test data | Preserve operational reference data during testing | Implemented |
| IMP-014 | Documentation | Maintain table-level data dictionaries and test reports | Improve traceability, maintainability and technical understanding | Implemented |
| IMP-015 | Development Workflow | Follow incremental table-level implementation, testing, documentation and version control | Reduce integration risks and improve development quality | Adopted |
| IMP-016 | Data Privacy | Use synthetic operational data and public reference data only | Protect confidential company and guest information | Adopted |
| IMP-017 | Database Execution | Execute SQL manually through Neon during initial development | Understand database behavior before introducing automated deployment | Adopted |
| IMP-018 | Regression Testing | Introduce automated database regression testing in a later implementation phase | Support repeatable validation as the database grows | Planned |
| IMP-019 | Financial Reporting | Maintain local currency at country level and use USD for global reporting | Support standardized cross-country financial analysis | Partially Implemented |
| IMP-020 | Timezone Management | Maintain country-level default timezones and future property-level timezone configuration | Support accurate local operational scheduling | Partially Implemented |

### Implementation Checkpoint — Countries Master Table

- Database schema version: 1.1
- Module: Organization and Employee Hierarchy
- Implemented table: staypulse.countries
- Initial master records: 6
- Planned SQL test cases: 15
- Reported passed test cases: 15
- Reported failed test cases: 0
- Reported pass rate: 100%
- Test report: TR-001
- Data dictionary: DD-001
- Next implementation target: Hubs Master Table

### Known Technical Limitations

- Country and currency code constraints validate format rather than official ISO membership.
- Timezone names have been validated through SQL tests but are not enforced by a database constraint.
- Identity sequences may contain gaps after rolled-back transactions.
- Automated schema deployment and regression testing remain pending.
- Planned foreign key relationships will be implemented with dependent tables.

### Pending Business Decision Consolidation

Previously discussed business requirements and design decisions will be consolidated into the formal decision log before the implementation of their respective modules.

This implementation checkpoint does not replace or renumber existing business decision IDs.
## 2026-12-18 - V2 Rebuild Decisions

| Decision | Rationale |
|---|---|
| Separate V2 development database | Protect the existing V1 database and support safe rebuilds. |
| Fixed historical reporting period | Enable reproducible synthetic data generation and comparisons. |
| Demand-driven booking generation | Achieve more realistic hotel occupancy and seasonality. |
| Transactional rebuild scripts | Support integrity validation and rollback on failure. |
| Exact actual-checkout timestamps | Calculate 72-hour review eligibility accurately. |
| Preserve existing Power BI model | Avoid rebuilding 174 existing DAX measures. |
| Bridge-level maintenance incidents | Avoid duplicate tickets for locks sharing a bridge. |
| Exclude generated data and credentials from Git | Protect sensitive configuration and avoid repository bloat. |

Booking-specific lock access event generation remains pending
until room-level allocation mapping is verified.

The existing scheduled checkout-date cohort relationship
is retained for reporting; review eligibility uses the
actual checkout timestamp.
