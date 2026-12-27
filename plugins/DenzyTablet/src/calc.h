/* The numbers behind the Calculator page. Everything comes from test flights of this plane in X-Plane 11 (docs/DenzyPlane2_performance.pdf), nothing from a real one.
   Air density rho in kg/m3 does most of the work: thin air from height or heat costs power, and needs more speed over the ground for the same airspeed. */
typedef struct { float lb, elev, temp, wind, cruise, thr, gal; } Plan;         /* wind: from ahead, minus is from behind. thr 0..1 */
typedef struct { float da, vr, vlo, roll, over50, climb, climb_top, ktas, kias, gph, hours, nm, vapp, land_roll, land; int level; } Perf;
static float lerp(float a, float b, float t) { return a+(b-a)*t; }
static float density(float ft, float c) { return 101325*powf(1-6.8756e-6f*ft, 5.2559f)/(287.05f*(c+273.15f)); }
static float density_alt(float rho) { return (1-powf(rho/1.225f, .23497f))/6.8756e-6f; }
/* level flight at 698 lb: rows are the density, columns the throttle. 0: does not hold height. In the densest row 70% and 90% are in between the flown ones */
#define NR 5
#define NT 6
static const float CR[NR] = {.8328f, .8873f, .9443f, 1.0043f, 1.1718f}, CT[NT] = {.55f, .65f, .70f, .80f, .90f, 1};
static const float TAS_[NR][NT] = {{0, 0, 0, 129.6f, 152.4f, 166.9f}, {0, 0, 0, 140.2f, 155.5f, 167.6f}, {0, 0, 122.0f, 144.2f, 159.3f, 166.2f}, {0, 113.0f, 128.8f, 147.0f, 160.0f, 168.9f}, {0, 129.0f, 137.0f, 151.0f, 162.0f, 171.9f}};
static const float GPH_[NR][NT] = {{0, 0, 0, 2.98f, 3.65f, 4.31f}, {0, 0, 0, 3.15f, 3.85f, 4.53f}, {0, 0, 2.60f, 3.31f, 4.04f, 4.76f}, {0, 2.43f, 2.73f, 3.48f, 4.23f, 4.98f}, {0, 2.70f, 3.08f, 3.86f, 4.69f, 5.51f}};
static float table(const float t[NR][NT], float rho, float thr) {
    int i = 0, j = 0; while (i < NR-2 && rho > CR[i+1]) i++;
    while (j < NT-2 && thr > CT[j+1]+1e-4f) j++;
    float u = (rho-CR[i])/(CR[i+1]-CR[i]), v = (thr-CT[j])/(CT[j+1]-CT[j]); u = u < 0 ? 0 : u > 1 ? 1 : u;
    if (thr < CT[0]-1e-4f) return 0;
    float r[2]; for (int k = 0; k < 2; k++) { float a = t[i+k][j], b = t[i+k][j+1]; r[k] = v > .999f ? b : v < .001f ? a : a > 0 && b > 0 ? lerp(a, b, v) : 0; }
    return u > .999f ? r[1] : u < .001f ? r[0] : r[0] > 0 && r[1] > 0 ? lerp(r[0], r[1], u) : 0;
}
/* Takeoff: one notch of flaps, nose up from 68 kias, paved and dry. Fitted to flights at 600, 660 and 720 lb, at three temperatures and in 15 kt of wind.
   Near the ground X-Plane slows the wind down, the wheels feel about a quarter of it */
static float still_air(float wind, float kt) { float k = 1-wind/kt; return k < .3f ? .3f : k; }
static Perf perform(const Plan *p) {
    Perf r; memset(&r, 0, sizeof r); float rho = density(p->elev, p->temp), up = p->cruise > p->elev ? p->cruise-p->elev : 0, rc = density(p->elev+up, p->temp-.00198f*up);
    r.da = density_alt(rho); float w = p->lb/660, s = sqrtf(1.225f/rho);
    r.vlo = 76*sqrtf(w); r.vr = 68; float near_ = powf(still_air(p->wind/4, r.vlo*s), 1.85f);
    r.roll = 1921*powf(w, 1.16f)*powf(1.045f/rho, 2.11f)*near_; r.over50 = r.roll+1172*powf(w, 4.36f)*powf(1.045f/rho, 2.99f)*still_air(p->wind, 30);
    r.climb = 876-2.97f*(p->lb-698)+2229*(rho-1.03f); r.climb_top = 876-2.97f*(p->lb-698)+2229*(rc-1.03f);
    r.ktas = table(TAS_, rc, p->thr); r.gph = table(GPH_, rc, p->thr); r.level = r.ktas > 0 && r.climb_top > 0;
    if (r.level) { r.kias = r.ktas*sqrtf(rc/1.225f); r.hours = p->gal/r.gph; r.nm = (r.hours > .5f ? r.hours-.5f : 0)*r.ktas; }
    r.vapp = 80;                                                /* full flaps, over the threshold at 27 ft: at 698 lb it touched down after 1150 ft and rolled 880 */
    r.land_roll = 880*p->lb/698*1.045f/rho*powf(still_air(p->wind/4, 72*s), 1.85f); r.land = r.land_roll+1150*sqrtf(1.045f/rho)*still_air(p->wind, 80*s);
    return r;
}
