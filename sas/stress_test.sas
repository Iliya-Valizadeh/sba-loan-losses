/* The bank loss model and the write-off odds, redone in SAS.

   Reads the small public files in this repo, so nothing has to be uploaded. Written for SAS
   OnDemand for Academics. The last step compares every number with the one Python published
   and prints the result in the log. */

%let repo = https://raw.githubusercontent.com/Iliya-Valizadeh/sba-loan-losses/master;
%let start = %eval(2025 * 4 + 3);     /* 2025 Q4 as a whole number: year * 4 + 0 to 3 */
%let quarters = 9;
options nodate nonumber;

/* 1. Read the files. */
filename rates url "&repo/data/fed/business_loan_charge_offs.csv";
data rates;
  infile rates dsd firstobs=2 truncover;
  input day :yymmdd10. rate;
  q = year(day) * 4 + qtr(day) - 1;
  keep q rate;
run;

%macro economy(file, out);
  filename fed url "&repo/data/fed/2026_Final_&file..csv";
  data &out;
    infile fed dsd firstobs=2 truncover;
    input scenario :$60. date :$10. gdp gdp_nominal income income_nominal jobless inflation
          bill treasury_5 treasury_10 bbb;
    q = input(substr(date, 1, 4), 4.) * 4 + input(substr(date, 7, 1), 1.) - 1;
    spread = bbb - treasury_10;
    keep q jobless spread;
  run;
%mend economy;
%economy(Historic_Domestic, history);
%economy(Supervisory_Baseline_Domestic, baseline);
%economy(Supervisory_Severely_Adverse_Domestic, severe);

filename counts url "&repo/outputs/written_off_counts.csv";
data counts;
  infile counts dsd firstobs=2 truncover;
  input term_band :$40. size_band :$40. sector :$40. loans written_off;
run;

filename python url "&repo/outputs/numbers_to_recheck.csv";
data published;
  infile python dsd firstobs=2 truncover;
  input name :$60. value;
run;

/* 2. The straight line: loss rate against the economy one quarter earlier. */
proc sql;
  create table known as
  select r.q, r.rate, h.jobless, h.spread
  from rates as r inner join history as h on h.q = r.q - 1
  where r.q <= &start and h.spread is not missing
  order by r.q;
quit;

title 'US business loans written off, against unemployment and the BBB spread a quarter earlier';
proc reg data=known outest=line;
  model rate = jobless spread;
run;
quit;
title;

/* 3. Nine quarters on each of the Fed's paths, from the level of the last four quarters. */
proc sql noprint;
  select mean(rate) into :level trimmed from rates where q between &start - 3 and &start;
  select mean(jobless), mean(spread) into :jobless0 trimmed, :spread0 trimmed
    from history where q between &start - 4 and &start - 1;
quit;

%macro project(path);
  data loss_&path;
    length name $ 60;
    if _n_ = 1 then set line (keep=jobless spread rename=(jobless=b_jobless spread=b_spread));
    set history &path;
    if &start <= q <= &start + &quarters - 1;
    value = max(0, &level + b_jobless * (jobless - &jobless0) + b_spread * (spread - &spread0));
    next = q + 1;
    name = catx(' ', cats("&path._", int(next / 4)), cats('Q', mod(next, 4) + 1));
    keep name value;
  run;
%mend project;
%project(baseline);
%project(severe);

/* 4. Odds of a write-off by length, size and sector. */
title 'Loans approved from 2010 to 2019 that ended: odds of a write-off';
proc logistic data=counts;
  class term_band (ref=first) size_band (ref=first) sector (ref=first) / param=ref;
  model written_off / loans = term_band size_band sector / link=logit gconv=1e-12;
  ods output ParameterEstimates=odds;
run;
title;

/* 5. Every number against the one Python published. */
data effects;
  length name $ 60;
  set line (keep=jobless spread);
  name = 'effect_jobless'; value = jobless; output;
  name = 'effect_spread';  value = spread;  output;
  keep name value;
run;

data logits;
  length name $ 60;
  set odds;
  if Variable = 'Intercept' then name = 'logit_start';
  else name = cats('logit_', Variable, '=', ClassVal0);
  value = Estimate;
  keep name value;
run;

data mine;
  set loss_baseline loss_severe effects logits;
run;

proc sql noprint;
  create table compared as
  select p.name, p.value as python, m.value as sas, abs(p.value - m.value) as gap
  from published as p left join mine as m on p.name = m.name
  order by p.name;
  select count(*), sum(gap is missing or gap > 1e-5), max(gap) format=e10.
    into :total trimmed, :different trimmed, :largest trimmed from compared;
  select sum(value) / 4 format=6.2 into :nine_baseline trimmed from loss_baseline;
  select sum(value) / 4 format=6.2 into :nine_severe trimmed from loss_severe;
quit;

title 'Python and SAS side by side';
proc print data=compared noobs;
  format python sas 12.6 gap e10.;
run;
title;

%put NOTE: Nine-quarter loss: baseline &nine_baseline percent, severe &nine_severe percent.;
%put NOTE: &total numbers redone in SAS, &different different, largest gap &largest.;
