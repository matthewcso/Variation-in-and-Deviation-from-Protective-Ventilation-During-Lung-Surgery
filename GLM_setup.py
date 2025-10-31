# %%

import numpy as np 
import pandas as pd
import os
import matplotlib.pyplot as plt
from utils.import_crf import master_sheet
from utils.patient import PreprocessPatient
plt.rcParams['savefig.dpi'] = 1600

# %%
relevant_ventilatory = [
    'PEEP-POS(cmH2O)',
    'TV-TIDAL(l)',
    'Ppeak-Ppeak(cmH2O)']


analyze_cols = relevant_ventilatory

# %%
# remove patients that don't have valid numerics data (exclusion)
# last checked, 'Legend', 'EV-OLV' are OK to not have Patient # column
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
    patient = PreprocessPatient(master_sheet, patient_id, pplat_loc='preprocessed_waves', OLV_main_path='...', OLV_reupload='...')
    patient.get_numerics()
    patient.get_pplat()
    patients.append(patient)

# %%
example = patients[3].get_preprocessed_numerics(analyze_cols)
fig = plt.figure(figsize=(10, 5))

# Create the axis
ax = plt.subplot()

# Plot the data
ax.plot(example['PEEP-POS(cmH2O)'][:100].to_numpy())

# Set the y-axis label
ax.set_ylabel('PEEP (cmH2O)')

# Add a dashed horizontal line at 5 cmH2O
ax.axhline(5, alpha=0.5, color='g', linestyle='--', linewidth=3)

x1 = 60
x2 = 89
#ax.axvline(x1, color='r', linestyle='--')
#ax.axvline(x2, color='r', linestyle='--')
ax.axvspan(x1, x2, color='red', alpha=0.2)

# Hide the x-axis
ax.set_xticklabels([])
ax.set_xlabel('Time')

# Show the plot
plt.savefig('outputs/example_protective.pdf')
plt.show()
#%%
print(np.sum(example[:100] >= 5) /len(example[:100]))
print(np.where(np.diff(example['PEEP-POS(cmH2O)'][:100].to_numpy() >= 5)))

# %%

prop_PEEPs = []
prop_Tvs = []
prop_PIPs = []

med_PEEPs = []
med_Tvs = []
med_PIPs = []

surgical_durations = []
accepted_patients_ns = []

for patient in patients:
    subject_data = patient.get_preprocessed_numerics(analyze_cols) 

    if subject_data is not None:
        patient_num = patient.patient_id

        accepted_patients_ns.append(patient_num)

        pbw =  patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')

        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw
        subject_data['protective_Tv'] = subject_data['TV/PBW(ml/kg)'] <= 5
        subject_data.loc[pd.isna(subject_data['TV/PBW(ml/kg)']), 'protective_Tv'] = np.nan

        subject_data['protective_PEEP'] = subject_data['PEEP-POS(cmH2O)'] >= 5
        subject_data.loc[pd.isna(subject_data['PEEP-POS(cmH2O)']),'protective_PEEP'] = np.nan

        subject_data['protective_PIP'] = subject_data['Ppeak-Ppeak(cmH2O)'] <= 25
        subject_data.loc[pd.isna(subject_data['Ppeak-Ppeak(cmH2O)']), 'protective_PIP'] = np.nan


        prop_Tvs.append(np.nanmean(subject_data['protective_Tv'].astype(np.float32)))
        prop_PEEPs.append(np.nanmean(subject_data['protective_PEEP'].astype(np.float32)))
        prop_PIPs.append(np.nanmean(subject_data['protective_PIP'].astype(np.float32)))

        med_Tvs.append(np.nanmedian(subject_data['TV/PBW(ml/kg)'].astype(np.float32)))
        med_PEEPs.append(np.nanmedian(subject_data['PEEP-POS(cmH2O)'].astype(np.float32)))
        med_PIPs.append(np.nanmedian(subject_data['Ppeak-Ppeak(cmH2O)'].astype(np.float32)))


        surgical_durations.append(patient.get_olv_duration())


feature_df = pd.DataFrame()

feature_df['Patient #'] = master_sheet['Baseline CRF']['Patient #']
feature_df['feature_BMI'] = master_sheet['Baseline CRF']['BMI']
feature_df['feature_female'] = master_sheet['Baseline CRF']['Sex  '] == 'F'
feature_df['feature_age'] = master_sheet['Patient Info']['Age (years)'] 
feature_df['feature_FEV1'] = master_sheet['Baseline CRF']['FEV1 (%)']
feature_df['feature_FVC'] = master_sheet['Baseline CRF']['FVC (%)']
feature_df['feature_FEV1FVC'] = master_sheet['Baseline CRF']['FEV1/FVC (%)']
feature_df['feature_DLCO'] = master_sheet['Baseline CRF']['DLCO (%)']
feature_df['feature_obstructive'] = master_sheet['Baseline CRF']['Obstructive'] | master_sheet['Baseline CRF']['Mixed']
feature_df['feature_restrictive'] = master_sheet['Baseline CRF']['Restrictive'] | master_sheet['Baseline CRF']['Mixed']
feature_df['PPC'] = master_sheet['Streck Shortlist']['PPCs']
feature_df['feature_surg_type'] = master_sheet['OR CRF']['Lung Removal Classification']



# %%
# -------------------------------------------------------------------------------------------------
# with regards to filtering the anesthesiologist column
anesthesiologist_col = master_sheet['OR CRF']['Anesthesiologist'].str.replace(' ', '').str.replace('Dr.', '')
anesthesiologist_col = anesthesiologist_col.str.replace('/', '+')
anesthesiologist_col = anesthesiologist_col.str.replace('and', '+')
anesthesiologist_col = anesthesiologist_col.str.replace('Cr.', '')
anesthesiologist_col = anesthesiologist_col.str.lower()


df = pd.DataFrame()
totals_0 = []
totals_1 = []
for x in anesthesiologist_col:
    if (type(x) == str) and (len(x)>0):
        splitted =x.split('+')
        if len(splitted) == 1:
            totals_0.append(splitted[0])
            totals_1.append(np.nan)
        elif len(splitted) == 2:
            totals_0.append(splitted[0])
            totals_1.append(splitted[1])
        else:
            raise Exception
    else:
        totals_0.append(np.nan)
        totals_1.append(np.nan)
feature_df['Anesthesiologist'] =  totals_0

# this counts the number of instances of anesthesiologists existing
df['a0'] = totals_0
df['a1'] = totals_1
df['OR date'] = master_sheet['OR CRF']['OR Date    MM/DD/YYYY'].values

new_rows = df.loc[~pd.isna(df['a1'])]
new_rows['a0'] = new_rows['a1']

total_df = pd.concat([df, new_rows])
total_df = total_df.drop(columns=['a1'])
counts = total_df.groupby('a0').count()
lookup_dict = dict(zip(counts.index, [x.tolist()[0] for x in counts.values]))
feature_df['Anesthesiologist_NCases'] = feature_df['Anesthesiologist'].map(lookup_dict)

glm_df = pd.DataFrame()
glm_df['Patient #'] = accepted_patients_ns
glm_df['label_prop_Tv'] = 1 - np.asarray(prop_Tvs)
glm_df['label_prop_PEEP'] = 1 - np.asarray(prop_PEEPs)
glm_df['label_prop_PIP'] = 1 - np.asarray(prop_PIPs)

glm_df['label_med_Tv'] = med_Tvs
glm_df['label_med_PEEP'] = med_PEEPs
glm_df['label_med_PIP'] = med_PIPs
glm_df['feature_OLV_duration'] = surgical_durations



glm_df = pd.merge(glm_df, feature_df, how='left', on='Patient #')
glm_df.to_csv('outputs/preoperative_vs_protective.csv')

# ------------------------------------------------------------------------------------------------------------------

# %%

prop_drivingPs = []
prop_PPlats = []

med_drivingPs = []
med_PPlats = []


surgical_durations = []
accepted_patients_ns = []

for patient in patients:
    subject_data = patient.get_numerics_and_pplat(analyze_cols) 

    if subject_data is not None:

        mostly_pcv = np.sum(subject_data['is_pcv'] == 1)/len(subject_data[~pd.isna(subject_data)['is_pcv']]) > 0.5
        mostly_vcv = np.sum(subject_data['is_pcv'] == 0)/len(subject_data[~pd.isna(subject_data)['is_pcv']]) > 0.5
        if mostly_vcv:
            subject_data[subject_data['is_pcv'] != 0] = np.nan
            subject_data['VCV-drivingP(cmH2O)'] = (np.nanmedian(subject_data['pdriving']))
            subject_data['VCV-PPlat(cmH2O)'] = (np.nanmedian(subject_data['pplat']))

            patient_num = patient.patient_id

            accepted_patients_ns.append(patient_num)

            pbw =  patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')

            subject_data['protective_drivingP'] = subject_data['VCV-drivingP(cmH2O)'] <= 15
            subject_data.loc[pd.isna(subject_data['VCV-drivingP(cmH2O)']), 'protective_drivingP'] = np.nan

            subject_data['protective_PPlat'] = subject_data['VCV-PPlat(cmH2O)'] <= 25
            subject_data.loc[pd.isna(subject_data['VCV-PPlat(cmH2O)']),'protective_PPlat'] = np.nan


           
            prop_drivingPs.append(np.nanmean(subject_data['protective_drivingP'].astype(np.float32)))
            prop_PPlats.append(np.nanmean(subject_data['protective_PPlat'].astype(np.float32)))

            med_drivingPs.append(np.nanmedian(subject_data['VCV-drivingP(cmH2O)'].astype(np.float32)))
            med_PPlats.append(np.nanmedian(subject_data['VCV-PPlat(cmH2O)'].astype(np.float32)))



            surgical_durations.append(patient.get_olv_duration())


# %%
glm_df_wave = pd.DataFrame()
glm_df_wave['Patient #'] = accepted_patients_ns
glm_df_wave['label_prop_drivingP'] = 1 - np.asarray(prop_drivingPs)
glm_df_wave['label_prop_PPlat'] = 1 - np.asarray(prop_PPlats)

glm_df_wave['label_med_drivingP'] = med_drivingPs
glm_df_wave['label_med_PPlat'] = med_PPlats

glm_df_wave['feature_OLV_duration'] = surgical_durations


glm_df_wave = pd.merge(glm_df_wave, feature_df, how='left', on='Patient #')
glm_df_wave = pd.merge(glm_df_wave, glm_df, how='left', on='Patient #', suffixes=('', 'y'))

glm_df_wave.to_csv('outputs/preoperative_vs_protective_waves.csv')


# %%

