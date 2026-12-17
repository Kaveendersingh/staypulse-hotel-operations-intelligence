# StayPulse — Change Log

All significant project changes will be documented in this file.

## [0.1.0] — 2026-11-26

### Added
- Project Blueprint and SDLC Implementation Roadmap.
- Database Design and Data Specification v1.0.
- Initial PostgreSQL database schema.
- GitHub repository with MIT License.
- Structured project directories for documentation, data, SQL, ETL, analytics, reporting, application development and testing.
- Python 3.13.9 virtual environment.
- Initial Python dependencies and requirements.txt.
- Environment configuration template (.env.example).
- Git ignore rules for credentials, virtual environments and generated outputs.
- Directory placeholders using .gitkeep.

### Verified
- Git installation and remote repository configuration.
- Local repository cloning and main branch.
- Python virtual environment activation.
- Python dependency consistency.
- Successful import of all initial Python libraries.
- Git exclusion rules for credentials and virtual environment.

### Resolved
- Git detection issue in VS Code.
- PowerShell virtual environment activation error using a session-scoped execution policy.

### Pending
- Database schema execution and validation.
- PostgreSQL installation and configuration.
- Synthetic data generation.
- ETL pipeline development.
- Automated testing.
- First development commit and GitHub push.
## [Unreleased]

### Added

#### Database Infrastructure
- Configured cloud-hosted Neon PostgreSQL database.
- Implemented Python-based database connectivity using SQLAlchemy and Psycopg.
- Added environment-based database configuration.
- Introduced modular database schema version 1.1.
- Created reusable automatic timestamp update function.

#### Organization Module
- Implemented Countries Master Table.
- Added automatic identity generation.
- Added primary key, unique, NOT NULL and check constraints.
- Implemented automatic record modification timestamp trigger.
- Added seed data for six operational markets: UAE, Saudi Arabia, Bahrain, Malaysia, Indonesia and Turkey.
- Implemented idempotent country seed insertion.

#### Testing and Quality Assurance
- Added 15 SQL validation test cases.
- Implemented positive and negative constraint testing.
- Implemented transaction-based testing with rollback.
- Validated automatic identity generation and default values.
- Validated timestamp trigger functionality.
- Validated seed idempotency and timezone reference values.
- Recorded a reported 100% pass rate across all 15 planned test cases.

#### Documentation
- Added Countries Master Table Test Report (TR-001).
- Added Countries Master Table Data Dictionary (DD-001).
- Documented database constraints, business rules, indexes, triggers, planned relationships and known limitations.

### Changed
- Introduced modular schema v1.1 alongside the preserved schema v1.0.
- Adopted cloud-hosted PostgreSQL for database development.
- Introduced a table-level implementation, testing and documentation workflow.
## 2026-12-18 - V2 Data and BI Checkpoint

### Added

- Demand-driven booking generation and inventory planning.
- Development database ETL for 71,196 bookings.
- Financial, review, RCA and digital operations rebuilds.
- Historical smart lock telemetry and maintenance records.
- Final database reconciliation report.
- Power BI-compatible reporting view migration.
- Executive Overview dashboard initial layout.

### Changed

- Rebuilt occupancy from 2.68% to 87.07%.
- Updated Power BI connection to the V2 development database.
- Preserved the existing 174 DAX measures.
- Added actual check-in and checkout timestamps to booking reporting.
- Added exact review delay and 72-hour eligibility fields.

### Fixed

- Corrected 72-hour review conversion calculation.
- Previously, 15,107 reviewed bookings were classified as timely.
- Exact timestamp-based validation confirmed 18,568 timely reviews.

### Verified

- All executed final database audit checks passed.
- Zero booking revenue reconciliation mismatches.
- Power BI record counts reconciled against PostgreSQL.

### Pending

- Complete dashboard visual design and interaction testing.
- Excel automation verification, analytics, application and CI/CD.
