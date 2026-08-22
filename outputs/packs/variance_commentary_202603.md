# Variance commentary 202603

19 exceptions were raised by 10 of 18 controls. 12 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 1,816,817,140.66 if there are any, and the portfolio-level difference is -1,462,479,490.42.

## Movements over threshold

| Entity | Prior | This month | Change | Change % | Root cause |
|---|---|---|---|---|---|
| E001 | 2,440,049,487 | 2,862,470,443 | 422,420,956 | +17.3% | flagged by CTL-04, CTL-12 |
| E004 | 575,261,255 | 0 | -575,261,255 | -100.0% | flagged by CTL-14 |
| E006 | 2,202,261,202 | 378,580,647 | -1,823,680,555 | -82.8% | flagged by CTL-08, CTL-12 |
| E007 | 3,161,619,312 | 2,281,379,781 | -880,239,531 | -27.8% | no other control fired, needs written commentary |
| E009 | 828,729,220 | 2,108,011,346 | 1,279,282,125 | +154.4% | no other control fired, needs written commentary |
| E092 | 52,386,841 | 0 | -52,386,841 | -100.0% | flagged by CTL-14 |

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
- CTL-17 Period-over-period movement: 6

