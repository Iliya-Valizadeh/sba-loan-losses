# The SAS run

`sas/stress_test.sas` ran on SAS OnDemand for Academics on December 22, 2026, at 11:51 PM Toronto time. It is run by hand, because the free SAS service can't be reached from GitHub.

| Check | Result |
|---|---|
| Errors and warnings in the log | 0 |
| Numbers redone in SAS | 45 |
| Numbers that differ from Python | 0 |
| Largest gap | 0.000000004549 |
| Loss over nine quarters, baseline | 1.44% |
| Loss over nine quarters, severe | 4.89% |

The bank loss line from `PROC REG`, on 148 quarters:

| Term | Estimate | Standard error | t value |
|---|---|---|---|
| Intercept | -0.42528 | 0.13898 | -3.06 |
| Unemployment one quarter earlier | 0.09137 | 0.02282 | 4.00 |
| BBB spread one quarter earlier | 0.36872 | 0.05177 | 7.12 |

R-squared is 0.3808.

The last lines of the log:

```
NOTE: Nine-quarter loss: baseline 1.44 percent, severe 4.89 percent.
NOTE: 45 numbers redone in SAS, 0 different, largest gap 4.549E-09.
```
