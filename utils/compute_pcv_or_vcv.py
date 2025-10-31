
import numpy as np
from utils.pressure_flow import compute_breath_start_idx


def compute_pcv_or_vcv(pressure:np.ndarray, flow:np.ndarray, period:float):
    """
    For each breath, computes if it was most likely PCV or VCV. ONLY VALID FOR RESPIRATOR-DETECTED BREATHS
    
    Args:
        pressure: pressure in cmH2O
        flow: flow in L/s
        period: period between pressure/flow samples
    
    Returns:
        array of same length of pressure, classification of each point of being PCV (True) or VCV (False)
    """
    breath_idx = compute_breath_start_idx(pressure, flow, period=period, insp_flow_quantile=0.97)
    splitted_pressure = []
    splitted_flow = []

    for i, _ in enumerate(breath_idx[:-1]):
        splitted_pressure.append(pressure[breath_idx[i]:breath_idx[i+1]])
        splitted_flow.append(flow[breath_idx[i]:breath_idx[i+1]])

    # 1. the PCV and VCV are distinguishable by the inspiratory phase.

    is_pcv = []
    
    for idx, _ in enumerate(splitted_pressure):

        volume = integration_function(splitted_flow[idx]-np.mean(splitted_flow[idx]), dx=period)
        inspiratory_phase_end = np.argmax(volume)

        # 2. pressure and flow are scaled differently. We care only about the shape, scale between 0 and 1.
        insp_pressure = splitted_pressure[idx][:inspiratory_phase_end] 
        insp_flow = splitted_flow[idx][:inspiratory_phase_end] - np.mean(splitted_flow[idx])


        # if there's no detectable inspiratory phase, then we cannot give an answer
        if len(insp_pressure) == 0:
            is_pcv.append(np.nan)
            #print('IDK')
        else:
            insp_pressure = (insp_pressure - np.min(insp_pressure))/(np.max(insp_pressure) - np.min(insp_pressure))
            insp_flow = (insp_flow - np.min(insp_flow))/(np.max(insp_flow) - np.min(insp_flow))

            # In PCV, the pressure is held at the max pressure and vice versa in VCV.
            # We can determine the peak pressure by looking at the quantiles... but we want to
            # avoid possible outliers.
            peak_flow = np.quantile(insp_flow, 0.9)
            peak_pressure = np.quantile(insp_pressure, 0.9)

            # In PCV, the pressure is held constant at end-inspiration
            # therefore, the flow should vary from the peak flow more than
            # the pressure should vary from the peak pressure.
            error_flow = np.abs(insp_flow - peak_flow)
            error_pressure = np.abs(insp_pressure - peak_pressure)

            # one more caveat - at start of inspiration, there is not time for the peak to be reached
            # so, let's simply drop the worst errors
            adjusted_error_flow = np.mean(error_flow[error_flow < np.quantile(error_flow, 0.5)])
            adjusted_error_pressure = np.mean(error_pressure[error_pressure < np.quantile(error_pressure, 0.5)])

            if adjusted_error_flow > adjusted_error_pressure:
                is_pcv.append(True)

            else:
                is_pcv.append(False)


    placeholder = np.zeros_like(pressure) * np.nan

    for i, _ in enumerate(breath_idx[:-1]):
        placeholder[breath_idx[i]:breath_idx[i+1]] = is_pcv[i]
    
    return placeholder


def integration_function(x:np.ndarray, dx:float):
    """
    Compute the area under the curve x.
    Args:
        x: for this project, this will be the flow curve in L/sec
        dx: 1/sampling rate of x (in sec)
    
    Returns:
        the area under the curve x. For this project, this will be volume in L
    """
    integrated = [0]
    current_val = 0
    for i, _ in enumerate(x[:-1]):
        current_val += (x[i] + x[i+1])/2 
        integrated.append(current_val)
    integrated = np.asarray(integrated, dtype=np.float32)
    integrated *= dx
    return integrated

