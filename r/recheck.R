# Redoes the bank loss model and the write-off odds in R, from the small files in this repo,
# and stops if any number differs from the one Python published.
#
# Run from the repo folder:  Rscript r/recheck.R

quarter <- function(text) as.integer(substr(text, 1, 4)) * 4L + as.integer(substr(text, 7, 7)) - 1L
start <- quarter("2025 Q4")
lag <- 1L

economy <- function(name) {
  t <- read.csv(file.path("data", "fed", paste0("2026_Final_", name, ".csv")), check.names = FALSE)
  data.frame(
    q = quarter(t[["Date"]]),
    jobless = as.numeric(t[["Unemployment rate"]]),
    spread = as.numeric(t[["BBB corporate yield"]]) - as.numeric(t[["10-year Treasury yield"]])
  )
}

# 1. The straight line: loss rate against the economy one quarter earlier.
rates <- read.csv(file.path("data", "fed", "business_loan_charge_offs.csv"))
day <- as.Date(rates$observation_date)
rates$q <- as.integer(format(day, "%Y")) * 4L + (as.integer(format(day, "%m")) - 1L) %/% 3L
rates$rate <- rates$CORBLACBS
history <- economy("Historic_Domestic")
known <- merge(rates[rates$q <= start, c("q", "rate")], transform(history, q = q + lag), by = "q")
line <- lm(rate ~ jobless + spread, data = known)
print(summary(line)$coefficients)
effect <- coef(line)[c("jobless", "spread")]
stopifnot(all(effect >= 0))

# 2. Nine quarters on each of the Fed's paths, from the level of the last four quarters.
mine <- c(effect_jobless = unname(effect["jobless"]), effect_spread = unname(effect["spread"]))
recent <- (start - 3L):start
level <- mean(rates$rate[rates$q %in% recent])
files <- c(baseline = "Supervisory_Baseline_Domestic", severe = "Supervisory_Severely_Adverse_Domestic")
for (path in names(files)) {
  e <- rbind(history, economy(files[[path]]))
  at <- function(q) as.matrix(e[match(q - lag, e$q), c("jobless", "spread")])
  ahead <- (start + 1L):(start + 9L)
  moved <- sweep(at(ahead), 2, colMeans(at(recent)))
  loss <- pmax(level + as.vector(moved %*% effect), 0)
  names(loss) <- paste0(path, "_", ahead %/% 4L, " Q", ahead %% 4L + 1L)
  mine <- c(mine, loss)
  cat(sprintf("%-9s nine-quarter loss: %.2f%% of balances\n", path, sum(loss) / 4))
}

# 3. Odds of a write-off by length, size and sector.
counts <- read.csv(file.path("outputs", "written_off_counts.csv"), stringsAsFactors = TRUE)
odds <- glm(cbind(written_off, loans - written_off) ~ term_band + size_band + sector,
            family = binomial, data = counts, control = glm.control(epsilon = 1e-12))
b <- coef(odds)
names(b) <- sub("^(term_band|size_band|sector)", "\\1=", sub("^\\(Intercept\\)$", "start", names(b)))
names(b) <- paste0("logit_", names(b))
mine <- c(mine, b)

# 4. Against the published numbers.
published <- read.csv(file.path("outputs", "numbers_to_recheck.csv"))
stopifnot(setequal(published$name, names(mine)))
gap <- abs(mine[as.character(published$name)] - published$value)
stopifnot(all(gap < 1e-6))
cat(sprintf("%d numbers redone in R, largest gap %.1e\n", length(gap), max(gap)))
