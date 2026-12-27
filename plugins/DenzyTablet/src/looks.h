/* What cold, damp, sun, dust and insects do to the plane. Only for looks: nothing here touches how it flies.
   blender/weather.py makes the 3D parts that show these numbers */
enum { FX_FOG, FX_SMOKE, FX_DIRT, FX_GLARE, NFX };
static int fx[NFX] = {1, 1, 1, 1};                                  /* switched on the tablet, remembered */
static float fog, frost, bugs, dust, smoke, warm, glare, settle, sunx, suny, sunz, sunh, sunp; static int fogn, frostn, bugsn, dustn, wasburn, fresh_;
enum { L_DEW, L_ELEV, L_AGL, L_RAIN, L_SUNP, L_SUNH, L_ROUGH, L_GRASS, L_HY, L_COV0, L_COV1, L_COV2, L_BASE0, L_BASE1, L_BASE2, L_REAL, L_VIS, NL };
static Ref LR[NL] = {{"sim/weather/dewpoi_sealevel_c", 0, 0}, {"sim/flightmodel/position/elevation", 0, 0}, {"sim/flightmodel/position/y_agl", 0, 0}, {"sim/weather/rain_percent", 0, 0}, {"sim/graphics/scenery/sun_pitch_degrees", 0, 0}, {"sim/graphics/scenery/sun_heading_degrees", 0, 0},
    {"sim/flightmodel2/gear/on_noisy[1]", 0, 0}, {"sim/flightmodel2/gear/on_grass[1]", 0, 0}, {"sim/graphics/view/pilots_head_y", 0, 0}, {"sim/weather/cloud_coverage[0]", 0, 0}, {"sim/weather/cloud_coverage[1]", 0, 0}, {"sim/weather/cloud_coverage[2]", 0, 0},
    {"sim/weather/cloud_base_msl_m[0]", 0, 0}, {"sim/weather/cloud_base_msl_m[1]", 0, 0}, {"sim/weather/cloud_base_msl_m[2]", 0, 0},
    {"sim/weather/use_real_weather_bool", 0, 0}, {"sim/weather/visibility_reported_m", 0, 0}};
#define LV(i) get(&LR[i])
static float unit(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
static float toward(float v, float to, float up, float down) { return to > v ? fminf(to, v+up) : fmaxf(to, v-down); }
static int steps(float v, int n) { return v < .04f ? 0 : (int)fminf(n, 1+floorf(v*n)); }
static void weather(float dt) {                                    /* a few times a second */
    int burn = V(BURN) > 0, ground = V(GROUND) > 0, shut = V(CANOPY) < .5f; float oat = V(OAT), dry = oat-(LV(L_DEW)-.0018f*LV(L_ELEV)), sun = LV(L_SUNP), v = V(GS), rain = LV(L_RAIN);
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
