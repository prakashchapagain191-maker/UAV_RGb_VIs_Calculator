"""RGB vegetation indices 19-index table
"""
import numpy as np

INDEX_INFO = {
 'BGI': ('Blue Green Pigment Index (Simple Blue-Green Ratio)', 'B/G', 'Zarco-Tejada et al. (2005)'),
 'BI': ('Brightness Index', '((R²+B²+G²)/3)²', 'Richardson & Wiegand (1977)'),
 'ExG': ('Excess Green Index', '2g-r-b', 'Woebbecke et al. (1995)'),
 'VARI': ('Visible Atmospherically Resistant Index', '(G-R)/(G+R-B)', 'Gitelson et al. (2002)'),
 'ExB': ('Excess Blue', '1.4b - g', 'Mao et al. (2003)'),
 'GCC': ('Green Percentage Index / Green Chromatic Coordinate', 'G/(R+G+B)', 'Richardson et al. (2007)'),
 'GLI': ('Green Leaf Index', '(2G-R-B)/(2G+R+B)', 'Louhaichi et al. (2001)'),
 'GR': ('Simple Green-to-Red Ratio', 'G/R', 'Gamon & Surfus (1999)'),
 'HUE': ('Overall Hue Index', 'atan(2(B-G-R)/(30.5(G-R)))', 'Escadafal et al. (1994)'),
 'MGRVI': ('Modified Green Red Vegetation Index', '(G²-R²)/(G²+R²)', 'Bendig et al. (2015)'),
 'MVARI': ('Modified Visible Atmospherically Resistant Vegetation Index', '(G-B)/(G+R-B)', 'Yang et al. (2008)'),
 'RCC': ('Red Chromatic Coordinate Index', 'R/(R+G+B)', 'De Swaef et al. (2021)'),
 'RGBVI': ('Red Green Blue Vegetation Index', '(G²-BR)/(G²+BR)', 'Bendig et al. (2015)'),
 'PRI': ('Photochemical Reflectance Index (RGB proxy as defined in supplied table)', 'R/G', 'Gamon et al. (1997), attribution as supplied'),
 'TGI': ('Triangular Greenness Index (supplied simplified equation)', 'G-0.39R-0.61B', 'Hunt et al. (2013)'),
 'VEG': ('Vegetative Index', 'G/(R^0.667 B^0.334)', 'Hague et al. (2006)'),
 'vNDVI': ('Visible NDVI', '0.5268(r^-0.1294 g^0.3389 b^-0.3118)', 'Costa et al. (2020)'),
 'WI': ('Woebbecke Index', '(G-B)/(R-G)', 'Woebbecke et al. (1995)'),
 'VIgreen': ('Visible Green Normalized Difference Index', '(G-R)/(G+R)', 'IndexDatabase, index 390'),
}
NAMES=list(INDEX_INFO)
FORMULAS={k:v[1] for k,v in INDEX_INFO.items()}

def divide(a,b):
    with np.errstate(divide='ignore',invalid='ignore',over='ignore'):
        return np.where(np.abs(b)>1e-10,np.asarray(a,dtype=np.float64)/b,np.nan)

def calculate(name,R,G,B):
    if name not in INDEX_INFO:raise ValueError('Unknown vegetation index: '+str(name))
    R,G,B=[np.asarray(a,dtype=np.float64) for a in (R,G,B)]
    total=R+G+B
    r,g,b=divide(R,total),divide(G,total),divide(B,total)
    with np.errstate(invalid='ignore',divide='ignore',over='ignore'):
        if name=='BGI':v=divide(B,G)
        elif name=='BI':v=((R**2+B**2+G**2)/3)**2
        elif name=='ExB':v=1.4*b-g
        elif name=='ExG':v=2*g-r-b
        elif name=='VARI':v=divide(G-R,G+R-B)
        elif name=='GCC':v=divide(G,total)
        elif name=='GLI':v=divide(2*G-R-B,2*G+R+B)
        elif name=='GR':v=divide(G,R)
        elif name=='HUE':v=np.arctan(divide(2*(B-G-R),30.5*(G-R)))
        elif name=='MGRVI':v=divide(G**2-R**2,G**2+R**2)
        elif name=='MVARI':v=divide(G-B,G+R-B)
        elif name=='RCC':v=divide(R,total)
        elif name=='RGBVI':v=divide(G**2-B*R,G**2+B*R)
        elif name=='PRI':v=divide(R,G)
        elif name=='TGI':v=G-0.39*R-0.61*B
        elif name=='VEG':v=divide(G,np.power(R,0.667)*np.power(B,0.334))
        elif name=='vNDVI':
            v=0.5268*np.power(r,-0.1294)*np.power(g,0.3389)*np.power(b,-0.3118)
            v=np.where((r>0)&(g>0)&(b>0),v,np.nan)
        elif name=='WI':v=divide(G-B,R-G)
        elif name=='VIgreen':v=divide(G-R,G+R)
    v=np.where(np.isfinite(v)&(np.abs(v)<1e30),v,np.nan)
    return np.asarray(v,dtype=np.float32)
