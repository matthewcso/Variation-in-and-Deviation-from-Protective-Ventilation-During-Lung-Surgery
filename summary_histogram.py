# %%
import numpy as np 
import pandas as pd
import warnings 
warnings.filterwarnings('ignore')

import matplotlib.pyplot as plt
from utils.import_crf import *
from utils.patient import PreprocessPatient
import seaborn as sns

params = {'mathtext.default': 'regular' }       
plt.rcParams['savefig.dpi'] = 1600
plt.rcParams.update(params)


# %%
relevant_vital = [
    'O2-INSP(%)',
    'SpO2-O2(%)',
    'CO2-ET(mmHg)', 
]

relevant_ventilatory_keep = [
    'PEEP-POS(cmH2O)',
    'TV-TIDAL(l)',
    'Ppeak-Ppeak(cmH2O)',
]

relevant_ventilatory = [
    'PEEP-POS(cmH2O)',
    'TV/PBW(ml/kg)',
    'Ppeak-Ppeak(cmH2O)']

waves_features = ['pplat', 
    'pdriving']

ventilatory_cols = ['PEEP-POS(cmH2O)', 'TV/PBW(ml/kg)', 'pplat', 'pdriving', 'Ppeak-Ppeak(cmH2O)']
# --------------------------------------------------------------------------------------------------


vital_quantiles = {
    'SpO2-O2(%)': (0.1, 0.5),
    'O2-INSP(%)': (0.5, 0.9),
    'CO2-ET(mmHg)': (0.1, 0.5)    
}

boundary_lines = {
    'PEEP-POS(cmH2O)': [5],
    'TV/PBW(ml/kg)': [5],
    'SpO2-O2(%)': [90],
    'pdriving': [15],
    'pplat': [25],
    'O2-INSP(%)': [90]
}

col_renames = {
    'O2-INSP(%)': 'FiO$_2$ (%)',
    'PEEP-POS(cmH_{2}O)': 'PEEP (cmH$_{2}$O)',
    'SpO2-O2(%)': 'SpO$_{2}$ (%)',
    'awRR-awRR(rpm)': 'Respiratory Rate (rpm)',
    'Ppeak-Ppeak(cmH2O)': 'Peak Inspiratory Pressure (cmH$_{2}$O)',
    'pplat': 'Plateau Pressure (cmH$_{2}$O)',
    'pdriving': 'Driving Pressure (cmH$_{2}$O)',
    'CO2-ET(mmHg)': 'ET-CO$_{2}$ (mmHg)',
    'TV/PBW(ml/kg)': 'Tidal Volume (mL/kg)'
}
# %%
# -----------------------------------------------------------------------------------------------
keep_cols = relevant_vital+ relevant_ventilatory_keep


olv_durations = []

medians = {}
for col in ventilatory_cols:
    medians[col] = []

vital_summaries = {}
for col in relevant_vital:
    vital_summaries[col] = []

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
# hypoxemia
hypoxemia_duration = []
vt = []
n_hypoxemia = 0
n_total_hypoxemia = 0
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 

    if subject_data is not None:
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        start_time = patient.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = patient.get_sheet_attribute('OR CRF', 'OLV End Time')

        subject_data = subject_data.between_time(start_time, end_time)
        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw

        if "SpO2-O2(%)" in subject_data.columns:
            hypoxemia_duration.append(np.sum((subject_data['SpO2-O2(%)'] < 90)))
            vt.append(np.median(subject_data['TV/PBW(ml/kg)']))
            n_total_hypoxemia += 1
            if np.sum((subject_data['SpO2-O2(%)'] < 90)) > 60:
                n_hypoxemia += 1
print(n_hypoxemia, n_total_hypoxemia)

hypoxemia_duration = np.asarray(hypoxemia_duration)
print('Hypoxemia duration (seconds)')
print(np.median(hypoxemia_duration[hypoxemia_duration > 0]))
print(np.quantile(hypoxemia_duration[hypoxemia_duration > 0], 0.25))
print(np.quantile(hypoxemia_duration[hypoxemia_duration > 0], 0.75))

# %%
from statsmodels.stats.weightstats import ttest_ind
test_df = pd.DataFrame()
test_df['hypoxemia']=hypoxemia_duration>60
test_df['vt'] = vt
test_df = test_df.dropna()
ttest_ind(test_df['hypoxemia'], test_df['vt'])
print('VT hypoxemia:')
print(np.mean(test_df['vt'][test_df['hypoxemia']]))
print('VT no hypoxemia:')
print(np.mean(test_df['vt'][~test_df['hypoxemia']]))

# %%

n_high_o2 = 0
n_total_o2 = 0
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 

    if subject_data is not None:
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        start_time = patient.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = patient.get_sheet_attribute('OR CRF', 'OLV End Time')

        subject_data = subject_data.between_time(start_time, end_time)

        if "O2-INSP(%)" in subject_data.columns:
            n_total_o2 += 1
            if np.nanmedian((subject_data['O2-INSP(%)'])) > 90:
                n_high_o2 += 1
print(n_high_o2, n_total_o2)


# %%
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 

    if subject_data is not None:
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        start_time = patient.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = patient.get_sheet_attribute('OR CRF', 'OLV End Time')
        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw
        subject_data = subject_data.drop(columns=['TV-TIDAL(l)'])
        subject_data = subject_data.between_time(start_time, end_time)
        for i, col in enumerate(relevant_vital):
            if (np.sum(pd.isna(subject_data[col]))/len(subject_data[col]) < 0.25):
                this_patient_quantiles = []
                for quantile in vital_quantiles[col]:
                    this_patient_quantiles.append(np.nanquantile(subject_data[col], quantile))
                vital_summaries[col].append(this_patient_quantiles)

        for i, col in enumerate(relevant_ventilatory):
            if (np.sum(pd.isna(subject_data[col]))/len(subject_data[col]) < 0.25):
                nanmed = np.nanmedian(subject_data[col])

                medians[col].append(np.nanmedian(subject_data[col]))

        olv_durations.append(patient.get_olv_duration() * 60)


# %%
for patient in patients:
    subject_data = patient.get_numerics_and_pplat(keep_cols)

    if subject_data is not None:
        
        mostly_pcv = np.sum(subject_data['is_pcv'] == 1)/len(subject_data[~pd.isna(subject_data['is_pcv'])]) > 0.5
        mostly_vcv = np.sum(subject_data['is_pcv'] == 0)/len(subject_data[~pd.isna(subject_data['is_pcv'])]) > 0.5
        if mostly_vcv:
            subject_data[subject_data['is_pcv'] != 0] = np.nan
           
            medians['pplat'].append(np.nanmedian(subject_data['pplat']))
            medians['pdriving'].append(np.nanmedian(subject_data['pdriving']))


# %%
n = 4
fig, ax = plt.subplots(ncols=n, nrows = 3, figsize=(20, 10))

i = 0

for _, col in enumerate(ventilatory_cols):

    if col in relevant_ventilatory:
        color = 'lightcoral' 
        
    elif col in waves_features:
        color = 'firebrick' 

    this_ax = ax[int(i/n)][i%n]
    medians[col] = np.asarray(medians[col])

    sns.histplot(x=medians[col], bins=20, alpha=0.75, ax= this_ax, color=color)

    if col in col_renames.keys():
        col_renamed = col_renames[col]
    else:
        col_renamed = col

    ax[int(i/n)][i%n].set_title('Median ' + col_renamed)
    ax[int(i/n)][i%n].set_xlabel(col_renamed)

    if col in boundary_lines.keys():
        for line in boundary_lines[col]:
            this_ax.axvline(line, color='black', alpha=0.75, linewidth=10, linestyle=':')
    i += 1


col = "O2-INSP(%)"
np_summary = np.asarray(vital_summaries[col])
color='indianred'

for i_quant in range(np_summary.shape[1]):
    this_ax = ax[int(i/n)][i%n]

    sns.histplot(np_summary[:, i_quant], bins=20, alpha=0.75, ax=this_ax, color=color)

    if col in col_renames.keys():
        col_renamed = col_renames[col]
    else:
        col_renamed = col

    quantile_str = str(round(vital_quantiles[col][i_quant] * 100)) + 'th percentile'
    if quantile_str == '50th percentile':
        quantile_str = 'Median'

    this_ax.set_title(quantile_str + ' ' + col_renamed)
    this_ax.set_xlabel(col_renamed)

    if col in boundary_lines.keys():
        for line in boundary_lines[col]:
            this_ax.axvline(line, color='black', alpha=0.75, linewidth=10, linestyle=':')

    i += 1

# --------------------------------------------------------------------------------------
# OLV duration
color="lavender"
this_ax = ax[int(i/n)][i%n]
sns.histplot(x=olv_durations, bins=20, alpha=0.75, ax= this_ax, color=color)

col_renamed = "OLV Duration (mins)"

ax[int(i/n)][i%n].set_title(col_renamed)
ax[int(i/n)][i%n].set_xlabel(col_renamed)

i += 1

for _, col in enumerate(relevant_vital[1:]):
    np_summary = np.asarray(vital_summaries[col])

    color='royalblue'
        
    for i_quant in range(np_summary.shape[1]):
        this_ax = ax[int(i/n)][i%n]

        sns.histplot(np_summary[:, i_quant], bins=20, alpha=0.75, ax=this_ax, color=color)

        if col in col_renames.keys():
            col_renamed = col_renames[col]
        else:
            col_renamed = col

        quantile_str = str(round(vital_quantiles[col][i_quant] * 100)) + 'th percentile'
        if quantile_str == '50th percentile':
            quantile_str = 'Median'
        
        this_ax.set_title(quantile_str + ' ' + col_renamed)
        this_ax.set_xlabel(col_renamed)

        if col in boundary_lines.keys():
            for line in boundary_lines[col]:
                this_ax.axvline(line, color='black', alpha=0.75, linewidth=10, linestyle=':')

        i += 1



plt.subplots_adjust(hspace=0.5)
plt.subplots_adjust(wspace=0.25)
plt.savefig('outputs/summary_histogram.jpg')


# %%
summary_df = pd.DataFrame(columns=['Variable', 'Mean', 'Median', 'Q1', 'Q3', 'N'])
for i, col in enumerate(ventilatory_cols):

    append_dict = {
        'Variable': col,
        'Mean': np.round(np.nanmean(medians[col]), 1),
        'Median': np.round(np.nanquantile(medians[col], 0.5), 1),
        'Q1': np.round(np.nanquantile(medians[col], 0.25), 1),
        'Q3': np.round(np.nanquantile(medians[col], 0.75), 1),
        'N': np.sum(~pd.isna(medians[col]))
    }
    summary_df = pd.concat([summary_df, pd.DataFrame([append_dict])], ignore_index=True)

for i, col in enumerate(relevant_vital):
    for iq, quantile in enumerate(vital_quantiles[col]):

        this_quantile = np.asarray(vital_summaries[col])[:, iq]
        append_dict = {
            'Variable': col + ' ' + str(quantile),
            'Mean': np.round(np.nanmean(this_quantile), 1),
            'Median': np.round(np.nanquantile(this_quantile, 0.5), 1),
            'Q1': np.round(np.nanquantile(this_quantile, 0.25), 1),
            'Q3': np.round(np.nanquantile(this_quantile, 0.75), 1),
            'N': np.sum(~pd.isna(this_quantile))
        }
        summary_df = pd.concat([summary_df, pd.DataFrame([append_dict])], ignore_index=True)

append_dict = {
    'Variable': 'OLV Durations (mins)',
    'Mean': np.round(np.nanmean(olv_durations), 1),
    'Median': np.round(np.nanquantile(olv_durations, 0.5), 1),
    'Q1': np.round(np.nanquantile(olv_durations, 0.25), 1),
    'Q3': np.round(np.nanquantile(olv_durations, 0.75), 1),
    'N': np.sum(~pd.isna(olv_durations))
}
summary_df = pd.concat([summary_df, pd.DataFrame([append_dict])], ignore_index=True)

summary_df.to_csv('outputs/summary_table.csv')



# %%
