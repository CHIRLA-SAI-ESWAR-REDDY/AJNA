"""Independent NumPy implementation of the published feature-level baseline."""
import numpy as np
from scipy.special import ndtr


class Baseline:
    def __init__(self, widths=(1152,768,4096), hidden=768, seed=42):
        self.rng = np.random.default_rng(seed)
        self.params = {}
        for i,width in enumerate(widths):
            self.layer(str(i),width,3*hidden)
        self.layer("shared",3*hidden,hidden)
        for i in range(32):
            self.layer(f"{i}a",3*hidden,hidden)
            self.layer(f"{i}b",hidden,32)
            self.layer(f"{i}c",32,5)
        self.step = 0
        self.moments = {}

    def layer(self,key,n,m):
        limit = n**-.5
        for suffix,shape in (("W",(n,m)),("b",(m,))):
            self.params[key+suffix] = self.rng.uniform(-limit,limit,shape).astype('f')

    def linear(self,key,x):
        return x@self.params[key+"W"] + self.params[key+"b"]

    def forward(self,xs):
        n = len(xs[0])
        if len(xs)!=3 or any(x.shape[:2]!=(n,6) or x.ndim!=3 for x in xs):
            raise ValueError('Expected three aligned six-answer streams')
        features, adapters, heads, pred = [], [], [], []
        for i in (0,2,1):  # input order V,A,T and concatenation order V,T,A
            z = xs[i].reshape(n*6,-1)
            u = self.linear(str(i),z)
            a = u*ndtr(u)
            features.append(self.linear("shared",a))
            adapters.append((str(i),z,u,a))
        x = np.concatenate(features,axis=1)
        for i in range(32):
            a = np.maximum(0,self.linear(f"{i}a",x))
            b = np.maximum(0,self.linear(f"{i}b",a))
            pred.append(self.linear(f"{i}c",b))
            heads.append((a,b))
        return np.stack(pred,axis=1).reshape(n,6,32,5),(adapters,x,heads)

    def gradients(self,xs,y):
        outputs,(adapters,x,heads) = self.forward(xs)
        if y.shape!=(len(outputs),5):
            raise ValueError('Expected five ratings per participant')
        error = outputs.mean(axis=(1,2))-y
        delta = np.repeat(2*error/(error.size*6*32),6,axis=0)
        gradients = {}
        def backward(key,z,d):
            for suffix,g in (("W",z.T@d),("b",d.sum(axis=0))):
                name = key+suffix
                if name in gradients:
                    gradients[name] += g
                else:
                    gradients[name] = g
            return d@self.params[key+"W"].T
        dx = np.zeros_like(x)
        for i,(a,b) in enumerate(heads):
            db = backward(f"{i}c",b,delta)*(b>0)
            da = backward(f"{i}b",a,db)*(a>0)
            dx += backward(f"{i}a",x,da)
        for dv,(key,z,u,a) in zip(np.split(dx,3,axis=1),adapters):
            da = backward("shared",a,dv)
            du = da*(ndtr(u)+u*np.exp(-u*u/2)*.3989422804014327)
            backward(key,z,du)
        return float(np.mean(error**2)),gradients

    def update(self,xs,y,lr=1e-4):
        loss, gradients = self.gradients(xs,y)
        if not np.isfinite(loss) or not all(np.isfinite(g).all() for g in gradients.values()):
            raise ValueError('Nonfinite training step')
        self.step += 1
        for key,w in self.params.items():
            if key not in self.moments:
                self.moments[key] = np.zeros_like(w),np.zeros_like(w)
            m,v = self.moments[key]
            g = gradients[key]
            m[:] = .9*m+.1*g
            v[:] = .999*v+.001*g*g
            w *= 1-lr*.01
            w -= lr*(m/(1-.9**self.step))/(np.sqrt(v/(1-.999**self.step))+1e-8)
        return loss
