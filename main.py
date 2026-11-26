"""EnergyGuard v2 — FastAPI Backend with Multi-Feature ML, Patterns, Cost & Recommendations"""
import json,math
import numpy as np
import pandas as pd
from datetime import datetime,timedelta
from pathlib import Path
from collections import defaultdict
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List,Optional
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

app=FastAPI(title="EnergyGuard v2")

class DataPoint(BaseModel):
    ts:str; value:float; isInjected:Optional[bool]=False; injectedType:Optional[str]=None
class DetectRequest(BaseModel):
    data:List[DataPoint]; method:str="rolling_zscore"; sensitivity:float=0.05; window:int=24; profile:str="unknown"
class CostRequest(BaseModel):
    data:List[DataPoint]; rate:float=8.0; anomalyIndices:List[int]=[]
class PatternRequest(BaseModel):
    data:List[DataPoint]
class RecommendationRequest(BaseModel):
    data:List[DataPoint]; anomalies:list=[]; stats:dict={}; profile:str="unknown"

def generate_synthetic_data(profile,hours=168):
    data=[];now=datetime.now().replace(minute=0,second=0,microsecond=0);start=now-timedelta(hours=hours);rng=np.random.default_rng(42)
    P={"industrial":dict(base=500,amp=100,wknd=.9,noise=20,ar=.04),"office":dict(base=150,amp=200,wknd=.3,noise=10,ar=.03),"residential":dict(base=40,amp=30,wknd=1.05,noise=5,ar=.025)}
    p=P.get(profile,P["residential"]);na=max(4,int(hours/24*p["ar"]*24));ai=set(rng.choice(hours,size=min(na,hours),replace=False))
    for i in range(hours):
        ts=start+timedelta(hours=i);h=ts.hour;d=ts.weekday()
        if profile=="office":daily=p["base"]+p["amp"]*(1.0 if 8<=h<=18 else .15)
        elif profile=="industrial":daily=p["base"]+p["amp"]*math.sin((h-6)*math.pi/12)
        else:daily=p["base"]+20*math.exp(-.5*((h-8)/2)**2)+40*math.exp(-.5*((h-19)/3)**2)
        wf=p["wknd"] if d>=5 else 1.0;v=max(1.0,daily*wf+rng.normal(0,p["noise"])+3*math.sin(i/(hours/3)*math.pi))
        ia=i in ai;at=None
        if ia:
            k=rng.random()
            if k<.4:v+=(rng.random()*.6+.5)*abs(daily);at="spike"
            elif k<.7:v=max(1.0,v-(rng.random()*.5+.3)*abs(daily));at="drop"
            else:v+=(rng.random()*.3+.15)*abs(daily);at="drift"
        data.append({"ts":ts.isoformat(),"value":round(float(v),2),"isInjected":ia,"injectedType":at})
    return data

def engineer_features(df):
    v=df["value"].values;n=len(v)
    try:ts=pd.to_datetime(df["ts"].str.replace("Z","",regex=False),format="mixed",utc=True)
    except:ts=pd.to_datetime(df["ts"],format="mixed",utc=True)
    h=ts.dt.hour.values.astype(float);d=ts.dt.dayofweek.values.astype(float)
    s=pd.Series(v);rm=s.rolling(min(24,n),min_periods=1).mean().values;rs=s.rolling(min(24,n),min_periods=1).std().fillna(0).values
    return np.column_stack([v,np.sin(2*np.pi*h/24),np.cos(2*np.pi*h/24),np.sin(2*np.pi*d/7),np.cos(2*np.pi*d/7),rm,rs,s.diff().fillna(0).values])

def _norm(a):mn,mx=a.min(),a.max();return(a-mn)/(mx-mn+1e-10)
def _zscore(values,cont):
    s=pd.Series(values[:,0] if values.ndim>1 else values);rm=s.rolling(24,min_periods=1).mean();rs=s.rolling(24,min_periods=1).std().fillna(s.std())
    z=np.abs((s-rm)/(rs+1e-10));sc=_norm(z.values);th=float(np.interp(cont,[.01,.25],[3.5,1.5]));return sc,z.values>th

def analyze_anomalies(df,method,sensitivity):
    n=len(df)
    if n<10:return np.zeros(n),np.zeros(n,dtype=bool)
    feat=engineer_features(df);sc=StandardScaler();X=sc.fit_transform(feat);cont=max(.005,min(.5,float(sensitivity)))
    scores=np.zeros(n);flags=np.zeros(n,dtype=bool)
    if method=="iforest":
        clf=IsolationForest(contamination=cont,random_state=42,n_estimators=200,max_features=min(4,X.shape[1]));clf.fit(X);scores=_norm(-clf.score_samples(X));flags=clf.predict(X)==-1
    elif method=="lof":
        k=min(20,max(2,n//3));clf=LocalOutlierFactor(n_neighbors=k,contamination=cont);flags=clf.fit_predict(X)==-1;scores=_norm(-clf.negative_outlier_factor_)
    elif method=="autoencoder":
        w=min(12,n//6)
        if w<3:return _zscore(df["value"].values.reshape(-1,1),cont)
        vs=X[:,0];ws=np.array([vs[i:i+w] for i in range(n-w+1)]);pca=PCA(n_components=max(1,w//3));pca.fit(ws)
        e=np.mean((ws-pca.inverse_transform(pca.transform(ws)))**2,axis=1);pad=np.zeros(n);pad[w-1:]=e;pad[:w-1]=e[0];scores=_norm(pad);flags=scores>np.percentile(scores,100*(1-cont))
    elif method=="ensemble":
        c1=IsolationForest(contamination=cont,random_state=42,n_estimators=200,max_features=min(4,X.shape[1]));c1.fit(X);s1=_norm(-c1.score_samples(X))
        c2=LocalOutlierFactor(n_neighbors=min(20,max(2,n//3)),contamination=cont);c2.fit_predict(X);s2=_norm(-c2.negative_outlier_factor_)
        s3,_=_zscore(df["value"].values.reshape(-1,1),cont);scores=(s1*.4+s2*.4+s3*.2);flags=scores>np.percentile(scores,100*(1-cont))
    else:scores,flags=_zscore(df["value"].values.reshape(-1,1),cont)
    return scores,flags

def get_cause(v,mean,std,hour,profile,at):
    if profile=="office":
        if(0<=hour<=6 or 20<=hour<=23)and at=="spike":return"Off-hours equipment left running (HVAC/lights)"
        if at=="drop"and 9<=hour<=17:return"Unexpected daytime power loss"
    elif profile=="industrial":
        if at=="spike":return"Heavy machinery fault or compressor overload"
        if at=="drop":return"Production line halt or maintenance"
    else:
        if at=="spike"and 1<=hour<=5:return"Night usage anomaly — faulty appliance or EV charger"
        if at=="drop"and 18<=hour<=21:return"Evening peak missing — sensor fault or outage"
    if at=="spike":return"Sudden load surge — investigate equipment"
    elif at=="drop":return"Unexpected consumption drop — check sensor"
    return"Sustained abnormal baseline shift"
def health_score(anomalies,data,stats):
    n=len(data)
    if n==0:return 50
    s=100;ar=len(anomalies)/n;s-=min(40,ar*400)
    s-=min(20,sum(1 for a in anomalies if a.get("severity")=="critical")*5)
    s-=min(15,sum(1 for a in anomalies if a.get("severity")=="high")*3)
    cv=stats.get("std",0)/(stats.get("mean",1)+1e-10)
    if cv>.5:s-=10
    elif cv>.3:s-=5
    return max(0,min(100,round(s)))

def _safe(v):
    if isinstance(v,(float,np.floating)):
        if math.isnan(v)or math.isinf(v):return 0.0
    return float(v) if isinstance(v,np.floating) else v

@app.get("/api/generate")
async def api_generate(profile:str="residential",windowHours:int=168):
    return{"status":"ok","data":generate_synthetic_data(profile,windowHours)}

@app.post("/api/detect")
async def api_detect(req:DetectRequest):
    if not req.data:raise HTTPException(400,"No data")
    df=pd.DataFrame([d.model_dump() for d in req.data]);scores,flags=analyze_anomalies(df,req.method,req.sensitivity)
    mean=float(df["value"].mean());std=float(df["value"].std());q1=float(df["value"].quantile(.25));q3=float(df["value"].quantile(.75))
    stats={"mean":_safe(mean),"std":_safe(std),"median":_safe(float(df["value"].median())),"q1":_safe(q1),"q3":_safe(q3),"iqr":_safe(q3-q1),"min":_safe(float(df["value"].min())),"max":_safe(float(df["value"].max()))}
    anomalies=[];results=[]
    for i,row in df.iterrows():
        d=row.to_dict();d["_flagged"]=bool(flags[i]);d["zScore"]=float(_safe(scores[i]))
        if d["_flagged"]:
            try:ts_dt=datetime.fromisoformat(str(d["ts"]).replace("Z",""))
            except:ts_dt=datetime.now()
            dev=d["value"]-mean;at="spike"if dev>std*1.5 else("drop"if dev<-std*1.5 else"drift")
            sev="critical"if scores[i]>.8 else("high"if scores[i]>.6 else"medium")
            d.update({"type":at,"severity":sev,"cause":get_cause(d["value"],mean,std,ts_dt.hour,req.profile,at),"index":int(i)});anomalies.append(d)
        results.append(d)
    return{"status":"ok","data":results,"anomalies":anomalies,"stats":stats,"healthScore":health_score(anomalies,results,stats)}
app.mount("/",StaticFiles(directory=str(Path(__file__).parent),html=True),name="static")
if __name__=="__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
