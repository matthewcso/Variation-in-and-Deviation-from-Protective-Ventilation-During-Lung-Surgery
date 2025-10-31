import pandas as pd
import numpy as np
from utils.compute_pcv_or_vcv import *
from utils.pressure_flow import *

def discontinuous_pplat_and_pcv(pressure:np.ndarray, flow:np.ndarray, period:float, index:pd.DatetimeIndex, min_continuous:int=10000):
    """
    Extends compute_plateau_pressure to handle signals that aren't contiguous (i.e. contains NaN or time skips).

    """
    breakpoint_idxs = find_contiguous_subsections(pressure, flow, index, period)
    breakpoint_idxs = [idx for idx in breakpoint_idxs if idx[1] - idx[0] > min_continuous]

    all_pplat = np.nan * np.ones_like(pressure)
    all_is_pcv = np.nan * np.ones_like(pressure)

    for idxs in breakpoint_idxs:
        pplat = compute_plateau_pressure(pressure[idxs[0]:idxs[1]], flow[idxs[0]:idxs[1]], period)
        is_pcv = compute_pcv_or_vcv(pressure[idxs[0]:idxs[1]], flow[idxs[0]:idxs[1]], period)
        pplat[is_pcv == 1] = np.nan
        
        all_is_pcv[idxs[0]:idxs[1]] = is_pcv
        all_pplat[idxs[0]:idxs[1]] = pplat

    results = pd.DataFrame()
    results['pplat'] = all_pplat
    results['is_pcv'] = all_is_pcv
    results.index = index


    
    return results

def find_contiguous_subsections(pressure:np.ndarray, flow:np.ndarray, index:pd.DatetimeIndex, period:float):
    breakpoint_idxs = []
    currently_valid = False

    # find contiguous subsections of breakpoint_idxs for which the signal is considered valid (non-NaN and constant period)
    for i in range(len(pressure)):
        invalid_timestep = np.isnan(pressure[i]) or np.isnan(flow[i])
        if not currently_valid: 
            if not invalid_timestep:
                breakpoint_idxs.append([i])
                currently_valid = True
        else:
            if invalid_timestep:
                breakpoint_idxs[-1].append(i-1)
                currently_valid = False
            
            elif i > 0 and index[i] - index[i-1] > pd.Timedelta(seconds=period):
                breakpoint_idxs[-1].append(i-1)
                currently_valid = False

    if len(breakpoint_idxs[-1]) == 1:
        breakpoint_idxs[-1].append(len(pressure)-1)
    
    return breakpoint_idxs