library(tidyverse)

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
    return (toString(round(x, digits=3)))
  }
  else{
    return (toString(round(x, digits=2)))
  }
}

df <- readr::read_csv('outputs/preoperative_vs_protective.csv')


desired_features <- c('feature_age', 'feature_female', 'feature_BMI','feature_OLV_duration',  
                       'feature_FEV1', 'feature_DLCO')
base_formula <- paste(desired_features, collapse = " + ")



label_name = 'med'
labels <- c(paste('label_', label_name, '_PIP', sep=''), 
            paste('label_', label_name, '_PEEP', sep=''), 
            paste('label_', label_name, '_Tv', sep=''))

for(label in labels){
  formula <- as.formula(paste(label, '~', base_formula, sep=''))
  print(formula)
  
  model <- lm(formula, data=df)
  n_obs <- nobs(model)
  # Compute confidence intervals
  conf_intervals <- confint(model)
  
  # Extract coefficients and p-values
  summary_model <- summary(model)
  coefficients <- summary_model$coefficients[, 1]
  pvals <- summary_model$coefficients[, 4]
  
  # Get number of observations

  
  # Compute global F-test p-value (model significance)
  model_pval <- pf(summary_model$fstatistic[1], 
                   summary_model$fstatistic[2], 
                   summary_model$fstatistic[3], 
                   lower.tail = FALSE)
  
  # Create the main dataframe
  df_lm <- data.frame(
    Predictor = names(coefficients),
    Estimate = round(coefficients, 2),
    Lower = round(conf_intervals[, 1], 2),
    Upper = round(conf_intervals[, 2], 2),
    Estimate_CI = paste0(round(coefficients, 2), ' [', round(conf_intervals[, 1], 2), '-', round(conf_intervals[, 2], 2), ']'),
    p = unlist(lapply(pvals, pval_helper))  # Assuming pval_helper formats p-values
  )
  
  # Add extra rows for nobs and model p-value
  df_lm <- rbind(
    df_lm,
    data.frame(Predictor = "nobs", Estimate = n_obs, Lower = NA, Upper = NA, Estimate_CI = as.character(n_obs), p = NA),
    data.frame(Predictor = "Model p-value", Estimate = model_pval, Lower = NA, Upper = NA, Estimate_CI = as.character(model_pval), p = NA)
  )
  
  # Print and save the dataframe
  print(df_lm)
  print(summary_model)
  print(n_obs)
  write.csv(df_lm, paste('outputs/lm_adherence_', label, '.csv', sep=''), row.names = FALSE)
}