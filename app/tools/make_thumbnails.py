"""
Make the listing thumbnails used on the "Find land" page (app/assets/listing_thumbnails.zip).

    python app/tools/make_thumbnails.py <Golbasi_Sentinel2_RGB_2026-10-09_vis.tif> <repo root>

1. Sentinel-2 RGB (2026-10-09, 10 m) crop of 600 m x 600 m around each listing, main roads on top.
2. Listings outside or at the edge of the image get a land-cover picture made from the 30 m feature rasters
   (ESA WorldCover shares and NDVI, data/rasters/) with roads, parks, lakes and rivers on top.
The red square has the listing area (m²); it is schematic, not the real parcel boundary.
"""
import os, zipfile
import sys, numpy as np, pandas as pd, rasterio, geopandas as gpd
from rasterio.windows import from_bounds
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
S2 = sys.argv[1]          # Golbasi_Sentinel2_RGB_2026-10-09_vis.tif (GEE export, Drive folder CME434_GEE)
REPO = sys.argv[2] if len(sys.argv) > 2 else "."
df = pd.read_csv(f"{REPO}/data/regression_dataset.csv")
roads = gpd.read_file(f"{REPO}/data/osm/main_roads.gpkg").to_crs(32636)
HALF, SIZE = 300, 160          # 600 m window -> 160 px
OUT = os.path.join(REPO, "app", "assets", "thumbs_tmp")
os.makedirs(OUT, exist_ok=True)
src = rasterio.open(S2)
idx = rasterio.open(f"{REPO}/results/price_index.tif")
from matplotlib.colors import ListedColormap, BoundaryNorm
cols = ["#2c7bb6", "#64a5cc", "#abd9e9", "#e0f3c6", "#fee090", "#fdae61", "#f46d43", "#a50026"]
bins = [0, 50, 75, 100, 150, 250, 500, 1000, 1e9]
cmap, norm = ListedColormap(cols), BoundaryNorm(bins, 8)
n_s2 = 0
for r in df.itertuples():
    b = (r.x - HALF, r.y - HALF, r.x + HALF, r.y + HALF)
    inside = b[0] >= src.bounds.left and b[2] <= src.bounds.right and b[1] >= src.bounds.bottom and b[3] <= src.bounds.top
    if inside:
        arr = src.read(window=from_bounds(*b, src.transform), out_shape=(3, 60, 60), boundless=True)
        img = Image.fromarray(np.moveaxis(arr, 0, -1)).resize((SIZE, SIZE), Image.LANCZOS)
        img = ImageEnhance.Contrast(img).enhance(1.1)
        n_s2 += 1
    else:
        a = idx.read(1, window=from_bounds(*b, idx.transform), out_shape=(20, 20), boundless=True, fill_value=-9999)
        rgba = cmap(norm(np.where(a < 0, 0, a)))
        img = Image.fromarray((rgba[..., :3] * 255).astype("uint8")).resize((SIZE, SIZE), Image.NEAREST)
    d = ImageDraw.Draw(img, "RGBA")
    sc = SIZE / (2 * HALF)
    for g in roads.cx[b[0]:b[2], b[1]:b[3]].geometry:
        for line in getattr(g, "geoms", [g]):
            pts = [((x - b[0]) * sc, (b[3] - y) * sc) for x, y in line.coords]
            d.line(pts, fill=(255, 255, 255, 200), width=3)
            d.line(pts, fill=(240, 200, 90, 255), width=1)
    # schematic parcel: square with the listing area (not the real parcel shape)
    side = max(np.sqrt(r.m2) * sc, 8)
    c = SIZE / 2
    d.rectangle([c - side / 2, c - side / 2, c + side / 2, c + side / 2], outline=(200, 40, 30, 255), width=2,
                fill=(220, 60, 40, 70))
    # 100 m scale bar
    L = 100 * sc
    d.rectangle([SIZE - L - 12, SIZE - 20, SIZE - 4, SIZE - 4], fill=(255, 255, 255, 220))
    d.line([SIZE - L - 8, SIZE - 8, SIZE - 8, SIZE - 8], fill=(30, 30, 30), width=2)
    d.text((SIZE - L / 2 - 20, SIZE - 20), "100 m", fill=(30, 30, 30))
    img.save(f"{OUT}/{r.listing_id}.jpg", quality=78)
print("thumbs", len(df), "from S2", n_s2)

# --- fallback vector thumbnails ---
L = {k: gpd.read_file(f"{REPO}/data/osm/{k}.gpkg").to_crs(32636) for k in ["main_roads", "lakes", "parks", "rivers"]}
LC = {k: rasterio.open(f"{REPO}/data/rasters/lc_{k}.tif") for k in ["tree", "grass", "crop", "built", "bare", "water"]}
NDVI = rasterio.open(f"{REPO}/data/rasters/ndvi.tif")
LC_RGB = {"tree": (62, 98, 52), "grass": (150, 172, 102), "crop": (196, 178, 120),
          "built": (168, 160, 152), "bare": (214, 200, 170), "water": (88, 132, 170)}


def landcover_image(b):
    """Natural-looking colours from WorldCover class shares (30 m), shaded by NDVI, smooth upsampling."""
    n = 24
    rgb = np.zeros((n, n, 3)); tot = np.zeros((n, n))
    for k, ras in LC.items():
        a = ras.read(1, window=from_bounds(*b, ras.transform), out_shape=(n, n), boundless=True, fill_value=0)
        a = np.where((a < 0) | ~np.isfinite(a), 0, a).astype(float)
        rgb += a[..., None] * np.array(LC_RGB[k]); tot += a
    base = np.where(tot[..., None] > 0, rgb / np.maximum(tot, 1e-9)[..., None], np.array(LC_RGB["bare"]))
    v = NDVI.read(1, window=from_bounds(*b, NDVI.transform), out_shape=(n, n), boundless=True, fill_value=0)
    v = np.clip(np.where(np.isfinite(v) & (v > -1), v, 0), 0, 0.8)
    base = base * (1.05 - 0.35 * v[..., None])
    img = Image.fromarray(np.clip(base, 0, 255).astype("uint8")).resize((SIZE, SIZE), Image.BICUBIC)
    return img.filter(ImageFilter.GaussianBlur(2))


fixed = 0
for r in df.itertuples():
    p = f"{OUT}/{r.listing_id}.jpg"
    a = np.asarray(Image.open(p))
    dark = (a.sum(-1) < 30).mean()
    blueish = (np.abs(a.astype(int) - np.array([0x2c, 0x7b, 0xb6])).sum(-1) < 60).mean() + \
              (np.abs(a.astype(int) - np.array([0x64, 0xa5, 0xcc])).sum(-1) < 60).mean() + \
              (np.abs(a.astype(int) - np.array([0xab, 0xd9, 0xe9])).sum(-1) < 60).mean()
    if dark < 0.03 and blueish < 0.2:
        continue
    b = (r.x - HALF, r.y - HALF, r.x + HALF, r.y + HALF)
    sc = SIZE / (2 * HALF)
    img = landcover_image(b)
    d = ImageDraw.Draw(img, "RGBA")
    tr = lambda xy: [((x - b[0]) * sc, (b[3] - y) * sc) for x, y in xy]
    for name, fill in [("parks", (190, 214, 170, 255)), ("lakes", (170, 204, 226, 255))]:
        for g in L[name].cx[b[0]:b[2], b[1]:b[3]].geometry:
            for poly in getattr(g, "geoms", [g]):
                d.polygon(tr(poly.exterior.coords), fill=fill)
    for g in L["rivers"].cx[b[0]:b[2], b[1]:b[3]].geometry:
        for line in getattr(g, "geoms", [g]):
            d.line(tr(line.coords), fill=(150, 190, 220), width=2)
    for g in L["main_roads"].cx[b[0]:b[2], b[1]:b[3]].geometry:
        for line in getattr(g, "geoms", [g]):
            d.line(tr(line.coords), fill=(255, 255, 255), width=5)
            d.line(tr(line.coords), fill=(232, 196, 120), width=3)
    d.rectangle([3, 3, 96, 17], fill=(255, 255, 255, 210))
    d.text((7, 5), "land cover 30 m", fill=(40, 40, 40))
    side = max(np.sqrt(r.m2) * sc, 8); c = SIZE / 2
    d.rectangle([c - side / 2, c - side / 2, c + side / 2, c + side / 2], outline=(200, 40, 30, 255), width=2,
                fill=(220, 60, 40, 70))
    Lb = 100 * sc
    d.rectangle([SIZE - Lb - 12, SIZE - 20, SIZE - 4, SIZE - 4], fill=(255, 255, 255, 220))
    d.line([SIZE - Lb - 8, SIZE - 8, SIZE - 8, SIZE - 8], fill=(30, 30, 30), width=2)
    d.text((SIZE - Lb / 2 - 20, SIZE - 20), "100 m", fill=(30, 30, 30))
    img.save(p, quality=80); fixed += 1
print("vector thumbs", fixed)

with zipfile.ZipFile(os.path.join(REPO, "app", "assets", "listing_thumbnails.zip"), "w", zipfile.ZIP_STORED) as z:
    for f in sorted(os.listdir(OUT)):
        z.write(os.path.join(OUT, f), f)
        os.remove(os.path.join(OUT, f))
os.rmdir(OUT)
print("written app/assets/listing_thumbnails.zip")
