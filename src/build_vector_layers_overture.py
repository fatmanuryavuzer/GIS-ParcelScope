"""Build the vector layers in data/osm/ from Overture Maps (release 2026-11-18.0).

Overture base layers (roads, transit stops, land use, water) are derived from
OpenStreetMap; schools, hospitals and shops come from Overture Places.
Used because the public Overpass API was rate-limited from Google Colab.
Run:  python src/build_vector_layers_overture.py   (needs pyarrow, geopandas)
"""
import pyarrow.fs as fs, pyarrow.dataset as ds, pyarrow.parquet as pq, os
R = 'overturemaps-us-west-2/release/2026-11-18.0'
W, S, E, N = 32.44, 39.33, 33.00, 39.90
OUT = os.path.join(os.path.dirname(__file__), '..', 'data', 'osm')
os.makedirs(OUT, exist_ok=True)
s3 = fs.S3FileSystem(anonymous=True, region='us-west-2',
                     proxy_options=os.environ.get('HTTPS_PROXY') or None)
flt = (ds.field('bbox', 'xmin') < E) & (ds.field('bbox', 'xmax') > W) & \
      (ds.field('bbox', 'ymin') < N) & (ds.field('bbox', 'ymax') > S)
SRC = [('base', 'infrastructure', 'id,geometry,subtype,class,names,bbox'),
       ('base', 'land_use', 'id,geometry,subtype,class,names,bbox'),
       ('base', 'water', 'id,geometry,subtype,class,names,bbox'),
       ('transportation', 'segment', 'id,geometry,subtype,class,names,bbox'),
       ('places', 'place', 'id,geometry,basic_category,confidence,names,bbox')]
for theme, ty, cols in SRC:
    if not os.path.exists(f'{ty}.parquet'):
        d = ds.dataset(f'{R}/theme={theme}/type={ty}', filesystem=s3, format='parquet')
        pq.write_table(d.to_table(filter=flt, columns=cols.split(',')), f'{ty}.parquet')

import geopandas as gpd, pyarrow.parquet as pq, shapely, pandas as pd, os
from shapely.geometry import box
reg=box(W,S,E,N)
def load(ty, cols):
    t=pq.read_table(f'{ty}.parquet').to_pandas()
    t['name']=t['names'].apply(lambda n: (n or {}).get('primary') or '')
    g=gpd.GeoDataFrame(t[cols+['name']], geometry=shapely.from_wkb(t['geometry']), crs=4326)
    return g[g.intersects(reg)]
inf=load('infrastructure',['id','subtype','class']); lu=load('land_use',['id','subtype','class'])
wa=load('water',['id','subtype','class']); seg=load('segment',['id','subtype','class'])
pl=load('place',['id','basic_category','confidence']); pl=pl[pl.confidence>=0.5]
def P(cats): return pl[pl.basic_category.isin(cats)].rename(columns={'basic_category':'class'})
L={
 'main_roads': seg[(seg.subtype=='road')&seg['class'].isin(['motorway','trunk','primary','secondary'])],
 'public_transport': inf[(inf.subtype=='transit')&inf['class'].isin(['bus_stop','bus_station','railway_station','subway_station','stop_position','platform'])],
 'schools': pd.concat([P(['elementary_school','middle_school','high_school','preschool','college_university']), lu[lu['class']=='school']]),
 'hospitals': P(['hospital','primary_care_or_general_clinic','pediatric_clinic','medical_service']),
 'parks': lu[lu['class'].isin(['park','playground'])],
 'lakes': wa[wa.subtype.isin(['lake','water','reservoir','pond']) & ~wa['class'].isin(['wastewater','swimming_pool']) & wa.geom_type.isin(['Polygon','MultiPolygon'])],
 'rivers': wa[wa.subtype.isin(['river','stream','canal']) & wa.geom_type.isin(['LineString','MultiLineString'])],
 'shops': P(['food_and_beverage_store','convenience_store','superstore','department_store','shopping_mall','warehouse_club_store','discount_store','market','farmers_market']),
}
for k,g in L.items():
    g=gpd.GeoDataFrame(g[['id','class','name','geometry']].reset_index(drop=True),crs=4326)
    g['source']='Overture Maps 2026-11-18.0'
    p=os.path.join(OUT, f'{k}.gpkg')
    if os.path.exists(p): os.remove(p)
    g.to_file(p,driver='GPKG'); print(k,len(g),g.geom_type.value_counts().to_dict(),round(os.path.getsize(p)/1e6,2),'MB')
