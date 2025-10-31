# %%
import warnings
warnings.filterwarnings('ignore')
import numpy as np 
import pandas as pd
from utils.import_crf import *
from utils.patient import PreprocessPatient
import matplotlib.pyplot as plt


TV_number=8
# -------------------------------------------------------------------------------------------------------
relevant_keep = [
    'PEEP-POS(cmH2O)',
    'TV-TIDAL(l)',
    'Ppeak-Ppeak(cmH2O)',
    'SpO2-O2(%)',
    'O2-INSP(%)']



# -----------------------------------------------------------------------------------------------
keep_cols = relevant_keep 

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
    patient = PreprocessPatient(master_sheet, patient_id, OLV_main_path='...', 
    OLV_reupload='...', pplat_loc='preprocessed_waves')
    patient.get_numerics()
    patient.get_pplat()
    patients.append(patient)




# %%
params = ['TV/PBW(ml/kg)', 'PEEP-POS(cmH2O)', 'pdriving', 'pplat', 'O2-INSP(%)', 'SpO2-O2(%)']

proportions = {}
for param in params:
    proportions[param] = []


# %%


#surgical_durations_ordinary = []
#surgical_durations_vcv = []
total_pcv = 0
total_vcv = 0
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 

    if subject_data is not None:
        # (Tidal Volume) ---------------------------------------------------------------------
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw
        subject_data['protective_Tv'] = subject_data['TV/PBW(ml/kg)'] <= TV_number
        subject_data.loc[pd.isna(subject_data['TV/PBW(ml/kg)']), 'protective_Tv'] = np.nan
        proportions['TV/PBW(ml/kg)'].append(np.nanmean(subject_data['protective_Tv'].astype(np.float32)))

        # (PEEP) ---------------------------------------------------------------------------
        subject_data['protective_PEEP'] = subject_data['PEEP-POS(cmH2O)'] >= TV_number
        subject_data.loc[pd.isna(subject_data['PEEP-POS(cmH2O)']),'protective_PEEP'] = np.nan
        proportions['PEEP-POS(cmH2O)'].append(np.nanmean(subject_data['protective_PEEP'].astype(np.float32)))

        
        # (SpO2) --------------------------------------------------------------------------
        subject_data['protective_SpO2'] = subject_data['SpO2-O2(%)'] >= 90
        subject_data.loc[pd.isna(subject_data['SpO2-O2(%)']),'protective_SpO2'] = np.nan
        proportions['SpO2-O2(%)'].append(np.nanmean(subject_data['protective_SpO2'].astype(np.float32)))

        # (O2-INSP) -----------------------------------------------------------------------------------
        subject_data['protective_O2-INSP'] = subject_data['O2-INSP(%)'] < 90
        subject_data.loc[pd.isna(subject_data['O2-INSP(%)']),'protective_O2-INSP'] = np.nan
        proportions['O2-INSP(%)'].append(np.nanmean(subject_data['protective_O2-INSP'].astype(np.float32)))

     #   surgical_durations_ordinary.append(patient.get_olv_duration())

    subject_data = patient.get_numerics_and_pplat(keep_cols) 
    if subject_data is not None:
        mostly_vcv = np.sum(subject_data['is_pcv'] == 0)/len(subject_data[~pd.isna(subject_data)['is_pcv']]) > 0.5

        if mostly_vcv:
            subject_data[subject_data['is_pcv'] != 0] = np.nan

            # (VCV - driving pressure) -------------------------------------------------------------------------------------------
            subject_data['protective_dP'] = subject_data['pdriving'] <= 15
            proportions['pdriving'].append(np.nanmean(subject_data['protective_dP'].astype(np.float32)))

            # (VCV - plateau pressure) -------------------------------------------------------------------------------------------
            subject_data['protective_PPlat'] = subject_data['pplat'] <= 25
            proportions['pplat'].append(np.nanmean(subject_data['protective_PPlat'].astype(np.float32)))
            total_vcv += 1
          #  surgical_durations_vcv.append(patient.get_olv_duration())
        else:
            total_pcv += 1
print('Total VCV: %s' % (str(total_vcv)))
print('Total PCV: %s' % (str(total_pcv)))

protective_df = pd.DataFrame(columns=['Parameter', '>50% protective', '>75% protective', '>90% protective'])

props = [proportions[col] for col in proportions.keys()]
props = [np.asarray(x) for x in props]
param_names = ['Tidal volume (<= %s mL/kg)' % (str(TV_number)), 'PEEP (>= 5 cmH2O)', 'PDriving (<= 15 cmH2O)', 'PPlateau (<= 25 cmH2O)', 'O2-INSP (< 90%)', 'SpO2 (>= 90%)']

for i, _ in enumerate(param_names): 
    append_dict = {'Parameter': param_names[i]}
    for cutoff in [0.5, 0.75, 0.9]:
        n_ok = np.sum(props[i] > cutoff) 
        n_total = np.sum(~pd.isna(props[i]))
        append_dict['>%s%% protective' % (str(int(round((cutoff)*100))))] = '%s%% (%s/%s)' % (str(round(n_ok/n_total*100, 1)), str(n_ok), str(n_total)) 

    protective_df = pd.concat([protective_df, pd.DataFrame(append_dict, index=[0])], ignore_index=True)
protective_df.to_csv('outputs/adherence_proportion_table_%s.csv' % str(TV_number))

# %%
peep_0s = []
zero_peep_raws = []
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 

    if subject_data is not None:
        # (PEEP) ---------------------------------------------------------------------------
        if np.sum(subject_data['PEEP-POS(cmH2O)'] <= 0) != 0:
            zero_peep_raws.append(subject_data['PEEP-POS(cmH2O)'])

        subject_data['nonprotective_PEEP'] = subject_data['PEEP-POS(cmH2O)'] == 0
        subject_data.loc[pd.isna(subject_data['PEEP-POS(cmH2O)']),'nonprotective_PEEP'] = np.nan
        peep_0s.append(subject_data['nonprotective_PEEP'])

# %%

import matplotlib.pyplot as plt
plt.plot(zero_peep_raws[5])
#print('The incidence of any period of zero PEEP on OLV is %s ' % np.sum([np.sum(x) for x in peep_0s]))# %%
# %%
print([np.sum(x <=0) for x in zero_peep_raws])
print('The incidence of any period of zero PEEP on OLV is %s ' % len(zero_peep_raws))# %%
# %%
