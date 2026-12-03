# StayPulse — Countries Master Table Test Report

## 1. Document Information

| Parameter | Details |
|---|---|
| Project | StayPulse — Hotel Operations Intelligence Platform |
| Document ID | TR-001 |
| Database Version | 1.1 |
| Module | Organization and Employee Hierarchy |
| Table | staypulse.countries |
| Test Execution Date | 01 December 2026 |
| Documentation Date | 03 December 2026 |
| Database Environment | Neon PostgreSQL 18.7 |
| Testing Method | Manual SQL Testing |
| Test Script | tests/sql/test_01_countries.sql |
| Document Version | 1.0 |
| Status | Completed |

## 2. Testing Objective

Validate the Countries Master Table to ensure data integrity, constraint enforcement, automatic identity generation, timestamp management, seed data idempotency and timezone validity.

## 3. Testing Scope

- Data quality validation
- Positive insertion testing
- Negative constraint testing
- Automatic identity generation
- Default value validation
- Timestamp trigger functionality
- Seed data idempotency
- Timezone reference validation
- Transaction rollback verification

## 4. Detailed Test Results

| Test ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-001 | Country count | 6 records | PASS |
| TC-002 | Duplicate country codes | 0 duplicates | PASS |
| TC-003 | Duplicate country names | 0 duplicates | PASS |
| TC-004 | Missing mandatory values | 0 NULL values | PASS |
| TC-005 | Valid country insertion | Record accepted | PASS |
| TC-006 | Duplicate country code | Record rejected | PASS |
| TC-007 | Duplicate country name | Record rejected | PASS |
| TC-008 | NULL country name | Record rejected | PASS |
| TC-009 | Lowercase country code | Record rejected | PASS |
| TC-010 | Invalid currency format | Record rejected | PASS |
| TC-011 | Automatic ID generation | Identity generated | PASS |
| TC-012 | Default active status | TRUE | PASS |
| TC-013 | Automatic timestamp update | Timestamp updated | PASS |
| TC-014 | Seed idempotency | 0 additional records | PASS |
| TC-015 | Timezone validation | 0 invalid timezones | PASS |

## 5. Testing Summary

| Metric | Result |
|---|---|
| Total planned test cases | 15 |
| Executed test cases | 15 |
| Passed test cases | 15 |
| Failed test cases | 0 |
| Pending test cases | 0 |
| Pass rate | 100% |

Results are based on manual execution, shared SQL output screenshots and tester confirmation.

## 6. Final Database State

| Parameter | Reported Result |
|---|---|
| Total countries | 6 |
| Unique country codes | 6 |
| Active countries | 6 |
| Duplicate records | 0 |
| Invalid timezone names | 0 |
| Temporary test records | 0 |

## 7. Operational Markets

| Country Code | Country | Currency | Default Timezone |
|---|---|---|---|
| AE | United Arab Emirates | AED | Asia/Dubai |
| SA | Saudi Arabia | SAR | Asia/Riyadh |
| BH | Bahrain | BHD | Asia/Bahrain |
| MY | Malaysia | MYR | Asia/Kuala_Lumpur |
| ID | Indonesia | IDR | Asia/Jakarta |
| TR | Turkey | TRY | Europe/Istanbul |

## 8. Testing Safety Measures

- Temporary test records were managed using explicit transactions.
- ROLLBACK was used to reverse temporary database modifications.
- Expected constraint violations were handled using PL/pgSQL exception blocks.
- No confidential company operational data was used.

## 9. Known Limitations

- Country and currency constraints validate code formats rather than official ISO membership.
- Timezone validation checks recognized PostgreSQL timezone names, not geographical correctness.
- Identity sequence gaps may occur during rollback and conflict-handling operations.
- Automated regression testing is pending.
- Explicit primary key duplication and identity override rejection tests are outside the current test suite.

## 10. Related Files

- sql/schema/v1.1/00_initialize.sql
- sql/schema/v1.1/01_organization.sql
- sql/seeds/01_countries_seed.sql
- tests/sql/test_01_countries.sql

## 11. Conclusion

All 15 planned test cases passed based on the reported execution results. The Countries Master Table is ready for integration with the Hubs Master Table.

Future schema changes must be followed by regression testing to ensure existing functionality remains unaffected.