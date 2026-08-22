# Variance commentary 202605

17 exceptions were raised by 10 of 18 controls. 13 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 726,275,429.56 if there are any, and the portfolio-level difference is -356,989,196.74.

## Movements over threshold

| Entity | Prior | This month | Change | Change % | Root cause |
|---|---|---|---|---|---|
| E004 | 550,846,162 | 975,297,107 | 424,450,944 | +77.1% | flagged by CTL-04, CTL-12, CTL-18 |
| E007 | 3,015,904,009 | 0 | -3,015,904,009 | -100.0% | flagged by CTL-14 |
| E008 | 887,616,426 | 1,238,429,089 | 350,812,663 | +39.5% | no other control fired, needs written commentary |
| E010 | 1,864,449,366 | 605,196,501 | -1,259,252,865 | -67.5% | flagged by CTL-08, CTL-12 |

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
- CTL-17 Period-over-period movement: 4
- CTL-18 Limit utilisation: 1

