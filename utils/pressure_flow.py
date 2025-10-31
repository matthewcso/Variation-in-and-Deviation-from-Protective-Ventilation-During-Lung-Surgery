import pandas as pd
import numpy as np
from scipy.signal import savgol_filter
from scipy.signal import find_peaks
from utils.compute_pcv_or_vcv import *


def compute_breath_start_idx(pressure:np.ndarray, flow:np.ndarray, period, insp_pressure_quantile = 0.75, insp_flow_quantile=0.97, inspiratory_cooldown=2):
    """
    Compute the indices where each inspiratory phase starts. Assumes that pressure and flow are non NaN, and that there are no breaks in the data.

    Args:
        pressure: pressure tracing in cmH2O
        flow: flow tracing in l/sec
        period: period between pressure/flow tracings in sec
        insp_pressure_quantile: cutoff to trigger a detected inspiration when considering the first derivative of pressure
        insp_flow_quantile: cutoff to trigger a detected inspiration when considering the first derivative of flow
        inspiratory_cooldown: if an inspiration is detected, a new inspiration can't be detected for `cooldown` seconds. 
    
    Returns:
        Indices of each inspiratory start
    """
    assert not np.any(np.isnan(pressure))
    assert not np.any(np.isnan(flow))
    diff_pressure = savgol_filter(pressure, window_length = 7, polyorder = 2, deriv=1)
    diff_flow = savgol_filter(flow, window_length = 7, polyorder = 2, deriv=1)
    
    insp_pressure_comparator = np.quantile(diff_pressure, insp_pressure_quantile)
    insp_flow_comparator = np.quantile(diff_flow, insp_flow_quantile)
    inspiration = False
    breath_start_idx = []
    
    smoothed_awp = savgol_filter(pressure, 51, polyorder=2, deriv=0) 

    n_cooldown_ticks = int(np.ceil(inspiratory_cooldown / period))

    pressure_peaks = find_peaks(smoothed_awp, distance=n_cooldown_ticks, prominence=(1, None))[0]

    next_pressure_peak_idx = 0

    for i, _ in enumerate(pressure):
        # if in the expiratory phase, a new inspiration can be triggered
        if not inspiration:
            # if there is a large increase in flow with corresponding increase in pressure, there could be a new inspiration
            if diff_flow[i] > insp_flow_comparator and diff_pressure[i] > insp_pressure_comparator:
                # new inspiration detected
                breath_start_idx.append(i)

                # update next pressure peak idx
                # choose the smallest pressure idx such that i < idx
                while pressure_peaks[next_pressure_peak_idx] <= i:
                    # if there is no next pressure peak, there is no way to get out of the inspiratory phase.
                    if next_pressure_peak_idx >= (len(pressure_peaks)-1):
                        break
                    next_pressure_peak_idx += 1

                inspiration = True
                        
        # if in the inspiratory phase, detect being after the pressure peak as being in "expiratory" phase
        # this isn't quite true, but good enough
        else:
            if i > pressure_peaks[next_pressure_peak_idx]:
                inspiration = False

    breath_start_idx = np.asarray(breath_start_idx)
    return breath_start_idx


def compute_plateau_pressure(pressure:np.ndarray, flow:np.ndarray, period:float, 
    min_breath_length = 2, max_breath_length=10, max_plateau_prop = 0.9, min_plateau_prop = 0.25):
    """
    Compute the plateau pressure, PIP, PEEP, and Tv based on pressure waveform. Assumes that pressure and flow are non NaN, and that there are no breaks in the data.

    Args:
        pressure: pressure tracing in cmH2O
        flow: flow tracing in l/sec
        period: period between pressure/flow tracings in sec
        min_breath_length: minimum length of a breath in seconds
        max_breath_length: maximum length of a breath in seconds
    Returns:
        plateau pressure
        breath start indices
    """
    pplats = np.nan * np.ones_like(pressure)

    breath_start_idx = compute_breath_start_idx(pressure, flow, period)

    smoothed_pressure = savgol_filter(pressure, window_length = 7, polyorder = 3, deriv=0)
    smoothed_flow = savgol_filter(flow, window_length = 7, polyorder = 2, deriv=0)
    deriv_pressure = savgol_filter(pressure, window_length = 7, polyorder = 3, deriv=1)
    concavity_pressure = savgol_filter(pressure, window_length = 7, polyorder = 3, deriv=2)
    deriv_pressure = savgol_filter(pressure, window_length = 7, polyorder = 3, deriv=1)
    for i in range(len(breath_start_idx)-1):
        i0 = breath_start_idx[i]
        i1 = breath_start_idx[i+1]

        # if breath is too short or too long, compute_breath_start_idx probably detected something weird. skip it.
        if (i1 - i0) < ((1/period) * min_breath_length):
            continue
        elif (i1 - i0) > ((1/period) * max_breath_length):
            continue
        
        # create some utility variables for the next portion
        this_pressure = smoothed_pressure[i0:i1]
        this_deriv_pressure = deriv_pressure[i0:i1]
        this_adj_flow = smoothed_flow[i0:i1]
        this_adj_flow = this_adj_flow - this_adj_flow[0] 


        max_pressure_idx = np.argmax(this_pressure) 
        end_pressure_drop_idx = np.argmin(this_adj_flow[max_pressure_idx:]) + max_pressure_idx 

        # # select the first zero crossing of flow between max pressure and end pressure drop (plateau pressure based on flow)
        diffs = np.diff(np.sign(this_adj_flow), prepend=np.nan)[max_pressure_idx:end_pressure_drop_idx]

        pplat_idx_flow = 0
        for i, _ in enumerate(diffs):
            if diffs[i] != 0:
                pplat_idx_flow = max_pressure_idx + i
                break 
        
        # # select the nearest-zero first derivative nearby the flow-based pplat, to fine-tune the corner detection
        # min_search_idx = min(0, pplat_idx_flow - 10)
        # max_search_idx = max(len(this_deriv_pressure), pplat_idx_flow + 10)
        # if min_search_idx < max_search_idx:
        #     pplat_idx_pressure = np.argmin(np.abs(this_deriv_pressure[min_search_idx:max_search_idx])) + min_search_idx
        # else:
        #     pplat_idx_pressure = pplat_idx_flow

        # if the pplat is too high or too low, the algorithm probably didn't detect the correct pplat
        probable_peep = (this_pressure[0] + this_pressure[-1])/2
        probable_pip = this_pressure[max_pressure_idx]
        this_breath_pplat = this_pressure[pplat_idx_flow]

        if this_breath_pplat > (probable_peep + (probable_pip-probable_peep) * max_plateau_prop):
            continue
        elif this_breath_pplat < (probable_peep + (probable_pip-probable_peep) * min_plateau_prop):
            continue
        
        # choose the pressure-based pplat because it more cleanly detects the corner
        pplats[i0:i1] = this_breath_pplat

    return pplats 

