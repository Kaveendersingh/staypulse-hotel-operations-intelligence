# StayPulse — Countries Master Table Data Dictionary

## 1. Document Information

| Parameter | Details |
|---|---|
| Project | StayPulse — Hotel Operations Intelligence Platform |
| Document ID | DD-001 |
| Document Version | 1.0 |
| Database Version | 1.1 |
| Module | Organization and Employee Hierarchy |
| Created On | 03 December 2026 |
| Database Engine | PostgreSQL 18.7 |
| Database Provider | Neon |
| Implementation Status | Implemented and Tested |

## 2. Table Information

| Parameter | Description |
|---|---|
| Schema | staypulse |
| Table Name | countries |
| Fully Qualified Name | staypulse.countries |
| Table Type | Master / Reference Table |
| Data Grain | One row per country |
| Primary Key | country_id |
| Initial Record Count | 6 |
| Update Frequency | As required |
| Data Sensitivity | Public geographical reference data |

## 3. Business Purpose

The Countries Master Table maintains the geographical and operational market information required by StayPulse.

It serves as a foundational reference table for organizational hierarchy, property management, local currency reporting, timezone management, country-level performance analysis and future market expansion.

## 4. Column-Level Data Dictionary

| Column Name | Data Type | Nullable | Default | Constraints | Description |
|---|---|---|---|---|---|
| country_id | SMALLINT | No | Generated Identity | Primary Key | Unique internal country identifier |
| country_code | CHAR(2) | No | None | UNIQUE, CHECK | Two-letter uppercase country code |
| country_name | VARCHAR(100) | No | None | UNIQUE | Official or commonly used country name |
| currency_code | CHAR(3) | No | None | CHECK | Three-letter uppercase local currency code |
| default_timezone | VARCHAR(100) | No | None | NOT NULL | Default operational timezone |
| is_active | BOOLEAN | No | TRUE | NOT NULL | Indicates whether the market is operationally active |
| created_at | TIMESTAMPTZ | No | CURRENT_TIMESTAMP | NOT NULL | Record creation timestamp |
| updated_at | TIMESTAMPTZ | No | CURRENT_TIMESTAMP | NOT NULL | Last record modification timestamp |

## 5. Primary Key

Column: country_id

- Automatically generated using GENERATED ALWAYS AS IDENTITY.
- Uniquely identifies every country record.
- Used as a reference by dependent tables.
- Identity values are not required to be gap-free.

## 6. Unique Constraints

| Column | Purpose |
|---|---|
| country_code | Prevent duplicate country codes |
| country_name | Prevent duplicate country names |

## 7. Check Constraints

| Constraint Name | Validation Rule |
|---|---|
| chk_country_code | Exactly two uppercase alphabetic characters |
| chk_currency_code | Exactly three uppercase alphabetic characters |

These constraints validate code formats rather than official ISO code membership.

## 8. Database Trigger

| Parameter | Details |
|---|---|
| Trigger Name | trg_countries_updated_at |
| Trigger Timing | BEFORE |
| Trigger Event | UPDATE |
| Execution Level | FOR EACH ROW |
| Function | staypulse.set_updated_at() |
| Purpose | Automatically maintain updated_at |

The trigger updates the modification timestamp whenever an existing country record is updated.

## 9. Indexes

| Indexed Column | Index Type | Creation Method |
|---|---|---|
| country_id | Unique B-tree | Automatically created by primary key |
| country_code | Unique B-tree | Automatically created by unique constraint |
| country_name | Unique B-tree | Automatically created by unique constraint |

Additional indexes are not currently required for this small reference table.

## 10. Business Rules

1. Each country must have a unique internal identifier.
2. Duplicate country codes are not permitted.
3. Duplicate country names are not permitted.
4. All eight columns are mandatory.
5. Country codes must follow the defined uppercase format.
6. Currency codes must follow the defined uppercase format.
7. Newly created countries are active by default.
8. Record creation and modification timestamps are maintained.
9. Country-level local currencies are stored for financial reporting.
10. USD is the global reporting currency for StayPulse.
11. Property-level timezones will be maintained separately where required.
12. Country records may be marked inactive when a market is no longer operational.

## 11. Initial Master Data

| Country Code | Country Name | Currency | Default Timezone |
|---|---|---|---|
| AE | United Arab Emirates | AED | Asia/Dubai |
| SA | Saudi Arabia | SAR | Asia/Riyadh |
| BH | Bahrain | BHD | Asia/Bahrain |
| MY | Malaysia | MYR | Asia/Kuala_Lumpur |
| ID | Indonesia | IDR | Asia/Jakarta |
| TR | Turkey | TRY | Europe/Istanbul |

## 12. Planned Table Relationships

| Parent Table | Child Table | Cardinality | Status |
|---|---|---|---|
| countries | hubs | One-to-Many | Planned |
| countries | cities | One-to-Many | Planned |
| countries | employee_assignments | One-to-Many | Planned |

Relationship constraints will be implemented when the respective child tables are created.

## 13. Data Quality and Validation

| Validation | Reported Status |
|---|---|
| Country record count | PASS |
| Duplicate country codes | PASS |
| Duplicate country names | PASS |
| Mandatory fields | PASS |
| Positive insertion | PASS |
| Negative constraint testing | PASS |
| Automatic identity generation | PASS |
| Default active status | PASS |
| Timestamp trigger | PASS |
| Seed idempotency | PASS |
| Timezone name validation | PASS |

Total planned test cases: 15

Reported passed test cases: 15

Reported pass rate: 100%

## 14. Known Limitations

- Official ISO country and currency membership is not enforced.
- Timezone geographical correctness is not enforced by a database constraint.
- A single country-level timezone may not represent every property location.
- Automatic regression testing is pending.
- Dependent foreign key relationships are not yet implemented.

## 15. Related Project Files

| File | Purpose |
|---|---|
| sql/schema/v1.1/00_initialize.sql | Schema and reusable function initialization |
| sql/schema/v1.1/01_organization.sql | Countries table definition |
| sql/seeds/01_countries_seed.sql | Initial master data |
| tests/sql/test_01_countries.sql | SQL validation test cases |
| docs/testing/test_results/TR_001_Countries.md | Test execution report |

## 16. Version History

| Version | Date | Description |
|---|---|---|
| 1.0 | 03 December 2026 | Initial Countries Master Table data dictionary |

## 17. Conclusion

The Countries Master Table has been implemented and validated against all 15 planned test cases based on reported manual execution results.

It provides the geographical foundation for the upcoming Hubs, Cities and Property Management modules.