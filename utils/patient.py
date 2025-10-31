
import numpy as np
from utils.load_file import load_csv_or_xlsx
import os
import warnings
from utils.subtract_times import subtract_times
from utils.preprocess import preprocess, preprocess_merge
import matplotlib as mpl
from copy import deepcopy

warnings.simplefilter(action='ignore', category=FutureWarning)

import pandas as pd

class Patient(object):
    def __init__(self, master_sheet:list, patient_id:int, OLV_main_path:str='...', OLV_reupload:str='...', verbose=False):
        """
        Instantiates the Patient object, which is only useful to load raw files from the dataset.

        Args:
            master_sheet: list of pd.DataFrame, created by importing the master sheet excel fil.
            patient_id: int, the patient number
            OLV_main_path: Path to the main OLV data files
            OLV_reupload: A path to the reuploaded OLV data can be given. If it is, it will try to replace any 0-byte files in the original OLV data with the reuploaded data.
        """
        
        self.patient_id = patient_id
        self.master_sheet = master_sheet
        self.OLV_path = OLV_main_path
        self.OLV_reupload = OLV_reupload
        self.verbose = verbose

        self.subfolder = os.path.join(self.OLV_path, 'OLV2 ' + str(self.patient_id).zfill(3))
        
        self.numerics = None
        self.waves = None

        
        if not os.path.exists(self.subfolder):
            if self.verbose:
                print('Ventilator data not found: ' + str(patient_id))
            self.ventilator_data_exists = False
            self.numerics = []
            self.waves = []
        else:
            self.ventilator_data_exists = True

    def get_sheet_attribute(self, sheet_name:str, attribute:str):
        if sheet_name == 'Legend':
            raise Exception("The Legend doesn't contain patient information")
        
        relevant_sheet = self.master_sheet[sheet_name]
        relevant_patient = relevant_sheet[relevant_sheet['Patient #'] == self.patient_id]
        relevant_attribute = relevant_patient[attribute].iloc[0]

        return relevant_attribute
    
    def get_numerics(self):
        if self.numerics is not None:
            return self.numerics
        else:
            if self.verbose:
                print('Loading numerics for patient ' + str(self.patient_id))
            self._load_raw_numerics()
            return self.numerics
    
    def get_waves(self):
        if self.waves is not None:
            return self.waves
        else:
            if self.verbose:
                print('Loading waves for patient ' + str(self.patient_id))
            self._load_raw_waves()
            return self.waves

    def check_valid_waves(self):
        if not self.ventilator_data_exists:
            print('Ventilator data does not exist for patient '+ str(self.patient_id))
            return False

        subfolder_contained_files = os.listdir(self.subfolder)
        possible_waves = list(filter(lambda file: file.find('waves') != -1, [os.path.join(self.subfolder, file) for file in subfolder_contained_files]))
        possible_waves_nofolder = list(filter(lambda file: file.find('waves') != -1,  subfolder_contained_files))

        for i, file in enumerate(possible_waves):
            size_orig = os.path.getsize(file)
            if size_orig == 0:
                if self.OLV_reupload == 'No':
                    print('Warning: Waves file corrupted in patient '+ str(self.patient_id))
                    return False
                else:
                    equivalent_file = os.path.join(self.OLV_reupload, str(self.patient_id).zfill(3), possible_waves_nofolder[i])
                    if not os.path.exists(equivalent_file):
                        print('Original waves file corrupted and equivalent file missing: '+ equivalent_file)
                        return False
                    if os.path.getsize(equivalent_file) == 0:
                        print('Original waves file corrupted and equivalent file corrupted: '+ equivalent_file)
                        return False
                
        return True

    def _load_raw_numerics(self):
        subfolder_contained_files = os.listdir(self.subfolder)
        possible_numeric = list(filter(lambda file: file.find('numerics') != -1, [os.path.join(self.subfolder, file) for file in subfolder_contained_files]))
        sheets = [load_csv_or_xlsx(file) for file in possible_numeric]

        self.numerics = sheets
        

    def _load_raw_waves(self):
        subfolder_contained_files = os.listdir(self.subfolder)
        possible_waves = list(filter(lambda file: file.find('waves') != -1, [os.path.join(self.subfolder, file) for file in subfolder_contained_files]))
        possible_waves_nofolder = list(filter(lambda file: file.find('waves') != -1,  subfolder_contained_files))

        sheets = []
        for i, file in enumerate(possible_waves):
            try:
                if os.path.getsize(file) == 0:
                    raise IOError
                sheet = load_csv_or_xlsx(file) 
                sheets.append(sheet)
            except (pd.errors.EmptyDataError, IOError): 
                equivalent_file = os.path.join(self.OLV_reupload, str(self.patient_id).zfill(3), possible_waves_nofolder[i])
                try:
                    sheet = load_csv_or_xlsx(equivalent_file)
                except Exception:
                    print('Original waves file corrupted and equivalent file missing or corrupted: '+ equivalent_file)
                    sheet = None
                if not sheet is None:
                    sheets.append(sheet)

        self.waves = sheets


class PreprocessPatient(Patient):
    def __init__(self, master_sheet:list, patient_id:int, OLV_main_path:str='data', 
        OLV_reupload:str='OLV Data Reupload', pplat_loc:str='preprocessed_waves', 
        verbose=False):
        """
        Instantiates the PreprocessPatient object, which is a wrapper for preprocessing files for data analysis.

        Args:
            master_sheet: list of pd.DataFrame, created by importing the master sheet excel fil.
            patient_id: int, the patient number
            OLV_main_path: Path to the main OLV data files
            OLV_reupload: A path to the reuploaded OLV data can be given. If it is, it will try to replace any 0-byte files in the original OLV data with the reuploaded data.
        """
        super().__init__(master_sheet, patient_id, OLV_main_path, OLV_reupload, verbose)
        self.pplat_loc = pplat_loc
        self.pplat = None
        self.clip = None

    def _load_pplat(self):
        t = '1s'
        loc = '%s/%s_%s.csv' % (self.pplat_loc, t, str(self.patient_id))
        if os.path.exists(loc):
            self.pplat = pd.read_csv(loc)
            self.pplat.index = pd.to_datetime(self.pplat['Unnamed: 0'])
            self.pplat = self.pplat.drop(columns=['Unnamed: 0'])
        else:
            return None

    def get_pplat(self):
        if self.pplat is not None:
            return self.pplat
        else:
            self._load_pplat()
            return self.pplat



    def get_preprocessed_numerics(self, analyze_cols, min_duration = 600, verbose=True):
        """
        Get preprocessed numerics data for the patient.

        Args:
            analyze_cols: list of str, the columns to analyze
            min_duration: int, the minimum duration of the data to return. If the data is shorter than this, None is returned.
        
        Returns:
            pd.DataFrame, the preprocessed data or NoneType (data too short, or no data in the specified analyze_cols during this timeframe)
        """
        if self.check_valid_times() != 'OK':
            return None

        numerics = self.get_numerics()
        subject_data = preprocess_merge(numerics, keep_cols=analyze_cols,resample_rate='1000ms', limit=60,apply_interp=True, max_sample_period='2000ms')

        if subject_data is None:
            if verbose:
                print('subject data is none')
            return None
        else:
            start_time = self.get_sheet_attribute('OR CRF', 'OLV Start Time')
            end_time = self.get_sheet_attribute('OR CRF', 'OLV End Time')
            subject_data = subject_data.between_time(start_time, end_time)
            if np.all(pd.isna(subject_data)):
                if verbose:
                    print('all nan')
                return None
            
            if len(subject_data) >= min_duration:
                return subject_data
            else:
                if verbose:
                    print('too short')
                return None

    def get_numerics_and_pplat(self, analyze_cols, min_duration = 600):
        numerics = self.get_preprocessed_numerics(analyze_cols, min_duration)
        pplat = deepcopy(self.get_pplat())


        if (pplat is not None) and (numerics is not None):
            total_sheet = pd.merge(numerics, pplat, how='outer', left_index=True, right_index=True)
            total_sheet['pdriving'] = total_sheet['pplat'] - total_sheet['PEEP-POS(cmH2O)']
            return total_sheet
        else:
            return None

    def check_valid_times(self):
        valid='OK'

        start_time = self.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = self.get_sheet_attribute('OR CRF', 'OLV End Time')
        
        if type(start_time) == str:
            start_time = np.nan
        if type(end_time) == str:
            end_time = np.nan

        if  (pd.isna(start_time) or pd.isna(end_time)):
            valid = 'Relabel: These patients are missing an OLV start/end time'
        elif start_time >= end_time:
            valid = 'Relabel: These patients have an OLV start time before end time, which doesnt make sense'
        
        return valid

    def get_olv_duration(self):
        start_time = self.get_sheet_attribute('OR CRF', 'OLV Start Time')
        end_time = self.get_sheet_attribute('OR CRF', 'OLV End Time')
        return (subtract_times(start_time, end_time).seconds/3600)