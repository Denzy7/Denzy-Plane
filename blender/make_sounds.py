"""Makes the plane's sound files.  All synthesized, no samples.
   python3 blender/make_sounds.py               sounds for the DenzySound plugin; X-Plane's own copies in sounds/ are made silent
   python3 blender/make_sounds.py --no-plugin   sounds played by X-Plane itself, for use without the plugin
Loops are built with circular filters so they repeat without a click.
Engine and prop are made at REF rpm = _snd_rpm_eng / _snd_rpm_prp in the .acf"""
import math, numpy as np, os, sys, wave
PLUGIN = '--no-plugin' not in sys.argv
SR = 44100; REF = 2000; CYL = 4; BLADES = 3
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sounds')
P3D = '../plugins/DenzySound/sounds/'
def silent(name):                                                   # a missing file would bring X-Plane's default sound back
    save(name, np.zeros(SR//2), 0)
def save(name, x, rms, peak=.92):
    x = np.atleast_2d(x); x = x-x.mean(1, keepdims=True); x = x*rms/max(np.sqrt((x**2).mean()), 1e-9)
    m = np.abs(x).max()
    if m > peak: x = peak*np.tanh(x/peak*1.15)                      # soft limit the odd spike
    p = os.path.join(OUT, name); os.makedirs(os.path.dirname(p), exist_ok=True)
    w = wave.open(p, 'wb'); w.setnchannels(len(x)); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x.T*32767).round().clip(-32767, 32767).astype('<i2').tobytes()); w.close()
def filt(x, H): return np.fft.irfft(np.fft.rfft(x)*H(np.fft.rfftfreq(len(x), 1/SR)), len(x))       # circular
def bands(*pts):                                                    # gain curve from (Hz, dB) points
    f, g = np.array(pts).T; return lambda q: 10**(np.interp(np.log10(np.maximum(q, 1)), np.log10(f), g)/20)
def res(*modes):                                                    # sum of resonances (Hz, Q, gain) on a flat floor
    return lambda q: sum(g/(1-(q/f)**2+1j*q/(f*Q)) for f, Q, g in modes)
def pulses(n, times, amps, width):
    """smooth pressure pulses at fractional sample times, wrapped round the loop"""
    x = np.zeros(n); L = int(width*8*SR); k = np.arange(L)
    for t, a in zip(times, amps):
        i = int(np.floor(t*SR)); u = (k-(t*SR-i))/(width*SR); u = np.maximum(u, 0); np.add.at(x, (i+k) % n, a*u**1.5*np.exp(-u*1.6))
    return x
def engine():
    rg = np.random.default_rng(7); cyc = 120/REF; nc = 80; n = int(round(cyc*nc*SR)); T = n/SR; cyc = T/nc
    t, a = [], []
    for c in range(nc):
        for k in range(CYL):                                         # each cylinder is a little different, each firing too
            t.append((c+k/CYL+[0, .006, -.004, .003][k]+rg.normal(0, .0022))*cyc % T); a.append([1, .90, 1.06, .95][k]*(1+rg.normal(0, .055)))
    fire = pulses(n, t, a, .0011); crack = pulses(n, t, a, .00028); env = pulses(n, t, a, .0045); env /= env.mean()
    ns = lambda: rg.normal(size=n)
    valve = pulses(n, [(i+.5+rg.normal(0, .03))*cyc/8 for i in range(nc*8)], rg.uniform(.5, 1, nc*8), .00012)
    pipe = res((92, 3, 1.0), (176, 4, .85), (318, 5, .55), (540, 5, .34), (905, 6, .20), (1480, 6, .11), (2350, 5, .055))
    ex = np.tanh(1.3*(lambda v: v/v.std())(filt(fire, pipe)))+.30*(lambda v: v/v.std())(filt(crack, res((760, 2, 1), (1700, 2, .6), (3100, 2, .3))))
    hiss = filt(ns(), bands((20, -60), (150, -20), (600, 0), (2500, -4), (6000, -14), (16000, -34))); hiss *= env/hiss.std()
    mech = filt(valve, res((1250, 8, .6), (2600, 9, .8), (4200, 9, .5))); mech /= mech.std()
    out = ex+.17*hiss+.10*mech
    out2 = np.roll(ex, 13)+.17*np.roll(hiss, 4001)*1.0+.10*np.roll(mech, 7)
    tone = bands((20, -22), (45, -11), (72, -8), (115, 0), (300, 1), (1200, 0), (4000, -5), (9000, -16), (20000, -40))
    if PLUGIN:
        save(P3D+'exhaust.wav', filt(ex+.12*hiss, tone), .25)
        save(P3D+'intake.wav', filt(.45*ex+.55*hiss+.50*mech, bands((20, -40), (90, -14), (250, -3), (700, 0), (3000, -2), (7000, -10), (20000, -40))), .16)
    else: save('engine/engn1_out.wav', [filt(out, tone), filt(out2, tone)], .25)
    # cabin: firewall and canopy take the top off, floor and panel hum along
    cab = bands((20, -22), (40, -15), (72, -11), (120, 1), (200, 1), (380, -2), (900, -9), (2500, -18), (6000, -31), (20000, -60))
    hum = filt(fire, res((58, 6, .8), (118, 7, .7), (232, 9, .35))); hum /= hum.std(); air = filt(ns(), bands((20, -30), (90, -6), (300, 0), (1200, -8), (5000, -26), (20000, -60))); air /= air.std()
    L = filt(ex+.35*mech*.5+.10*hiss, cab)+.30*hum+.10*air; R = filt(np.roll(ex, 21)+.35*np.roll(mech, 9)*.5+.10*np.roll(hiss, 901), cab)+.30*np.roll(hum, 30)+.10*np.roll(air, 12345)
    save(P3D+'cabin.wav' if PLUGIN else 'engine/engn1_inn.wav', [L, R], .20 if PLUGIN else .27)
def prop():
    rg = np.random.default_rng(11); bp = 60/REF/BLADES; nb = 180; n = int(round(bp*nb*SR)); T = n/SR; bp = T/nb
    amp = np.tile([1, .93, 1.05], nb//3); t = [(i+[0, .004, -.003][i % 3])*bp % T for i in range(nb)]
    thump = filt(pulses(n, t, amp, .0016), bands((20, -10), (60, 0), (300, -2), (900, -12), (4000, -34), (20000, -70))); thump /= thump.std()
    env = pulses(n, t, amp, .0028); env /= env.mean()
    sw = filt(rg.normal(size=(1, n))[0], bands((20, -50), (200, -14), (700, 0), (1800, -2), (5000, -12), (20000, -40))); sw *= (.35+.65*env)/sw.std()
    sw2 = np.roll(sw, 5*int(round(bp*3*SR)))
    if PLUGIN: save(P3D+'prop.wav', thump+.42*sw, .16)
    else: save('engine/prop1.wav', [thump+.42*sw, np.roll(thump, 17)+.42*sw2], .085)
def starter():
    # geared electric motor turning over 4 cylinders, labouring on each compression
    rg = np.random.default_rng(3); ev = 8; T = 1.2; n = int(T*SR); t = np.arange(n)/SR; w = 2*np.pi*ev/T
    f0 = 384; k0 = round(f0*T); ph = 2*np.pi*k0*t/T+(k0/T)*2*np.pi*.055/w*np.sin(w*t)
    m = sum(a*np.sin(h*ph+p) for h, a, p in ((1, 1, 0), (2, .55, 1), (3, .40, 2), (5, .16, .5), (8, .10, 1.7), (11, .05, .2)))*(1-.32*np.cos(w*t+.6))
    puff = pulses(n, [i*T/ev for i in range(ev)], [1, .9, 1.05, .95]*2, .012); puff = filt(puff, bands((20, -6), (60, 0), (200, -4), (800, -20), (20000, -80))); puff /= puff.std()
    gr = filt(rg.normal(size=n), bands((20, -50), (500, -8), (1800, 0), (4200, -6), (20000, -40))); gr *= (1-.4*np.cos(w*t+.6))/gr.std()
    if PLUGIN: save(P3D+'starter.wav', .55*m+.9*puff+.30*gr, .16)
    else: save('engine/star1.wav', [.55*m+.9*puff+.30*gr, .55*m+.9*np.roll(puff, 40)+.30*np.roll(gr, 999)], .075)
def motor(name, T, f0, rms, load, seed, rough):
    rg = np.random.default_rng(seed); n = int(T*SR); t = np.arange(n)/SR; k = round(f0*T); ph = 2*np.pi*k*t/T+.35*np.sin(2*np.pi*round(3*T)*t/T)
    m = sum(np.sin(h*ph+h*h)/h**1.35 for h in (1, 2, 3, 4, 6, 9))+load*np.sin(2*np.pi*round(f0/6.5*T)*t/T)
    g = filt(rg.normal(size=n), bands((20, -40), (180, -8), (900, 0), (2600, -5), (20000, -40))); g *= (1+.35*np.sin(2*np.pi*round(f0/6.5*T)*t/T))/g.std()
    x = filt(m/m.std()+rough*g, res((240, 2, .8), (620, 3, 1), (1500, 4, .6))); 
    if PLUGIN: save(P3D+os.path.basename(name), x, .16)
    else: save(name, [x, np.roll(x, 60)], rms)
def oneshot(name, T, hits, rms, noise=.6, seed=5):
    # hits: (time, strength, ((Hz, decay s, gain), ...))
    rg = np.random.default_rng(seed); n = int(T*SR); t = np.arange(n)/SR; x = np.zeros(n)
    for at, a, modes in hits:
        u = np.maximum(t-at, 0); on = t >= at
        x += on*a*(sum(g*np.sin(2*np.pi*f*u+f)*np.exp(-u/d) for f, d, g in modes)+noise*rg.normal(size=n)*np.exp(-u/.0012))
    x *= np.minimum(1, (T-t)/.004); save(name, x, rms)
def wind():
    # canopy rush: broad, soft, a touch of slow movement
    rg = np.random.default_rng(21); T = 8; n = T*SR; t = np.arange(n)/SR
    mk = lambda: (lambda v: v/v.std())(filt(rg.normal(size=n), bands((20, -16), (70, -4), (180, 0), (500, -3), (1400, -9), (3500, -17), (9000, -32), (20000, -60))))
    lfo = 1+.10*np.sin(2*np.pi*3*t/T)+.07*np.sin(2*np.pi*7*t/T+1); 
    save(P3D+'cabin_wind.wav' if PLUGIN else 'weather/wind.wav', [mk()*lfo, mk()*np.roll(lfo, 9000)], .20)
    if PLUGIN:                                                      # open canopy: brighter rush with slow uneven buffeting
        v = filt(rg.normal(size=n), bands((20, -8), (45, 0), (160, -3), (500, -4), (1500, -5), (4000, -11), (9000, -20), (20000, -45)))
        slow = filt(rg.normal(size=n), lambda q: (q > .2)*(q < 7)*1.); slow /= slow.std()
        save(P3D+'wind_open.wav', v*np.exp(.28*np.clip(slow, -2.5, 2.5)), .22)
def roll():
    rg = np.random.default_rng(31); T = 3; n = T*SR
    mk = lambda: (lambda v: v/v.std())(filt(rg.normal(size=n), bands((18, -10), (38, 0), (95, 0), (240, -8), (800, -20), (3000, -34), (20000, -60))))
    bump = filt(pulses(n, np.sort(rg.uniform(0, T, 34)), rg.uniform(.3, 1, 34), .006), bands((20, -4), (70, 0), (300, -10), (20000, -70))); bump /= bump.std()
    
    if PLUGIN: save(P3D+'roll.wav', mk()+.6*bump, .24)
    else: save('contact/roll_runway.wav', [mk()+.6*bump, mk()+.6*bump], .24)
def skid():
    # tyre squeal: unsteady tone with rubber noise
    rg = np.random.default_rng(37); T = 2; n = T*SR; t = np.arange(n)/SR; sl = filt(rg.normal(size=n), lambda q: (q > .4)*(q < 25)*1.); sl /= sl.std()
    ph = 2*np.pi*760*t+1.6*np.cumsum(sl)/SR*2*np.pi*22; ph += (np.round(ph[-1]/2/np.pi)*2*np.pi-ph[-1])*t/T
    v = filt(rg.normal(size=n), bands((20, -50), (300, -10), (900, 0), (2200, -5), (8000, -24), (20000, -50))); save(P3D+'skid.wav', (sum(a*np.sin(h*ph) for h, a in ((1, 1), (2, .5), (3, .25)))+.9*v/v.std())*(1+.2*sl.clip(-2, 2)), .16)
def rain():
    # drops on the canopy: each one rings the thin plexiglass for a moment, over a soft hiss
    rg = np.random.default_rng(51); T = 6; n = T*SR
    def side(k):
        big = pulses(n, rg.uniform(0, T, 420), rg.uniform(.15, 1, 420)**2, .00022); big = filt(big, res((410, 5, .9), (780, 6, 1), (1350, 7, .8), (2300, 7, .5), (3900, 6, .3))); big /= big.std()
        small = pulses(n, rg.uniform(0, T, 5200), rg.uniform(.1, 1, 5200)**2, .00010); small = filt(small, res((1100, 3, .5), (2600, 4, 1), (5200, 4, .8))); small /= small.std()
        hiss = filt(rg.normal(size=n), bands((20, -50), (300, -16), (1200, -4), (4000, 0), (9000, -8), (20000, -30))); return .8*big+.7*small+.28*hiss/hiss.std()
    save(P3D+'rain.wav', [side(0), side(1)], .12)
    o = [filt(rg.normal(size=n), bands((20, -50), (250, -14), (900, -3), (3000, 0), (8000, -5), (20000, -22))) for _ in range(2)]; save(P3D+'rain_out.wav', o, .09)
def creak():
    # the airframe takes the weight: metal and glass fibre slip in little steps, first quickly, then slower
    rg = np.random.default_rng(57); T = .95; n = int(T*SR); t, a, q = [], [], .015
    for f0, f1, d, g in ((95, 38, .34, 1), (60, 88, .20, .55)):
        s = q
        while q < s+d: u = (q-s)/d; t.append(q); a.append(g*math.sin(math.pi*min(1, u*1.05+.03))**.7*rg.uniform(.6, 1)); q += rg.uniform(.88, 1.12)/(f0+(f1-f0)*u)
        q += .06
    x = pulses(n, t, a, .00035); x = filt(x, res((330, 9, 1), (610, 12, .9), (1040, 14, .7), (1720, 12, .45), (2650, 10, .2))); x *= np.minimum(1, (T-np.arange(n)/SR)/.02); save(P3D+'creak.wav', x, .11)
def fan():
    # the little fans behind the screens: air, the blades and a trace of motor whine
    rg = np.random.default_rng(23); n = 4*SR; t = np.arange(n)/SR; air = filt(rg.normal(size=n), bands((20, -40), (90, -16), (300, 0), (900, -3), (2500, -9), (6000, -18), (20000, -45))); air /= air.std()
    tone = sum(a*np.sin(2*np.pi*f*t+p) for f, a, p in ((207, .5, 0), (209.5, .4, 2), (418, .55, 1), (627, .2, 3), (1484, .10, 2)))
    save(P3D+'fan.wav', air+.45*tone, .06)
def horn():
    # reed stall horn
    T = 1; t = np.arange(SR)/SR; x = sum(np.sin(2*np.pi*468*h*t+h)/h**.7 for h in range(1, 10))*(1+.18*np.sin(2*np.pi*31*t)); save('alert/stall.wav', filt(x, res((950, 2, 1), (2100, 3, .8))), .07)
if __name__ == '__main__':
    engine(); prop(); starter(); wind(); roll(); horn()
    if PLUGIN: skid()
    motor('systems/flap.wav', 1.5, 212, .085, .5, 41, .35); motor('systems/gear.wav', 2, 148, .13, .9, 43, .6)
    oneshot('systems/click.wav', .09, [(0, .55, ((2900, .004, 1), (1500, .006, .7))), (.016, 1, ((3500, .005, 1), (2050, .008, .9), (620, .012, .6)))], .030)
    if PLUGIN:
        # toggle switch: over the spring, then home
        oneshot(P3D+'switch.wav', .12, [(0, .35, ((2700, .003, 1), (1350, .005, .7))), (.014, 1, ((3300, .004, 1), (1900, .007, .9), (560, .013, .8)))], .075)
        oneshot(P3D+'button.wav', .08, [(0, 1, ((1500, .004, 1), (820, .006, .9), (2900, .002, .4)))], .05, .35)
        oneshot(P3D+'detent.wav', .06, [(0, 1, ((4100, .0022, .7), (2300, .003, 1), (1200, .004, .5)))], .045, .3)
        oneshot(P3D+'lever.wav', .20, [(0, .4, ((900, .006, 1), (1900, .004, .5))), (.030, 1, ((210, .022, 1), (430, .018, .9), (980, .010, .6), (2100, .005, .4)))], .10)
        oneshot(P3D+'latch_open.wav', .42, [(0, 1, ((1450, .010, .9), (2700, .008, .7), (520, .020, .8))), (.085, .8, ((310, .030, 1), (690, .020, .8), (1650, .010, .5))), (.19, .3, ((180, .050, 1), (390, .030, .5)))], .11)
        oneshot(P3D+'latch_shut.wav', .50, [(0, 1, ((88, .060, 1.3), (165, .045, 1), (340, .030, .7), (760, .015, .4))), (.11, .75, ((1300, .012, .9), (2500, .009, .8), (560, .022, .8))), (.15, .4, ((1850, .008, 1), (3100, .005, .6)))], .13)
        oneshot(P3D+'door.wav', .45, [(0, 1, ((74, .070, 1.2), (138, .050, 1), (255, .035, .8), (520, .018, .5), (1150, .008, .25))), (.045, .30, ((210, .030, 1), (640, .015, .7), (1500, .006, .4)))], .16)
        oneshot(P3D+'touch.wav', .50, [(0, 1, ((46, .090, 1.3), (81, .070, 1.1), (150, .045, .7), (330, .020, .35))), (.060, .35, ((120, .040, 1), (480, .018, .5), (1300, .008, .25))), (.13, .18, ((95, .050, 1), (700, .012, .4)))], .17, .25)
        rain(); creak(); fan()
    CONTACT = ['contact/'+f for f in ('roll_ground', 'skid_dry_inn', 'skid_dry_out', 'skid_wet_inn', 'skid_wet_out')]
    if PLUGIN:
        for f in ['engine/engn1_inn', 'engine/engn1_out', 'engine/prop1', 'engine/star1', 'systems/flap', 'systems/gear', 'systems/click', 'systems/avionics', 'weather/wind', 'weather/rain', 'contact/roll_runway']+CONTACT: silent(f+'.wav')
    else:
        for f in CONTACT+['weather/rain', 'systems/avionics']:                                           # X-Plane's own are used again
            if os.path.exists(os.path.join(OUT, f+'.wav')): os.remove(os.path.join(OUT, f+'.wav'))
