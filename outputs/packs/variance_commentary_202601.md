# Variance commentary 202601

10 exceptions were raised by 7 of 18 controls. 10 carry a high severity and go back to the source team before the pack is signed.

3 entities have detail that does not tie to the summary extract. The largest single break is 435,250,383.86 if there are any, and the portfolio-level difference is -294,275,374.74.

## Movements over threshold

No entity moved more than 15% and 50,000,000 against the prior month.

Root cause is read off the exception log rather than written by hand. A movement with no other control against it is the one to look at, because nothing in the data explains it and it is often the prior month's error washing back out.

## Controls that failed

- CTL-02 Entity key hygiene: 1
- CTL-03 Numeric type integrity: 2
- CTL-04 Duplicate facility rows: 1
- CTL-08 Sign convention on drawn exposure: 1
- CTL-12 Detail ties to summary by entity: 3
- CTL-13 Detail ties to summary at portfolio level: 1
- CTL-16 Reference data completeness: 1

