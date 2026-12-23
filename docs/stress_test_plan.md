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

## What happened, and a second test

Added 2026-12-22, after the test above was scored and before the data below was downloaded.

The economy did not help. Over the 16 test windows the average miss was 53.2% with
unemployment and 49.1% without it. Repeating the last nine quarters missed by 64.3%. The
severe path also came out only a little worse than the baseline, which I did not expect.

The reason is in the dates. Write-offs in this file come in batches (2006, 2008, 2010, and
2015 to 2016) that do not line up with recessions. They look like dates of paperwork.
A model cannot learn what a recession does from them.

A bank with this problem learns the effect of the economy from outside data. The Federal
Reserve publishes the share of business loans written off by all US commercial banks, each
quarter since 1985 ([CORBLACBS](https://fred.stlouisfed.org/series/CORBLACBS)). So:

- Model: the log of that rate against unemployment, the BBB spread or both, acting at
  once or one or two quarters later. That is nine versions. The start is the average of the last four
  quarters and the wrong sign becomes zero, as before.
- Setup: nine-quarter projections started every half year from the end of 1994 to the end of 2004.
- Test: started every half year from June 2007 to June 2023, scored once. This covers the
  2008 crisis and Covid.
- Compared with the last four quarters held flat, and the last nine quarters repeated.
- Then the winner is fitted on everything to the end of 2025 and run on the Fed's two paths. The
  loss over nine quarters goes next to the rate the Fed published for business loans. The same
  effect is put on the loans in this repo to get the amounts under IFRS 9 and CECL.

What I expect: it beats both simple methods over the test windows, mostly because of 2008, and it is too
high in Covid, when support kept borrowers alive.

## The second test failed in the crisis, and a third one

Added 2026-12-22, after the second test was scored and before the loan types below were
downloaded.

The winner on the setup years was unemployment and the spread together, one quarter late (34.1%
average miss, against 65.8% for holding the last four quarters flat). On the test years it
broke. Its average miss was 521.1%, against 63.0% for holding flat. For a start in June 2007
it projected losses of 195% of all loans. The real number was 2.98%.

The model works on the log of the loss rate. In 2008 the BBB spread went far past anything in
its history, and a log model turns that into a multiple with no limit.

The fix is one of two, picked on the same setup years with the same measures and lag:

- Straight line: the effect is added to the loss rate instead of multiplying it. The rate
  cannot go below zero.
- Capped: the log model, but no measure may go past the highest or lowest value seen so far.

Business loans can no longer give a clean test, because I have seen those years. So the fix is
tested once, with nothing tuned, on five other loan types from the same Fed release: commercial
real estate, leases, credit cards, other consumer loans and home mortgages. Each uses its own
history only, with starts from June 2007 to June 2023 as before. Some of those rates
are close to zero, so the miss is measured in points of the balance and not in percent.

What I expect: it beats holding flat on commercial real estate and leases. It should be weak on home
mortgages, because house prices are not in it.

## The third test failed too, and what is used in the end

Added 2026-12-22, after the third test was scored.

On the setup years the capped form missed by 30.7% and the straight line by 42.7%, so the capped
form was locked and run once on the five other loan types. It failed. The cap does nothing when the
history is short or calm, and on commercial real estate it still projected losses above 100%.
Average miss in points of the balance over the 33 test starts:

| Loan type | Held flat | Capped (locked) | Straight line (looked at after) |
|---|---|---|---|
| Commercial real estate | 0.97 | 59.54 | 0.75 |
| Leases | 0.51 | 0.55 | 0.37 |
| Credit cards | 3.34 | 3.12 | 3.24 |
| Other consumer loans | 0.93 | 0.82 | 0.72 |
| Home mortgages | 0.86 | 1.05 | 0.78 |
| Business loans, years already seen | 0.86 | 2.25 | 0.79 |

The last column is not a clean test. I ran the straight line on these years only after the capped
form had failed on them, and it had lost on the setup years. It beats holding flat on all six
types, mostly by getting closer in 2008 (on business loans that part is a tie). Around Covid it was worse than holding flat on five of the six.

The straight line is what I use for the Fed's paths, for a reason that does not depend on that column:
it cannot run away, because each extra point of spread adds the same amount of loss. It has no clean
test yet. The first one will be the years after 2026.

## A correction before publishing

Added 2026-12-22. The loan book starts from how its losses stood over the last four quarters. I first took
the average of the logs there, and the plain average for US banks. The two should be the
same kind, and one very quiet quarter (2025 Q4) pulled the log average down. With the plain average for both, the
nine-quarter loss goes from $1.6 to $1.8 billion on the baseline and from $5.2 to $5.9 billion on the severe
path. I had already seen the real losses of early 2026 when I made this change, and it moves
the baseline closer to them.

## The public test

Added 2026-12-22, before the Fed released its number for 2026 Q4. Each quarter the straight line forecasts
the loss rate of the six loan types one quarter ahead. Two simple rules go next to it: the average of
the last four quarters and the last quarter again. The score is the average distance from the first number
the Fed releases, over the six types. A forecast is never changed after it is published.
