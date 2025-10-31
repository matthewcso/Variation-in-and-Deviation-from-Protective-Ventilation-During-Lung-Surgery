# %%
import numpy as np 
import pandas as pd
import matplotlib.pyplot as plt
from utils.import_crf import *
from utils.patient import PreprocessPatient
import seaborn as sns

# %%
relevant_vital = [
    'SpO2-O2(%)',
    'O2-INSP(%)',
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

waves_features = ['VCV-drivingP(cmH2O)', 
    'VCV-PPlat(cmH2O)']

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
    'Mean BP(mmHg)': [65, 95],
    'Systolic BP(mmHg)': [90, 130],
    'Diastolic BP(mmHg)': [50, 80],
    'PCV-PPeak-PEEP(cmH2O)': [15],
    'PCV-PPeak(cmH2O)': [25], 
    'VCV-drivingP(cmH2O)': [15],
    'VCV-PPlat(cmH2O)': [25],
    'O2-INSP(%)': [90]
}

col_renames = {
    'O2-INSP(%)' : 'Fraction of inspired oxygen (%)',
    'PEEP-POS(cmH2O)': 'PEEP(cmH2O)',
    'SpO2-O2(%)': 'SpO2(%)',
    'awRR-awRR(rpm)': 'Respiratory Rate(rpm)',
    'Ppeak-Ppeak(cmH2O)': 'Peak Inspiratory Pressure(cmH2O)',
    'VCV-drivingP(cmH2O)': 'Driving Pressure (cmH2O)',
    'VCV-PPlat(cmH2O)': 'Plateau Pressure (cmH2O)',
    'CO2-ET(mmHg)': 'ET-CO2(mmHg)'
}
# %%
# -----------------------------------------------------------------------------------------------
keep_cols = relevant_vital+ relevant_ventilatory_keep 
ventilatory_cols = relevant_ventilatory + waves_features+ ['OLV Duration (hr)']

medians = {}
for col in ventilatory_cols:
    medians[col] = []

vital_summaries = {}
for col in relevant_vital:
    vital_summaries[col] = []



# %%
patients = []
for patient_id in master_sheet['OR CRF']['Patient #'].to_numpy():
    patient = PreprocessPatient(master_sheet, patient_id, OLV_main_path='data/OLV Data')
    patient.get_numerics()
    patient.get_pplat()
    patients.append(patient)



# %%
for patient in patients:
    subject_data = patient.get_preprocessed_numerics(keep_cols) 
    if subject_data is not None:
        pbw = patient.get_sheet_attribute('Baseline CRF', 'Predicted Body Weight (kg)')
        start_time = patient.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = patient.get_sheet_attribute('OR CRF', 'OLV End Time')
        subject_data['TV/PBW(ml/kg)'] = subject_data['TV-TIDAL(l)'] * 1000/pbw
        subject_data = subject_data.drop(columns=['TV-TIDAL(l)'])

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

        medians['OLV Duration (hr)'].append(patient.get_olv_duration())


# %%
for patient in patients:
    subject_data = patient.get_numerics_and_pplat(keep_cols, use_clip=True)

    if subject_data is not None:
        # print(np.sum(pd.isna(subject_data_2['Is PCV?'])) - np.sum(pd.isna(subject_data['Is PCV?'])))
        mostly_pcv = np.sum(subject_data['Is PCV?'] == 1)/len(subject_data[~pd.isna(subject_data['Is PCV?'])]) > 0.5
        mostly_vcv = np.sum(subject_data['Is PCV?'] == 0)/len(subject_data[~pd.isna(subject_data['Is PCV?'])]) > 0.5
        if mostly_vcv:
            subject_data[subject_data['Is PCV?'] != 0] = np.nan
           
            medians['VCV-drivingP(cmH2O)'].append(np.nanmedian(subject_data['PPlat(cmH2O)'] - subject_data['PEEP-POS(cmH2O)']))
            medians['VCV-PPlat(cmH2O)'].append(np.nanmedian(subject_data['PPlat(cmH2O)']))


# %%
n = 4
fig, ax = plt.subplots(ncols=n, nrows = 3, figsize=(20,10))


i = 0
for _, col in enumerate(relevant_vital):
    np_summary = np.asarray(vital_summaries[col])
    if col in ['SpO2-O2(%)', 'O2-INSP(%)']:
        color='lightsteelblue'
    else:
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

for _, col in enumerate(ventilatory_cols):
    if col in relevant_ventilatory:
        color = 'lightcoral' 
        
    elif col in waves_features:
        color = 'firebrick' 

    elif col == 'OLV Duration (hr)':
        color= 'mediumpurple'

    this_ax = ax[int(i/n)][i%n]
    medians[col] = np.asarray(medians[col])
    if col == 'Mean BP(mmHg)':
        sns.histplot(x=medians[col][medians[col] <= 150], bins=20, alpha=0.25, ax= this_ax, color=color)
    else:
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
fig.subplots_adjust(hspace=0.5)

plt.savefig('outputs/summary_histogram.png')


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
    summary_df = summary_df.append(append_dict, ignore_index=True)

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
        summary_df = summary_df.append(append_dict, ignore_index=True)

summary_df.to_csv('outputs/summary_table.csv')



# %%
