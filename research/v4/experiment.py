"""Paired, expanding-fold V4 comparisons. No provider or serving integration."""
import argparse
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
import json
from time import perf_counter,process_time
import resource
import tracemalloc

import numpy as np
from scipy.optimize import minimize,minimize_scalar
from scipy.special import gammaln,softmax
from metrics import stats,block_ci,labels
from reference.forecast_integrity import digest
from replay import GROUPS, CLS, I,J,G,grids,markets,normalize,scaled,poisson_fit,logistic_fit


def portfolio():
    def lightgbm(size):
        from lightgbm import LGBMRegressor
        return LGBMRegressor(objective="poisson",n_estimators=size,learning_rate=.045,
                             num_leaves=7,min_child_samples=80,verbosity=-1,n_jobs=1,random_state=42)
    def xgboost(size):
        from xgboost import XGBRegressor
        return XGBRegressor(objective="count:poisson",n_estimators=size,learning_rate=.045,
                            max_depth=3,min_child_weight=40,n_jobs=1,random_state=42)
    return {"lightgbm":lightgbm,"xgboost":xgboost}


def nll(grid,y):
    p=markets(grid)[:,:3]
    return -np.log(np.maximum(1e-12,p[np.arange(len(y)),labels(y)])).mean()


def corrections(fit_x, other_x, y, base_rates, other_rates, rho, keep):
    a,b=scaled(fit_x.reshape(-1,len(GROUPS)),other_x.reshape(-1,len(GROUPS)))
    beta=poisson_fit(a[:,keep],y.ravel(),base_rates.ravel())
    rates=other_rates*np.exp(np.clip(b[:,keep]@beta,-.4,.4)).reshape(-1,2)
    return grids(rates,rho), rates


def temper(grid,weight):
    return normalize(grid ** np.asarray(weight).reshape(-1,1,1))


def calibrated(val,test,truth,league_val,league_test):
    def fit(grid,y):
        result=minimize_scalar(lambda w:nll(temper(grid,w),y),bounds=(.8,1.2),method="bounded")
        if not result.success: raise ValueError(result.message)
        return float(result.x)
    power=fit(val,truth)
    local=np.full(len(test),power)
    for league in np.unique(league_test):
        indices=league_val==league
        n=indices.sum()
        if n>=100:
            local[league_test==league]=(250*power+n*fit(val[indices],truth[indices]))/(250+n)
    return temper(test,local)


def ensemble(candidates,y,n):
    anchor=nll(candidates["joint_dc"][:n],y)
    good=["joint_dc"]+[k for k,p in candidates.items() if k!="joint_dc" and nll(p[:n],y)<anchor]
    arrays=np.stack([candidates[k] for k in good])
    if len(good)==1:
        return arrays[0,n:], {"joint_dc":1.0}
    init=np.ones(len(good))/len(good)
    fit=minimize(lambda w:nll(np.einsum("m,mijk->ijk",w,arrays[:,:n]),y),init,
                 bounds=[(0,1)]*len(good), constraints={"type":"eq","fun":lambda w:w.sum()-1},
                 method="SLSQP")
    weights=fit.x if fit.success else np.eye(len(good))[0]
    return normalize(np.einsum("m,mijk->ijk",weights,arrays[:,n:])),dict(zip(good,map(float,weights)))


def selection(matrix,y):
    p=matrix[:,:3]/matrix[:,:3].sum(axis=1,keepdims=True)
    truth=labels(y)
    markets_labels=("home","draw","away","1X","X2","over","under","BTTS","no_BTTS")
    probs=np.column_stack((p,p[:,0]+p[:,1],p[:,2]+p[:,1],matrix[:,3],1-matrix[:,3],matrix[:,4],1-matrix[:,4]))
    outcomes=np.column_stack((truth==0,truth==1,truth==2,truth!=2,truth!=0,
                              y.sum(axis=1)>2,y.sum(axis=1)<=2,(y>0).all(axis=1),(y==0).any(axis=1)))
    result={}
    for name,ids in (("primary",list(range(9))),("double_chance",[3,4])):
        best=np.asarray(ids)[probs[:,ids].argmax(axis=1)]
        confidence=probs[np.arange(len(p)),best]
        hits=outcomes[np.arange(len(p)),best]
        result[name]={str(t):{"n":int((confidence>=t).sum()),"coverage":float((confidence>=t).mean()),
                              "accuracy": float(hits[confidence>=t].mean()) if (confidence>=t).any() else None}
                      for t in (0,.55,.65,.75,.85)}
        result[name]["market_mix"]={k:int((best==i).sum()) for i,k in enumerate(markets_labels)}
    return result


def evaluate(rows):
    days,league,season,hc,ac,y,x,rates,rho,mean,legacy=(np.array(col) for col in zip(*rows))
    chunks=defaultdict(list)
    evaluation_indices=[]
    weights={}
    failures={}
    tuning={}
    bench=None
    for fold in [date(year,month,1) for year in range(2019,2024) for month in (1,7) if (year,month)<(2023,7)]:
        end=date(fold.year,7,1) if fold.month==1 else date(fold.year+1,1,1)
        val_start=fold-timedelta(days=182)
        train=days<(val_start-timedelta(days=4)).isoformat()
        val=(days>=val_start.isoformat())&(days<(fold-timedelta(days=4)).isoformat())
        test=(days>=fold.isoformat())&(days<end.isoformat())
        both=val|test
        n=int(val.sum())
        evaluation_indices.extend(np.flatnonzero(test))
        joint=grids(rates[both],rho[both])
        grids_by={"joint_dc":joint,"independent_poisson":grids(rates[both],np.zeros(int(both.sum())))}
        keep=list(range(len(GROUPS)+1))
        full,uncorrected=corrections(x[train],x[both],y[train],rates[train],rates[both],rho[both],keep)
        grids_by["ridge_rates"]=full
        for i,k in enumerate(GROUPS,1):
            candidate,_=corrections(x[train],x[test],y[train],rates[train],rates[test],rho[test],
                                    [j for j in keep if j!=i])
            chunks["without_"+k].append(markets(candidate))
        el=x[both,0,0]
        grids_by["elo"]=grids(np.column_stack((mean[both]*np.exp(.15+.25*el),mean[both]*np.exp(-.25*el))),rho[both])
        a,b=scaled(x[train].reshape(int(train.sum()),-1),x[both].reshape(int(both.sum()),-1))
        q=softmax(b@logistic_fit(a,y[train]),axis=1)
        grids_by["logistic"]=normalize(joint*(q/markets(joint)[:,:3])[:,CLS])
        features=np.column_stack((x.reshape(len(x),-1),np.log(rates)))
        for key,factory in portfolio().items():
            try:
                candidates = {}
                for size in (25,45):
                    pair=[factory(size).fit(features[train],y[train,i]).predict(features[both]) for i in range(2)]
                    candidates[size]=grids(np.clip(np.column_stack(pair),.1,7),rho[both])
                best=min(candidates,key=lambda k:nll(candidates[k][:n],y[val]))
                grids_by[key]=candidates[best]
                tuning.setdefault(key,{})[fold.isoformat()]=best
            except (ImportError,ValueError,RuntimeError,OSError) as exc:
                failures[key]=type(exc).__name__
        chunks["calibrated_ridge"].append(markets(calibrated(full[:n],full[n:],y[val],league[val],league[test])))
        ensemble_grid,weights[fold.isoformat()]=ensemble(grids_by,y[val],n)
        chunks["ensemble"].append(markets(ensemble_grid))
        for key,grid in grids_by.items():
            chunks[key].append(markets(grid[n:]))
        chunks["baseline"].append(legacy[test])
        bench=(uncorrected[-1:],rho[both][-1:])
    ix=np.array(evaluation_indices)
    out={}
    _,ref_loss=stats(legacy[ix],y[ix])
    for key,parts in chunks.items():
        p=np.concatenate(parts)
        if len(p)!=len(ix):
            continue
        overall,loss=stats(p,y[ix])
        cohorts={}
        for dim,values in (("league",league[ix]),("season",season[ix]),("confidence",np.digitize(p[:,:3].max(axis=1),[.5,.65])),
                           ("support",np.select([np.minimum(hc,ac)[ix]==0,np.minimum(hc,ac)[ix]<5],["zero","1-4"],default="5+"))):
            cohorts[dim]={str(v):stats(p[values==v],y[ix][values==v],details=False)[0] for v in np.unique(values)}
        out[key]={"overall":overall,"delta":float((loss-ref_loss).mean()),"ci":block_ci(loss-ref_loss,days[ix]),
                  "selection":selection(p,y[ix]),"cohorts":cohorts}
    t=perf_counter()
    for _ in range(3000):
        markets(grids(*bench))
    latency=(perf_counter()-t)/3
    return {"results":out,"errors":failures,"weights":weights,"tree_counts":tuning,"n":len(ix),"leagues":len(set(league[ix])),
            "train_and_dev_n":len(rows),"first":min(days[ix]),"last":max(days[ix]),
            "cold":int((np.minimum(hc,ac)[ix]==0).sum()),"thin":int(((np.minimum(hc,ac)[ix]>0)&(np.minimum(hc,ac)[ix]<5)).sum()),
            "joint_grid_ms":latency}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("rows",type=Path);p.add_argument("output",type=Path);args=p.parse_args()
    evidence=json.loads(args.rows.read_text())
    rows=evidence.pop("rows")
    assert digest(rows)==evidence["sha256"]
    t,c=perf_counter(),process_time()
    result=evaluate(rows)
    result.update(replay=evidence,training_wall=perf_counter()-t,training_cpu=process_time()-c,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,row_storage_bytes=args.rows.stat().st_size)
    with args.output.open("x") as f: json.dump(result,f,separators=(",",":"))
