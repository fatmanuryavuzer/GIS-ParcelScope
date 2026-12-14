/**************************************************************************
 * CME434 GIS Final Project – Adım 1: Çalışma alanı + Sentinel-2 RGB
 * Çalışma alanı: Gölbaşı ilçesi, Ankara
 *
 
 **************************************************************************/

// ---------------- 1) Çalışma alanı (Gölbaşı, Ankara) ----------------
var gaul = ee.FeatureCollection('FAO/GAUL/2015/level2');
var golbasi = gaul
  .filter(ee.Filter.eq('ADM0_NAME', 'Turkey'))
  .filter(ee.Filter.eq('ADM1_NAME', 'Ankara'))
  .filter(ee.Filter.stringContains('ADM2_NAME', 'lba'));   // "Gölbaşı" / "Golbasi"
// Not: Adıyaman'da da bir Gölbaşı var; ADM1_NAME = Ankara filtresi onu dışarıda bırakır.

print('Bulunan ilçe kaydı (1 olmalı):', golbasi.size(), golbasi.aggregate_array('ADM2_NAME'));

// Yedek: GAUL'da bulunamazsa yaklaşık bir kutu kullan.
var yedekKutu = ee.Geometry.Rectangle([32.55, 39.45, 33.10, 39.85]);
var aoi = ee.Geometry(ee.Algorithms.If(golbasi.size().gt(0), golbasi.geometry(), yedekKutu));

// ---------------- 2) Sentinel-2 L2A, son 3 ay ----------------
var bitis = ee.Date(Date.now());
var baslangic = bitis.advance(-3, 'month');

var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterBounds(aoi)
  .filterDate(baslangic, bitis)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30))
  .map(function (img) {
    return img.set('tarih', img.date().format('YYYY-MM-dd'));
  });

// Her tarih için: o günkü karolar ilçeyi tamamen kaplıyor mu, ortalama bulut ne?
var tarihler = ee.List(s2.aggregate_array('tarih')).distinct();
var tarihTablosu = ee.FeatureCollection(tarihler.map(function (t) {
  var gun = s2.filter(ee.Filter.eq('tarih', t));
  return ee.Feature(null, {
    tarih: t,
    bulut: gun.aggregate_mean('CLOUDY_PIXEL_PERCENTAGE'),
    karo_sayisi: gun.size(),
    tam_kaplama: gun.geometry().contains(aoi, ee.ErrorMargin(100))
  });
}));
print('Aday tarihler (tarih, bulut %, tam kaplama):', tarihTablosu);

var adaylar = tarihTablosu.filter(ee.Filter.eq('tam_kaplama', true)).sort('bulut');
var enIyiTarih = ee.String(adaylar.first().get('tarih'));

var gunGoruntusu = s2.filter(ee.Filter.eq('tarih', enIyiTarih));
var rgb = gunGoruntusu.mosaic().select(['B4', 'B3', 'B2']).clip(aoi);

print('Seçilen Sentinel-2 görüntü tarihi:', enIyiTarih);
print('Kullanılan karolar (PRODUCT_ID):', gunGoruntusu.aggregate_array('PRODUCT_ID'));
print('Ortalama bulut oranı (%):', adaylar.first().get('bulut'));

// ---------------- 3) Harita + tarih etiketi ----------------
var vis = {bands: ['B4', 'B3', 'B2'], min: 0, max: 3000, gamma: 1.2};
Map.centerObject(aoi, 11);
Map.setOptions('SATELLITE');
Map.addLayer(rgb, vis, 'Sentinel-2 RGB (B4,B3,B2)');
var sinir = ee.Image().byte().paint({featureCollection: ee.FeatureCollection([ee.Feature(aoi)]), color: 1, width: 2});
Map.addLayer(sinir, {palette: ['yellow']}, 'Gölbaşı ilçe sınırı');

var etiket = ui.Label({
  value: 'Yükleniyor…',
  style: {fontWeight: 'bold', fontSize: '14px', padding: '6px', backgroundColor: 'rgba(255,255,255,0.85)'}
});
var panel = ui.Panel({widgets: [etiket], style: {position: 'top-left'}});
Map.add(panel);

enIyiTarih.evaluate(function (t) {
  if (!t) {
    etiket.setValue('Uygun tarih bulunamadı: bulut eşiğini (30) artır veya tarih aralığını genişlet.');
    return;
  }
  etiket.setValue('Gölbaşı, Ankara – Sentinel-2 L2A gerçek renk (B4/B3/B2)\n' +
                  'Görüntü tarihi: ' + t + '  |  Çözünürlük: 10 m');
  etiket.style().set('whiteSpace', 'pre');

  // ---------------- 4) Dışa aktarım (dosya adında tarih) ----------------
  var ad = 'Golbasi_Sentinel2_RGB_' + t;
  // a) Analiz için: 10 m GeoTIFF (ham yansıma değerleri, B4/B3/B2)
  Export.image.toDrive({
    image: rgb.toUint16(),
    description: ad + '_raw',
    folder: 'CME434_GEE',
    fileNamePrefix: ad + '_raw',
    region: aoi,
    scale: 10,
    crs: 'EPSG:32636',      // UTM 36N (Ankara)
    maxPixels: 1e10
  });
  // b) Rapor/görsel için: 8-bit renkli GeoTIFF (vis ayarları uygulanmış)
  Export.image.toDrive({
    image: rgb.visualize(vis),
    description: ad + '_vis',
    folder: 'CME434_GEE',
    fileNamePrefix: ad + '_vis',
    region: aoi,
    scale: 10,
    crs: 'EPSG:32636',
    maxPixels: 1e10
  });

  // c) Hızlı önizleme PNG linki (rapora koymak için)
  print('PNG önizleme linki:', rgb.visualize(vis).getThumbURL({
    region: aoi.bounds(), dimensions: 1600, format: 'png'
  }));
});
