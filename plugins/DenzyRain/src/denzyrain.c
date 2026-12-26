/* Rain (and ice) on the canopy glass, drawn by Saso Kiselkov's librain: https://github.com/skiselkov/librain
   The glass and the things in front of it are in objects/librain, made by blender/rain.py. Works with OpenGL only, stays off with Vulkan and in VR.
   This only sets librain up and says when to draw. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <XPLMDataAccess.h>
#include <XPLMDisplay.h>
#include <XPLMPlanes.h>
#include <XPLMPlugin.h>
#include <XPLMProcessing.h>
#include <XPLMUtilities.h>
#include <acfutils/crc64.h>
#include <acfutils/glew.h>
#include <acfutils/glutils.h>
#include <acfutils/helpers.h>
#include <acfutils/log.h>
#include <acfutils/time.h>
#include "librain.h"

enum { G = 2 };
static librain_glass_t glass[G]; static obj8_t *mask;
static char plane[1024], shaders[1024];
static enum { WAIT, READY, OFF } state;
static int drops = 1, works; static char prefs[1100];             /* switched on and off with denzy/rain/drops, on the tablet under Settings. Remembered */
static int g_int(void *p) { return *(int *)p; }
static void s_drops(void *p, int v) { (void)p; if (drops == (v > 0)) return; drops = v > 0; FILE *f = fopen(prefs, "w"); if (f) { fprintf(f, "drops %d\n", drops); fclose(f); } }
static XPLMDataRef own[2];
static int on, glok; static float wet, told;
enum { WATER, EXTERNAL, VR, VULKAN, RUNNING, HX, HZ, TEMP, NR };
static const char *RN[NR] = {"sim/weather/precipitation_on_aircraft_ratio", "sim/graphics/view/view_is_external", "sim/graphics/VR/enabled", "sim/graphics/view/using_modern_driver",
    "sim/flightmodel/engine/ENGN_running", "sim/graphics/view/pilots_head_x", "sim/graphics/view/pilots_head_z", "sim/weather/temperature_ambient_c"};
static XPLMDataRef R[NR];
static float get(int i) {
    if (!R[i]) return 0;
    XPLMDataTypeID t = XPLMGetDataRefTypes(R[i]); int v = 0;
    if (t & xplmType_Float) return XPLMGetDataf(R[i]);
    if (t & xplmType_Int) return XPLMGetDatai(R[i]);
    if (t & xplmType_IntArray) XPLMGetDatavi(R[i], &v, 0, 1);
    return v;
}
static void note(const char *s) { XPLMDebugString("DenzyRain: "); XPLMDebugString(s); XPLMDebugString("\n"); }

/* the water moves on a square, x and y from 0 to 1, and is pushed away from each point. y runs from the nose to the tail.
   x goes round from the left sill over the roof to the right */
static const struct { const char *file; double slant, gx, gy, gravity, prop, slip; } GL[G] = {
    {"front", 1, .5, 1.6, .35, .7, 1}, {"hatch", 1, .5, .26, .3, .4, 0}};
static obj8_t *load(const char *n) { char f[1200]; snprintf(f, sizeof f, "%s/objects/librain/%s.obj", plane, n); return obj8_parse(f, (vect3_t){0, 0, 0}); }
static int setup(void) {
    memset(glass, 0, sizeof glass);
    for (int i = 0; i < G; i++) {
        librain_glass_t *g = &glass[i];
        g->name = GL[i].file; g->slant_factor = GL[i].slant;
        g->gravity_point = (vect2_t){GL[i].gx, GL[i].gy}; g->gravity_factor = GL[i].gravity;
        g->wind_point = (vect2_t){.5, -2}; g->wind_factor = 1; g->wind_normal = GL[i].slip; g->max_tas = 75;
        g->thrust_point = (vect2_t){.5, -2}; g->thrust_factor = GL[i].prop; g->max_thrust = 1100;       /* N, the wind of the propeller */
        g->therm_inertia = 20; g->cabin_temp = 294;
        g->qual.use_compute = B_TRUE; g->qual.num_droplets = 8192;                  /* falls back by itself on older graphics cards */
        if (!(g->obj = load(GL[i].file))) return 0;
    }
    return (mask = load("mask")) != NULL;
}
static void stop(void) { if (on) librain_fini(); on = 0; }
static int draw(XPLMDrawingPhase p, int before, void *r) {
    (void)p; (void)before; (void)r; if (!on) return 1;
    librain_draw_prepare_all();
    for (unsigned i = 0; i < librain_get_call_count(); i++) { librain_draw_prepare_eye(i, B_FALSE); librain_draw_z_depth(mask, NULL); librain_draw_exec(); }
    librain_draw_finish_all();
    return 1;
}
static float loop(float dt, float a, int n, void *r) {
    (void)a; (void)n; (void)r;
    if (state == OFF) return 0;
    if (state == WAIT) {
        if (get(VULKAN) > 0) { note("off, it needs OpenGL"); state = OFF; works = 0; return 0; }
        state = glok && setup() ? READY : OFF; note(state == READY ? "ready" : "off, see the messages above"); works = state == READY; return -1;
    }
    wet = get(WATER) > .001f ? 90 : fmaxf(0, wet-dt);                                   /* the drops stay for a while after the rain */
    int inside = get(EXTERNAL) == 0 && fabsf(get(HX)) < .8f && fabsf(get(HZ)-.24f) < 1.5f;      /* from outside it would shine through all that is in front */
    int want = drops && wet > 0 && inside && !(get(VR) > 0);
    if (want != on) {
        if (!want) { told += dt; if (drops && wet > 0 && told < 20) { librain_set_enabled(B_FALSE); return -1; } stop(); }           /* a short look outside keeps the drops */
        else if (librain_init(shaders, glass, G)) on = 1;
        else { note("librain did not start, see the messages above"); state = OFF; works = 0; return 0; }
    }
    told = 0; if (on) librain_set_enabled(B_TRUE);
    int warm = get(RUNNING) > 0;                                                    /* warm air from the engine keeps the front clear of ice: x1, x2, y1, y2 */
    glass[0].heat_zones[0] = .1f*warm; glass[0].heat_zones[1] = .9f*warm; glass[0].heat_zones[2] = 0; glass[0].heat_zones[3] = .6f*warm; glass[0].heat_tgt_temps[0] = 500*warm;
    return -1;
}

static void dbg(const char *s) { XPLMDebugString(s); }
PLUGIN_API int XPluginStart(char *name, char *sig, char *desc) {
    char f[256], *q; XPLMPluginID me = XPLMGetMyID();
    strcpy(name, "DenzyPlane 2 rain"); strcpy(sig, "denzy.denzyplane2.rain"); strcpy(desc, "Rain on the canopy, drawn by librain");
    XPLMEnableFeature("XPLM_USE_NATIVE_PATHS", 1);
    log_init(dbg, "DenzyRain"); crc64_init(); crc64_srand(microclock()+clock()); glutils_texsz_init();
    XPLMGetPluginInfo(me, NULL, shaders, NULL, NULL);                                       /* .../DenzyRain/64/lin.xpl */
    for (int i = 0; i < 2; i++) { char *a = strrchr(shaders, '/'), *b = strrchr(shaders, '\\'); if ((q = a > b ? a : b)) *q = 0; }
    snprintf(prefs, sizeof prefs, "%s/rain_prefs.txt", shaders); FILE *s = fopen(prefs, "r"); drops = 1; if (s) { if (fscanf(s, "drops %d", &drops) != 1) drops = 1; fclose(s); }
    strncat(shaders, "/shaders", sizeof shaders-strlen(shaders)-1);
    XPLMGetNthAircraftModel(0, f, plane); { char *a = strrchr(plane, '/'), *b = strrchr(plane, '\\'); if ((q = a > b ? a : b)) *q = 0; }
    GLenum e = glewInit(); glok = (e == GLEW_OK || e == GLEW_ERROR_NO_GLX_DISPLAY) && GLEW_VERSION_2_1;
    for (int i = 0; i < NR; i++) R[i] = XPLMFindDataRef(RN[i]);
    works = 0; own[0] = XPLMRegisterDataAccessor("denzy/rain/drops", xplmType_Int, 1, g_int, s_drops, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, &drops, &drops);
    own[1] = XPLMRegisterDataAccessor("denzy/rain/works", xplmType_Int, 0, g_int, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, &works, 0);
    return 1;
}
PLUGIN_API int XPluginEnable(void) { state = WAIT; wet = 0; XPLMRegisterDrawCallback(draw, xplm_Phase_LastScene, 0, NULL); XPLMRegisterFlightLoopCallback(loop, 1, NULL); return 1; }
PLUGIN_API void XPluginDisable(void) {
    XPLMUnregisterDrawCallback(draw, xplm_Phase_LastScene, 0, NULL); XPLMUnregisterFlightLoopCallback(loop, NULL); stop();
    for (int i = 0; i < G; i++) if (glass[i].obj) { obj8_free(glass[i].obj); glass[i].obj = NULL; }
    if (mask) { obj8_free(mask); mask = NULL; }
}
PLUGIN_API void XPluginStop(void) { for (int i = 0; i < 2; i++) XPLMUnregisterDataAccessor(own[i]); glutils_texsz_fini(); }
PLUGIN_API void XPluginReceiveMessage(XPLMPluginID from, int msg, void *p) { (void)from; (void)msg; (void)p; }
