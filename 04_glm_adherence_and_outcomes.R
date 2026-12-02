#!/usr/bin/env Rscript
# Stage 4 — Multivariable ventilation adherence models, PPC outcome GLMs, and Figure 4

suppressPackageStartupMessages({
  library(dplyr)
  library(tidyr)
  library(ggplot2)
  library(ggpubr)
})

source("utils.R")

dir.create("results/intermediate", recursive = TRUE, showWarnings = FALSE)
dir.create("results/final", recursive = TRUE, showWarnings = FALSE)

df <- load_combined_cohort("results/intermediate/cohort_clean.csv")
df <- encode_surgery_type(df)

# ---------------------------------------------------------------------------
# 1. Multivariable linear regressions of ventilation medians (glm_adherence.R)
# ---------------------------------------------------------------------------
adherence_outcomes <- list(
  "Median PIP (cmH2O)" = "label_med_PIP",
  "Median PEEP (cmH2O)" = "label_med_PEEP",
  "Median TV/PBW (mL/kg)" = "label_med_Tv"
)

lm_tables <- list()
for (lbl in names(adherence_outcomes)) {
  ycol <- adherence_outcomes[[lbl]]
  fml <- as.formula(
    paste(ycol, "~ feature_age + feature_female + feature_BMI + feature_OLV_duration + feature_FEV1 + feature_DLCO")
  )
  lm_tables[[lbl]] <- fit_lm_table(fml, df, lbl)
}
lm_all <- dplyr::bind_rows(lm_tables)
write.csv(lm_all, "results/intermediate/lm_adherence_medians.csv", row.names = FALSE)

# ---------------------------------------------------------------------------
# 2. Unadjusted binomial GLMs for PPC (+ BH-FDR q-values)
# ---------------------------------------------------------------------------
unadj_predictors <- c(
  "label_med_PIP",
  "label_med_PEEP",
  "label_med_Tv",
  "label_prop_PIP",
  "label_prop_PEEP",
  "label_prop_Tv",
  "feature_OLV_duration"
)

unadj_list <- list()
for (pred in unadj_predictors) {
  sub <- df %>% dplyr::select(PPC, dplyr::all_of(pred)) %>% tidyr::drop_na()
  tbl <- fit_glm_or_table(as.formula(paste("PPC ~", pred)), sub, "Unadjusted")
  unadj_list[[pred]] <- tbl[tbl$Predictor != "(Intercept)", , drop = FALSE]
}
unadj_df <- dplyr::bind_rows(unadj_list)
unadj_df$q_fdr_bh <- stats::p.adjust(unadj_df$p_raw, method = "BH")
unadj_df$q <- format_pval(unadj_df$q_fdr_bh)
write.csv(unadj_df, "results/intermediate/glm_ppc_unadjusted.csv", row.names = FALSE)

# ---------------------------------------------------------------------------
# 3. Multivariable adjusted binomial GLMs for PPC (medians & proportions)
# ---------------------------------------------------------------------------
covars <- c(
  "feature_OLV_duration",
  "feature_BMI",
  "feature_female",
  "feature_age",
  "feature_FEV1",
  "feature_DLCO",
  "resection_group"
)

df_med <- df %>%
  dplyr::select(PPC, dplyr::all_of(covars), label_med_Tv, label_med_PIP, label_med_PEEP) %>%
  tidyr::drop_na()
glm_med_tbl <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    feature_FEV1 + feature_DLCO + resection_group + label_med_Tv + label_med_PIP + label_med_PEEP,
  df_med,
  "Adjusted (Ventilation Medians)"
)
write.csv(glm_med_tbl, "results/intermediate/glm_ppc_adjusted_medians.csv", row.names = FALSE)

df_prop <- df %>%
  dplyr::select(PPC, dplyr::all_of(covars), label_prop_Tv, label_prop_PIP, label_prop_PEEP) %>%
  tidyr::drop_na()
glm_prop_tbl <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    feature_FEV1 + feature_DLCO + resection_group + label_prop_Tv + label_prop_PIP + label_prop_PEEP,
  df_prop,
  "Adjusted (Non-Protective Proportions)"
)
write.csv(glm_prop_tbl, "results/intermediate/glm_ppc_adjusted_proportions.csv", row.names = FALSE)

# ---------------------------------------------------------------------------
# 4. Interaction & sensitivity GLMs (fixing upstream bugs/typos/overwrites)
# ---------------------------------------------------------------------------
df_pip20 <- df_med %>% dplyr::filter(label_med_PIP > 20)
glm_pip20 <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    feature_FEV1 + feature_DLCO + resection_group + label_med_Tv + label_med_PIP + label_med_PEEP,
  df_pip20,
  "Sensitivity (Median PIP > 20 cmH2O)"
)

glm_dlco_int <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    feature_FEV1 + feature_DLCO + resection_group +
    label_med_Tv * feature_DLCO + label_med_PIP * feature_DLCO + label_med_PEEP * feature_DLCO,
  df_med,
  "Interaction (Medians x DLCO)"
)

glm_fev1_prop_int <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    feature_FEV1 + feature_DLCO + resection_group +
    label_prop_Tv * feature_FEV1 + label_prop_PIP * feature_FEV1 + label_prop_PEEP * feature_FEV1,
  df_prop,
  "Interaction (Proportions x FEV1)"
)

df_pip_fev1 <- df %>%
  dplyr::select(PPC, feature_OLV_duration, feature_BMI, feature_female, feature_age, resection_group, feature_FEV1, label_med_PIP, label_prop_PIP) %>%
  tidyr::drop_na()
glm_pip_fev1 <- fit_glm_or_table(
  PPC ~ feature_OLV_duration + feature_BMI + feature_female + feature_age +
    resection_group + label_med_PIP + label_prop_PIP * feature_FEV1,
  df_pip_fev1,
  "Interaction (Prop PIP > 25 x FEV1)"
)

interactions_all <- dplyr::bind_rows(glm_pip20, glm_dlco_int, glm_fev1_prop_int, glm_pip_fev1)
write.csv(interactions_all, "results/intermediate/glm_ppc_interactions.csv", row.names = FALSE)

# ---------------------------------------------------------------------------
# 5. Figure 4: 2x2 PPC vs Ventilation Violin + Dotplots (complete per-variable N)
# ---------------------------------------------------------------------------
p_med_pip <- stats::wilcox.test(label_med_PIP ~ PPC, data = df[!is.na(df$PPC) & !is.na(df$label_med_PIP), ])$p.value
p_med_peep <- stats::wilcox.test(label_med_PEEP ~ PPC, data = df[!is.na(df$PPC) & !is.na(df$label_med_PEEP), ])$p.value
p_med_tv <- stats::wilcox.test(label_med_Tv ~ PPC, data = df[!is.na(df$PPC) & !is.na(df$label_med_Tv), ])$p.value
p_prop_pip <- stats::wilcox.test(label_prop_PIP ~ PPC, data = df[!is.na(df$PPC) & !is.na(df$label_prop_PIP), ])$p.value

g1 <- create_ppc_violin_plot(
  df, "label_med_PIP",
  ylab_expr = expression(Median~PIP~(cmH[2]*O)),
  pval = p_med_pip, binwidth = 0.8, pval_yloc = 37, hline = 25, dotsize = 0.45
)
g2 <- create_ppc_violin_plot(
  df, "label_med_PEEP",
  ylab_expr = expression(Median~PEEP~(cmH[2]*O)),
  pval = p_med_peep, binwidth = 0.25, pval_yloc = 9.5, hline = 5, dotsize = 0.35
)
g3 <- create_ppc_violin_plot(
  df, "label_med_Tv",
  ylab_expr = expression(Median~V[T]/PBW~(mL/kg)),
  pval = p_med_tv, binwidth = 0.25, pval_yloc = 8.7, hline = 5, dotsize = 0.35
)
g4 <- create_ppc_violin_plot(
  df, "label_prop_PIP",
  ylab_expr = expression(Proportion~of~OLV~with~PIP > 25~cmH[2]*O),
  pval = p_prop_pip, binwidth = 0.03, pval_yloc = 0.92, ylim_vals = c(0, 1.02), dotsize = 0.35
)

arranged <- ggpubr::ggarrange(g1, g2, g3, g4, labels = c("A", "B", "C", "D"), nrow = 2, ncol = 2)
ggplot2::ggsave("results/final/figure4_ppc_ventilation_violins.png", plot = arranged, width = 9.0, height = 7.5, dpi = 300, bg = "white")
ggplot2::ggsave("results/final/figure4_ppc_ventilation_violins.pdf", plot = arranged, width = 9.0, height = 7.5, bg = "white")

cat(sprintf("Stage 4 R complete: df_med=%d, df_prop=%d, df_pip20=%d\n", nrow(df_med), nrow(df_prop), nrow(df_pip20)))
