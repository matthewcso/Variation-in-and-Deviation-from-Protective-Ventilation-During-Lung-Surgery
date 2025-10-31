# %%
import pandas as pd
import numpy as np
from utils.patient import PreprocessPatient
from utils.import_crf import *
import os

valid_patient_idxs = []

# Only consider analyzing patients with valid PEEP, PIP, and TV data (at least one)
analyze_cols = ['PEEP-POS(cmH2O)',
                'TV-TIDAL(l)',
                'Ppeak-Ppeak(cmH2O)']

for patient_id in master_sheet['OR CRF']['Patient #'].to_numpy():
    print(patient_id)
    patient = PreprocessPatient(master_sheet, patient_id, OLV_main_path='...', OLV_reupload='...')
    preprocessed_numerics = patient.get_preprocessed_numerics(analyze_cols, min_duration = 600)
    numerics_and_pplat =  patient.get_numerics_and_pplat(analyze_cols, min_duration=600) 

    if (preprocessed_numerics is not None) and (numerics_and_pplat is not None) :
        valid_patient_idxs.append(patient.patient_id)

# %%
print(valid_patient_idxs)

# %%
