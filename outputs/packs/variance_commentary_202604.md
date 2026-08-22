# Variance commentary 202604

21 exceptions were raised by 11 of 18 controls. 14 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 521,136,816.29 if there are any, and the portfolio-level difference is 62,060,056.53.

## Movements over threshold

| Entity | Prior | This month | Change | Change % | Root cause |
|---|---|---|---|---|---|
| E001 | 2,862,470,443 | 2,417,110,089 | -445,360,353 | -15.6% | flagged by CTL-02 |
| E006 | 378,580,647 | 2,264,755,899 | 1,886,175,252 | +498.2% | flagged by CTL-02 |
| E007 | 2,281,379,781 | 3,015,904,009 | 734,524,228 | +32.2% | flagged by CTL-18 |
| E008 | 1,314,825,190 | 887,616,426 | -427,208,764 | -32.5% | flagged by CTL-08, CTL-12 |
| E010 | 1,344,530,280 | 1,864,449,366 | 519,919,086 | +38.7% | flagged by CTL-04, CTL-12 |

Root cause is read off the exception log rather than written by hand. A movement with no other control against it is the one to look at, because nothing in the data explains it and it is often the prior month's error washing back out.

## Controls that failed

- CTL-02 Entity key hygiene: 2
- CTL-03 Numeric type integrity: 2
- CTL-04 Duplicate facility rows: 1
- CTL-05 As-of date agrees with period: 2
- CTL-08 Sign convention on drawn exposure: 1
- CTL-12 Detail ties to summary by entity: 3
- CTL-13 Detail ties to summary at portfolio level: 1
- CTL-15 New entity without a prior-month record: 2
- CTL-16 Reference data completeness: 1
- CTL-17 Period-over-period movement: 5
- CTL-18 Limit utilisation: 1

