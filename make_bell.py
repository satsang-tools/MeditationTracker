import numpy as np, scipy.signal as ss, scipy.io.wavfile as wf, sys
sr=48000; dur=16.0; t=np.arange(int(sr*dur))/sr
rng=np.random.default_rng(7)
f0=float(sys.argv[1]) if len(sys.argv)>1 else 196.0
# (ratio, amp, decay tau s, beat Hz) — modal set typical of a hammered bronze bowl
modes=[(1.000,1.00,10.0,0.9),(2.756,0.55,6.5,1.7),(5.18,0.28,3.4,2.6),
       (8.30,0.13,1.8,3.1),(12.0,0.06,0.9,4.0),(16.3,0.03,0.45,5.0)]
def chan(seed):
    r=np.random.default_rng(seed); y=np.zeros_like(t)
    for ratio,a,tau,beat in modes:
        f=f0*ratio*(1+r.uniform(-.002,.002))
        ph1,ph2=r.uniform(0,2*np.pi,2)
        # doublet: two near-degenerate modes beating slowly ("wah")
        mix=r.uniform(.35,.5)
        d=np.sin(2*np.pi*f*t+ph1)*(1-mix)+np.sin(2*np.pi*(f+beat)*t+ph2)*mix
        y+=a*np.exp(-t/tau)*d
    # attack: ~3 ms rise so it doesn't click
    y*=1-np.exp(-t/0.003)
    # mallet strike: brief band-passed noise
    n=r.standard_normal(len(t))*np.exp(-t/0.012)
    b,a_=ss.butter(2,[800/(sr/2),5000/(sr/2)],'band'); y+=0.25*ss.lfilter(b,a_,n)
    return y
L,R=chan(1),chan(2)
# small, dark room: exponential noise IR
ir_t=np.arange(int(sr*1.2))/sr
def room(x,seed):
    ir=np.random.default_rng(seed).standard_normal(len(ir_t))*np.exp(-ir_t/0.35)
    b,a_=ss.butter(1,3000/(sr/2)); ir=ss.lfilter(b,a_,ir); ir/=np.sqrt((ir**2).sum())
    return x+0.25*ss.fftconvolve(x,ir)[:len(x)]
L,R=room(L,11),room(R,12)
st=np.stack([L,R],1)
fade=np.ones(len(t)); k=int(sr*3); fade[-k:]=np.linspace(1,0,k)**2
st*=fade[:,None]; st/=np.abs(st).max(); st*=0.89
wf.write(sys.argv[2] if len(sys.argv)>2 else 'bell.wav',sr,(st*32767).astype(np.int16))
