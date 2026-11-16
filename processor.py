"""Memory-efficient raster processing, optional polygon mask, reports and previews."""
from pathlib import Path
import csv, json, math, logging
from datetime import datetime
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rasterio.enums import ColorInterp
from rasterio.windows import Window
from indices import NAMES, FORMULAS, INDEX_INFO, calculate

NODATA=-9999.0

class Stats:
    def __init__(self):
        self.n=0; self.minimum=float('inf'); self.maximum=float('-inf'); self.mean=0.; self.m2=0.
    def update(self, arr):
        v=np.asarray(arr); v=v[np.isfinite(v)]
        if not v.size:return
        count=int(v.size); mn=float(np.min(v)); mx=float(np.max(v)); avg=float(np.mean(v,dtype=np.float64)); var=float(np.var(v,dtype=np.float64))
        if self.n:
            delta=avg-self.mean; new_n=self.n+count
            self.m2+=var*count+delta*delta*self.n*count/new_n
            self.mean+=delta*count/new_n; self.n=new_n
        else:
            self.n=count; self.mean=avg; self.m2=var*count
        self.minimum=min(self.minimum,mn); self.maximum=max(self.maximum,mx)
    def row(self,name):
        return {'Band / VI':name,'Min':self.minimum if self.n else None,'Max':self.maximum if self.n else None,'Mean':self.mean if self.n else None,'Valid Pixels':self.n,'Std Dev':math.sqrt(self.m2/self.n) if self.n else None}

def load_geometries(path, target_crs):
    import fiona
    from rasterio.warp import transform_geom
    geoms=[]
    with fiona.open(path) as src:
        if not src.crs_wkt and not src.crs: raise ValueError('Mask shapefile has no CRS. Define its correct CRS first.')
        source_crs=src.crs_wkt or src.crs
        for feature in src:
            geom=feature['geometry']
            if geom:
                geoms.append(transform_geom(source_crs,target_crs,dict(geom)))
    if not geoms: raise ValueError('Mask shapefile has no valid polygon geometries.')
    return geoms

def make_pdf(path, metadata, rows, selected, histogram_paths=None):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,KeepTogether,Image,PageBreak
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    styles=getSampleStyleSheet(); story=[]
    story.append(Paragraph('UAV RGB Vegetation Index Generator',styles['Title']))
    story.append(Paragraph('Pixel Statistics Report',styles['Heading2']))
    story.append(Paragraph('Generated: '+datetime.now().strftime('%Y-%m-%d %H:%M:%S'),styles['Normal']))
    for k,v in metadata.items():story.append(Paragraph(f'<b>{k}:</b> {str(v).replace("&","&amp;").replace("<","&lt;")}',styles['Normal']))
    story.append(Spacer(1,15));story.append(Paragraph('Pixel statistics (valid pixels only)',styles['Heading2']))
    fmt=lambda x: 'N/A' if x is None else f'{x:.6f}'
    data=[['Band / VI','Min','Max','Mean','Valid Pixels','Std Dev']]
    for row in rows:data.append([row['Band / VI'],fmt(row['Min']),fmt(row['Max']),fmt(row['Mean']),str(row['Valid Pixels']),fmt(row['Std Dev'])])
    t=Table(data,repeatRows=1,colWidths=[82,73,73,73,73,73],hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#196b50')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f0f5f2')]),('FONTSIZE',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),('GRID',(0,0),(-1,-1),0.25,colors.lightgrey)]))
    story.append(t);story.append(Spacer(1,12))
    story.append(Paragraph('Index formulas and conventions',styles['Heading2']))
    for name in selected:
        full,formula,reference=INDEX_INFO[name]
        story.append(Paragraph(f'<b>{name} — {full}</b>: {formula} | {reference}'.replace('&','&amp;').replace('<','&lt;'),styles['Normal']))
    story.append(Spacer(1,10));story.append(Paragraph('Statistics are calculated from original numeric pixel values, not colorized previews. Masked, NoData and undefined values are excluded. RGB values reflect input raster values (or optional 0–255 normalization).',styles['Normal']))
    if histogram_paths:
        story.append(PageBreak());story.append(Paragraph('Vegetation index pixel histograms',styles['Heading2']))
        for i,(name,chart) in enumerate(histogram_paths.items()):
            if i and i%2==0:story.append(PageBreak())
            story.append(Paragraph(name+' — valid pixel value distribution',styles['Heading3']))
            story.append(Image(str(chart),width=420,height=220))
    SimpleDocTemplate(str(path),pagesize=A4,leftMargin=30,rightMargin=30,topMargin=35,bottomMargin=35).build(story)

def preview_png(tif_path, png_path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    with rasterio.open(tif_path) as ds:
        scale=max(ds.width/900,ds.height/900,1)
        arr=ds.read(1,out_shape=(max(1,int(ds.height/scale)),max(1,int(ds.width/scale))),resampling=Resampling.average,masked=True).astype('float32')
    vals=arr.compressed(); vals=vals[np.isfinite(vals)]
    if not len(vals):return
    lo,hi=np.percentile(vals,[2,98]);
    if hi<=lo:hi=lo+1
    fig,ax=plt.subplots(figsize=(9,6)); ax.imshow(arr,cmap='RdYlGn',vmin=lo,vmax=hi);ax.axis('off');fig.tight_layout(pad=0);fig.savefig(png_path,dpi=140,bbox_inches='tight',pad_inches=0);plt.close(fig)

def make_histograms(geo, histogram_dir, selected, callback=None, cancel=None):
    """Exact pixel-frequency histograms, reading every valid output raster pixel in windows."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    histogram_dir.mkdir(exist_ok=True)
    paths={}
    for idx,name in enumerate(selected):
        if cancel and cancel.is_set():raise InterruptedError('Cancelled by user')
        if callback:callback(f'Histogram — {name}: counting pixel values',None)
        with rasterio.open(geo/(name+'.tif')) as ds:
            # Two-pass streaming histogram: exact counts, 60 fixed-width bins.
            low=float('inf');high=float('-inf');count=0
            for _,window in ds.block_windows(1):
                arr=ds.read(1,window=window,masked=True)
                v=arr.compressed();v=v[np.isfinite(v)]
                if v.size:
                    low=min(low,float(v.min()));high=max(high,float(v.max()));count+=v.size
            if not count:continue
            if low==high:edges=np.linspace(low-0.5,high+0.5,61)
            else:edges=np.linspace(low,high,61)
            counts=np.zeros(60,dtype=np.int64)
            for _,window in ds.block_windows(1):
                arr=ds.read(1,window=window,masked=True)
                v=arr.compressed();v=v[np.isfinite(v)]
                if v.size:counts+=np.histogram(v,bins=edges)[0]
        fig,ax=plt.subplots(figsize=(8,4.2))
        ax.bar(edges[:-1],counts,width=np.diff(edges),align='edge',color='#267a5a',edgecolor='none')
        ax.set_title(f'{name} — Pixel Value Histogram')
        ax.set_xlabel(f'{name} pixel value');ax.set_ylabel('Valid pixel count')
        ax.grid(axis='y',alpha=.18)
        fig.tight_layout()
        path=histogram_dir/(name+'_histogram.png');fig.savefig(path,dpi=150);plt.close(fig)
        paths[name]=path
    return paths

def process(input_file, output_dir, selected, band_map=(1,2,3), mask_file=None, target_epsg=None, normalize=False, make_report=True, make_previews=True, make_histograms_output=True, callback=None, cancel=None):
    def emit(message,progress=None):
        if callback:callback(message,progress)
    def check_cancel():
        if cancel and cancel.is_set():raise InterruptedError('Cancelled by user')
    if not selected:raise ValueError('Select at least one vegetation index.')
    if any(x not in NAMES for x in selected):raise ValueError('Unrecognized index name.')
    root=Path(output_dir); root.mkdir(parents=True,exist_ok=True)
    geo=root/'GeoTIFF';geo.mkdir(exist_ok=True)
    previews=root/'Preview'; reports=root/'Reports'
    if make_previews:previews.mkdir(exist_ok=True)
    histogram_dir=root/'Histograms'
    if make_report:reports.mkdir(exist_ok=True)
    emit('Opening RGB orthomosaic...',0)
    for name in selected:emit(f'{name} — queued')
    with rasterio.open(input_file) as src:
        if max(band_map)>src.count or min(band_map)<1 or len(set(band_map))!=3:raise ValueError('Select three different valid RGB bands.')
        if src.crs is None:raise ValueError('Input has no CRS. Define the correct CRS before geospatial processing.')
        shapes=load_geometries(mask_file,src.crs) if mask_file else None
        if shapes:emit('Mask polygons loaded and reprojected to input CRS.')
        stats={x:Stats() for x in ['R','G','B']+selected}
        dsts={}
        profile=src.profile.copy();profile.update(driver='GTiff',count=1,dtype='float32',nodata=NODATA,compress='deflate',predictor=3,tiled=True,blockxsize=256,blockysize=256)
        try:
            for name in selected:dsts[name]=rasterio.open(geo/(name+'.tif'),'w',**profile)
            # Fixed-size windows keep memory bounded even for non-tiled input files.
            windows=[Window(x,y,min(512,src.width-x),min(512,src.height-y)) for y in range(0,src.height,512) for x in range(0,src.width,512)]
            total=len(windows); valid_total=0
            for wi,window in enumerate(windows):
                check_cancel()
                rgb=[src.read(b,window=window,masked=True).astype(np.float32) for b in band_map]
                valid=np.logical_and.reduce([~np.ma.getmaskarray(a) & np.isfinite(a.data) for a in rgb])
                if shapes:
                    inside=geometry_mask(shapes,out_shape=(int(window.height),int(window.width)),transform=src.window_transform(window),invert=True)
                    valid &= inside
                if normalize:
                    # Optional 16-bit/other image normalization requires user-supplied scale (not automatic per-tile).
                    raise ValueError('Automatic RGB normalization is not supported; provide RGB already in intended value scale.')
                R,G,B=[a.data for a in rgb]
                valid_total+=int(np.count_nonzero(valid))
                for n,a in zip(('R','G','B'),(R,G,B)):stats[n].update(a[valid])
                for name in selected:
                    if wi==0:emit(f'{name} — processing')
                    result=calculate(name,R,G,B)
                    good=valid & np.isfinite(result)
                    stats[name].update(result[good]);result=np.where(good,result,NODATA).astype('float32')
                    dsts[name].write(result,1,window=window)
                p=5+int(75*(wi+1)/total)
                if wi==0 or wi==total-1 or wi%max(1,total//30)==0:emit(f'Processing all selected indices: tile {wi+1}/{total}',p)
            if not valid_total:raise ValueError('No valid pixels inside the selected study area. Check mask overlap and NoData.')
            for name in selected:emit(f'{name} — completed')
        finally:
            for ds in dsts.values():ds.close()
        metadata={'Input':str(input_file),'Mask':str(mask_file) if mask_file else 'None','Input CRS':str(src.crs),'Input size':f'{src.width} x {src.height} pixels','Band mapping':str(band_map),'Selected indices':', '.join(selected),'Valid RGB pixels':valid_total}
    # Report source statistics refer to native raster grid; output CRS transformation does not change report values.
    rows=[stats[x].row(x) for x in ['R','G','B']+selected]
    if target_epsg:
        target=f'EPSG:{int(target_epsg)}'
        emit('Reprojecting calculated GeoTIFFs to '+target,82)
        for name in selected:
            check_cancel();original=geo/(name+'.tif');temp=geo/(name+'_reprojected.tmp.tif')
            with rasterio.open(original) as src:
                transform,w,h=calculate_default_transform(src.crs,target,src.width,src.height,*src.bounds)
                prof=src.profile.copy();prof.update(crs=target,transform=transform,width=w,height=h)
                with rasterio.open(temp,'w',**prof) as dst:
                    reproject(source=rasterio.band(src,1),destination=rasterio.band(dst,1),src_transform=src.transform,src_crs=src.crs,src_nodata=NODATA,dst_transform=transform,dst_crs=target,dst_nodata=NODATA,resampling=Resampling.bilinear)
            temp.replace(original)
        metadata['Output CRS']=target
    else:metadata['Output CRS']=metadata['Input CRS']
    if make_previews:
        for i,name in enumerate(selected):
            check_cancel();emit('Creating preview: '+name,85+int(8*(i+1)/len(selected)))
            preview_png(geo/(name+'.tif'),previews/(name+'_preview.png'))
    histogram_paths={}
    if make_histograms_output:
        emit('Calculating full-pixel histograms...',94)
        histogram_paths=make_histograms(geo,histogram_dir,selected,callback=lambda msg,p:emit(msg,p),cancel=cancel)
    if make_report:
        emit('Generating statistics CSV and PDF...',97)
        with open(reports/'VI_Statistics.csv','w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        make_pdf(reports/'VI_Statistical_Report.pdf',metadata,rows,selected,histogram_paths)
    with open(root/'Processing_Log.txt','w',encoding='utf-8') as f:
        f.write(json.dumps(metadata,indent=2)+'\n\nIndex formulas:\n'+'\n'.join(f'{n}: {FORMULAS[n]}' for n in selected))
    emit('Completed all selected indices.',100)
    return rows
