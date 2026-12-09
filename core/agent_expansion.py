"""Exploratory features for the second adaptive tranche."""
from collections import Counter
from math import log1p, nan
import re


def scalar(rows, mode):
    from core.agent_features import number
    def transform(row, training):
        if mode == "lexical":
            tokens = re.findall(r"[^\W\d_]+", row["name"].casefold())
            return len(set(tokens))/len(tokens) if len(tokens)>=3 else nan
        if mode == "stale":
            total, recent = number(row["number_of_reviews"]), number(row["number_of_reviews_ltm"])
            return log1p(total)*(recent==0) if total is not None and recent is not None and 0<=recent<=total else nan
        raise ValueError(mode)
    return transform


def coordinate_repetition(rows):
    from core.agent_features import number
    def cell(row):
        lat,lon=(number(row[k]) for k in ("latitude","longitude"))
        return (round(lat,4),round(lon,4)) if lat is not None and lon is not None else None
    sizes = Counter(c for row in rows if (c:=cell(row)) is not None)
    return lambda row,t: log1p(sizes[c]-int(t)) if (c:=cell(row)) is not None else nan


def local_profile(rows, mode):
    from core.agent_features import number

    def group(row):
        if mode=="host":
            return row["neighbourhood"],row["room_type"]
        if mode=="license":
            a,b=number(row["latitude"]),number(row["longitude"])
            return (int(a//.01),int(b//.01)) if a is not None and b is not None else None
        return row["neighbourhood"]

    def observation(row):
        if mode=="host":
            h=number(row["calculated_host_listings_count"])
            return h>=5 if h is not None and h>=1 else None
        if mode=="license":
            label=row["license"].strip().casefold()
            return label!="no license" if label else None
        return row["room_type"] or None

    total, peers, counts, local = Counter(),Counter(),Counter(),Counter()
    for row in rows:
        key, val=group(row),observation(row)
        if val is not None:
            total[val]+=1
            if mode=="host":
                peers[row["room_type"],val]+=1
            if key is not None:
                counts[key]+=1
                local[key,val]+=1

    def transform(row, training):
        key, own=group(row),observation(row)
        if key is None:
            return nan
        offset=int(training and own is not None)
        if mode!="mix":
            if mode=="host":
                room=row["room_type"]
                support=sum(peers[room,k] for k in (True,False))
                positive=peers[room,True]
            else:
                support=0
            if support<=offset:
                support,positive=sum(total.values()),total[True]
            prior=(positive-offset*(own is True))/max(1,support-offset)
            return (local[key,True]-offset*(own is True)+10*prior)/(counts[key]-offset+10)
        n=max(1,sum(total.values())-offset)
        return 1-sum(((local[key,k]-offset*(own==k)+10*(v-offset*(own==k))/n)/
                      (counts[key]-offset+10))**2 for k,v in total.items())
    return transform


OPERATORS={
 "agent_title_lexical_v1":(("name",),scalar,("lexical",)),
 "agent_stale_history_v1":(("number_of_reviews","number_of_reviews_ltm"),scalar,("stale",)),
 "agent_coordinate_repetition_v1":(("latitude","longitude"),coordinate_repetition,()),
 "agent_neighborhood_host_mix_v1":(("neighbourhood","room_type","calculated_host_listings_count"),local_profile,("host",)),
 "agent_cell_license_mix_v1":(("latitude","longitude","license"),local_profile,("license",)),
 "agent_neighborhood_diversity_v1":(("neighbourhood","room_type"),local_profile,("mix",)),
}


def stay_positive(rows):
    from core.agent_context import nearby_stay_deviation
    feature = nearby_stay_deviation(rows,30,2000,10)
    return lambda row,training: log1p(max(0,feature(row,training)))


def entire_bath_surplus(rows):
    from core.agent_features import number

    def transform(row,_):
        baths=number(row["baths"])
        bedrooms=0 if row["bedrooms"].strip()=="Studio" else number(row["bedrooms"])
        return log1p(max(0,baths-bedrooms)) if row["room_type"]=="Entire home/apt" and None not in (baths,bedrooms) else 0.0
    return transform


def review_window(rows, days):
    from core.agent_continuation import review_age
    age = review_age(rows,0)
    return lambda row,t: float(age(row,t)<=log1p(days))


OPERATORS.update({
 "agent_stay_positive_v1":(("latitude","longitude","room_type","minimum_nights"),stay_positive,()),
 "agent_entire_bath_surplus_v1":(("baths","bedrooms","room_type"),entire_bath_surplus,()),
 "agent_recent_90_v1":(("last_review",),review_window,(90,)),
})


def supplemental(rows, mode):
    from datetime import date
    from core.agent_features import number
    import unicodedata
    def parse(r):
        try:
            return date.fromisoformat(r["last_review"])
        except ValueError:
            return None
    latest=max((d for r in rows if (d:=parse(r)) is not None),default=None) if mode=="closed_recent" else None

    def transform(row, _):
        if mode=="calendar_extreme":
            a=number(row["availability_365"])
            return abs(a-182.5)/182.5 if a is not None and 0<=a<=365 else nan
        if mode=="review_weekend":
            d=parse(row)
            return float(d.weekday()>=5) if d else nan
        if mode=="title_separators":
            label=unicodedata.normalize("NFKC",row["name"])
            return sum(char in "|/•–—:" for char in label) if label.strip() else nan
        if mode=="review_months":
            n,m=(number(row[k]) for k in ("number_of_reviews","reviews_per_month"))
            return log1p(n/m) if n is not None and n>0 and m is not None and m>0 else nan
        if mode=="closed_recent":
            d=parse(row)
            n=number(row["number_of_reviews"]) or 0
            return float(d is not None and latest is not None and 0<=(latest-d).days<=30 and n>=5
                         and number(row["availability_365"])==0)
        if mode=="gated_bath":
            beds,baths=(number(row[k]) for k in ("beds","baths"))
            return float(row["room_type"]=="Entire home/apt" and beds>=4 and baths<=1) if None not in (beds,baths) else nan
        raise ValueError(mode)
    return transform


def relative_borough_longitude(rows):
    from core.agent_features import number
    from collections import defaultdict
    from statistics import median, quantiles
    groups=defaultdict(list)
    for row in rows:
        value=number(row["longitude"])
        if value is not None:
            groups[row["neighbourhood_group"]].append(value)
    stats={}
    for key, values in groups.items():
        if len(values)>1:
            q1,_,q3=quantiles(values,n=4,method="inclusive")
            stats[key]=(median(values),q3-q1)
    def transform(row,_):
        value=number(row["longitude"])
        med,spread=stats.get(row["neighbourhood_group"],(0,0))
        return (value-med)/spread if value is not None and spread>0 else nan
    return transform


def neighbor_concentration(rows):
    from math import expm1,log
    from core.agent_exploration import density
    from core.agent_features import point
    small,large=density(rows,5),density(rows,20)
    return lambda row,t: log((expm1(small(row,t))+.05)/(expm1(large(row,t))+.05)) if point(row) else 0


def absolute_stay_gap(rows):
    from math import expm1,copysign
    from core.agent_features import number
    from core.agent_context import nearby_stay_deviation
    fitted=nearby_stay_deviation(rows,30,2000,10)
    def transform(row,t):
        value=number(row["minimum_nights"])
        if value is None or value<0: return 0.0
        gap=value-expm1(log1p(value)-fitted(row,t))
        return copysign(log1p(abs(gap)),gap)
    return transform


OPERATORS.update({
 "agent_borough_eastness_v1":(("longitude","neighbourhood_group"),relative_borough_longitude,()),
 "agent_neighbor_concentration_v1":(("latitude","longitude","room_type"),neighbor_concentration,()),
 "agent_absolute_stay_gap_v1":(("latitude","longitude","room_type","minimum_nights"),absolute_stay_gap,()),
})
for name, fields in {
 "calendar_extreme":("availability_365",), "review_weekend":("last_review",), "title_separators":("name",),
 "review_months":("number_of_reviews","reviews_per_month"), "closed_recent":("availability_365","last_review","number_of_reviews"),
 "gated_bath":("beds","baths","room_type"),
}.items():
    OPERATORS[f"agent_{name}_v1"]=(fields,supplemental,(name,))


def coarse_status(row):
    value = " ".join(row["license"].casefold().split())
    if not value: return None
    if value in {"no license","unlicensed","not licensed"}: return "unlicensed"
    if re.search(r"\bexempt(?:ion)?\b|\bnot required\b",value): return "exempt"
    return "reported"


def coarse_aggregate(rows, mode):
    from math import log
    from core.agent_features import number

    def key(row):
        if mode in {"entropy","centered"}:
            lat,lon=(number(row[k]) for k in ("latitude","longitude"))
            return (int(lat//.01),int(lon//.01)) if lat is not None and lon is not None else None
        return (row["neighbourhood"] if mode=="agreement" else row["neighbourhood_group"],row["room_type"])

    totals, local, sizes, room, borough = Counter(),Counter(),Counter(),Counter(),Counter()
    for row in rows:
        state=coarse_status(row)
        if state is None: continue
        k=key(row)
        totals[state]+=1
        room[row.get("room_type",""),state]+=1
        if "neighbourhood_group" in row:
            borough[(row["neighbourhood_group"],row["room_type"]),state]+=1
        if k is not None:
            sizes[k]+=1
            local[k,state]+=1

    def transform(row,is_train):
        k,state=key(row),coarse_status(row)
        if k is None: return nan
        offset=int(is_train and state is not None)
        n=sizes[k]-offset
        values={s:local[k,s]-offset*(state==s) for s in totals}
        if mode=="agreement":
            ordered=sorted(values,key=values.get,reverse=True)
            return float(state==ordered[0]) if n>=20 and state is not None and ordered and (len(ordered)==1 or values[ordered[0]]>values[ordered[1]]) else nan
        global_n=max(1,sum(totals.values())-offset)
        adjusted=[(v+10*(totals[s]-offset*(s==state))/global_n)/(n+10) for s,v in values.items()]
        if mode=="entropy":
            return -sum(v*log(v) for v in adjusted if v>0)
        for bucket,lookup in (((row["neighbourhood_group"],row["room_type"]),borough),(row["room_type"],room)):
            group={s:lookup[bucket,s]-offset*(state==s) for s in totals}
            count=sum(group.values())
            if count>=20:
                prior=sum(v for s,v in group.items() if s!="unlicensed")/count
                break
        else:
            prior=1-(totals["unlicensed"]-offset*(state=="unlicensed"))/global_n
        if mode=="borough":
            return prior
        return sum(v for s,v in zip(values,adjusted) if s!="unlicensed")-prior
    return transform


def license_interaction(rows):
    local=local_profile(rows,"license")
    statuses=[coarse_status(row) for row in rows if coarse_status(row) is not None]
    n=len(statuses)
    successes=sum(s!="unlicensed" for s in statuses)
    def transform(row,t):
        state=coarse_status(row)
        known=int(t and state is not None)
        return local(row,t)*(float(state!="unlicensed")-(successes-known*(state!="unlicensed"))/max(1,n-known)) if state is not None else 0
    return transform


def miscellaneous(rows, mode):
    from core.agent_features import number
    from datetime import date
    from calendar import isleap
    from math import cos,tau
    import unicodedata
    def transform(row,_):
        if mode=="season":
            try: d=date.fromisoformat(row["last_review"])
            except ValueError: return nan
            return cos(tau*(d.timetuple().tm_yday-1)/(365+isleap(d.year)))
        if mode=="title_word_length":
            words=re.findall(r"[^\W\d_]+",unicodedata.normalize("NFKC",row["name"]))
            return sum(map(len,words))/len(words) if words else nan
        a=number(row["availability_365"])
        if a is None or not 0<=a<=365: return nan
        return (a-182.5)/182.5 * (a<=30 or a>=335)
    return transform


def under_peer_stay(rows):
    from core.agent_features import number
    from core.agent_context import nearby_stay_deviation
    transform=nearby_stay_deviation(rows,30,2000,10)
    def operator(row,t):
        n=number(row["minimum_nights"])
        return float(n is not None and 0<n<=3 and transform(row,t)<0)
    return operator


OPERATORS.update({
 "agent_license_diversity_v1":(("latitude","longitude","license"),coarse_aggregate,("entropy",)),
 "agent_license_agreement_v1":(("neighbourhood","room_type","license"),coarse_aggregate,("agreement",)),
 "agent_borough_room_license_v1":(("neighbourhood_group","room_type","license"),coarse_aggregate,("borough",)),
 "agent_license_share_deviation_v1":(("latitude","longitude","neighbourhood_group","room_type","license"),coarse_aggregate,("centered",)),
 "agent_license_interaction_v1":(("latitude","longitude","license"),license_interaction,()),
 "agent_review_season_v1":(("last_review",),miscellaneous,("season",)),
 "agent_title_word_length_v1":(("name",),miscellaneous,("title_word_length",)),
 "agent_calendar_tail_side_v1":(("availability_365",),miscellaneous,("calendar_tail_side",)),
 "agent_under_peer_stay_v1":(("latitude","longitude","room_type","minimum_nights"),under_peer_stay,()),
})


def median_centered_license(rows):
    from core.agent_context import group_deviation
    fit = local_profile(rows,"license")
    def augment(r,t):
        return {**r,"share":fit(r,t)}
    deviation=group_deviation([augment(r,True) for r in rows],"share",
                             (("neighbourhood_group","room_type"),("room_type",)),30)
    return lambda row,t: deviation(augment(row,t),t)


def median_peer_stay(rows):
    from core.agent_features import number
    from core.agent_context import nearby_stay_deviation
    fit=nearby_stay_deviation(rows,30,2000,10)
    def transform(row,t):
        nights=number(row["minimum_nights"])
        return log1p(nights)-fit(row,t) if nights is not None and nights>=0 else nan
    return transform


def closing_layout(rows,mode):
    from core.agent_features import number
    def transform(row,_):
        beds,baths=(number(row[k]) if k in row else None for k in ("beds","baths"))
        b=0 if row["bedrooms"].strip()=="Studio" else number(row["bedrooms"])
        if b is None or b<0:return nan
        if mode=="large_entire":
            return float(b>=3 and baths is not None and baths>=2 and row["room_type"]=="Entire home/apt")
        if beds is None or beds<0:return nan
        if mode=="matched_beds":
            return log1p(min(beds,b)) if row["room_type"]=="Entire home/apt" else 0.0
        return max(0,b-beds)
    return transform


def title_property_leads(rows):
    import unicodedata
    aliases={"rental unit","home","condo","townhouse","loft","hotel","guest suite",
             "serviced apartment","boutique hotel","guesthouse"}
    def transform(row,_):
        title=" ".join(unicodedata.normalize("NFKC",row["name"]).casefold().split())
        return float(any(title==term or title.startswith(term+" ") for term in aliases)) if title else nan
    return transform


def borough_axis(rows):
    from core.agent_features import number
    import numpy as np
    from collections import defaultdict
    from math import cos,radians
    boroughs,neighborhoods=defaultdict(list),defaultdict(list)

    def position(row):
        a,b=(number(row[k]) for k in ("latitude","longitude"))
        return (a,b) if None not in (a,b) else None

    for row in rows:
        coord=position(row)
        if coord is not None:
            b=row["neighbourhood_group"]
            boroughs[b].append(coord)
            neighborhoods[b,row["neighbourhood"]].append(coord)
    axes={}
    for b, coords in boroughs.items():
        if len(coords)<20:continue
        matrix=np.array(coords)
        scale=cos(radians(np.median(matrix[:,0])))
        matrix[:,1]*=scale
        _,_,vectors=np.linalg.svd(matrix-matrix.mean(axis=0),full_matrices=False)
        axis=vectors[0]
        if axis[0]<0 or (axis[0]==0 and axis[1]<0):axis=-axis
        axes[b]=scale,axis
    medians={k:np.median(v,axis=0) for k,v in neighborhoods.items()}

    def transform(row,_):
        b=row["neighbourhood_group"]
        center=medians.get((b,row["neighbourhood"]))
        coord=position(row)
        if b not in axes or center is None or coord is None:return nan
        scale,axis=axes[b]
        return float((coord[0]-center[0])*axis[0]+(coord[1]-center[1])*axis[1]*scale)
    return transform


def calendar_room_delta(rows):
    from core.agent_context import group_deviation
    fitted=group_deviation(rows,"availability_365",(("room_type",),),20)
    return lambda row,t:fitted(row,t)/365


def overdue_review(rows):
    from core.agent_continuation import review_age
    from core.agent_features import number
    from math import expm1
    age=review_age(rows,0)
    def transform(row,t):
        rate=number(row["reviews_per_month"])
        elapsed=expm1(age(row,t))
        return log1p(max(0,elapsed*rate/30.4375-1)) if rate is not None and rate>0 and elapsed==elapsed else nan
    return transform


def rating_deficit(rows):
    from core.agent_context import group_deviation
    from core.agent_features import number
    score=group_deviation(rows,"rating",(("room_type",),),20)
    def transform(row,t):
        n=number(row["number_of_reviews"])
        return log1p(n)*max(0,-score(row,t)) if n is not None and n>=0 and number(row["rating"]) is not None else nan
    return transform


def property_review_share(rows):
    from core.agent_exploration import room_property_type
    from core.agent_continuation import review_age
    from core.agent_features import point
    from math import log1p
    from scipy.spatial import cKDTree
    from collections import defaultdict
    proxy=room_property_type(rows)
    age=review_age(rows,0)
    groups=defaultdict(list)
    states=[]
    for r in rows:
        a=age(r,True)
        if a!=a:continue
        status=a<=log1p(90)
        states.append(status)
        if (xyz:=point(r)) is not None:groups[proxy(r,True)].append((xyz,status))
    indices={k:cKDTree([xyz for xyz,_ in v]) for k,v in groups.items()}
    positives=sum(states)

    def transform(row,t):
        key=proxy(row,t); xyz=point(row)
        if xyz is None or key not in indices:return 0.0
        items=groups[key]
        k=min(len(items),20+int(t))
        order=indices[key].query(xyz,k=k)[1]
        outcomes=[items[int(i)][1] for i in (order if k>1 else [order])]
        own_age=age(row,True)
        if t and own_age==own_age:
            own=own_age<=log1p(90)
            if own in outcomes:outcomes.remove(own)
            else: outcomes=outcomes[:-1]
        if len(outcomes)<5:return 0.0
        offset=int(t and own_age==own_age)
        p=(positives-offset*(own_age<=log1p(90)))/max(1,len(states)-offset)
        return (sum(outcomes)+10*p)/(len(outcomes)+10)-p
    return transform


OPERATORS.update({
 "agent_median_centered_license_v1":(("latitude","longitude","license","neighbourhood_group","room_type"),median_centered_license,()),
 "agent_median_peer_stay_v1":(("latitude","longitude","room_type","minimum_nights"),median_peer_stay,()),
 "agent_matched_beds_v1":(("beds","bedrooms","room_type"),closing_layout,("matched_beds",)),
 "agent_large_entire_v1":(("baths","bedrooms","room_type"),closing_layout,("large_entire",)),
 "agent_bedroom_surplus_v1":(("beds","bedrooms"),closing_layout,("surplus",)),
 "agent_title_property_leads_v1":(("name",),title_property_leads,()),
 "agent_borough_axis_v1":(("latitude","longitude","neighbourhood_group","neighbourhood"),borough_axis,()),
 "agent_calendar_room_delta_v1":(("availability_365","room_type"),calendar_room_delta,()),
 "agent_overdue_review_v1":(("last_review","reviews_per_month"),overdue_review,()),
 "agent_rating_deficit_v1":(("rating","number_of_reviews","room_type"),rating_deficit,()),
 "agent_property_review_share_v1":(("latitude","longitude","room_type","name","last_review"),property_review_share,()),
})
