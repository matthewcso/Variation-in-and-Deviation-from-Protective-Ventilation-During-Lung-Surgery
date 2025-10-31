# %%
import numpy as np 
import pandas as pd
import os
import matplotlib.pyplot as plt
from utils.import_crf import *
from utils.patient import PreprocessPatient

from scipy.stats import ttest_ind, norm, mannwhitneyu
import numpy as np, statsmodels.stats.api as sms

# %%
relevant_ventilatory = [
    'TV-TIDAL(l)', 'SpO2-O2(%)']
analyze_cols = relevant_ventilatory

# %%

from outputs.valid_patient_ids import valid_patient_ids
for sheet_name in master_sheet:
    this_sheet = master_sheet[sheet_name]
    if type(this_sheet) != pd.core.frame.DataFrame:
        continue
    elif 'Patient #' in this_sheet.columns:
        this_sheet = this_sheet[this_sheet['Patient #'].isin(valid_patient_ids)]
        master_sheet[sheet_name] = this_sheet


# %%
patients = []
for patient_id in master_sheet['OR CRF']['Patient #'].to_numpy():
    patient = PreprocessPatient(master_sheet, patient_id, OLV_main_path='...', 
    OLV_reupload='...', pplat_loc='preprocessed_waves')
    patient.get_numerics()
    patient.get_pplat()
    patients.append(patient)


# %%
med_Tvs = []

accepted_patients_ns = []
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(analyze_cols) 

    if subject_data is not None:
        # (Tidal Volume) ---------------------------------------------------------------------
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw


    
        med_Tvs.append(np.nanmedian(subject_data['TV-TIDAL(l)'].astype(np.float32)))
        accepted_patients_ns.append(patient.patient_id)

# %%
glm_df = pd.DataFrame()
glm_df['Patient #'] = accepted_patients_ns
glm_df['label_med_Tv'] = med_Tvs

feature_df = pd.DataFrame()
feature_df['Patient #'] = master_sheet['Baseline CRF']['Patient #']
feature_df['feature_BMI'] = master_sheet['Baseline CRF']['BMI']
feature_df['feature_male'] = master_sheet['Baseline CRF']['Sex  '] == 'M'

feature_df['feature_PBW'] = master_sheet['Baseline CRF']['Predicted Body Weight (kg)']
feature_df['feature_ABW'] = master_sheet['Baseline CRF']['Weight  (kg)']

glm_df = pd.merge(glm_df, feature_df, how='left', on='Patient #')
df_pbw = glm_df[['feature_PBW', 'feature_ABW', 'label_med_Tv', 'feature_male', 'feature_BMI']]
df_pbw = df_pbw.dropna()

# %%
df_pbw['TV/ABW'] = df_pbw['label_med_Tv']*1000/df_pbw['feature_ABW']
df_pbw['TV/PBW'] = df_pbw['label_med_Tv']*1000/df_pbw['feature_PBW']


# %%

import seaborn as sns

ax = plt.figure(figsize=(10, 10))
sns.kdeplot(data = df_pbw[df_pbw['feature_male'] == 1], x='TV/PBW', label='Male: TV/PBW')
sns.kdeplot(data = df_pbw[df_pbw['feature_male'] == 0], x='TV/PBW', label='Female: TV/PBW')
sns.kdeplot(data = df_pbw[df_pbw['feature_male'] == 1], x='TV/ABW', label='Male: TV/ABW')
sns.kdeplot(data = df_pbw[df_pbw['feature_male'] == 0], x='TV/ABW', label='Female: TV/ABW')
plt.legend()

# %%
# as suggested in https://stats.stackexchange.com/questions/43586/how-to-test-whether-the-difference-in-difference-between-means-is-significantly
# approach makes sense to me
# the value diff group 1 - diff group 2 is to be tested
# the listed SEM is the SEM for this value
# the rest is standard stats, CDF of the normal distribution with SE=SEM, compute the probability of finding a result at least as 
# extreme as the value, multiply by 2 for 2-sided test, 

# ----------------------------------------------------------------
# Male vs female
pbw_male = df_pbw[df_pbw['feature_male'] == 1]['TV/PBW']

pbw_female = df_pbw[df_pbw['feature_male'] == 0]['TV/PBW']
abw_male = df_pbw[df_pbw['feature_male'] == 1]['TV/ABW']
abw_female = df_pbw[df_pbw['feature_male'] == 0]['TV/ABW']


print('Difference in TV using PBW')

print('Male median: '+ str(np.median(pbw_male) ))
print('Female median: ' + str(np.median(pbw_female)))
print(mannwhitneyu(pbw_male, pbw_female))
# %%
print('Difference in TV using ABW')

print('Male median: '+ str(np.median(abw_male) ))
print('Female median: ' + str(np.median(abw_female)))
print(mannwhitneyu(abw_male, abw_female))


# %%
# Obese vs non-obses

pbw_obese = df_pbw[df_pbw['feature_BMI'] >= 30]['TV/PBW']
pbw_nonobese = df_pbw[df_pbw['feature_BMI'] < 30]['TV/PBW']


print('Difference in TV using PBW')
print(ttest_ind(pbw_obese, pbw_nonobese))
print('Obese median: '+ str(np.median(pbw_obese) ))
print('Nonobese median: ' + str(np.median(pbw_nonobese)))
print(np.median(pbw_male) - np.median(pbw_female))


# %%
