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


GROUPS = ("elo", "opponent", "attack_defense", "form", "difficulty", "support", "home_advantage", "venue", "trend", "rest_congestion", "season_progress")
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
        self.venue = defaultdict(lambda: deque(maxlen=10))
        self.dates = defaultdict(lambda: deque(maxlen=12))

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
            self.venue[(h, 1)].append(hg-ag)
            self.venue[(a, -1)].append(ag-hg)
            self.dates[h].append(row["date"])
            self.dates[a].append(row["date"])
            self.count[h] += 1
            self.count[a] += 1
        for team, change in changes.items():
            self.elo[team] += change

    def features(self, h, a, home_advantage, target, season):
        def side(t, o, venue):
            recent = self.recent[t]
            attack, defense, form, diff = (sum(recent, np.zeros(5)) / (len(recent)+3))[1:]
            residual = sum(r[0] for r in recent) / (len(recent)+3)
            venue_history = self.venue[(t,venue)]
            near = list(recent)[-3:]
            trend = sum(r[3] for r in near)/(len(near)+2)-form
            rests = [(target-date.fromisoformat(d)).days for d in self.dates[t]]
            rest = min(rests, default=14)
            congestion = sum(d<=14 for d in rests)
            return [(self.elo[t] - self.elo[o]) / 400, residual,
                    attack - defense, form, diff,
                    np.log1p(self.count[t]), venue * np.log(home_advantage),
                    sum(venue_history)/(len(venue_history)+5),trend,
                    (min(rest,30)-2*congestion)/10,
                    (target-date(season,1,1)).days/365]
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
        if day < START or (day-date(1970, 1, 1)).days % 4:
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
                            [row["hg"],row["ag"]], history.features(h,a,fit["H"],day,season), lam,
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


