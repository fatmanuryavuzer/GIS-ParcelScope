/**************************************************************************
 * CME434 GIS Final Project – Step 3: Remote-sensing feature layers
 * Study area: Gölbaşı district, Ankara
 *
 * Exports ONE multi-band GeoTIFF (30 m, UTM 36N) to Google Drive folder
 * CME434_GEE. The web app later reads these layers locally (no GEE calls
 * at runtime), so the features can be computed for any location.
 *
 * Band order (must match BAND_NAMES in src/features.py):
 *   1 ndvi            Sentinel-2 L2A median, Jun–Oct 2026
 *   2 ndbi            Sentinel-2 L2A median, Jun–Oct 2026
 *   3 mndwi           Sentinel-2 L2A median, Jun–Oct 2026
 *   4 viirs           VIIRS DNB monthly avg_rad, median of last 12 months
 *   5 elevation       SRTM 1 arc-second (m)
 *   6 slope           degrees, from SRTM
 *   7 lc_tree         ESA WorldCover 2021 share of 10 m pixels (0–1)
 *   8 lc_grass        "
 *   9 lc_crop         "
 *  10 lc_built        "
 *  11 lc_bare         "
 *  12 lc_water        "
 *  13 built_2026      Dynamic World 'built' probability, mean Jun–Oct 2026
 *  14 built_change    built_2026 minus the same for Jun–Oct 2019
 * No-data value: -9999
 *
 * Usage: code.earthengine.google.com -> New script -> paste -> Run
 *        -> Tasks tab -> RUN next to "Golbasi_features_30m".
 **************************************************************************/

// ---------- Settings ----------
// Rectangle covering the Gölbaşı district AND all 304 listing points
// (+ ~3 km margin). The FAO GAUL boundary is coarse and leaves some
// listings outside, so we export a rectangle instead of clipping to it.
var REGION = ee.Geometry.Rectangle([32.44, 39.33, 33.00, 39.90], null, false);
var CRS = 'EPSG:32636';   // UTM zone 36N
var SCALE = 30;           // metres
var S2_START = '2026-06-01', S2_END = '2026-11-01';
var OLD_START = '2019-06-01', OLD_END = '2019-11-01';

// ---------- 1) Sentinel-2 indices ----------
function maskS2(img) {
  var scl = img.select('SCL');
  // remove cloud shadow (3), clouds (8, 9), cirrus (10), snow (11)
  var ok = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
  return img.select(['B3', 'B4', 'B8', 'B11']).updateMask(ok).divide(10000);
}
var s2col = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(REGION)
  .filterDate(S2_START, S2_END)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 40));
print('Sentinel-2 images used:', s2col.size());
var s2 = s2col.map(maskS2).median();
var ndvi  = s2.normalizedDifference(['B8', 'B4']).rename('ndvi');
var ndbi  = s2.normalizedDifference(['B11', 'B8']).rename('ndbi');
var mndwi = s2.normalizedDifference(['B3', 'B11']).rename('mndwi');

// ---------- 2) VIIRS night lights (last 12 available months) ----------
var viirsCol = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG')
  .filterDate('2024-01-01', '2027-01-01')
  .sort('system:time_start', false)
  .limit(12);
print('VIIRS months used:', viirsCol.aggregate_array('system:time_start')
  .map(function (t) { return ee.Date(t).format('YYYY-MM'); }));
var viirs = viirsCol.select('avg_rad').median().rename('viirs');

// ---------- 3) Elevation and slope ----------
var dem = ee.Image('USGS/SRTMGL1_003').select('elevation');
var slope = ee.Terrain.slope(dem).rename('slope');

// ---------- 4) Land cover shares (ESA WorldCover 10 m -> 30 m share) ----------
var wc = ee.ImageCollection('ESA/WorldCover/v200').first().select('Map');
var wcProj = wc.projection();
var shares = ee.Image.cat([
  wc.eq(10).rename('lc_tree'),
  wc.eq(30).rename('lc_grass'),
  wc.eq(40).rename('lc_crop'),
  wc.eq(50).rename('lc_built'),
  wc.eq(60).rename('lc_bare'),
  wc.eq(80).rename('lc_water')
]).toFloat()
  .setDefaultProjection(wcProj)
  .reduceResolution({reducer: ee.Reducer.mean(), maxPixels: 1024})
  .reproject({crs: CRS, scale: SCALE});

// ---------- 5) Built-up and built-up change (Dynamic World) ----------
var dw = ee.ImageCollection('GOOGLE/DYNAMICWORLD/V1').filterBounds(REGION);
var built2026 = dw.filterDate(S2_START, S2_END).select('built').mean().rename('built_2026');
var built2019 = dw.filterDate(OLD_START, OLD_END).select('built').mean();
var builtChange = built2026.subtract(built2019).rename('built_change');

// ---------- Stack ----------
var stack = ee.Image.cat([ndvi, ndbi, mndwi, viirs, dem, slope, shares, built2026, builtChange])
  .toFloat()
  .clip(REGION)
  .unmask(-9999);
print('Band order (check it matches the header of this script):', stack.bandNames());

// ---------- Map preview (for screenshots in the report) ----------
Map.centerObject(REGION, 10);
Map.addLayer(ndvi.clip(REGION), {min: 0, max: 0.6, palette: ['brown', 'yellow', 'green']}, 'NDVI');
Map.addLayer(ndbi.clip(REGION), {min: -0.3, max: 0.3, palette: ['blue', 'white', 'red']}, 'NDBI', false);
Map.addLayer(mndwi.clip(REGION), {min: -0.5, max: 0.5, palette: ['white', 'blue']}, 'MNDWI', false);
Map.addLayer(viirs.clip(REGION), {min: 0, max: 40, palette: ['black', 'yellow', 'white']}, 'VIIRS night lights', false);
Map.addLayer(dem.clip(REGION), {min: 800, max: 1500}, 'Elevation', false);
Map.addLayer(slope.clip(REGION), {min: 0, max: 20}, 'Slope', false);
Map.addLayer(built2026.clip(REGION), {min: 0, max: 0.8, palette: ['white', 'red']}, 'Built-up 2026 (DW)', false);
Map.addLayer(builtChange.clip(REGION), {min: -0.3, max: 0.3, palette: ['blue', 'white', 'red']}, 'Built-up change 2019-2026', false);
Map.addLayer(ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(REGION)]), 1, 2),
             {palette: ['yellow']}, 'Export region');

// ---------- Export ----------
Export.image.toDrive({
  image: stack,
  description: 'Golbasi_features_30m',
  folder: 'CME434_GEE',
  fileNamePrefix: 'Golbasi_features_30m',
  region: REGION,
  scale: SCALE,
  crs: CRS,
  maxPixels: 1e10,
  fileDimensions: 4096   // keeps the result in a single .tif file
});
