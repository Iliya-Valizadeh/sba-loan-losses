# How the two models work

One page for a reviewer. The limits are in [whats_weak.md](whats_weak.md) and the code is in `src/`.

## 1. Expected loss on the loans

Each open loan is seen once a year. In the next 12 months it can be written off, paid early, or stay open. Two logistic regressions give the first two chances:

$$
\text{logit}\,P(\text{written off}) = \alpha_{\text{age},\text{term}} + \beta_{\text{size}} + \gamma_{\text{sector}} + \delta\,\text{revolver} + \theta\,\text{past end date}
$$

The second has the same inputs and gives the chance of early payment. Severity, $S$, is the share of the approved amount lost when a loan is written off. It is averaged by term and age, and small groups lean on their term's average. With approved amount $A$ and chance $p_k$ of a write-off in year $k$:

$$
\text{Loss}_k = \text{Alive}_{k-1}\; p_k\, m_k\; S_k\, A
\qquad
\text{Alive}_k = \text{Alive}_{k-1}\,(1 - p_k m_k - \text{paid}_k)
$$

The factor $m_1$ is the square root of last year's real loss over the forecast without $m$. It goes back to 1 in even steps over three years.

- **IFRS 9:** $\text{Loss}_1$ for a healthy loan, and the sum over all years once its risk is at least twice that of a similar loan not past its end date.
- **CECL:** the sum over all years for every loan.
- Both mix three futures with weights of 50%, 20% and 30%. Nothing is discounted.

Each test year trains only on years already finished at that date. All amounts are in millions of dollars:

| Year | AUC | Model | Last year's rate | Real |
|---|---|---|---|---|
| 2016 | 0.79 | 1,701 | 1,965 | 892 |
| 2017 | 0.81 | 1,116 | 962 | 627 |
| 2018 | 0.79 | 905 | 663 | 820 |
| 2019 | 0.78 | 1,034 | 842 | 488 |
| 2020 | 0.78 | 829 | 517 | 485 |
| 2021 | 0.78 | 795 | 528 | 607 |
| 2022 | 0.76 | 844 | 611 | 693 |
| 2023 | 0.78 | 903 | 711 | 837 |
| 2024 | 0.81 | 1,032 | 879 | 753 |
| 2025 | 0.73 | 977 | 808 | 754 |

The AUC says the order of the loans is right. The amounts say the level is too high. The training data holds the 2008 crisis and every one of these years was milder.

## 2. The Fed's recession

The bank model works on the loss rate $L_t$ of US banks, in percent a year. $U$ is unemployment, $B$ is the BBB yield minus the 10-year Treasury yield, and a bar is the average over four quarters:

$$
L_{t+h} = \bar{L}_t + 0.091\,(U_{t+h-1} - \bar{U}_{t-1}) + 0.369\,(B_{t+h-1} - \bar{B}_{t-1})
$$

Both effects come from least squares on quarters since 1988, when the Fed's BBB yield starts. A rate below zero is set to zero.

For the loans in this repo, each kind of loan has a normal chance of a write-off in a quarter. It is an average from the file by age and kind of loan, not the regression above. Every one of these chances is multiplied by a factor $M$ that starts at $\bar{M}$, the level of the last four quarters:

$$
M_{t+h} = \bar{M}_t \; \frac{L_{t+h}}{\bar{L}_t}
$$

Three earlier versions failed. [The plan](stress_test_plan.md) has each one with its numbers.

## 3. How it is checked

- R refits the bank model and the write-off odds on every push and compares 45 numbers.
- SAS did the same once by hand on December 22, 2026. All 45 numbers match.
- Spark on Hadoop recounts the loans and losses, and all 97 groups match DuckDB.
- [Public forecasts](../reports/public_forecasts/README.md) go out before the Fed releases each quarter.
- Nobody else has reviewed the models. A bank would need that before using them.
