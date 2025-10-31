from datetime import datetime, date

def subtract_times(t1, t2):
    arbitrary_date = datetime(2022, 4, 23)
    return datetime.combine(arbitrary_date, t2) - datetime.combine(arbitrary_date, t1) 
