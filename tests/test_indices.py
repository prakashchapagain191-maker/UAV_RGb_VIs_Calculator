import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from indices import NAMES,calculate

def test_all_indices():
    R=np.array([[80,100]],dtype=np.float32);G=np.array([[130,120]],dtype=np.float32);B=np.array([[60,50]],dtype=np.float32)
    assert len(NAMES)==19
    for name in NAMES:
        out=calculate(name,R,G,B)
        assert out.shape==R.shape
        assert np.all(np.isfinite(out)),name

def test_table_formulas():
    R=np.array([80.]);G=np.array([130.]);B=np.array([60.]);r=80/270;g=130/270;b=60/270
    expected={'BGI':60/130,'BI':((80**2+60**2+130**2)/3)**2,'ExB':1.4*b-g,
    'ExG':2*g-r-b,'VARI':(130-80)/(130+80-60),'GCC':130/270,'GLI':(260-80-60)/(260+80+60),'GR':130/80,
    'HUE':np.arctan(2*(60-130-80)/(30.5*(130-80))),
    'MGRVI':(130**2-80**2)/(130**2+80**2),'MVARI':(130-60)/(130+80-60),
    'RCC':80/270,'RGBVI':(130**2-60*80)/(130**2+60*80),
    'PRI':80/130,'TGI':130-.39*80-.61*60,
    'VEG':130/(80**.667*60**.334),
    'vNDVI':.5268*(r**(-.1294)*g**.3389*b**(-.3118)),
    'WI':(130-60)/(80-130),'VIgreen':(130-80)/(130+80)}
    for k,v in expected.items():assert np.isclose(calculate(k,R,G,B)[0],v,rtol=1e-5),k

def test_undefined_values():
    assert np.isfinite(calculate('GR',np.array([2]),np.array([0]),np.array([1]))[0])
    assert np.isnan(calculate('WI',np.array([1]),np.array([1]),np.array([0]))[0])


def test_exg_and_vari_zero_denominators():
    import numpy as np
    from indices import calculate
    assert np.isnan(calculate("ExG",np.array([0]),np.array([0]),np.array([0]))[0])
    assert np.isnan(calculate("VARI",np.array([1]),np.array([0]),np.array([1]))[0])
