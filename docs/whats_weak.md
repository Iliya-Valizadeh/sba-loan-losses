# What's weak

The limits of the expected loss model, with the biggest one first.

1. **The level is too high.** It learns from every finished year, and the crisis years weigh a lot. In all ten test years the real loss came in below the forecast. Repeating last year's loss rate was closer. The setup was fixed before the test years were opened, so I left it as it is and report the gap. I also tried correcting the level with the average miss of the last one, two or three years. The best of those was still 35.1% off in the test years, against 33.6% for last year's rate, so I left the model as it was.
2. **No missed payments.** The public file says how a loan ended, not whether it was late last month. IFRS 9 normally uses that to move a loan to the higher stage. Here the only sign is a loan still open after its end date. There is no third stage for loans already in default.
3. **Approved amount, not balance.** The file has no balance, so a loan that is half paid still counts in full. The shares in the table are of the approved amount.
4. **Gross losses.** Money recovered later and the government guarantee are left out. The guarantee covers most of these loans, so a real lender would set aside much less.
5. **Not discounted.** IFRS 9 asks for losses in today's money. These are plain sums, which makes the lifetime amounts look larger.
6. **The scenario weights are mine.** They are 50%, 20% and 30%. Nothing in the data sets them.
7. **Write-off dates are bookkeeping dates.** A loan can stop paying long before it is written off, so the model learns when the loss was booked and not when the trouble started.
8. **US small business loans with a guarantee.** I looked for a public file of Canadian business loans with outcomes and found none. The method carries over, the numbers do not.
9. **The ranking is by group.** Loans of the same age, length, size and sector share one score. The file has no credit score or income.

## The stress test

1. **The version in use has no clean test yet.** Three versions were locked and tested, and all three failed. The straight line was picked after that, on years I had already seen. Its first honest test is the [public forecast](../reports/public_forecasts/README.md) for the last quarter of 2026. That is one calm quarter, where all three rules say almost the same, so it will take many quarters or a recession to tell them apart.
2. **About half of the Fed's loss.** It gives 4.9% on the severe path and the Fed gives 9.0%. The worst nine quarters it learned from cost 4.4%, and a straight line does not go far past its own history.
3. **Two measures of the economy.** Unemployment and the gap between BBB and government bond yields. House prices, rates and growth are left out. On home mortgages it was only a little better than assuming no change.
4. **It is late in a crisis like Covid.** Unemployment jumped and support kept borrowers alive. The model expected losses that never came.
5. **The loans here follow US banks one for one.** If bank losses go up four times, so do these. Small business loans with a guarantee may not move like that.
6. **Loans do not change stage on the severe path.** A bank would move many healthy loans to lifetime losses. If all of them moved, the IFRS 9 number would equal the CECL one, $14.6 billion. The truth is somewhere between.
7. **Balances are estimated.** The file has none. They assume every payment was made on time, and a loan past its end date counts as zero.
8. **One path at a time.** Both rules ask for a mix of futures with weights. These amounts show each path on its own, before the government guarantee.
9. **After the path ends, losses drift back to their long run average.** That average includes 2008. It is why the CECL amount is high even on the baseline.
10. **Bank rates are after money recovered.** The losses on the loans here are before it.
11. **The SAS check is run by hand.** All 45 numbers matched on December 22, 2026, but nothing reruns it when the code changes. R does that on every push.
