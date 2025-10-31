# %%
import argparse
from utils.patient import PreprocessPatient, Patient
from utils.import_crf import *

import os
from utils.preprocess import preprocess_merge
import matplotlib.pyplot as plt


parser = argparse.ArgumentParser()
parser.add_argument(dest='argument1', help='Patient number in master sheet', type=int)

args = parser.parse_args()
idx = args.argument1

ids = master_sheet['OR CRF']['Patient #'].to_numpy()
patient = Patient(master_sheet, idx, OLV_main_path='data', OLV_reupload='OLV Waves Reupload')


df = preprocess_merge(patient.get_waves(),  keep_cols=['AWP-AWAY(cmH2O)', 'AWF-AWAY(l/min)'], resample_rate='20ms', limit=10, min_sample_period='50ms')
if df is None:
    print('No waves data found for patient %s' % str(idx))
else:
    fig, ax = plt.subplots(nrows=2)

    ax[0].plot(df.index, df['AWP-AWAY(cmH2O)'], alpha=0.5)
    ax[1].plot(df.index, df['AWF-AWAY(l/min)'], alpha=0.5)
    plt.show()
