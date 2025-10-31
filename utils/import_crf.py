
import pandas as pd
import numpy as np

master_sheet = pd.read_excel('master_sheet.xls', sheet_name=None)


# Predicted body weight
predicted_body_weights = []
for _, row in master_sheet['Baseline CRF'].iterrows():
    height = row['Height (cm)']
    sex = row['Sex  ']
    if sex == 'M':
        predicted_body_weight = 50 + 0.91 * (height - 152.4)
    elif sex == 'F':
        predicted_body_weight = 45.5 + 0.91 * (height - 152.4)
    else:
        raise Exception('Sex is not M or F: '+ sex)

    predicted_body_weights.append(predicted_body_weight)

for sheet in master_sheet.keys():
    master_sheet[sheet] = master_sheet[sheet].replace('N/A', np.nan)

master_sheet['Baseline CRF']['Predicted Body Weight (kg)'] = predicted_body_weights

# Age
patient_info = master_sheet['Patient Info']
age = patient_info['Surgery            DD/MM/YYYY'] - patient_info['DOB                            DD/MM/YYYY']
age = age.dt.days/365
age[age<0] = np.nan

master_sheet['Patient Info']['Age (years)'] = age

# restrictive/obstructive PFT
baseline = master_sheet['Baseline CRF']
nan_FVC = pd.isna(baseline['FVC (%)'])
nan_FEV1FVC = pd.isna(baseline['FEV1/FVC (%)'])
master_sheet['Baseline CRF']['Restrictive'] = (baseline['FVC (%)'] < 80) & (baseline['FEV1/FVC (%)'] >= 85)
master_sheet['Baseline CRF']['Restrictive'] [nan_FEV1FVC] = np.nan
master_sheet['Baseline CRF']['Restrictive'] [nan_FVC] = np.nan

master_sheet['Baseline CRF']['Obstructive'] = (baseline['FVC (%)'] >= 80) & (baseline['FEV1/FVC (%)'] < 85)
master_sheet['Baseline CRF']['Obstructive'] [nan_FEV1FVC] = np.nan
master_sheet['Baseline CRF']['Obstructive'] [nan_FVC] = np.nan

master_sheet['Baseline CRF']['Mixed'] = (baseline['FVC (%)'] < 80) & (baseline['FEV1/FVC (%)'] < 85)
master_sheet['Baseline CRF']['Mixed'] [nan_FEV1FVC] = np.nan
master_sheet['Baseline CRF']['Mixed'] [nan_FVC] = np.nan

pulmonary_complication_columns = list(filter(lambda x: (('Pulmonary' in x) or ('Pleural' in x)) and ('Emboli' not in x), master_sheet['Streck Shortlist']))
pulmonary_complication_yes = (~pd.isna(master_sheet['Streck Shortlist'][pulmonary_complication_columns])).any(axis=1)

#print(master_sheet['Streck Shortlist'][pulmonary_complication_columns])
master_sheet['Streck Shortlist']['PPCs'] = (master_sheet['Streck Shortlist']['Complications?'] == 'Y') & pulmonary_complication_yes
master_sheet['Streck Shortlist']['PPCs'][pd.isna(master_sheet['Streck Shortlist']['Complications?'])] = np.nan

# # -------------------------------------------------------------------------------------------------------------------------------------------------
