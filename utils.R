# Shared R utilities for ventilation_lung_surgery_legacy

format_pval <- function(x) {
  sapply(x, function(val) {
    if (is.na(val) || !is.finite(val)) {
      return("NA")
    }
    if (val < 0.001) {
      return("<0.001")
    }
    sprintf("%.3f", val)
  })
}

load_combined_cohort <- function(path = "data/combined_data.csv") {
  df <- read.csv(path, na.strings = c("", "NA", "NaN"), check.names = FALSE, stringsAsFactors = FALSE)
  if ("PPC" %in% names(df)) {
    df$PPC <- as.logical(df$PPC)
  }
  if ("feature_female" %in% names(df)) {
    df$feature_female <- as.logical(df$feature_female)
  }
  df
}

encode_surgery_type <- function(df) {
  out <- df
  mapped <- dplyr::case_when(
    out$feature_surg_type %in% c("N", "W") ~ "Sublobar / Wedge / Biopsy",
    out$feature_surg_type == "L" ~ "Lobectomy",
    out$feature_surg_type %in% c("B", "P") ~ "Bilobectomy / Pneumonectomy",
    TRUE ~ NA_character_
  )
  out$resection_group <- factor(
    mapped,
    levels = c("Sublobar / Wedge / Biopsy", "Lobectomy", "Bilobectomy / Pneumonectomy")
  )
  out
}

fit_lm_table <- function(formula_obj, data, outcome_label) {
  model <- stats::lm(formula_obj, data = data)
  sm <- summary(model)
  coefs <- sm$coefficients
  ci <- stats::confint(model)
  n_obs <- stats::nobs(model)
  fstat <- sm$fstatistic
  model_p <- if (!is.null(fstat)) {
    stats::pf(fstat[1], fstat[2], fstat[3], lower.tail = FALSE)
  } else {
    NA_real_
  }

  est <- coefs[, 1]
  lo <- ci[, 1]
  hi <- ci[, 2]
  p_raw <- coefs[, 4]

  data.frame(
    Outcome = outcome_label,
    Predictor = rownames(coefs),
    Estimate = round(est, 3),
    Lower = round(lo, 3),
    Upper = round(hi, 3),
    Estimate_CI = sprintf("%.2f [%.2f, %.2f]", est, lo, hi),
    p_raw = as.numeric(p_raw),
    p = format_pval(p_raw),
    N = as.integer(n_obs),
    Model_p = format_pval(model_p),
    Adj_R2 = round(sm$adj.r.squared, 3),
    stringsAsFactors = FALSE
  )
}

fit_glm_or_table <- function(formula_obj, data, model_label) {
  model <- stats::glm(formula_obj, data = data, family = stats::binomial())
  mf <- stats::model.frame(model)
  n_obs <- nrow(mf)
  n_events <- sum(as.numeric(mf[[1]]) == 1, na.rm = TRUE)

  null_model <- stats::glm(stats::as.formula(paste(names(mf)[1], "~ 1")), data = mf, family = stats::binomial())
  lrt <- stats::anova(null_model, model, test = "Chisq")
  lrt_p <- lrt[["Pr(>Chi)"]][2]

  sm <- summary(model)
  coefs <- sm$coefficients
  ci <- suppressMessages(stats::confint.default(model))
  or_vals <- exp(coefs[, 1])
  lo <- exp(ci[, 1])
  hi <- exp(ci[, 2])
  p_raw <- coefs[, 4]

  data.frame(
    Model = model_label,
    Predictor = rownames(coefs),
    OR = round(or_vals, 3),
    Lower = round(lo, 3),
    Upper = round(hi, 3),
    OR_CI = sprintf("%.2f [%.2f, %.2f]", or_vals, lo, hi),
    p_raw = as.numeric(p_raw),
    p = format_pval(p_raw),
    N = as.integer(n_obs),
    Events = as.integer(n_events),
    Model_LRT_p = format_pval(lrt_p),
    stringsAsFactors = FALSE
  )
}

create_ppc_violin_plot <- function(
    data,
    yvar,
    ylab_expr,
    pval,
    binwidth,
    pval_yloc,
    ylim_vals = NULL,
    hline = NULL,
    dotsize = 0.35
) {
  sub <- data[!is.na(data$PPC) & !is.na(data[[yvar]]), , drop = FALSE]
  sub$PPC_label <- factor(
    ifelse(sub$PPC, "PPC", "No PPC"),
    levels = c("No PPC", "PPC")
  )
  fill_colors <- c("No PPC" = "#9ECAE1", "PPC" = "#3182BD")
  p_txt <- paste0("p = ", format_pval(pval), " (n=", nrow(sub), ")")

  p <- ggplot2::ggplot(sub, ggplot2::aes(x = PPC_label, y = .data[[yvar]], fill = PPC_label)) +
    ggplot2::geom_violin(trim = FALSE, color = "#222222", alpha = 0.45, linewidth = 0.4) +
    ggplot2::geom_dotplot(
      binaxis = "y",
      stackdir = "center",
      dotsize = dotsize,
      binwidth = binwidth,
      color = "#111111",
      fill = "#111111",
      alpha = 0.6
    ) +
    ggplot2::stat_summary(
      fun = stats::median,
      geom = "crossbar",
      width = 0.45,
      color = "#D62728",
      linewidth = 0.45
    ) +
    ggplot2::scale_fill_manual(values = fill_colors) +
    ggplot2::labs(y = ylab_expr, x = NULL) +
    ggplot2::annotate("text", x = 1.5, y = pval_yloc, label = p_txt, size = 3.2) +
    ggplot2::scale_x_discrete(
      labels = c(
        "No PPC" = "No PPC",
        "PPC" = "PPC"
      )
    ) +
    ggplot2::theme_minimal(base_size = 10) +
    ggplot2::theme(
      legend.position = "none",
      panel.grid.minor = ggplot2::element_blank(),
      axis.title.y = ggplot2::element_text(size = 9),
      plot.margin = ggplot2::margin(t = 8, r = 8, b = 6, l = 8)
    )

  if (!is.null(hline)) {
    p <- p + ggplot2::geom_hline(
      yintercept = hline,
      linetype = "dashed",
      color = "#333333",
      linewidth = 0.6,
      alpha = 0.65
    )
  }
  if (!is.null(ylim_vals)) {
    p <- p + ggplot2::coord_cartesian(ylim = ylim_vals)
  }
  p
}
