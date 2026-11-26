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
@app.get("/api/generate")
async def api_generate(profile:str="residential",windowHours:int=168):
    return{"status":"ok","data":generate_synthetic_data(profile,windowHours)}
app.mount("/",StaticFiles(directory=str(Path(__file__).parent),html=True),name="static")
if __name__=="__main__":
    import uvicorn, os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
