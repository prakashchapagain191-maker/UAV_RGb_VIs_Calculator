# UAV RGB Vegetation Index Generator — Tkinter Desktop Application

Calculate **19 RGB vegetation indices** directly from a georeferenced UAV orthomosaic, optionally restrict processing to a polygon shapefile, and export georeferenced GeoTIFFs, previews, **full-pixel histograms**, and an optional PDF/CSV statistical report.

>

## About this project

I built this desktop tool to make vegetation-index processing more straightforward for anyone working with UAV RGB orthomosaics. Instead of writing a separate script for each index, you can choose the indices you need, optionally limit the analysis to a study-area shapefile, and save the results in one run. Here I have 19 RGB vegetation-index calculation based on user preference.

The program keeps the original raster values for calculations. Preview images are only for viewing. If you request a PDF report, the statistics are calculated from valid raster pixels, not from the colorized images.

## 1. Install and run (Windows / VS Code)

1. Download and extract the ZIP.
2. In VS Code, select **File → Open Folder** and open `UAV_RGB_VI_Generator`.
3. Select **Terminal → New Terminal**.
4. In a **PowerShell** terminal, run these commands **one at a time**:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

For **Git Bash**, activate with:

```bash
source .venv/Scripts/activate
```

For **Command Prompt**, activate with:

```cmd
.venv\Scripts\activate.bat
```

If PowerShell blocks activation, use the environment's Python directly (no activation needed):

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

On later runs, open the project folder, activate `.venv`, and run `python main.py`.

**Requirements:** Python 3.10+, Tkinter (normally bundled with Windows Python), NumPy, Rasterio, Fiona, Matplotlib, Pillow, ReportLab. Package versions are listed in `requirements.txt`.

## 2. Use the GUI

1. Click **Browse** to choose a georeferenced RGB GeoTIFF (`.tif` / `.tiff`).
2. Click **Browse** to select an output folder.
3. Optionally check **Mask to polygon shapefile** and select a `.shp` (keep its `.shx`, `.dbf`, and `.prj` files together). Polygons and holes are respected; areas outside are NoData.
4. Confirm **Red**, **Green**, and **Blue** band numbers (1-based). Input CRS, dimensions, and resolution are displayed.
5. Leave **Output EPSG** blank to keep the original CRS. Or enter a valid EPSG code to reproject outputs.
6. Click **Preview image + mask** to inspect a downsampled RGB image and optional mask overlay. The preview does not change analysis pixels.
7. Use **Select indices ▼** to choose any of the 19 indices, or **Select all / Clear**.
8. Check or uncheck **colorized previews**, **PDF/CSV statistics**, and **full-pixel histograms**.
9. Click **Calculate indices**. The progress bar and live log show processing, index completion, histogram generation, and report creation. **Cancel** requests cancellation between raster windows.

The application processes images in bounded windows rather than loading the entire orthomosaic at once. Invalid pixels, raster NoData, and undefined divisions are excluded from statistics and written as NoData in output rasters.

## 3. RGB vegetation indices: formulas, full names, and references

**Symbols:** `R`, `G`, `B` = numeric input red, green, blue channels; `r=R/(R+G+B)`, `g=G/(R+G+B)`, `b=B/(R+G+B)` = normalized channels. `^` means exponentiation. `atan` returns **radians**. Calculations use original channel values, not preview-stretched values.

| VI | Full name | Implemented equation | 
|---|---|---|
| BGI | Blue Green Pigment Index / Simple Blue-Green Ratio | `B/G` | 
| BI | Brightness Index | `((R²+B²+G²)/3)²` | 
| ExG | Excess Green Index | `2g-r-b` |
| VARI | Visible Atmospherically Resistant Index | `(G-R)/(G+R-B)` | 
| ExB | Excess Blue | `1.4b - g` | 
| GCC | Green Percentage Index / Green Chromatic Coordinate | `G/(R+G+B)` | 
| GLI | Green Leaf Index | `(2G-R-B)/(2G+R+B)` |
| GR | Simple Green-to-Red Ratio (called “Simple red-green Ratio” in supplied table) | `G/R` |
| HUE | Overall Hue Index | `atan(2(B-G-R)/(30.5(G-R)))` |
| MGRVI | Modified Green Red Vegetation Index | `(G²-R²)/(G²+R²)` |
| MVARI | Modified Visible Atmospherically Resistant Vegetation Index | `(G-B)/(G+R-B)` |
| RCC | Red Chromatic Coordinate Index | `R/(R+G+B)` | 
| RGBVI | Red Green Blue Vegetation Index | `(G²-BR)/(G²+BR)` | 
| PRI | Photochemical Reflectance Index **(RGB ratio used in supplied table)** | `R/G` | 
| TGI | Triangular Greenness Index **(simplified table equation)** | `G-0.39R-0.61B` | 
| VEG | Vegetative Index | `G/(R^0.667 B^0.334)` | 
| vNDVI | Visible NDVI | `0.5268 × r^-0.1294 × g^0.3389 × b^-0.3118` |
| WI | Woebbecke Index | `(G-B)/(R-G)` |
| VIgreen | Visible Green Normalized Difference Index | `(G-R)/(G+R)` | 

## 4. Outputs

```text
Your_Output_Folder/
├── GeoTIFF/
│   ├── BGI.tif
│   ├── MGRVI.tif
│   └── ... (one Float32 GeoTIFF per selected index)
├── Preview/                  # optional
│   ├── BGI_preview.png
│   └── ...
├── Histograms/               # optional
│   ├── BGI_histogram.png
│   ├── MGRVI_histogram.png
│   └── ...
├── Reports/                  # optional
│   ├── VI_Statistics.csv
│   └── VI_Statistical_Report.pdf
└── Processing_Log.txt
```

The **statistics table** has one row each for **R, G, B, and each selected VI**, with columns **Min, Max, Mean, Valid Pixels, Std Dev**. All valid pixels inside the optional polygon mask contribute to these statistics. Statistics refer to the **original calculation grid**, before any optional output reprojection.

**Histograms** count every valid pixel in each **saved output VI GeoTIFF**, using **60 equal-width bins** (not random sampling). The histogram image is also included in the PDF report when **both** histogram and report options are checked. If you request output EPSG reprojection, histogram values describe the **reprojected saved output**, while the PDF statistics table describes the original calculation grid.

## 5. Coordinate systems and masking

- Input RGB GeoTIFF must have a correctly defined CRS.
- Shapefile must have a correct CRS and polygon geometry; geometries are reprojected internally to match the input raster before masking.
- Blank target EPSG keeps the input CRS. A supplied target EPSG causes actual output reprojection with bilinear resampling; it does not merely change the EPSG label.
- The input raster's pixel grid, valid-data mask, and original values are retained for calculation. Only output rasters are optionally reprojected.
- The mask should overlap the orthomosaic. Shapefile interior holes remain excluded.

## 6. Pixel statistics and histograms

For every valid pixel in the study area:

- **Min / Max:** smallest/largest numeric values
- **Mean:** sum of valid pixel values divided by valid pixel count
- **Std Dev:** population standard deviation of valid pixel values
- **Valid Pixels:** count of pixels included for that band/index

Pixels outside the shapefile, masked input pixels, NoData, NaN/Inf, and undefined index pixels are excluded. The report uses numeric raster values rather than display color or PNG pixel values.

Histograms require another sequential scan of saved index rasters, so enabling them increases processing time on very large orthomosaics.

## 7. Tests

From the project folder:

```powershell
python -m pytest -q
```

If pytest is not installed:

```powershell
pip install pytest
python -m pytest -q
```

The tests compare all 19 formulas with numerical expectations. For a first real-world run, use a small GeoTIFF and inspect the output in ArcGIS Pro or QGIS.

## 8. Files and GitHub

- `main.py` — Tkinter GUI, preview, input controls, live log
- `indices.py` — full names, formulas, references, calculations
- `processor.py` — window-based raster processing, masking, reprojection, reports, histograms
- `requirements.txt` — Python dependencies
- `tests/` — formula tests
- `.gitignore` — excludes virtual environments and temporary files
- `LICENSE` — open-source license

Do **not** upload `.venv`, private UAV imagery, or field shapefiles to GitHub. Include small permission-cleared example inputs and screenshots instead.

## 9. A few practical tips

**Start with a small image.** I recommend testing a cropped orthomosaic first, then opening one or two output GeoTIFFs in ArcGIS Pro or QGIS to check the results.

**Check the RGB band order.** Some images store channels differently. If the wrong band numbers are entered, the program will run but the vegetation-index values will not be meaningful.

**Use a shapefile when you only want the planted field.** The program reprojects the shapefile to match the image, keeps polygon holes excluded, and ignores pixels outside the mask. Keep the `.shp`, `.shx`, `.dbf`, and `.prj` files together.

**Choose an EPSG code only when you need a different output CRS.** Leaving the box blank is usually best. Reprojection changes the output grid and resamples values; the PDF statistics are based on the original calculation grid.

**Be careful with unusual formulas.** The equations for BI, HUE, PRI and vNDVI were transcribed from the supplied table. In particular, `R/G` is *not* a conventional narrowband PRI measurement. For a paper or thesis, verify those equations against the original references.

If you find a bug or want to suggest an index, please open an issue on the GitHub repository.
