
import pandas as pd
import numpy as np
from copy import deepcopy
from pandas.tseries.frequencies import to_offset


def preprocess(df:pd.DataFrame, keep_cols:list, resample_rate:str, limit:int=10, 
    apply_interp = True, drop_zero = True, max_sample_period:str= '99999ms'):
    """
    Preprocess sheet by removing unused columns, filling missing columns with NaN,
    and resampling data to desired rate.

    Note that if keep_cols is not None, then if they are missing, it will result in all NaNs in that column.

    Args:
        s: DataFrame to be processed
        keep_cols: a list of columns to keep, or None
        resample_rate: the rate to resample the dataframe to (i.e. "20ms", "1000ms")
        limit: maximum number of consecutive NaNs to fill
        apply_interp: whether to attempt interpolation (turn off if just checking columns)
    Returns:
        preprocessed sheet
    """
    sheet = deepcopy(df)

    if 'Milliseconds since 01.01.1970' in sheet.columns:
        sheet.index = pd.DatetimeIndex(pd.to_datetime(sheet['Milliseconds since 01.01.1970'], unit='ms', utc=True)).tz_convert('America/Winnipeg')
        sheet.index.name = None
    elif ('Date' in sheet.columns) and ('Time' in sheet.columns):
        date = pd.to_datetime(sheet['Date'].astype('str') + ' ' + sheet['Time'].astype('str'), format='mixed', dayfirst=True)
        sheet.index = pd.DatetimeIndex(date)
        sheet.index.name = None

    if keep_cols is not None:
        # re-add missing columns
        for column in keep_cols:
            if column not in sheet.columns:
                sheet[column] = np.nan

    # reject waves files that have an invalid sampling rate
    rate = sheet.index.to_series().diff().median()
    if rate > pd.Timedelta(max_sample_period):
        print('Sheet has a sampling period > ' + max_sample_period)
        return None

    # do trivial unit conversions
    if 'PEEP-POS(mBar)' in sheet.columns:
        sheet['PEEP-POS(cmH2O)'] = sheet['PEEP-POS(mBar)'].astype(np.float32) * 1.0197162129779
        sheet = sheet.drop(columns=['PEEP-POS(mBar)'])
    if 'TV-TIDAL(ml)' in sheet.columns:
        sheet['TV-TIDAL(l)'] = sheet['TV-TIDAL(ml)'].astype(np.float32) / 1000
        sheet = sheet.drop(columns=['TV-TIDAL(ml)'])
    if 'PIP-MAX(mBar)' in sheet:
        sheet['Ppeak-Ppeak(cmH2O)'] = sheet['PIP-MAX(mBar)'].astype(np.float32) * 1.0197162129779
        sheet = sheet.drop(columns=['PIP-MAX(mBar)'])

    trivial_renamings = {'HR ': 'HR-HR(bpm)',
                        'SpO? ': 'SpO2-O2(%)',
                        'CO? - ET ': 'CO2-ET(mmHg)',
                        'PEEP ': 'PEEP-POS(cmH2O)',
                        'TV ': 'TV-TIDAL(l)',
                        'O? - INSP ': 'O2-INSP(%)',
                        'Ppeak ': 'Ppeak-Ppeak(cmH2O)',
                        'awRR ':'awRR-awRR(rpm)',
                        'RRaw-RRaw(rpm)':'awRR-awRR(rpm)',
                        'AWP-AWAY(mBar)': 'AWP-AWAY(cmH2O)'
                        }
                        
    for name in trivial_renamings.keys():
        if name in sheet.columns:
            sheet[trivial_renamings[name]] = sheet[name]
            sheet = sheet.drop(columns=[name])
    
    # agglomerate all blood pressures into the same variable
    # where multiple exist, arterial lines take priority over noninvasive
    # special case 0 --> nan conversion for all of these first
    sheet['Systolic BP(mmHg)'] = np.nan * np.zeros(shape=(len(sheet),))
    for variable in ['ABP-SYS(mmHg)', 'ART-SYS(mmHg)', 'ABP - SYS ', 'NBP-SYS(mmHg)']:
        if variable in sheet.columns:
            sheet[variable] = sheet[variable].astype('float32').replace(0, np.nan)
            sheet.loc[pd.isna(sheet['Systolic BP(mmHg)']), 'Systolic BP(mmHg)'] = sheet.loc[pd.isna(sheet['Systolic BP(mmHg)']), variable].astype('float32')
            sheet= sheet.drop(columns=variable)

    sheet['Diastolic BP(mmHg)'] = np.nan * np.zeros(shape=(len(sheet),))
    for variable in ['ABP-DIA(mmHg)', 'ART-DIA(mmHg)', 'ABP - DIA ', 'NBP-DIA(mmHg)']:
        if variable in sheet.columns:
            sheet[variable] = sheet[variable].astype('float32').replace(0, np.nan)
            sheet.loc[pd.isna(sheet['Diastolic BP(mmHg)']), 'Diastolic BP(mmHg)'] = sheet.loc[pd.isna(sheet['Diastolic BP(mmHg)']), variable].astype('float32')
            sheet= sheet.drop(columns=variable)

    # for mean BPs, there is a formula that can compute it
    # so if systolic and diastolic BP exist, impute this in order
    sheet['Computed Mean BP(mmHg)'] = 2/3 * sheet['Diastolic BP(mmHg)'] + 1/3 * sheet['Systolic BP(mmHg)']
    sheet['Mean BP(mmHg)'] = np.nan * np.zeros(shape=(len(sheet),))
    for variable in ['ABP-MEAN(mmHg)', 'ART-MEAN(mmHg)', 'NBP-MEAN(mmHg)', 'ABP - MEAN ', 'Computed Mean BP(mmHg)']:
        if variable in sheet.columns:
            sheet[variable] = sheet[variable].astype('float32').replace(0, np.nan)
            sheet.loc[pd.isna(sheet['Mean BP(mmHg)']), 'Mean BP(mmHg)'] = sheet.loc[pd.isna(sheet['Mean BP(mmHg)']), variable].astype('float32')
            sheet= sheet.drop(columns=variable)

    # Agglomerate HR and Pulse rate
    sheet['Heart Rate(bpm)'] = np.nan * np.zeros(shape=(len(sheet),))
    for variable in ['HR-HR(bpm)', 'Pulse-Pulse(bpm)','Pulse-Pulse(bpm).1', 'Pulse-Pulse(bpm).2']:
        if variable in sheet.columns:
            sheet[variable] = sheet[variable].astype('float32').replace(0, np.nan)
            sheet.loc[pd.isna(sheet['Heart Rate(bpm)']), 'Heart Rate(bpm)'] = sheet.loc[pd.isna(sheet['Heart Rate(bpm)']), variable].astype('float32')
            sheet= sheet.drop(columns=variable)
            
    # special-case: a TV/PBW of 6000 is not intended
    # it is probably actually a case of wrong units (mL instead of L)
    if 'TV-TIDAL(l)' in sheet.columns:
        if np.nanmedian(sheet['TV-TIDAL(l)'].astype('float32')) > 10:
            sheet['TV-TIDAL(l)'] = np.nan

    sheet = sheet.dropna(axis=0, how='all')
    if keep_cols is not None:
        sheet = sheet[keep_cols]


    if apply_interp:
        sheet = sheet.apply(pd.to_numeric)

        if drop_zero:
            sheet = sheet.replace(0, np.nan)
        sheet = sheet.resample(resample_rate).mean()

        
        try:
            sheet = sheet.interpolate(method='slinear', limit=limit) 
        except ValueError:
            print('Sheet failed for interpolate due to pandas bug, appears to be this one https://github.com/pandas-dev/pandas/issues/46230')
            pass
        
    return sheet



def preprocess_merge(numerics, keep_cols:list, resample_rate:str, limit:int=10, 
    apply_interp = True, drop_zero = True, max_sample_period:str = '99999ms'):
    """
    Preprocess multiple files returned by patient.get_numerics() or patient.get_waves() into a single sheet
    For backwards compatibility, returns a list containing only one element. Tested on numerics files.
    Args:
        numerics: list of numerics or waves files from the same surgery
        keep_cols: a list of columns to keep, or None
        resample_rate: the rate to resample the dataframe to (i.e. "20ms", "1000ms")
        limit: maximum number of consecutive NaNs to fill
        apply_interp: whether to attempt interpolation (turn off if just checking columns). 
    Returns:
        preprocessed sheet (pd.DataFrame) or NoneType (invalid or no data)
    """


    preprocessed_numerics = [preprocess(x, keep_cols, resample_rate, limit, apply_interp, drop_zero, max_sample_period) for x in numerics]
    preprocessed_numerics = list(filter(lambda x: x is not None, preprocessed_numerics))
    if len(preprocessed_numerics) == 0:
        return None
    start_times = [numeric.index[0] for numeric in preprocessed_numerics]
    proper_order = np.argsort(start_times)
    concatenated = pd.concat([preprocessed_numerics[x] for x in proper_order], axis=0).resample(resample_rate).mean()
    
    return concatenated