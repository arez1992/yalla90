"""Standard-library score-grid inference for an isolated rate-based candidate."""
import math


def forecast(rates, rho, multipliers=(1.,1.)):
    home,away=(a*b for a,b in zip(rates,multipliers,strict=True))
    if not all(math.isfinite(x) and x>0 for x in (home,away)) or not math.isfinite(rho):
        raise ValueError("Invalid goal rates")
    rho=max(-.999/max(home,away),min(.999/max(1,home*away),rho))

    def poisson(rate):
        out=[math.exp(-rate)]
        for i in range(1,11):
            out.append(out[-1]*rate/i)
        return out

    hp,ap=poisson(home),poisson(away)
    grid=[[x*y for y in ap] for x in hp]
    grid[0][0]*=1-home*away*rho
    grid[0][1]*=1+home*rho
    grid[1][0]*=1+away*rho
    grid[1][1]*=1-rho
    mass=math.fsum(map(math.fsum,grid))
    if not math.isfinite(mass) or mass<=0 or any(not math.isfinite(v) or v<0 for row in grid for v in row):
        raise ValueError("Invalid grid mass")
    grid=[[p/mass for p in row] for row in grid]
    h=d=a=btts=0.
    totals=[0.]*5
    for i,row in enumerate(grid):
        for j,p in enumerate(row):
            h+=p if i>j else 0
            d+=p if i==j else 0
            a+=p if i<j else 0
            btts+=p if i and j else 0
            for k in range(min(i+j,len(totals))):
                totals[k]+=p
    _,gh,ga=max((p,i,j) for i,row in enumerate(grid) for j,p in enumerate(row))
    return {"grid":grid,"1X2":[h,d,a],"double_chance":[h+d,h+a,d+a],"totals_over":totals,
            "btts":btts,"clean_sheet":[sum(row[0] for row in grid),sum(grid[0])],"mode":[gh,ga]}
