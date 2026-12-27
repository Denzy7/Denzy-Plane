/* What cold, damp, sun, dust and insects do to the plane, and looking it over before a flight. Only for looks: nothing here touches how it flies.
   blender/weather.py makes the 3D parts that show these numbers */
enum { FX_FOG, FX_SMOKE, FX_DIRT, FX_GLARE, NFX };
static int fx[NFX] = {1, 1, 1, 1};                                  /* switched on the tablet, remembered */
static float fog, frost, bugs, dust, smoke, warm, glare, settle, sunx, suny, sunz, sunh, sunp; static int fogn, frostn, bugsn, dustn, wasburn, fresh_;
enum { L_DEW, L_ELEV, L_AGL, L_RAIN, L_SUNP, L_SUNH, L_ROUGH, L_GRASS, L_HY, L_COV0, L_COV1, L_COV2, L_BASE0, L_BASE1, L_BASE2, L_FUEL0, L_FUEL1, L_OIL, L_TYRE0, L_TYRE1, L_TYRE2, L_REAL, L_VIS, NL };
static Ref LR[NL] = {{"sim/weather/dewpoi_sealevel_c", 0, 0}, {"sim/flightmodel/position/elevation", 0, 0}, {"sim/flightmodel/position/y_agl", 0, 0}, {"sim/weather/rain_percent", 0, 0}, {"sim/graphics/scenery/sun_pitch_degrees", 0, 0}, {"sim/graphics/scenery/sun_heading_degrees", 0, 0},
    {"sim/flightmodel2/gear/on_noisy[1]", 0, 0}, {"sim/flightmodel2/gear/on_grass[1]", 0, 0}, {"sim/graphics/view/pilots_head_y", 0, 0}, {"sim/weather/cloud_coverage[0]", 0, 0}, {"sim/weather/cloud_coverage[1]", 0, 0}, {"sim/weather/cloud_coverage[2]", 0, 0},
    {"sim/weather/cloud_base_msl_m[0]", 0, 0}, {"sim/weather/cloud_base_msl_m[1]", 0, 0}, {"sim/weather/cloud_base_msl_m[2]", 0, 0}, {"sim/flightmodel/weight/m_fuel[0]", 0, 0}, {"sim/flightmodel/weight/m_fuel[1]", 0, 0}, {C2 "engine/indicators/oil_quantity_ratio[0]", 0, 0},
    {"sim/operation/failures/rel_tire1", 0, 0}, {"sim/operation/failures/rel_tire2", 0, 0}, {"sim/operation/failures/rel_tire3", 0, 0},
    {"sim/weather/use_real_weather_bool", 0, 0}, {"sim/weather/visibility_reported_m", 0, 0}};
#define LV(i) get(&LR[i])
static float unit(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
static float toward(float v, float to, float up, float down) { return to > v ? fminf(to, v+up) : fmaxf(to, v-down); }
static int steps(float v, int n) { return v < .04f ? 0 : (int)fminf(n, 1+floorf(v*n)); }
static void weather(float dt) {                                    /* a few times a second */
    int burn = V(BURN) > 0, ground = V(GROUND) > 0, shut = V(CANOPY) < .5f || fresh_; float oat = V(OAT), dry = oat-(LV(L_DEW)-.0018f*LV(L_ELEV)), sun = LV(L_SUNP), v = V(GS), rain = LV(L_RAIN);
    int real = LV(L_REAL) > 0; dry = fminf(dry, rain > .1f ? 2 : 1+(LV(L_VIS)-3000)/1500);     /* mist and rain mean damp air. With weather set by hand X-Plane's dew point is always far too dry */
    if (fresh_) warm = !ground;                                      /* stood there all night, also if X-Plane starts with the engine running */
    warm = unit(warm+(burn ? dt/150 : -dt/900));
    float damp = unit((7-dry)/5)*fmaxf(unit((25-sun)/10), unit((8000-LV(L_VIS))/3000));      /* mornings, evenings and nights: at noon the sun warms the glass, but not through mist */
    float want = shut ? .85f*damp*unit((20-oat)/10)*(1-(ground ? 1-.35f*unit((4-dry)/2) : 1)*unit(1.6f*warm)) : 0, ice = ground && !burn && oat < .5f && (dry < 6 || !real) && sun < 15;
    if (fresh_) { fresh_ = 0; fog = want; frost = ice ? unit(.45f-oat/10) : 0; }     /* it stood there all night */
    fog = toward(fog, want, dt/60, shut ? dt/40 : dt/12);
    frost = toward(frost, ice ? unit(.45f-oat/10) : 0, dt/1500, oat > 1 || sun > 15 ? dt/240 : warm > .3f ? dt/100 : 0);
    if (v > 25 && !ground && LV(L_AGL) < 600 && sun > -4) bugs = unit(bugs+dt*v/60*unit((oat-6)/14)/7200);
    if (ground && v > 2) dust = unit(dust+dt*fminf(v, 25)/15*(LV(L_ROUGH) > 0 || LV(L_GRASS) > 0 ? 1/300.f : 1/14400.f));
    if (rain > .1f) { dust = fmaxf(0, dust-dt*rain/400); bugs = fmaxf(0, bugs-dt*rain/1800); }
    if (burn && !wasburn && dt < 5) smoke = .35f+.65f*(1-warm)*unit((30-oat)/25+.3f);
    wasburn = burn; smoke = smoke < .02f ? 0 : smoke*expf(-dt/(burn ? 4.5f : 1.5f));
    fogn = fx[FX_FOG] ? steps(fog, 8) : 0; frostn = fx[FX_FOG] ? steps(frost, 4) : 0; bugsn = fx[FX_DIRT] ? steps(bugs, 4) : 0; dustn = fx[FX_DIRT] ? steps(dust, 4) : 0;
}
static void wash(void) { bugs = dust = 0; }
static void wipe(void) { fog = frost = 0; }
static float puff(void *p) { (void)p; return fx[FX_SMOKE] ? smoke : 0; }
/* scratches in the plastic light up in rings around the sun. The ring stands in front of the eye, in the direction of the sun */
static void sunring(void) {
    float p = LV(L_SUNP)*.0174533f, h = LV(L_SUNH)*.0174533f, ct = cosf(V(THE)*.0174533f), st = sinf(V(THE)*.0174533f), cp = cosf(V(PHI)*.0174533f), sp = sinf(V(PHI)*.0174533f), cs = cosf(V(PSI)*.0174533f), ss = sinf(V(PSI)*.0174533f);
    float wx = cosf(p)*sinf(h), wy = sinf(p), wz = -cosf(p)*cosf(h), x = wx*cs+wz*ss, z = wz*cs-wx*ss, y = wy*ct+z*st, d[3]; d[2] = z*ct-wy*st; d[0] = x*cp-y*sp; d[1] = x*sp+y*cp;
    float a = unit(LV(L_SUNP)/4+.4f)*unit((LV(L_VIS)-3000)/12000); for (int i = 0; i < 3; i++) if (LV(L_COV0+i) >= 5 && LV(L_BASE0+i) > LV(L_ELEV)) a = 0;
    glare = !fx[FX_GLARE] || V(EXTERNAL) || walking() ? 0 : a; if (glare <= 0) return;
    sunx = V(HX)+1.3f*d[0]; suny = LV(L_HY)+V(CGY)*.3048f+1.3f*d[1]; sunz = V(HZ)+V(CGZ)*.3048f+1.3f*d[2]; sunh = atan2f(d[0], -d[2])*57.29578f; sunp = asinf(lim(d[1], 1))*57.29578f;
}
/* ------------------------------------------------------------------ looking it over: click on it from outside */
enum { W_FUEL, W_OIL, W_TYRES, W_PROP, W_CONTROLS, NWALK };
static const char *WREF[NWALK] = {"fuel", "oil", "tyres", "prop", "controls"};
static const struct { int k; float a[3], b[3], r; const char *n; int d; } LOOK[] = {
    {W_FUEL, {-3, -.30f, 4.55f}, {-3, -.30f, 4.56f}, .14f, "Left fuel cap", 0}, {W_FUEL, {3, -.30f, 4.55f}, {3, -.30f, 4.56f}, .14f, "Right fuel cap", 1}, {W_OIL, {.24f, .30f, 1.08f}, {.24f, .30f, 1.22f}, .13f, "Oil", 0},
    {W_TYRES, {0, -1.55f, 1.65f}, {0, -1.55f, 1.69f}, .22f, "Nose tyre", 0}, {W_TYRES, {-2.55f, -1.45f, 5.5f}, {-2.55f, -1.45f, 5.51f}, .22f, "Left tyre", 1}, {W_TYRES, {2.55f, -1.45f, 5.5f}, {2.55f, -1.45f, 5.51f}, .22f, "Right tyre", 2},
    {W_PROP, {0, -.05f, -.55f}, {0, -.05f, -.35f}, .30f, "Propeller", 0}, {W_CONTROLS, {-6.3f, -.15f, 5.62f}, {-5.2f, -.27f, 5.78f}, .16f, "Left aileron", 0}, {W_CONTROLS, {6.3f, -.15f, 5.62f}, {5.2f, -.27f, 5.78f}, .16f, "Right aileron", 1},
    {W_CONTROLS, {-2.5f, .1f, 11.2f}, {2.5f, .1f, 11.2f}, .16f, "Elevator", 2}, {W_CONTROLS, {0, .9f, 11.3f}, {0, 2.6f, 11.5f}, .18f, "Rudder", 3}};
#define NLOOK (int)(sizeof LOOK/sizeof *LOOK)
static int seen_[sizeof LOOK/sizeof *LOOK];
static int walked(int k) { for (int i = 0; i < NLOOK; i++) if (LOOK[i].k == k && !seen_[i]) return 0; return 1; }
static int g_walk(void *p) { return walked((int)(intptr_t)p); }
static void found(int i, char *s, int n) {
    const char *w = LOOK[i].n; int d = LOOK[i].d;
    if (LOOK[i].k == W_PROP && V(IGNKEY) > 0) { snprintf(s, n, "%s: IGNITION IS ON, a good swing starts it", w); return; }
    switch (!seen_[i] ? -1 : LOOK[i].k) {
        case W_FUEL: { float g = LV(L_FUEL0+d)/2.72f; snprintf(s, n, g < .5f ? "%s: empty" : "%s: %.1f gal, no water in it", w, g); break; }
        case W_OIL: { float q = LV(L_OIL); snprintf(s, n, q < .5f ? "%s: low, %d%%" : "%s: %d%%, good", w, (int)lroundf(100*q)); break; }
        case W_TYRES: snprintf(s, n, LV(L_TYRE0+d) > 5.5f ? "%s: FLAT" : "%s: hard, good tread", w); break;
        case W_PROP: snprintf(s, n, "%s: no nicks, nothing loose", w); break;
        case W_CONTROLS: snprintf(s, n, "%s: hinges and rods good", w); break;
        default: snprintf(s, n, LOOK[i].k == W_PROP || LOOK[i].k == W_CONTROLS ? "%s: hold and move it" : "%s: click to check", w);
    }
}
