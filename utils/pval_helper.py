
def _pval(x):
    if x < 0.001:
        return '<0.001'
    elif x < 0.01:
        return str(round(x, 3))
    elif x <= 0.05:
        return str(round(x, 2))
    else:
        return 'ns'

def pval_helper(x):
    return list(map(_pval, x))

