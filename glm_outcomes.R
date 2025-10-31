
library(dplyr)
library(tidyverse)
library(ggpubr)
library(ggtext)

# HELPER FUNCTIONS --------------------------------------------------------------------------------------------------------
pval_helper <- function(x){
  if (x < 0.0001){
    return ('<0.0001')
  }
  else if (x < 0.001){
    return (toString(round(x, digits=5)))
  }
  else if (x < 0.01){
    return (toString(round(x, digits=4)))
  }
  else if (x < 0.1){
    return (toString(round(x, digits=4)))
  }
  else{
    return (toString(round(x, digits=2)))
  }
}


options(scipen = 999)
df <- readr::read_csv('outputs/preoperative_vs_protective.csv')
df <- data.frame(df) 

df$feature_surg_type = replace(df$feature_surg_type, df$feature_surg_type=='L', '_2Lobectomy')
df$feature_surg_type = replace(df$feature_surg_type, df$feature_surg_type=='N', '_1Wedge, lung bx, or no resection')
df$feature_surg_type = replace(df$feature_surg_type, df$feature_surg_type=='W', '_1Wedge, lung bx, or no resection')
df$feature_surg_type = replace(df$feature_surg_type, df$feature_surg_type=='B', '_3Bilobectomy or pulmonectomy')
df$feature_surg_type = replace(df$feature_surg_type, df$feature_surg_type=='P', '_3Bilobectomy or pulmonectomy')
df$feature_surg_type = as.factor(df$feature_surg_type)

value_counts <- df %>%
  group_by(feature_surg_type) %>%
  summarise(count = n())
value_counts

# ---------------------------------------------------------------------------------------------------------------------------------
# model 1: PPC ~ ... + medians
desired_cols <- c('feature_OLV_duration', 'feature_BMI', 'feature_female', 
                  'feature_age', 'feature_FEV1', 'feature_DLCO', 'feature_surg_type',
                  'label_med_Tv', 'label_med_PIP', 'label_med_PEEP','PPC')
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na()
print(nrow(df_reg))


model = glm(as.formula('PPC ~ feature_OLV_duration+feature_BMI + feature_female + feature_age + feature_FEV1 +feature_DLCO+ feature_surg_type +label_med_Tv + label_med_PIP+ label_med_PEEP'),
           data = df_reg, family='binomial')
model_base = glm(as.formula('PPC ~ 1'),
                 data = df_reg, family='binomial')
print(summary(model))
print(exp(confint(model)))
anova(model_base, model, test='Chisq')

# Compute odds ratios and confidence intervals
odds_ratios <- exp(coef(model))
conf_intervals <- exp(confint(model))
pvals <- summary(model)$coefficients[, 4]

# Create a dataframe
df_or <- data.frame(
  Predictor = names(odds_ratios),
  OR = round(odds_ratios, 2),
  Lower = round(conf_intervals[, 1], 2),
  Upper = round(conf_intervals[, 2], 2)
) %>%
  mutate(OR_readable = paste0(OR, ' [', Lower, '-', Upper, ']')) %>%
  mutate(p = pvals) %>%
  mutate(p=unlist(lapply(p, pval_helper)))


# Print the dataframe
print(df_or)
print(nobs(model))
write.csv(df_or, 'outputs/glm_medians.csv')





# ------------------------------------------------------------------------------------------------------------------------------
# model 2: PPC ~ ... + proportions, PIP
desired_cols <- c('feature_OLV_duration', 'feature_BMI', 'feature_female', 'feature_age', 'feature_FEV1', 'feature_DLCO','feature_surg_type', 
                  'label_prop_Tv', 'label_prop_PIP', 'label_prop_PEEP', 'PPC')
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na()

model = glm(as.formula('PPC ~ feature_OLV_duration+feature_BMI + feature_female + 
                       feature_age + feature_FEV1 + feature_DLCO+ feature_surg_type+label_prop_Tv + label_prop_PIP+ label_prop_PEEP'),
            data = df_reg, family='binomial')
model_base = glm(as.formula('PPC ~ 1'),
                 data = df_reg, family='binomial')

print(summary(model))
print(nobs(model))
anova(model_base, model, test='Chisq')

# Compute odds ratios and confidence intervals
odds_ratios <- exp(coef(model))
conf_intervals <- exp(confint(model))
pvals <- summary(model)$coefficients[, 4]

# Create a dataframe
df_or <- data.frame(
  Predictor = names(odds_ratios),
  OR = round(odds_ratios, 2),
  Lower = round(conf_intervals[, 1], 2),
  Upper = round(conf_intervals[, 2], 2)
) %>%
  mutate(OR_readable = paste0(OR, ' [', Lower, '-', Upper, ']')) %>%
  mutate(p = pvals) %>%
  mutate(p=unlist(lapply(p, pval_helper)))


# Print the dataframe
print(df_or)
write.csv(df_or, 'outputs/glm_proportions.csv')


# ------------------------------------------------------------------------------------------------------------
# Unadjusted

predictors <- c('label_med_PIP','label_med_PEEP', 'label_med_Tv', 
                'label_prop_PIP', 'label_prop_PEEP', 'label_prop_Tv',
                'feature_OLV_duration')

odds_ratios <- c()
conf_lower <- c()
conf_upper <- c()
p_values <- c()
n_obs <- c()

# Loop through predictors and fit GLM
for (predictor in predictors) {
  model <- glm(as.formula(paste('PPC ~ ', predictor, sep='')), 
               data = df, family = 'binomial')
  
  # Extract odds ratio and confidence intervals
  OR <- exp(coef(model))
  CI <- exp(confint(model))
  
  # Store results
  odds_ratios <- c(odds_ratios, OR[2])
  conf_lower <- c(conf_lower, CI[2, 1])
  conf_upper <- c(conf_upper, CI[2, 2])
  p_values <- c(p_values, summary(model)$coefficients[2, 4])
  n_obs <- c(n_obs, nobs(model))

}

# Create a dataframe
df_or <- data.frame(
  Predictor = predictors,
  OR = round(odds_ratios, 2),
  Lower = round(conf_lower, 2),
  Upper = round(conf_upper, 2),
  N=n_obs
) %>%
  mutate(OR_readable = paste0(OR, ' [', Lower, '-', Upper, ']')) %>%
  mutate(p = p_values) %>%
  mutate(p = unlist(lapply(p, pval_helper))) 

# Print and save results
print(df_or)
write.csv(df_or, 'outputs/glm_unadj.csv', row.names = FALSE)


# -----------------------------------------------------------------------------------------------------
library(ggplot2)
library(ggpubr)
library(ggtext)  # for markdown in axis labels

# Define color scale
fill_colors <- c("FALSE" = "skyblue", "TRUE" = "steelblue")

# Base plot function
create_violin_plot <- function(data, yvar, ylab, pval, binwidth, pval_yloc, 
                               ylim_vals=NULL, hline=NULL, digits=3, dotsize=0.4
                               ) {
  p <- ggplot(data %>% drop_na(), aes(x = factor(PPC), y = !!sym(yvar), fill = factor(PPC))) +
    geom_violin(trim = FALSE, color = "black", alpha = 0.3) +
    geom_dotplot(
      binaxis = "y", stackdir = "center",
      dotsize = dotsize, 
      color = "black",
      binwidth = binwidth
    ) +
    scale_fill_manual(values = fill_colors) +
    stat_summary(
      fun = "mean", geom = "crossbar", width = 0.5, 
      color = "red", size = 0.3, fatten = 2
    ) +
    labs(y = ylab, x='') +
    theme_minimal() +
    theme(
      legend.position = "none",
      axis.title.y = element_markdown(),
      plot.margin = margin(l = 10)
    ) +
    geom_text(
      aes(x = 1.45, y = pval_yloc, 
          label = paste("p =", format.pval(pval, digits = digits))),
      size = 3
    ) +
    scale_x_discrete(labels = c('FALSE' = "No postoperative\npulmonary\ncomplications", 'TRUE' = "Postoperative\npulmonary\ncomplications"))
  
  if (!is.null(hline)) {
    p <- p + geom_hline(yintercept = hline, linetype = "dashed", color = "black", size = 1, alpha = 0.1)
  }
  
  if (!is.null(ylim_vals)) {
    p <- p + coord_cartesian(ylim = ylim_vals)
  }
  
  return(p)
}
# Plot 1: Median PIP
p_value_pip <- wilcox.test(df$label_med_PIP[df$PPC], df$label_med_PIP[!df$PPC])$p.value
gg_pip <- create_violin_plot(
  df, "label_med_PIP",
  ylab = "Median peak inspiratory<br>pressures (cmH<sub>2</sub>O)",
  pval = p_value_pip, binwidth = 1,
  pval_yloc = 35,
  digits=1,
  dotsize=0.5,
)
ggsave('outputs/central_image.jpg', plot = gg_pip, dpi = 1200, bg = 'white', width = 10, height = 6, units = 'cm')

# Plot 2: Median Tidal Volume
p_value_tv <- wilcox.test(df$label_med_Tv[df$PPC], df$label_med_Tv[!df$PPC])$p.value
gg_tv <- create_violin_plot(
  df, "label_med_Tv",
  ylab = "Median V<sub>T</sub> (mL/kg)",
  pval = p_value_tv, binwidth = 0.5,  hline = 5,
  pval_yloc = 8,
  dotsize=0.2,
  digits=2
)
ggsave('outputs/Tv_image.png', plot = gg_tv, dpi = 1200, bg = 'white', width = 10, height = 6, units = 'in')

# Plot 3: Median PEEP
p_value_peep <- wilcox.test(df$label_med_PEEP[df$PPC], df$label_med_PEEP[!df$PPC])$p.value
gg_peep <- create_violin_plot(
  df, "label_med_PEEP",
  ylab = "Median PEEP (cmH<sub>2</sub>O)",
  pval = p_value_peep, binwidth = 0.25, hline = 5,
  pval_yloc = 8,
  dotsize=0.2,
  digits=2
)
ggsave('outputs/PEEP_image.png', plot = gg_peep, dpi = 1200, bg = 'white', width = 10, height = 6, units = 'in')

# Plot 4: Proportion PIP > 25
p_value_pip_prop <- wilcox.test(df$label_prop_PIP[df$PPC], df$label_prop_PIP[!df$PPC])$p.value
gg_pip_prop <- create_violin_plot(
  df, "label_prop_PIP",
  ylab = "Proportion of time where<br>peak inspiratory pressure<br> > 25 cmH<sub>2</sub>O",
  pval = p_value_pip_prop, binwidth = 0.03, ylim_vals = c(0, 1),
  pval_yloc = 0.75,
  dotsize=0.25,
  digits=1
)
gg_pip_prop
ggsave('outputs/PIP_prop_image.png', plot = gg_pip_prop, dpi = 1200, bg = 'white', width = 10, height = 6, units = 'cm')

# Final Arrangement
arranged <- ggarrange(gg_pip, gg_peep, gg_tv, gg_pip_prop, nrow = 2, ncol = 2)
ggsave('outputs/adherence_arrange.jpg', plot = arranged, width = 16, height = 16, bg = 'white', units = 'cm')