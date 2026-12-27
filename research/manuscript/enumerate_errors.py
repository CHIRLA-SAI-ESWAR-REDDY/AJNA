"""Enumerate an artificial residual grid. No interview data needed."""
from itertools import product
from pathlib import Path
from fractions import Fraction as F
import csv
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from experiments.aggregation import weights

out=Path(__file__).parent
errors=list(product((-1,0,1),repeat=6))
with (out/'grid.csv').open('w',newline='') as fp:
    writer=csv.writer(fp)
    writer.writerow(['quality','group','n','equal_mse','adjusted_mse','better','tie','worse'])
    for q in (100,75,50,25,0):
        w=F(7,60)+F(3,10)*F(q+1,506+q)
        actual=weights([1,1,1,q/100,1,1],[0]*6,0)[0]
        assert abs(actual[3]-float(w))<1e-14
        for label,group in [('nonzero',[e for e in errors if e[3]]),('zero',[e for e in errors if not e[3]]),('all',errors)]:
            a=b=better=tie=0
            for e in group:
                before=F(sum(e),6)**2
                after=(w*e[3]+(1-w)*(sum(e)-e[3])/5)**2
                assert abs(float(after)-(actual@e)**2)<1e-14
                a+=before
                b+=after
                better+=after<before
                tie+=after==before
            n=len(group)
            writer.writerow([q/100,label,n,float(a/n),float(b/n),better,tie,n-better-tie])
            if label=='all':
                assert (b-a)/n==F(4,5)*(w-F(1,6))**2

