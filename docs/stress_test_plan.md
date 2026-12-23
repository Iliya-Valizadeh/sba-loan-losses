# Plan for the stress test

Date: 2026-12-22. Written and committed before any result was computed.

## Why

Large banks in the US, including the US arms of Canadian banks, must show each year what
they would lose if the economy went through a path the Federal Reserve writes. The
expected loss model in this repo cannot do that. Unemployment did not help it, and after 2016 it set
aside too much, because it remembers the level of 2008.

## What I will build

1. **Quarterly history.** Every loan from 2000 on, open at the end of each quarter, and
   what happened to it in the next quarter: written off, paid off or still open.
2. **A normal quarter.** The average chance of each outcome by age, length, credit line or
   not, and past its end date or not. This uses only quarters before the starting date.
3. **The economy.** Real write-offs divided by the normal number gives one figure per quarter,
   how bad the times are. Its log is regressed on the economy.
4. **The projection.** It starts from the level of the last four quarters and moves only as
   far as the economy moves from there. That is meant to fix the level problem.

Only loans open on the starting date are followed, so no guess about new lending is needed.
The amount projected is the loss over the next nine quarters, which is the length the Fed uses.

## Choices left open, to be made on the setup years only

- Which measures of the economy: the unemployment rate, the gap between BBB bond yields and
  the 10-year Treasury yield, or both.
- How late they act: two or four quarters.

Six versions in all. A version whose effect has the wrong sign (losses falling when things get
worse) uses zero for that measure.

## Test

- Setup: nine-quarter projections started every half year from the end of 2006 to the end of 2012.
  The version with the smallest average miss wins.
- Test: started every half year from the end of 2015 to June 2023, scored once. The projection is
  given the real path of the economy, as in a stress test, and nothing else from the future.
- Compared with two simple methods: repeating the share lost over the last nine quarters, and
  the same model with the economy switched off.

I have already seen yearly losses for 2016 to 2025 in the first model's test, so this is a
second look at those years with a new model. It is not a blind test in the full sense.

From April 2020 the government made the payments on these loans for some months. No model
trained on earlier years can know that. The result is shown for every starting date, so the
effect can be seen.

## Then

The winning version is fitted on everything to the end of 2025 and run on the Fed's 2026
baseline and severely adverse paths, for the loans open on December 31, 2025:

- loss over nine quarters, in dollars and as a share of the average balance
- the amount to set aside under IFRS 9 and CECL on each path
- next to the loss rate the Fed itself published for business loans at the banks it tested

Balances are not in the file. They are estimated from the rate and length of each loan, as if
every payment was made on time.

What I expect: the economy helps in 2008 and does little after 2016. The severe path will at
least double the loss of the baseline.
