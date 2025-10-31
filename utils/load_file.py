import pandas as pd
import numpy as np
import os
from io import StringIO
import datetime

def load_csv_or_xlsx(path:str):
    """
    Load any sheet within the dataset, even ones that are weird.
    Also does some minimal replacements and drops all NaN columns,
    and replaces the index with a readable timestamp

    Args:
        path: path to file 
    Returns:
        pd.DataFrame
    """

    malformed_sheet = False
    file_name, file_ext = os.path.splitext(path)

    if file_ext == '.csv':
        try:
            sheet = pd.read_csv(path, engine='python')
            if len(list(sheet.columns)) <= 1:
                malformed_sheet = True
        except Exception:
            malformed_sheet = True

        if malformed_sheet:
            with open(path, 'r') as r:
                csv_string = r.read()
            csv_string = csv_string.replace(',', '.')
            sheet = pd.read_csv(StringIO(csv_string), sep=';')
        
    elif (file_ext == '.xlsx') or (file_ext == '.xls'):
        sheet = pd.read_excel(path)

    #assert len(list(sheet.columns)) > 1

    sheet = sheet.replace(to_replace='?', value=np.nan)
    sheet = sheet.dropna(axis=1, how='all')


    return sheet