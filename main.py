"""Tkinter GUI for UAV RGB Vegetation Index Generator."""
import os, queue, threading, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import rasterio
from rasterio.enums import Resampling
from indices import NAMES, FORMULAS
from processor import process, load_geometries

class App(tk.Tk):
    def __init__(self):
        super().__init__();self.title('UAV RGB Vegetation Index Generator');self.geometry('950x790');self.minsize(760,620)
        self.input=tk.StringVar();self.output=tk.StringVar();self.mask=tk.StringVar();self.usemask=tk.BooleanVar(value=False)
        self.usepdf=tk.BooleanVar(value=True);self.usepreview=tk.BooleanVar(value=True);self.usehist=tk.BooleanVar(value=True)
        self.epsg=tk.StringVar();self.red=tk.StringVar(value='1');self.green=tk.StringVar(value='2');self.blue=tk.StringVar(value='3')
        self.selected={n:tk.BooleanVar(value=n in ('ExG','VARI','MGRVI')) for n in NAMES}
        self.events=queue.Queue();self.cancel=threading.Event();self.running=False
        self._build();self.after(100,self.poll)
    def _build(self):
        outer=ttk.Frame(self,padding=12);outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='UAV RGB Vegetation Index Generator',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(outer,text='19 RGB indices • Optional study-area masking • PDF reports and histograms').pack(anchor='w',pady=(0,8))
        files=ttk.LabelFrame(outer,text='1. Input / Output',padding=8);files.pack(fill='x')
        self.path_row(files,'RGB orthomosaic',self.input,self.browse_input,0)
        self.path_row(files,'Output folder',self.output,lambda:self.choose_dir(self.output),1)
        ttk.Checkbutton(files,text='Mask to polygon shapefile (optional)',variable=self.usemask,command=self.toggle_mask).grid(row=2,column=0,columnspan=3,sticky='w',pady=4)
        self.mask_label=ttk.Label(files,text='Study-area .shp');self.mask_entry=ttk.Entry(files,textvariable=self.mask);self.mask_button=ttk.Button(files,text='Browse',command=lambda:self.choose_file(self.mask,[('Shapefile','*.shp')]))
        self.mask_label.grid(row=3,column=0,sticky='w');self.mask_entry.grid(row=3,column=1,sticky='ew',padx=5);self.mask_button.grid(row=3,column=2)
        files.columnconfigure(1,weight=1);self.toggle_mask()
        settings=ttk.LabelFrame(outer,text='2. RGB bands and output CRS',padding=8);settings.pack(fill='x',pady=6)
        ttk.Label(settings,text='Red band').grid(row=0,column=0);ttk.Entry(settings,textvariable=self.red,width=6).grid(row=0,column=1,padx=6)
        ttk.Label(settings,text='Green band').grid(row=0,column=2);ttk.Entry(settings,textvariable=self.green,width=6).grid(row=0,column=3,padx=6)
        ttk.Label(settings,text='Blue band').grid(row=0,column=4);ttk.Entry(settings,textvariable=self.blue,width=6).grid(row=0,column=5,padx=6)
        ttk.Label(settings,text='Output EPSG (optional)').grid(row=1,column=0,columnspan=2,sticky='w',pady=6)
        ttk.Entry(settings,textvariable=self.epsg,width=14).grid(row=1,column=2,columnspan=2,sticky='w')
        ttk.Label(settings,text='Blank = keep input CRS').grid(row=1,column=4,columnspan=2,sticky='w')
        self.meta=ttk.Label(settings,text='Choose input to view CRS, size and band count');self.meta.grid(row=2,column=0,columnspan=6,sticky='w')
        choices=ttk.LabelFrame(outer,text='3. RGB vegetation indices',padding=8);choices.pack(fill='x',pady=6)
        top=ttk.Frame(choices);top.pack(fill='x')
        ttk.Button(top,text='Select all',command=lambda:self.set_all(True)).pack(side='left');ttk.Button(top,text='Clear',command=lambda:self.set_all(False)).pack(side='left',padx=5)
        ttk.Button(top,text='Show selected formulas',command=self.formulas).pack(side='left')
        self.menu_button=ttk.Menubutton(top,text='Select indices ▼');self.menu_button.pack(side='right')
        menu=tk.Menu(self.menu_button,tearoff=False)
        for n in NAMES:menu.add_checkbutton(label=n,variable=self.selected[n],command=self.refresh_selection)
        self.menu_button.configure(menu=menu)
        self.selection_text=ttk.Label(choices,text='',wraplength=850);self.selection_text.pack(anchor='w',pady=5);self.refresh_selection()
        options=ttk.LabelFrame(outer,text='4. Optional outputs',padding=8);options.pack(fill='x')
        ttk.Checkbutton(options,text='Generate colorized PNG previews',variable=self.usepreview).pack(anchor='w')
        ttk.Checkbutton(options,text='Generate PDF and CSV statistics (R, G, B and selected VIs)',variable=self.usepdf).pack(anchor='w')
        ttk.Checkbutton(options,text='Generate full-pixel VI histograms (PNG, included in PDF when enabled)',variable=self.usehist).pack(anchor='w')
        buttons=ttk.Frame(outer);buttons.pack(fill='x',pady=8)
        self.preview_button=ttk.Button(buttons,text='Preview image + mask',command=self.preview);self.preview_button.pack(side='left')
        self.run_button=ttk.Button(buttons,text='Calculate indices',command=self.start);self.run_button.pack(side='left',padx=7)
        self.stop_button=ttk.Button(buttons,text='Cancel',command=self.cancel.set,state='disabled');self.stop_button.pack(side='left')
        self.progress=ttk.Progressbar(outer,maximum=100);self.progress.pack(fill='x')
        self.status=ttk.Label(outer,text='Ready');self.status.pack(anchor='w',pady=3)
        logframe=ttk.LabelFrame(outer,text='5. Live processing log',padding=5);logframe.pack(fill='both',expand=True)
        self.log=tk.Text(logframe,height=11,wrap='word',state='disabled');self.log.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(logframe,command=self.log.yview);scroll.pack(side='right',fill='y');self.log.configure(yscrollcommand=scroll.set)
    def path_row(self,parent,label,var,command,row):
        ttk.Label(parent,text=label).grid(row=row,column=0,sticky='w');ttk.Entry(parent,textvariable=var).grid(row=row,column=1,sticky='ew',padx=5,pady=3);ttk.Button(parent,text='Browse',command=command).grid(row=row,column=2)
    def choose_file(self,var,types):
        p=filedialog.askopenfilename(filetypes=types)
        if p:var.set(p)
    def choose_dir(self,var):
        p=filedialog.askdirectory()
        if p:var.set(p)
    def browse_input(self):
        self.choose_file(self.input,[('GeoTIFF','*.tif *.tiff'),('All files','*.*')]);self.read_metadata()
    def read_metadata(self):
        try:
            with rasterio.open(self.input.get()) as src:
                self.meta.configure(text=f'Input: {src.width} × {src.height} | {src.count} bands | CRS: {src.crs or "MISSING"} | GSD: {abs(src.transform.a):.5g} × {abs(src.transform.e):.5g} map units')
        except Exception as e:self.meta.configure(text='Unable to read input: '+str(e))
    def toggle_mask(self):
        state='normal' if self.usemask.get() else 'disabled'
        for w in (self.mask_entry,self.mask_button):w.configure(state=state)
    def set_all(self,val):
        for v in self.selected.values():v.set(val)
        self.refresh_selection()
    def chosen(self):return [n for n in NAMES if self.selected[n].get()]
    def refresh_selection(self):
        names=self.chosen();self.selection_text.configure(text=f'{len(names)} selected: '+(', '.join(names) if names else '(none)'))
    def formulas(self):
        w=tk.Toplevel(self);w.title('Formula conventions');w.geometry('680x440')
        t=tk.Text(w,wrap='word');t.pack(fill='both',expand=True)
        for n in self.chosen():t.insert('end',f'{n}: {FORMULAS[n]}\n\n')
        t.configure(state='disabled')
    def preview(self):
        try:
            import numpy as np
            from PIL import Image,ImageTk,ImageDraw
            with rasterio.open(self.input.get()) as src:
                bands=[int(self.red.get()),int(self.green.get()),int(self.blue.get())]
                scale=max(src.width/850,src.height/540,1)
                out=(max(1,int(src.height/scale)),max(1,int(src.width/scale)))
                a=src.read(bands,out_shape=(3,*out),resampling=Resampling.bilinear,masked=True).filled(0).astype('float32')
                # Display stretch only; scientific values are not changed.
                for k in range(3):
                    lo,hi=np.percentile(a[k][np.isfinite(a[k])],[2,98]);a[k]=np.clip((a[k]-lo)/(hi-lo if hi>lo else 1)*255,0,255)
                im=Image.fromarray(np.moveaxis(a.astype('uint8'),0,-1),'RGB').convert('RGBA')
                if self.usemask.get():
                    from rasterio.features import rasterize
                    geoms=load_geometries(self.mask.get(),src.crs)
                    from affine import Affine
                    transform=src.transform*Affine.scale(src.width/out[1],src.height/out[0])
                    mask=rasterize([(g,1) for g in geoms],out_shape=out,transform=transform,fill=0)
                    overlay=Image.new('RGBA',im.size,(0,0,0,0));ov=np.zeros((out[0],out[1],4),dtype='uint8');ov[mask==0]=[0,0,0,145];ov[mask==1]=[30,230,120,35]
                    overlay=Image.fromarray(ov,'RGBA');im=Image.alpha_composite(im,overlay)
                w=tk.Toplevel(self);w.title('Input preview (downsampled)');photo=ImageTk.PhotoImage(im);lab=ttk.Label(w,image=photo);lab.image=photo;lab.pack(padx=8,pady=8)
                ttk.Label(w,text='Preview only. Raster calculations use original pixels.').pack(pady=5)
        except Exception as e:messagebox.showerror('Preview failed',str(e))
    def write_log(self,s):
        self.log.configure(state='normal');self.log.insert('end',s+'\n');self.log.see('end');self.log.configure(state='disabled')
    def start(self):
        try:
            if not os.path.isfile(self.input.get()):raise ValueError('Choose an existing input GeoTIFF.')
            if not self.output.get():raise ValueError('Choose an output folder.')
            if self.usemask.get() and not os.path.isfile(self.mask.get()):raise ValueError('Choose a valid shapefile.')
            bands=tuple(int(x.get()) for x in (self.red,self.green,self.blue))
            if not self.chosen():raise ValueError('Select at least one VI.')
            target=self.epsg.get().strip()
            if target:
                from rasterio.crs import CRS
                CRS.from_epsg(int(target))
            with rasterio.open(self.input.get()) as src:
                if src.crs is None:raise ValueError('Input CRS missing. Define its correct CRS first.')
                if min(bands)<1 or max(bands)>src.count or len(set(bands))!=3:raise ValueError('Invalid RGB band mapping.')
        except Exception as e:messagebox.showerror('Validation error',str(e));return
        self.cancel.clear();self.running=True;self.run_button.configure(state='disabled');self.stop_button.configure(state='normal');self.progress['value']=0
        params=dict(input_file=self.input.get(),output_dir=self.output.get(),selected=self.chosen(),band_map=bands,mask_file=self.mask.get() if self.usemask.get() else None,target_epsg=target or None,make_report=self.usepdf.get(),make_previews=self.usepreview.get(),make_histograms_output=self.usehist.get())
        def worker():
            try:
                result=process(**params,callback=lambda msg,p:self.events.put(('progress',msg,p)),cancel=self.cancel)
                self.events.put(('done',len(result)))
            except Exception as e:self.events.put(('error',str(e)+'\n'+traceback.format_exc()))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=='progress':
                    _,msg,p=event;self.write_log(msg);self.status.configure(text=msg)
                    if p is not None:self.progress['value']=p
                else:
                    self.running=False;self.run_button.configure(state='normal');self.stop_button.configure(state='disabled')
                    if event[0]=='done':messagebox.showinfo('Completed',f'Processing finished. Results saved in:\n{self.output.get()}')
                    else:
                        self.write_log(event[1]);messagebox.showerror('Processing stopped',event[1].splitlines()[0])
        except queue.Empty:pass
        self.after(100,self.poll)

if __name__=='__main__':App().mainloop()
