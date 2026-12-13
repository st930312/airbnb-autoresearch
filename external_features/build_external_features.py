#!/usr/bin/env python3
"""External feature linkage. No model fit, no label use (train price never read as feature;
valid/test only X). Definitions follow EXTERNAL_RAW_ROW_MAPPING.md."""
import csv, gzip, json, math, os, struct, zipfile, io
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree

BASE=os.path.expanduser('~/workspace/airbnb-autoresearch-prepared')
EXT=f'{BASE}/external'; OUT=f'{BASE}/external_features'
R=6371008.8; COS=math.cos(math.radians(40.7))
def xy(lat,lon): return np.column_stack([np.radians(lon)*R*COS, np.radians(lat)*R])
def fnum(v):
    try:
        x=float(v); return x if math.isfinite(x) else np.nan
    except: return np.nan

# listings (X only; train price column deliberately not used)
splits={}
for name,fn in [('train','train.csv'),('valid','valid_X.csv'),('test','test_X.csv')]:
    rows=list(csv.DictReader(open(f'{BASE}/prepared/{fn}',newline='',encoding='utf-8')))
    splits[name]=rows
allrows=[r for s in splits.values() for r in s]
ids=[r['id'] for r in allrows]
lat=np.array([fnum(r['latitude']) for r in allrows]); lon=np.array([fnum(r['longitude']) for r in allrows])
P=xy(lat,lon); N=len(allrows)
F={}  # feature -> array
def put(name,arr): F[name]=np.asarray(arr,dtype=float)
def tree(lat_,lon_): return cKDTree(xy(np.asarray(lat_,float),np.asarray(lon_,float)))
def nearest(t): return t.query(P)[0]
def ball(t,r): return t.query_ball_point(P,r)

# ---------- ACS: shapefile point-in-polygon ----------
def read_shp_dbf(zpath):
    z=zipfile.ZipFile(zpath)
    shp=z.read('tl_2023_36_tract.shp'); dbf=z.read('tl_2023_36_tract.dbf')
    # dbf
    nrec=struct.unpack('<I',dbf[4:8])[0]; hlen=struct.unpack('<H',dbf[8:10])[0]; rlen=struct.unpack('<H',dbf[10:12])[0]
    fields=[]; off=32
    while dbf[off]!=0x0D:
        fields.append((dbf[off:off+11].split(b'\0')[0].decode(),dbf[off+16])); off+=32
    recs=[]
    for i in range(nrec):
        rec=dbf[hlen+i*rlen:hlen+(i+1)*rlen]; pos=1; d={}
        for nm,ln in fields:
            d[nm]=rec[pos:pos+ln].decode('utf-8','ignore').strip(); pos+=ln
        recs.append(d)
    # shp polygons (type 5)
    polys=[]; pos=100
    while pos<len(shp):
        _,clen=struct.unpack('>ii',shp[pos:pos+8]); content=shp[pos+8:pos+8+clen*2]; pos+=8+clen*2
        stype=struct.unpack('<i',content[0:4])[0]
        if stype==0: polys.append([]); continue
        nparts,npoints=struct.unpack('<ii',content[36:44])
        parts=struct.unpack(f'<{nparts}i',content[44:44+4*nparts])
        pts=np.frombuffer(content,dtype='<f8',count=npoints*2,offset=44+4*nparts).reshape(-1,2)
        rings=[]
        for j in range(nparts):
            a=parts[j]; b=parts[j+1] if j+1<nparts else npoints
            rings.append(pts[a:b])  # lon,lat
        polys.append(rings)
    return recs,polys

recs,polys=read_shp_dbf(f'{EXT}/acs/tl_2023_36_tract.zip')
nyc={'36005','36047','36061','36081','36085'}
tracts=[]
for rec,rings in zip(recs,polys):
    if rec['STATEFP']+rec['COUNTYFP'] in nyc:
        allpts=np.vstack(rings) if rings else np.zeros((0,2))
        tracts.append((rec['GEOID'],rings,allpts.min(0),allpts.max(0),fnum(rec['INTPTLAT']),fnum(rec['INTPTLON'])))
print('tracts',len(tracts))
# grid index on bbox
grid=defaultdict(list); CELL=0.02
for ti,(g,rings,mn,mx,ila,ilo) in enumerate(tracts):
    for gx in range(int(mn[0]//CELL),int(mx[0]//CELL)+1):
        for gy in range(int(mn[1]//CELL),int(mx[1]//CELL)+1):
            grid[(gx,gy)].append(ti)
def pip(px,py,rings):
    inside=False
    for ring in rings:
        x=ring[:,0]; y=ring[:,1]
        # ray casting vectorized per ring
        cond=((y[:-1]>py)!=(y[1:]>py))
        xint=np.where(cond,(x[1:]-x[:-1])*(py-y[:-1])/np.where(y[1:]==y[:-1],np.nan,y[1:]-y[:-1])+x[:-1],np.nan)
        inside ^= (np.nansum((xint>px)&cond)%2==1)
    return inside
geoid=[None]*N
for i in range(N):
    for ti in grid.get((int(lon[i]//CELL),int(lat[i]//CELL)),[]):
        g,rings,mn,mx,_,_=tracts[ti]
        if mn[0]<=lon[i]<=mx[0] and mn[1]<=lat[i]<=mx[1] and pip(lon[i],lat[i],rings):
            geoid[i]=g; break
acs={r['GEOID']:r for r in csv.DictReader(open(f'{EXT}/acs/acs_2018_2022_5yr.csv'))}
def acsval(g,col):
    if g is None or g not in acs: return np.nan
    v=fnum(acs[g][col]); return v if v>=0 else np.nan
put('acs_median_rent',[acsval(g,'B25064_001E') for g in geoid])
put('acs_median_income',[acsval(g,'B19013_001E') for g in geoid])
put('acs_median_home_value',[acsval(g,'B25077_001E') for g in geoid])
tot=np.array([acsval(g,'B25003_001E') for g in geoid]); rent=np.array([acsval(g,'B25003_003E') for g in geoid])
put('acs_renter_share',np.where(tot>0,rent/tot,np.nan))
# 500m distance-weighted rent over tract internal points, w=1/(d+100)
tlat=np.array([t[4] for t in tracts]); tlon=np.array([t[5] for t in tracts])
trent=np.array([acsval(t[0],'B25064_001E') for t in tracts])
tt=tree(tlat,tlon); dw=np.full(N,np.nan)
for i,idxs in enumerate(ball(tt,500)):
    idxs=[j for j in idxs if not np.isnan(trent[j])]
    if idxs:
        d=np.linalg.norm(P[i]-xy(tlat[idxs],tlon[idxs]),axis=1); w=1/(d+100)
        dw[i]=np.sum(w*trent[idxs])/np.sum(w)
put('acs_rent_dw500',dw)
print('acs matched',sum(g is not None for g in geoid))

# ---------- Subway ----------
ent=[r for r in csv.DictReader(open(f'{EXT}/subway/mta_subway_entrances_exits_2024.csv')) if r['Entry Allowed']=='YES']
elat=[fnum(r['Entrance Latitude']) for r in ent]; elon=[fnum(r['Entrance Longitude']) for r in ent]
et=tree(elat,elon); nd=nearest(et)
put('subway_nearest_entrance_log_m',np.log1p(nd)); put('subway_nearest_entrance_m',nd)
c500=np.zeros(N); r500=np.zeros(N); c1000=np.zeros(N)
for i,idxs in enumerate(ball(et,1000)):
    d=np.linalg.norm(P[i]-xy(np.array(elat)[idxs],np.array(elon)[idxs]),axis=1) if idxs else np.array([])
    i500=[j for j,dd in zip(idxs,d) if dd<=500]
    c500[i]=len({ent[j]['Complex ID'] for j in i500})
    routes=set()
    for j in i500: routes.update(ent[j]['Daytime Routes'].split())
    r500[i]=len(routes); c1000[i]=len({ent[j]['Complex ID'] for j in idxs})
put('subway_complex_500m',c500); put('subway_routes_500m',r500); put('subway_complex_1000m',c1000)
# CBD distance: Times Square centroid 40.7580,-73.9855 (defined constant, documented)
put('cbd_distance_m',np.linalg.norm(P-xy(np.array([40.7580]),np.array([-73.9855]))[0],axis=1))

# ---------- Parks / shoreline: segment distance via grid ----------
def segments_from_geojson(path,filterfn=None):
    d=json.load(open(path)); feats=[]
    for f in d['features']:
        if filterfn and not filterfn(f['properties']): continue
        geom=f['geometry']; coords=geom['coordinates']; typ=geom['type']
        lines=[]
        if typ=='MultiPolygon':
            for poly in coords:
                for ring in poly: lines.append(ring)
        elif typ=='Polygon':
            lines=coords
        elif typ=='MultiLineString': lines=coords
        elif typ=='LineString': lines=[coords]
        segs=[]
        for line in lines:
            a=np.array(line,float)
            if len(a)>=2: segs.append(np.column_stack([a[:-1],a[1:]]))  # lon1 lat1 lon2 lat2
        feats.append((f['properties'],np.vstack(segs) if segs else np.zeros((0,4))))
    return feats

class SegIndex:
    def __init__(self,feats):
        self.feats=feats; self.grid=defaultdict(list); self.cell=1000.0
        for fi,(props,segs) in enumerate(feats):
            if len(segs)==0: continue
            p1=xy(segs[:,1],segs[:,0]); p2=xy(segs[:,3],segs[:,2])
            mn=np.minimum(p1,p2); mx=np.maximum(p1,p2)
            # insert feature into cells overlapped by its bbox (capped)
            fmn=mn.min(0); fmx=mx.max(0)
            for gx in range(int(fmn[0]//self.cell),int(fmx[0]//self.cell)+1):
                for gy in range(int(fmn[1]//self.cell),int(fmx[1]//self.cell)+1):
                    self.grid[(gx,gy)].append(fi)
            feats[fi]=(props,segs,p1,p2)
    def dist_to(self,fi,pt):
        props,segs,p1,p2=self.feats[fi]
        ab=p2-p1; t=np.clip(np.sum((pt-p1)*ab,axis=1)/np.maximum(np.sum(ab*ab,axis=1),1e-9),0,1)
        proj=p1+t[:,None]*ab
        return np.linalg.norm(pt-proj,axis=1).min()
    def nearest(self,pt,pred=lambda props:True):
        gx,gy=int(pt[0]//self.cell),int(pt[1]//self.cell)
        best=np.inf; seen=set()
        for ring in range(0,60):
            cand=[]
            for dx in range(-ring,ring+1):
                for dy in range(-ring,ring+1):
                    if max(abs(dx),abs(dy))!=ring: continue
                    cand+=self.grid.get((gx+dx,gy+dy),[])
            for fi in cand:
                if fi in seen: continue
                seen.add(fi)
                if pred(self.feats[fi][0]):
                    best=min(best,self.dist_to(fi,pt))
            if best<ring*self.cell: break
        return best
    def within(self,pt,r,pred=lambda props:True):
        gx,gy=int(pt[0]//self.cell),int(pt[1]//self.cell)
        k=int(r//self.cell)+1; out=[]
        cand=set()
        for dx in range(-k,k+1):
            for dy in range(-k,k+1): cand.update(self.grid.get((gx+dx,gy+dy),[]))
        for fi in cand:
            if pred(self.feats[fi][0]) and self.dist_to(fi,pt)<=r: out.append(fi)
        return out

def acq_ok(p):
    d=(p.get('acquisitiondate') or '')[:10]
    return (not d) or d<='2024-12-31'
parks=segments_from_geojson(f'{EXT}/parks/nyc_parks_properties.geojson',acq_ok)
pidx=SegIndex(parks)
def acres(p): return fnum(p.get('acres')) or 0
park1=np.zeros(N); parkbig=np.zeros(N); parkarea=np.zeros(N)
for i in range(N):
    park1[i]=pidx.nearest(P[i],lambda p:acres(p)>=1)
    parkbig[i]=pidx.nearest(P[i],lambda p:acres(p)>=10)
    parkarea[i]=sum(acres(parks[fi][0]) for fi in pidx.within(P[i],500))
    if i%5000==0: print('parks',i)
put('park_nearest_ge1acre_m',park1); put('park_nearest_ge10acre_m',parkbig)
put('park_area_500m_log_acres',np.log1p(parkarea))
shore=segments_from_geojson(f'{EXT}/parks/nyc_planimetric_shoreline.geojson')
sidx=SegIndex(shore)
put('shoreline_nearest_m',[sidx.nearest(P[i]) for i in range(N)])
print('parks done')

# ---------- point-count families ----------
def counts(lat_,lon_,r,weights=None):
    t=tree(lat_,lon_); out=np.zeros(N)
    for i,idxs in enumerate(ball(t,r)):
        out[i]=sum(weights[j] for j in idxs) if weights is not None else len(idxs)
    return out,t

nypd=list(csv.DictReader(open(f'{EXT}/nypd/nypd_2023.csv')))
for cat,col in [('FELONY','nypd_felony_500m_log1p'),('MISDEMEANOR','nypd_misdemeanor_500m_log1p')]:
    sub=[r for r in nypd if r['law_cat_cd']==cat and fnum(r['latitude'])>0]
    c,_=counts([fnum(r['latitude']) for r in sub],[fnum(r['longitude']) for r in sub],500)
    put(col,np.log1p(c))

rest={}
for r in csv.DictReader(open(f'{EXT}/restaurants/dohmh_restaurant_inspections_le2023.csv')):
    if r['inspection_date'].startswith('1900') or not (fnum(r['latitude'])>0): continue
    k=r['camis']
    if k not in rest or r['inspection_date']>rest[k]['inspection_date']: rest[k]=r
rest=list(rest.values()); print('restaurants dedup',len(rest))
c,_=counts([fnum(r['latitude']) for r in rest],[fnum(r['longitude']) for r in rest],500)
put('restaurants_500m_log1p',np.log1p(c))

# employment + xwalk (also zcta for zillow)
xw={}
with gzip.open(f'{EXT}/employment/ny_xwalk.csv.gz','rt') as fh:
    for r in csv.DictReader(fh):
        if r['cty'] in nyc: xw[r['tabblk2020']]=r
blocks=[]; jobs=[]
with gzip.open(f'{EXT}/employment/ny_wac_S000_JT00_2021.csv.gz','rt') as fh:
    for r in csv.DictReader(fh):
        if r['w_geocode'] in xw:
            blocks.append(xw[r['w_geocode']]); jobs.append(fnum(r['C000']))
blat=np.array([fnum(b['blklatdd']) for b in blocks]); blon=np.array([fnum(b['blklondd']) for b in blocks])
c,bt=counts(blat,blon,500,weights=jobs); put('employment_500m_log1p',np.log1p(c))
# zillow via nearest block zcta (documented definition; no ZCTA boundary file)
_,nearest_block=bt.query(P)
zcta=[blocks[j]['zcta'] for j in nearest_block]
zori={r['RegionName']:r for r in csv.DictReader(open(f'{EXT}/zillow/zori_zip_nyc_counties.csv'))}
zv=np.array([fnum(zori[z]['2023-12-31']) if z in zori else np.nan for z in zcta])
zv22=np.array([fnum(zori[z]['2022-12-31']) if z in zori else np.nan for z in zcta])
put('zori_2023_12',zv); put('zori_yoy',np.where((zv22>0)&~np.isnan(zv),zv/zv22-1,np.nan))

# bus / ferry
bus={}
for r in csv.DictReader(open(f'{EXT}/bus_ferry/mta_bus_stops_2023-12-31_slice.csv')):
    bus[r['stop_id']]=(fnum(r['latitude']),fnum(r['longitude']))
buslat=[v[0] for v in bus.values()]; buslon=[v[1] for v in bus.values()]
bust=tree(buslat,buslon); put('bus_nearest_stop_m',nearest(bust))
c,_=counts(buslat,buslon,500); put('bus_stops_500m',c)
z=zipfile.ZipFile(f'{EXT}/bus_ferry/nyc_ferry_gtfs.zip')
ferry=list(csv.DictReader(io.TextIOWrapper(z.open('stops.txt'),encoding='utf-8')))
ft=tree([fnum(r['stop_lat']) for r in ferry],[fnum(r['stop_lon']) for r in ferry])
put('ferry_nearest_m_vintage2026',nearest(ft))

# landmarks
lm=[r for r in csv.DictReader(open(f'{EXT}/landmarks/lpc_designated_calendared_buildings_sites.csv'))
    if r['status']=='DESIGNATED' and (r['desdate'] or '')[:10]<='2023-12-31' and fnum(r['latitude'])>0]
print('landmarks',len(lm))
lmt=tree([fnum(r['latitude']) for r in lm],[fnum(r['longitude']) for r in lm])
put('landmark_nearest_m',nearest(lmt))
c,_=counts([fnum(r['latitude']) for r in lm],[fnum(r['longitude']) for r in lm],500)
put('landmarks_500m_log1p',np.log1p(c))

# DOF: no PLUTO coordinates -> explicit missing columns
put('dof_median_sale_500m_log',np.full(N,np.nan))
put('dof_sales_500m_log1p',np.full(N,np.nan))

# airbnb_alt id linkage (historical values only; no target price)
for yr,fn in [('2023','AB_US_2023_NYC_extract.csv'),('2019','AB_NYC_2019_hf_gradio.csv')]:
    hist={}
    for r in csv.DictReader(open(f'{EXT}/airbnb_alt/{fn}')):
        hist[r['id']]=r
    matched=np.array([1.0 if i in hist else 0.0 for i in ids])
    put(f'alt{yr}_matched',matched)
    hp=np.array([fnum(hist[i]['price']) if i in hist else np.nan for i in ids])
    put(f'alt{yr}_hist_price_log',np.where(hp>0,np.log(hp),np.nan))
    put(f'alt{yr}_hist_reviews',np.array([fnum(hist[i]['number_of_reviews']) if i in hist else np.nan for i in ids]))
    put(f'alt{yr}_hist_min_nights',np.array([fnum(hist[i]['minimum_nights']) if i in hist else np.nan for i in ids]))
    put(f'alt{yr}_hist_reviews_per_month',np.array([fnum(hist[i]['reviews_per_month']) if i in hist else np.nan for i in ids]))
    print(yr,'matched',matched.mean())

# write per split
cols=['id']+list(F.keys())
start=0
for name,rows in splits.items():
    idx=range(start,start+len(rows)); start+=len(rows)
    with open(f'{OUT}/external_features_{name}.csv','w',newline='') as fh:
        w=csv.writer(fh); w.writerow(cols)
        for i in idx:
            w.writerow([ids[i]]+[('' if np.isnan(F[c][i]) else f'{F[c][i]:.6g}') for c in cols[1:]])
    print(name,len(rows))
json.dump({'columns':cols,'n':{k:len(v) for k,v in splits.items()}},open(f'{OUT}/columns.json','w'),indent=1)
# example listing row for report
ex='1000041661179181846'
if ex in ids:
    i=ids.index(ex); print('EXAMPLE',{c:(None if np.isnan(F[c][i]) else round(float(F[c][i]),4)) for c in cols[1:]})
