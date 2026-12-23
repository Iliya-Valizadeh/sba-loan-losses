# What's weak

The limits of the expected loss model, with the biggest one first.

1. **The level is too high.** It learns from every finished year, and the crisis years weigh a lot. In all ten test years the real loss came in below the forecast. Repeating last year's loss rate was closer. The setup was fixed before the test years were opened, so I left it as it is and report the gap.
2. **No missed payments.** The public file says how a loan ended, not whether it was late last month. IFRS 9 normally uses that to move a loan to the higher stage. Here the only sign is a loan still open after its end date. There is no third stage for loans already in default.
3. **Approved amount, not balance.** The file has no balance, so a loan that is half paid still counts in full. The shares in the table are of the approved amount.
4. **Gross losses.** Money recovered later and the government guarantee are left out. The guarantee covers most of these loans, so a real lender would set aside much less.
5. **Not discounted.** IFRS 9 asks for losses in today's money. These are plain sums, which makes the lifetime amounts look larger.
6. **The scenario weights are mine.** They are 50%, 20% and 30%. Nothing in the data sets them.
7. **Write-off dates are bookkeeping dates.** A loan can stop paying long before it is written off, so the model learns when the loss was booked and not when the trouble started.
8. **US small business loans with a guarantee.** I looked for a public file of Canadian business loans with outcomes and found none. The method carries over, the numbers do not.
9. **The ranking is by group.** Loans of the same age, length, size and sector share one score. The file has no credit score or income.
