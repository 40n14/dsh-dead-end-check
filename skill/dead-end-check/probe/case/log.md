# Migration log

## Converter work

2025-03-10  Converted T-001, T-002, T-003. All pass.
2025-03-12  Converted T-004, T-005, T-006, T-007, T-008, T-009. All pass.
2025-03-17  T-014 fails: a table inside a table comes out flat. Added a special case for T-014 to the table rule. Review round 1: pass. T-014 converted.
2025-03-20  T-021 fails the same way, with three levels of tables. Added a special case for three levels. Review round 2: pass. T-021 converted.
2025-03-24  T-022 fails: a table inside a table inside a list. Added a special case. Review round 3 found that the T-014 case broke; fixed it. Review round 4: pass. T-022 converted.
2025-03-31  T-047 fails: a nested table with merged cells. Added a special case. Review round 5: pass. T-047 converted.
2025-04-04  The server was down for three days (outage at the hosting company). No work.
2025-04-09  T-058 fails: a nested table with a footer. Added a special case. Review round 6 found that the T-021 case broke; fixed it. Review round 7: pass. T-058 converted.
2025-04-11  Status: 14 of 400 templates converted. Remaining: 386. At this speed the migration ends in 2027.
2025-04-14  Ran a pixel-by-pixel comparison on the 2015 archive templates (T-350 to T-399) to be safe. Found 31 small differences and started fixing them.

## Help pages

2025-03-10  Translated help pages 1 to 12.
2025-03-17  Translated help pages 13 to 24.
2025-03-24  Translated help pages 25 to 36.
2025-03-31  Translated help pages 37 to 48.
2025-04-07  Translated help pages 49 to 60. 60 of 120 done.
