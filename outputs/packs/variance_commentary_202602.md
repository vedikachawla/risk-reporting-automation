# Variance commentary 202602

21 exceptions were raised by 12 of 18 controls. 14 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 1,293,879,767.14 if there are any, and the portfolio-level difference is -510,934,304.71.

## Movements over threshold

| Entity | Prior | This month | Change | Change % | Root cause |
|---|---|---|---|---|---|
| E002 | 1,433,722,786 | 1,211,251,737 | -222,471,049 | -15.5% | no other control fired, needs written commentary |
| E007 | 2,233,751,731 | 3,161,619,312 | 927,867,581 | +41.5% | flagged by CTL-04, CTL-12, CTL-18 |
| E009 | 2,137,793,524 | 828,729,220 | -1,309,064,304 | -61.2% | flagged by CTL-08, CTL-12 |
| E010 | 1,914,582,972 | 1,357,481,633 | -557,101,339 | -29.1% | flagged by CTL-02 |
| E011 | 1,437,438,248 | 0 | -1,437,438,248 | -100.0% | flagged by CTL-14 |
| E012 | 638,766,247 | 1,059,313,693 | 420,547,445 | +65.8% | no other control fired, needs written commentary |

Root cause is read off the exception log rather than written by hand. A movement with no other control against it is the one to look at, because nothing in the data explains it and it is often the prior month's error washing back out.

## Controls that failed

- CTL-02 Entity key hygiene: 1
- CTL-03 Numeric type integrity: 1
- CTL-04 Duplicate facility rows: 1
- CTL-05 As-of date agrees with period: 2
- CTL-08 Sign convention on drawn exposure: 1
- CTL-12 Detail ties to summary by entity: 3
- CTL-13 Detail ties to summary at portfolio level: 1
- CTL-14 Entity population against prior month: 2
- CTL-15 New entity without a prior-month record: 1
- CTL-16 Reference data completeness: 1
- CTL-17 Period-over-period movement: 6
- CTL-18 Limit utilisation: 1

