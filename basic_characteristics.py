# %%
# %%
import pandas as pd
import numpy as np
from utils.patient import PreprocessPatient
from utils.import_crf import *
import os
from outputs.valid_patient_ids import valid_patient_ids

# %%
if not os.path.exists('outputs'):
    os.mkdir('outputs')

# %%
# remove patients that don't have valid numerics data (exclusion)
# last checked, 'Legend', 'EV-OLV' are OK to not have Patient # column
for sheet_name in master_sheet:
    this_sheet = master_sheet[sheet_name]
    if type(this_sheet) != pd.core.frame.DataFrame:
        continue
    elif 'Patient #' in this_sheet.columns:
        this_sheet = this_sheet[this_sheet['Patient #'].isin(valid_patient_ids)]
        master_sheet[sheet_name] = this_sheet


# %%

basic_characteristics = pd.DataFrame()

# %%
output_df = pd.DataFrame(columns = ['Characteristic', 'Value', 'Missing N'])
baseline = master_sheet['Baseline CRF']
patient_info = master_sheet['Patient Info']


# Continuous variables
smoking_status = master_sheet['Baseline CRF']['Smoking Status (Pack Years)']
other_significant_smokers = np.sum(smoking_status=='significant')
print('Note that other significant smoking is considered missing: there are %s' % str(other_significant_smokers) + ' other significant smokers.')

smoking_status[smoking_status=='significant'] = np.nan
smoking_status = smoking_status.astype(float)
age = master_sheet['Patient Info']['Age (years)']

continuous_vars = [age, baseline['BMI'], baseline['DLCO (%)'],baseline['FEV1 (%)'],baseline['FVC (%)'],baseline['FEV1/FVC (%)'], smoking_status]
continuous_vars_label = ['Age (years)', 'BMI (kg/m^2)', 'DLCO (%pred)', 'FEV1 (%pred)', 'FVC (%pred)', 'FEV1/FVC (%pred (!!))', 'Smoking status (pack years)']

for i, value in enumerate(continuous_vars):
    print(continuous_vars_label[i])
    output_df = pd.concat([output_df, pd.DataFrame({
        'Characteristic': continuous_vars_label[i],
        'Value': '%s (%s, %s)' % (str(np.round(np.nanquantile(value, 0.5), 1)), str(np.round(np.nanquantile(value, 0.25))), str(np.round(np.nanquantile(value, 0.75), 1))),
        'Missing N': '%s' % str(np.sum(pd.isna(value)))
    }, index=[0])], ignore_index=True)



# %%

# %%
# Dichotomous variables
# sex
n_female = np.sum(master_sheet['Baseline CRF']['Sex  '] == 'F')
total_sex= np.sum((master_sheet['Baseline CRF']['Sex  '] == 'F') | (master_sheet['Baseline CRF']['Sex  '] == 'M'))
missing_sex = np.sum(~((master_sheet['Baseline CRF']['Sex  '] == 'F') | (master_sheet['Baseline CRF']['Sex  '] == 'M')))

n_obstructive = np.sum(master_sheet['Baseline CRF']['Obstructive'])
n_restrictive = np.sum(master_sheet['Baseline CRF']['Restrictive'])
n_mixed = np.sum(master_sheet['Baseline CRF']['Mixed'])
nan_FVC = pd.isna(baseline['FVC (%)'])
nan_FEV1FVC = pd.isna(baseline['FEV1/FVC (%)'])
total_pft = np.sum( ~(nan_FEV1FVC | nan_FVC ))
missing_pft =  np.sum((nan_FEV1FVC | nan_FVC ))

# # %%
dichotomous_vars_n = [n_female, n_obstructive, n_restrictive, n_mixed]
dichotomous_vars_total = [total_sex, total_pft, total_pft, total_pft]
dichotomous_vars_missing = [missing_sex, missing_pft, missing_pft, missing_pft]
dichotomous_vars_label = ['Sex (female %)', 'Obstructive pattern PFT (%)', 'Restrictive pattern PFT (%)', 'Mixed pattern PFT(%)']

# analysis

for i, value in enumerate(dichotomous_vars_n):
    output_df = pd.concat([output_df, pd.DataFrame({
        'Characteristic': dichotomous_vars_label[i],
        'Value': '%s%% (%s/%s)' % (str(round(dichotomous_vars_n[i] / dichotomous_vars_total[i] * 100, 1)), str(dichotomous_vars_n[i]), str(dichotomous_vars_total[i])),
        'Missing N': '%s' % str(dichotomous_vars_missing[i])
    }, index=[0])], ignore_index=True)


# %%
surgery_type = master_sheet['OR CRF']['Lung Removal Classification']
surgery_type[pd.isna(surgery_type)] = 'Missing'
wedges = surgery_type[(surgery_type == 'W') | (surgery_type == 'N')]
lobes = surgery_type[surgery_type == 'L']
bilobes = surgery_type[surgery_type == 'B']
multilobes = surgery_type[surgery_type == 'P']
other = surgery_type[surgery_type == 'Missing']

output_df = pd.concat([output_df, pd.DataFrame({
    'Characteristic': 'Common surgeries (N)',
    'Value': '< 1 lobe removed (wedge/segment/biopsy): %s, ~1 lobe removed (single lobectomy +/- wedge resections): %s, Bilobectomy: %s, pneumonectomy: %s, Missing: %s' % \
        (str(len(wedges)), str(len(lobes)), str(len(bilobes)), str(len(multilobes)), str(len(other))),
    'Missing N': np.nan
}, index=[0])], ignore_index=True)

surgery_type_thoracoscopic = master_sheet['OR CRF']['Surgery type']
VATS = surgery_type_thoracoscopic[surgery_type_thoracoscopic=='VATS']
Open = surgery_type_thoracoscopic[surgery_type_thoracoscopic=='Open']
not_specified = surgery_type_thoracoscopic[surgery_type_thoracoscopic=='Not specified']
output_df = pd.concat([output_df, pd.DataFrame({
    'Characteristic': 'Thoracoscopy',
    'Value': 'VATS: %s, Open: %s, Missing: %s' % \
        ((str(len(VATS))), str(len(Open)), str(len(not_specified))),
    'Missing N': np.nan
}, index=[0])], ignore_index=True)


surgery_type_wedge = master_sheet['OR CRF']['Wedge subclassification']
Wedge = surgery_type_wedge[surgery_type_wedge=='Wedge']
Segment = surgery_type_wedge[surgery_type_wedge=='Segment']
no = surgery_type[surgery_type=='N']

output_df = pd.concat([output_df, pd.DataFrame({
    'Characteristic': 'Sublobar',
    'Value': 'Wedge: %s, Segment: %s, None: %s' % \
        ((str(len(Wedge))), str(len(Segment)), str(len(no))),
    'Missing N': np.nan
}, index=[0])], ignore_index=True)

output_df.to_csv('outputs/basic_characteristics_table.csv')




# %%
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


df['a0'] = totals_0
df['a1'] = totals_1
df['OR date'] = master_sheet['OR CRF']['OR Date    MM/DD/YYYY'].values

new_rows = df.loc[~pd.isna(df['a1'])]
new_rows['a0'] = new_rows['a1']

total_df = pd.concat([df, new_rows])
total_df = total_df.drop(columns=['a1'])
mins = total_df.groupby('a0').min()
maxs = total_df.groupby('a0').max()
merged = pd.merge(mins, maxs, left_index=True, right_index=True)
merged = merged.reset_index()
merged = merged.rename(columns={'a0':'Anesthesiologist', 'OR date_x':'Earliest OR date', 'OR date_y':'Latest OR date'})
merged.to_csv('outputs/anesthesia_names.csv', index=False)


