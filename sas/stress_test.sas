/* The bank loss model and the write-off odds, redone in SAS.

   Written for SAS OnDemand for Academics. It reads six small public files from this repo.
   If the web is blocked, upload the files to one folder and put its path in FOLDER below.
   The last step compares every number with the one Python published and prints the result
   in the log. */

%let folder = ;                       /* for example /home/u12345678/stress */
%let repo = https://raw.githubusercontent.com/Iliya-Valizadeh/sba-loan-losses/master;
%let start = %eval(2025 * 4 + 3);     /* 2025 Q4 as a whole number: year * 4 + 0 to 3 */
%let quarters = 9;
options nodate nonumber;

%macro source(ref, path, file);
  %if %length(&folder) %then %do;
    filename &ref "&folder/&file";
  %end;
  %else %do;
    filename &ref url "&repo/&path/&file";
  %end;
%mend source;

/* 1. Read the files. A comma or a carriage return ends a field. */
%source(rates, data/fed, business_loan_charge_offs.csv);
data rates;
  infile rates dsd dlm='2C0D'x firstobs=2 truncover lrecl=32767;
  input day :yymmdd10. rate;
  q = year(day) * 4 + qtr(day) - 1;
  keep q rate;
run;

%macro economy(file, out);
  %source(fed, data/fed, 2026_Final_&file..csv);
  data &out;
    infile fed dsd dlm='2C0D'x firstobs=2 truncover lrecl=32767;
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

%source(counts, outputs, written_off_counts.csv);
data counts;
  infile counts dsd dlm='2C0D'x firstobs=2 truncover lrecl=32767;
  input term_band :$40. size_band :$40. sector :$40. loans written_off;
run;

%source(python, outputs, numbers_to_recheck.csv);
data published;
  infile python dsd dlm='2C0D'x firstobs=2 truncover lrecl=32767;
  input name :$80. value;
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
  select mean(rate) format=best32. into :level trimmed from rates where q between &start - 3 and &start;
  select mean(jobless) format=best32., mean(spread) format=best32. into :jobless0 trimmed, :spread0 trimmed
    from history where q between &start - 4 and &start - 1;
quit;

%macro project(path);
  data loss_&path;
    length name $ 80;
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

/* 4. Odds of a write-off within three years. The groups get numbers first, because SAS can
      cut long names short in its output tables. */
%macro number(var);
  proc sql;
    create table key_&var as select distinct &var from counts order by &var;
  quit;
  data key_&var;
    set key_&var;
    &var._id = _n_;
  run;
%mend number;
%number(term_band);
%number(size_band);
%number(sector);

proc sql;
  create table coded as
  select c.loans, c.written_off, t.term_band_id, z.size_band_id, s.sector_id
  from counts as c, key_term_band as t, key_size_band as z, key_sector as s
  where c.term_band = t.term_band and c.size_band = z.size_band and c.sector = s.sector;
quit;

title 'Loans first paid out from 2010 to 2019: odds of a write-off within three years';
proc logistic data=coded;
  class term_band_id (ref=first) size_band_id (ref=first) sector_id (ref=first) / param=ref;
  model written_off / loans = term_band_id size_band_id sector_id / link=logit gconv=1e-12;
  ods output ParameterEstimates=odds;
run;
title;

/* 5. Every number against the one Python published. */
data effects;
  length name $ 80;
  set line (keep=jobless spread);
  name = 'effect_jobless'; value = jobless; output;
  name = 'effect_spread';  value = spread;  output;
  keep name value;
run;

%macro named(var);
  select cats("logit_&var.=", k.&var) as name length=80, o.Estimate as value
  from odds as o, key_&var as k
  where upcase(o.Variable) = upcase("&var._id") and input(o.ClassVal0, 8.) = k.&var._id
%mend named;

proc sql;
  create table logits as
  select 'logit_start' as name length=80, Estimate as value from odds where Variable = 'Intercept'
  union all %named(term_band)
  union all %named(size_band)
  union all %named(sector);
quit;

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
%put NOTE: &total numbers redone in SAS, &different different, largest gap &largest..;
