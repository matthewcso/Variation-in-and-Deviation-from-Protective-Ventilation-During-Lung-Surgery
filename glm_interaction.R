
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
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na() %>% subset(label_med_PIP > 20)
print(nrow(df_reg))


model = glm(as.formula('PPC ~ feature_OLV_duration+feature_BMI + feature_female + feature_age + feature_FEV1 +feature_DLCO+ feature_surg_type+
                       label_med_PIP + label_med_Tv + label_med_PEEP'),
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
write.csv(df_or, 'outputs/glm_medians_interaction.csv')



# ---------------------------------------------------------------------------------------------------------------------------------
# model 1: PPC ~ ... + medians
desired_cols <- c('feature_OLV_duration', 'feature_BMI', 'feature_female', 
                  'feature_age', 'feature_FEV1', 'feature_DLCO', 'feature_surg_type',
                  'label_med_Tv', 'label_med_PIP', 'label_med_PEEP','PPC')
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na()
print(nrow(df_reg))


model = glm(as.formula('PPC ~ feature_OLV_duration+feature_BMI + feature_female + feature_age + feature_FEV1 +feature_DLCO+ feature_surg_type +
                       label_med_Tv*feature_DLCO + label_med_PIP*feature_DLCO+ label_med_PEEP*feature_DLCO'),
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
write.csv(df_or, 'outputs/glm_medians_interaction.csv')






# ------------------------------------------------------------------------------------------------------------------------------
# model 2: PPC ~ ... + proportions, PIP
desired_cols <- c('feature_OLV_duration', 'feature_BMI', 'feature_female', 'feature_age', 'feature_FEV1', 'feature_DLCO','feature_surg_type', 
                  'label_prop_Tv', 'label_prop_PIP', 'label_prop_PEEP', 'PPC')
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na()

model = glm(as.formula('PPC ~ feature_OLV_duration+feature_BMI + feature_female + 
                       feature_age + feature_FEV1 + feature_DLCO+ feature_surg_type+label_prop_Tv*feature_FEV1 + label_prop_PIP*feature_FEV1+
                       label_prop_PEEP*feature_FEV1'),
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
write.csv(df_or, 'outputs/glm_proportions_interaction.csv')




# ------------------------------------------------------------------------------------------------------------------------------
# model 2: PPC ~ ... + proportions, PIP
desired_cols <- c('feature_OLV_duration', 'feature_BMI', 'feature_female', 'feature_age', 'feature_FEV1', 'feature_DLCO','feature_surg_type', 
                  'label_med_Tv', 'label__PIP', 'label_med_PEEP', 'PPC')
df_reg <- df %>% select(c('Patient..', desired_cols)) %>% drop_na() 

model = glm(as.formula('PPC ~ feature_OLV_duration + feature_BMI + feature_female +feature_age + feature_surg_type + feature_FEV1 + 
label_med_PIP + label_prop_PIP*feature_FEV1
                    '),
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
write.csv(df_or, 'outputs/glm_proportions_interaction.csv')
