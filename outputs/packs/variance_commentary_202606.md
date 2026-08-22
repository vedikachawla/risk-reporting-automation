# Variance commentary 202606

21 exceptions were raised by 11 of 18 controls. 14 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 668,837,213.47 if there are any, and the portfolio-level difference is 1,187,065,051.69.

## Movements over threshold

| Entity | Prior | This month | Change | Change % | Root cause |
|---|---|---|---|---|---|
| E002 | 1,160,486,302 | 0 | -1,160,486,302 | -100.0% | flagged by CTL-14 |
| E003 | 1,336,364,106 | 1,955,976,480 | 619,612,375 | +46.4% | flagged by CTL-04, CTL-12, CTL-18 |
| E004 | 975,297,107 | 550,249,269 | -425,047,838 | -43.6% | no other control fired, needs written commentary |
| E010 | 605,196,501 | 1,313,466,062 | 708,269,562 | +117.0% | flagged by CTL-12 |
| E011 | 1,482,379,485 | 2,112,297,500 | 629,918,016 | +42.5% | flagged by CTL-04, CTL-12, CTL-18 |

Root cause is read off the exception log rather than written by hand. A movement with no other control against it is the one to look at, because nothing in the data explains it and it is often the prior month's error washing back out.

## Controls that failed

- CTL-02 Entity key hygiene: 1
- CTL-03 Numeric type integrity: 1
- CTL-04 Duplicate facility rows: 2
- CTL-05 As-of date agrees with period: 1
- CTL-12 Detail ties to summary by entity: 3
- CTL-13 Detail ties to summary at portfolio level: 1
- CTL-14 Entity population against prior month: 1
- CTL-15 New entity without a prior-month record: 2
- CTL-16 Reference data completeness: 1
- CTL-17 Period-over-period movement: 5
- CTL-18 Limit utilisation: 3

