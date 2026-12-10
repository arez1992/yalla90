"""Development-only V3 walk-forward experiments."""
import argparse
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
from time import perf_counter, process_time
import resource
import tracemalloc

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln, softmax

import baseline as ref
from metrics import stats, block_ci

GROUPS = ("elo", "opponent", "attack_defense", "form", "difficulty", "support", "home_advantage")
START, TEST, END = date(2017, 1, 1), date(2019, 1, 1), date(2023, 7, 1)
G = np.arange(11)
I, J = np.meshgrid(G, G, indexing="ij")
CLS = np.where(I > J, 0, np.where(I == J, 1, 2))
MASK = [CLS == k for k in range(3)] + [I + J > 2, (I > 0) & (J > 0)]


class TeamHistory:
    def __init__(self):
        self.elo = defaultdict(float)
        self.recent = defaultdict(lambda: deque(maxlen=8))
        self.count = defaultdict(int)

    def record_day(self, rows):
        # Freeze ratings for the whole source day, whose actual fixture order is unknown.
        changes = defaultdict(float)
        for row in rows:
            h, a = row["hk"], row["ak"]
            hg, ag = row["hg"], row["ag"]
            expected = 1 / (1 + 10 ** (-(self.elo[h] - self.elo[a] + 55) / 400))
            points = 1 if hg > ag else 0 if hg < ag else .5
            residual = points - expected
            changes[h] += 20 * residual
            changes[a] -= 20 * residual
            self.recent[h].append([residual, hg, ag, points, self.elo[a] / 400])
            self.recent[a].append([-residual, ag, hg, 1-points, self.elo[h] / 400])
            self.count[h] += 1
            self.count[a] += 1
        for team, change in changes.items():
            self.elo[team] += change

    def features(self, h, a, home_advantage):
        def side(t, o, venue):
            recent = self.recent[t]
            attack, defense, form, diff = (sum(recent, np.zeros(5)) / (len(recent)+3))[1:]
            residual = sum(r[0] for r in recent) / (len(recent)+3)
            return [(self.elo[t] - self.elo[o]) / 400, residual,
                    attack - defense, form, diff,
                    np.log1p(self.count[t]), venue * np.log(home_advantage)]
        return [side(h, a, 1), side(a, h, -1)]


def build_league(job):
    source, league, code = job
    rows, _ = ref.load(source, code)
    days, seasons = defaultdict(list), defaultdict(list)
    for row in rows:
        if row["date"] >= END.isoformat():
            break
        days[date.fromisoformat(row["date"])].append(row)
        seasons[row["season"]].append(row)
    history, past = TeamHistory(), iter(sorted(days))
    next_day = next(past, None)
    records = []
    ref.model.XG_WEIGHT = 0
    for day, matches in sorted(days.items()):
        if day < START or (day-date(1970, 1, 1)).days % 8:
            continue
        origin = day - timedelta(days=1)
        cutoff = origin - timedelta(days=2)
        cutoff_dt = ref.dt.datetime.combine(cutoff, ref.dt.time(), ref.dt.timezone.utc)
        while next_day is not None and next_day < cutoff:
            if next_day + timedelta(days=1) <= cutoff:
                history.record_day(days[next_day])
            next_day = next(past, None)
        fits = {}
        for row in matches:
            season = row["season"]
            if season not in fits:
                train = [m for k in (season-2, season-1, season) for m in seasons[k]
                         if m["date"] < cutoff.isoformat() and
                         ref.integrity.eligible_result(m, cutoff_dt, historical=True)]
                fits[season] = ref.model.fit(train, origin.isoformat()+"T00:00:00Z")
            fit = fits[season]
            if not fit:
                continue
            h, a = row["hk"], row["ak"]
            try:
                p = ref.model.predict(fit, h, a)
            except ref.model.InvalidScoreGrid:
                continue
            wa, wd = fit["weak"]
            lam = [fit["H"] * fit["att"].get(h,wa)*fit["def"].get(a,wd)*fit["base"],
                   fit["att"].get(a,wa)*fit["def"].get(h,wd)*fit["base"]]
            records.append([day.isoformat(), str(league), season, history.count[h], history.count[a],
                            [row["hg"],row["ag"]], history.features(h,a,fit["H"]), lam,
                            fit["rho"], fit["base"],
                            [p["pH"],p["pD"],p["pA"],p["o25"],p["btts"],*map(int,p["score"].split("-"))]])
    return records


def grids(lam, rho):
    h, a = lam.T
    rho = np.clip(rho, -.999/np.maximum(h,a), .999/np.maximum(1,h*a))
    pmf = np.exp(G * np.log(lam[:,:,None]) - lam[:,:,None] - gammaln(G+1))
    grid = pmf[:,0,:,None] * pmf[:,1,None,:]
    grid[:,0,0] *= 1-h*a*rho
    grid[:,0,1] *= 1+h*rho
    grid[:,1,0] *= 1+a*rho
    grid[:,1,1] *= 1-rho
    return normalize(grid)


def normalize(grid):
    if not np.isfinite(grid).all() or (grid<0).any() or (grid.sum(axis=(1,2))<=0).any():
        raise ValueError("Invalid score grid")
    return grid/grid.sum(axis=(1,2),keepdims=True)


def markets(grid):
    flat = grid.reshape(len(grid),-1)
    score = flat.shape[1]-1-flat[:,::-1].argmax(axis=1)
    return np.column_stack([*(grid[:, mask].sum(axis=1) for mask in MASK),
                            score//len(G),score%len(G)])


def scaled(train, test):
    mean, sd = train.mean(axis=0), train.std(axis=0)
    sd = np.where(sd>1e-8,sd,1.)
    return tuple(np.concatenate((np.ones((*a.shape[:-1],1)), (a-mean)/sd),axis=-1)
                 for a in (train,test))


def poisson_fit(x, y, offset):
    def obj(beta):
        z = np.log(offset)+x@beta
        mu = np.exp(z)
        return (mu-y*z).mean()+.045*(beta@beta), (x.T@(mu-y))/len(y)+.09*beta
    result = minimize(obj,np.zeros(x.shape[-1]),jac=True,method="L-BFGS-B",
                      bounds=[(-.4,.4)]*x.shape[-1])
    if not result.success:
        raise ValueError(result.message)
    return result.x


def logistic_fit(x, y):
    z = np.eye(3)[np.where(y[:,0]>y[:,1],0,np.where(y[:,0]==y[:,1],1,2))]
    def obj(beta):
        matrix=beta.reshape(x.shape[-1],3)
        p=softmax(x@matrix,axis=1)
        return (-np.log(np.maximum(p[z.astype(bool)],1e-12)).mean()+.045*(beta@beta),
                ((x.T@(p-z))/len(y)).ravel()+.09*beta)
    result=minimize(obj,np.zeros(x.shape[-1]*3),jac=True,method="L-BFGS-B")
    if not result.success:
        raise ValueError(result.message)
    return result.x.reshape(x.shape[-1],3)


def calibrate_grid(grid, goals):
    """Fit one joint-grid temperature on the earlier chronological calibration set."""
    labels = np.where(goals[:, 0] > goals[:, 1], 0, np.where(goals[:, 0] == goals[:, 1], 1, 2))

    def loss(power):
        p = markets(normalize(grid ** power))[:, :3]
        return -np.log(p[np.arange(len(p)), labels]).mean()

    fit = minimize_scalar(loss, bounds=(.8, 1.2), method="bounded")
    if not fit.success:
        raise ValueError(fit.message)
    return float(fit.x)


def calibration_fold(days, start, train, test, x, goals, lam, rho):
    calibration_start = start - timedelta(days=182)
    early = train & (days < (calibration_start - timedelta(days=4)).isoformat())
    cal = train & (days >= calibration_start.isoformat())
    pre, rest = scaled(x[early].reshape(-1, len(GROUPS)), x[cal | test].reshape(-1, len(GROUPS)))
    beta = poisson_fit(pre, goals[early].ravel(), lam[early].ravel())
    adjusted = lam[cal | test] * np.exp(np.clip(rest @ beta, -.4, .4)).reshape(-1, 2)
    joint = grids(adjusted, rho[cal | test])
    n_cal = int(cal.sum())
    power = calibrate_grid(joint[:n_cal], goals[cal])
    return markets(normalize(joint[n_cal:] ** power)), power


def evaluate(records):
    days, league, season, home_count, away_count, goals, x, lam, rho, avg, baseline_p = (
        np.array(c) for c in zip(*records))
    support=np.minimum(home_count,away_count)
    outputs=defaultdict(list)
    selected=[]
    calibration_powers={}
    for yr in range(2019,2024):
        for month in (1,7):
            start=date(yr,month,1)
            if start>=END:
                continue
            # Earlier labels are available to all supervised challengers only after embargo.
            train=days<(start-timedelta(days=4)).isoformat()
            end=date(yr,7,1) if month==1 else date(yr+1,1,1)
            test=(days>=start.isoformat())&(days<min(end,END).isoformat())
            if not test.any():
                continue
            selected.extend(np.flatnonzero(test))
            a,b=scaled(x[train].reshape(-1,len(GROUPS)),x[test].reshape(-1,len(GROUPS)))
            outputs["baseline"].append(baseline_p[test])
            outputs["raw_joint_baseline"].append(markets(grids(lam[test],rho[test])))
            for name in ("challenger",*GROUPS):
                keep=[0]+[i+1 for i,k in enumerate(GROUPS) if k!=name]
                beta=poisson_fit(a[:,keep],goals[train].ravel(),lam[train].ravel())
                correction=np.exp(np.clip(b[:,keep]@beta,-.4,.4)).reshape(-1,2)
                outputs[name if name=="challenger" else "without_"+name].append(markets(grids(lam[test]*correction,rho[test])))
                if name=="challenger":
                    last_index=int(np.flatnonzero(test)[0])
                    last_params=(last_index,b[:2,keep].copy(),beta.copy())
            calibrated, power = calibration_fold(days, start, train, test, x, goals, lam, rho)
            outputs["calibrated_challenger"].append(calibrated)
            calibration_powers[start.isoformat()] = power
            elo=x[test,0,0]
            elo_rates=np.column_stack((avg[test]*np.exp(.15+.25*elo),avg[test]*np.exp(-.25*elo)))
            outputs["elo"].append(markets(grids(elo_rates,rho[test])))
            la,lb=scaled(x[train].reshape(-1,2*len(GROUPS)),x[test].reshape(-1,2*len(GROUPS)))
            q=softmax(lb@logistic_fit(la,goals[train]),axis=1)
            joint=grids(lam[test],rho[test])
            p=markets(joint)[:,:3]
            outputs["logistic"].append(markets(normalize(joint*(q/p)[:,CLS])))
    index=np.array(selected)
    results={}
    for name, chunks in outputs.items():
        p=np.concatenate(chunks)
        y=goals[index]
        overall,loss=stats(p,y)
        if name=="baseline":
            reference=loss
        cohorts={}
        for dim,key in (("league",league[index]),("season",season[index]),
                        ("cold_start",np.select([support[index]==0,support[index]<5],["zero","1–4"],default="5+")),
                        ("confidence",np.digitize(p[:,:3].max(axis=1),[.5,.65]))):
            cohorts[dim]={str(k):stats(p[key==k],y[key==k])[0] for k in np.unique(key)}
        results[name]={"overall":overall,"cohorts":cohorts,"delta_logloss":float((loss-reference).mean()),
                       "paired_95":block_ci(loss-reference,days[index])}
    i,x1,beta=last_params
    def infer():
        return markets(grids(lam[i:i+1]*np.exp(np.clip(x1@beta,-.4,.4)),rho[i:i+1]))
    for _ in range(30):
        infer()
    start=perf_counter()
    for _ in range(3000):
        infer()
    ms=(perf_counter()-start)*1000/3000
    tracemalloc.start()
    for _ in range(200):
        infer()
    _, peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"results":results,"n":len(index),"train_and_development":len(days),
            "distinct_leagues":len(set(league[index])),"coverage":{"first":str(min(days[index])),
                "last":str(max(days[index])),"cold":int(sum(support[index]==0)),
                "thin":int(sum((support[index]>0)&(support[index]<5))),
                "neutral_or_unknown_venue":"excluded as a separate feature: no verified flag"},
            "local_mean_ms_per_fixture":ms,"local_python_allocation_peak_bytes":peak,
            "provider_requests":0, "calibration_powers": calibration_powers}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    for name,expected in ref.ENGINE_FILES.items():
        assert hashlib.sha256((ref.ROOT/name).read_bytes()).hexdigest()==expected
    assert ref.manifest(args.source,"domestic")==json.loads(Path(__file__).with_name("domestic-manifest.json").read_text())
    t=perf_counter()
    cpu_start=process_time()
    with ProcessPoolExecutor(max_workers=2) as pool:
        replay=list(pool.map(build_league,[(args.source,l,c) for l,c in ref.DOMESTIC.items()]))
    rows=sorted(row for items in replay for row in items)
    replay_seconds=perf_counter()-t
    children=resource.getrusage(resource.RUSAGE_CHILDREN)
    replay_cpu=children.ru_utime+children.ru_stime+process_time()-cpu_start
    t=perf_counter()
    evaluation_start=process_time()
    result=evaluate(rows)
    result.update(replay_wall_seconds=replay_seconds, evaluation_wall_seconds=perf_counter()-t,
                  replay_cpu_seconds=replay_cpu, evaluation_cpu_seconds=process_time()-evaluation_start,
                  process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  worker_peak_rss_kib=children.ru_maxrss, retrospective_inputs_hash=ref.integrity.digest(rows))
    args.output.write_text(json.dumps(result,separators=(",",":"),ensure_ascii=False)+"\n")


if __name__=="__main__":
    main()
