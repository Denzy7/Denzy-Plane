/* DenzySound: 3D engine, prop, wind and system sounds for the DenzyPlane 2 (X-Plane 11).
   Sound only: it never touches how the plane flies.
   Every sound sits at its real place on the plane. The cabin muffles what is outside until the canopy opens.
   Build: CMakeLists.txt   Test: test.c */
#define _GNU_SOURCE
#if IBM
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#undef far
#undef near
#define dlopen(n, f) ((void *)LoadLibraryA(n))
#define dlsym(l, n) ((void *)GetProcAddress((HMODULE)(l), n))
#else
#include <dlfcn.h>
#endif
#include <math.h>
#include <stdint.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <AL/al.h>
#include <AL/alc.h>
#include <AL/alext.h>
#include <AL/efx.h>
#include "XPLMCamera.h"
#include "XPLMDataAccess.h"
#include "XPLMPlugin.h"
#include "XPLMProcessing.h"
#include "XPLMUtilities.h"

/* OpenAL is loaded by hand so we never pick up a copy exported by X-Plane or another plugin */
#define ALF(X) X(alGenBuffers) X(alDeleteBuffers) X(alBufferData) X(alGenSources) X(alDeleteSources) X(alSourcei) X(alSourcef) \
    X(alSource3f) X(alSource3i) X(alSourcePlay) X(alSourceStop) X(alListenerfv) X(alListener3f) X(alListenerf) X(alDistanceModel) X(alDopplerFactor) X(alGetError) X(alGetProcAddress) X(alIsExtensionPresent) \
    X(alcOpenDevice) X(alcCloseDevice) X(alcCreateContext) X(alcDestroyContext) X(alcMakeContextCurrent) X(alcGetCurrentContext) X(alcIsExtensionPresent) X(alcGetProcAddress)
#define X(f) static __typeof__(f) *p_##f;
ALF(X)
#undef X
static PFNALCSETTHREADCONTEXTPROC setThread; static PFNALCGETTHREADCONTEXTPROC getThread;
static int hasRadius;      /* AL_EXT_SOURCE_RADIUS: gives sounds a size, so they never sit in one ear only */
static LPALGENFILTERS genFilters; static LPALDELETEFILTERS delFilters; static LPALFILTERI filteri; static LPALFILTERF filterf;

static void *lib; static ALCdevice *dev; static ALCcontext *ctx, *prev;
static void say(const char *m) { char b[1600]; snprintf(b, sizeof b, "DenzySound: %s\n", m); XPLMDebugString(b); }
static void enter(void) { if (setThread) { prev = getThread(); setThread(ctx); } else { prev = p_alcGetCurrentContext(); p_alcMakeContextCurrent(ctx); } }
static void leave(void) { if (setThread) setThread(prev); else p_alcMakeContextCurrent(prev); }

/* X-Plane stops calling plugins in the flight configuration screen and while loading, but the loops would play on at their
   last volume. A small thread pauses the sound device when the calls stop, the next call resumes it. */
static LPALCDEVICEPAUSESOFT devPause; static LPALCDEVICERESUMESOFT devResume;
static pthread_mutex_t mtx = PTHREAD_MUTEX_INITIALIZER; static pthread_t dog; static int dogOn, dogQuit, held; static double beat;
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec+t.tv_nsec*1e-9; }
static void *watch(void *a) {
    for (;;) {
        usleep(50000); pthread_mutex_lock(&mtx); int quit = dogQuit;
        if (!quit && !held && now()-beat > .4) { devPause(dev); held = 1; }
        pthread_mutex_unlock(&mtx); if (quit) return a;
    }
}
static void alive(void) {
    if (!dogOn) return;
    pthread_mutex_lock(&mtx); int was = held; if (held) { devResume(dev); held = 0; } beat = now(); pthread_mutex_unlock(&mtx);
    static int notes; if (was && notes < 20) { say("resumed after X-Plane stopped for a menu or loading"); notes++; }
}
static void dogStart(void) {
    dogQuit = held = 0; beat = now();
    if (!p_alcIsExtensionPresent(dev, "ALC_SOFT_pause_device")) return;
    devPause = (LPALCDEVICEPAUSESOFT)p_alcGetProcAddress(dev, "alcDevicePauseSOFT"); devResume = (LPALCDEVICERESUMESOFT)p_alcGetProcAddress(dev, "alcDeviceResumeSOFT");
    dogOn = devPause && devResume && !pthread_create(&dog, NULL, watch, NULL);
}
static void dogStop(void) {
    if (!dogOn) return;
    pthread_mutex_lock(&mtx); dogQuit = 1; pthread_mutex_unlock(&mtx); pthread_join(dog, NULL); dogOn = 0;
    if (held) { devResume(dev); held = 0; }
}

/* ---- sounds. Positions in metres from the Plane Maker reference point (as in the .obj files): x right, y up, z aft */
enum { EXHAUST_L, EXHAUST_R, INTAKE, PROP, STARTER, GEAR, FLAP, TIP_L, TIP_R, TAIL, ROLL_N, ROLL_L, ROLL_R, SKID, WIND_L, WIND_R, CABIN, CABIN_WIND, RAIN, RAIN_OUT, FAN,
    /* from here on played once at a time */ ONCE, DOOR_N = ONCE, DOOR_L, DOOR_R, TOUCH_N, TOUCH_L, TOUCH_R, CREAK, LATCH_OPEN, LATCH_SHUT, SWITCH_A, SWITCH_B, LEVER_A, LEVER_B, BUTTON_A, BUTTON_B, DETENT_A, DETENT_B, NS };
typedef struct { const char *file; float pos[3], ref; int flat; } Def;       /* ref: distance of full loudness, flat: stereo, not placed */
static const Def D[NS] = {
    [EXHAUST_L]  = {"exhaust.wav",    {-.13f, -.33f,  .62f}, 9.f, 0},
    [EXHAUST_R]  = {"exhaust.wav",    { .13f, -.33f,  .62f}, 9.f, 0},
    [INTAKE]     = {"intake.wav",     { 0.f,  -.05f,  .20f}, 6.f, 0},
    [PROP]       = {"prop.wav",       { 0.f,  -.02f, -.12f}, 9.f, 0},
    [STARTER]    = {"starter.wav",    { 0.f,  -.12f,  .25f}, 5.f, 0},
    [GEAR]       = {"gear.wav",       { 0.f,  -.30f, 1.45f}, 1.f, 0},
    [FLAP]       = {"flap.wav",       {-.10f, -.25f, 1.85f}, 1.f, 0},
    [TIP_L]      = {"wind_open.wav",  {-2.2f,  .00f, 1.45f}, 5.f, 0},
    [TIP_R]      = {"wind_open.wav",  { 2.2f,  .00f, 1.45f}, 5.f, 0},
    [TAIL]       = {"wind_open.wav",  { 0.f,   .35f, 3.40f}, 5.f, 0},
    [ROLL_N]     = {"roll.wav",       { 0.f,  -.55f,  .51f}, 3.f, 0},
    [ROLL_L]     = {"roll.wav",       {-.655f,-.50f, 1.68f}, 3.f, 0},
    [ROLL_R]     = {"roll.wav",       { .655f,-.50f, 1.68f}, 3.f, 0},
    [SKID]       = {"skid.wav",       { 0.f,  -.52f, 1.68f}, 4.f, 0},
    [WIND_L]     = {"wind_open.wav",  {-.34f,  .42f, 1.15f}, 1.f, 0},
    [WIND_R]     = {"wind_open.wav",  { .34f,  .42f, 1.15f}, 1.f, 0},
    [CABIN]      = {"cabin.wav",      {0}, 1.f, 1},
    [CABIN_WIND] = {"cabin_wind.wav", {0}, 1.f, 1},
    [RAIN]       = {"rain.wav",       {0}, 1.f, 1},
    [RAIN_OUT]   = {"rain_out.wav",   {0}, 1.f, 1},
    [FAN]        = {"fan.wav",        { 0.f,   .05f, 1.10f}, .8f, 0},        /* behind the screens. X-Plane's own is silent (sounds/systems/avionics.wav), it would not go under the headset */
    [DOOR_N]     = {"door.wav",       { 0.f,  -.28f,  .50f}, 2.f, 0},
    [DOOR_L]     = {"door.wav",       {-.45f, -.20f, 1.68f}, 2.f, 0},
    [DOOR_R]     = {"door.wav",       { .45f, -.20f, 1.68f}, 2.f, 0},
    [TOUCH_N]    = {"touch.wav",      { 0.f,  -.50f,  .51f}, 3.f, 0},
    [TOUCH_L]    = {"touch.wav",      {-.655f,-.45f, 1.68f}, 3.f, 0},
    [TOUCH_R]    = {"touch.wav",      { .655f,-.45f, 1.68f}, 3.f, 0},
    [CREAK]      = {"creak.wav",      { 0.f,  -.15f, 2.05f}, 1.f, 0},
    [LATCH_OPEN] = {"latch_open.wav", {-.28f,  .16f, 1.31f}, 1.f, 0},
    [LATCH_SHUT] = {"latch_shut.wav", {-.28f,  .16f, 1.31f}, 1.f, 0},
    /* these move to the control that is used, two each so quick ones overlap */
    [SWITCH_A]   = {"switch.wav",     {0}, 1.f, 0}, [SWITCH_B] = {"switch.wav", {0}, 1.f, 0}, [LEVER_A]  = {"lever.wav",  {0}, 1.f, 0}, [LEVER_B]  = {"lever.wav",  {0}, 1.f, 0},
    [BUTTON_A]   = {"button.wav",     {0}, 1.f, 0}, [BUTTON_B] = {"button.wav", {0}, 1.f, 0}, [DETENT_A] = {"detent.wav", {0}, 1.f, 0}, [DETENT_B] = {"detent.wav", {0}, 1.f, 0},
};
static ALuint buf[NS], src[NS], flt[NS]; static int ready; 
/* loudness by kind, 1 is normal. On the tablet under Settings, also as denzy/sound/..., and remembered in volume.txt in this order */
enum { ALL, V_ENGINE, V_WIND, V_RAIN, V_WHEELS, V_CLICKS, V_HEADSET, NV }; static const char *VN[NV] = {"all", "engine", "wind", "rain", "wheels", "clicks", "headset"};       /* headset: how much of the noise it takes away, 0 to 1 */
static float userVol[NV] = {1, 1, 1, 1, 1, 1, .7f}; static char volfile[1400]; static XPLMDataRef vr[NV];
static int kind(int i) { return i == FAN ? -1 : i <= STARTER || i == CABIN ? V_ENGINE : (i >= TIP_L && i <= TAIL) || i == WIND_L || i == WIND_R || i == CABIN_WIND ? V_WIND : i == RAIN || i == RAIN_OUT ? V_RAIN : i >= LATCH_OPEN ? V_CLICKS : V_WHEELS; }
static float g_vol(void *p) { return *(float *)p; }
static void s_vol(void *p, float v) {
    float top = p == &userVol[V_HEADSET] ? 1 : 3; v = v > 0 ? v < top ? v : top : 0; if (*(float *)p == v) return; *(float *)p = v;
    FILE *f = volfile[0] ? fopen(volfile, "w") : NULL; if (f) { for (int i = 0; i < NV; i++) fprintf(f, "%.2f%s", userVol[i], i < NV-1 ? " " : "\n"); fclose(f); }
}
static float at[NS][3], amp[NS], pit[NS]; static int due[NS];             /* sounds played once: where, how loud, how high, and to be started this frame */

static int loadWav(const char *path, ALuint b) {
    FILE *f = fopen(path, "rb"); unsigned char h[12], c[8]; int ch = 0, rate = 0, bits = 0, ok = 0;
    if (!f) return 0;
    if (fread(h, 1, 12, f) == 12 && !memcmp(h, "RIFF", 4) && !memcmp(h+8, "WAVE", 4))
        while (fread(c, 1, 8, f) == 8) {
            unsigned n = c[4] | c[5]<<8 | c[6]<<16 | (unsigned)c[7]<<24;
            if (n > 50u<<20) break;
            unsigned char *d = malloc(n+1);
            if (!d || fread(d, 1, n, f) != n) { free(d); break; }
            if (!memcmp(c, "fmt ", 4) && n >= 16) { ch = d[2]; rate = d[4] | d[5]<<8 | d[6]<<16; bits = d[14]; }
            if (!memcmp(c, "data", 4) && bits == 16 && (ch == 1 || ch == 2)) { p_alBufferData(b, ch == 1 ? AL_FORMAT_MONO16 : AL_FORMAT_STEREO16, d, n, rate); ok = 1; }
            free(d); if (ok) break;
            if (n & 1) fseek(f, 1, SEEK_CUR);
        }
    fclose(f); return ok;
}

/* ---- datarefs */
#define REFS(R) R(x,"sim/flightmodel/position/local_x") R(y,"sim/flightmodel/position/local_y") R(z,"sim/flightmodel/position/local_z") \
    R(the,"sim/flightmodel/position/theta") R(phi,"sim/flightmodel/position/phi") R(psi,"sim/flightmodel/position/psi") R(ias,"sim/flightmodel/position/indicated_airspeed") \
    R(rpm,"sim/flightmodel2/engines/engine_rotation_speed_rad_sec") R(prp,"sim/flightmodel2/engines/prop_rotation_speed_rad_sec") R(burn,"sim/flightmodel2/engines/engine_is_burning_fuel") \
    R(thr,"sim/flightmodel2/engines/throttle_used_ratio") R(sta,"sim/flightmodel2/engines/starter_is_running") R(gear,"sim/flightmodel2/gear/deploy_ratio") R(flap,"sim/flightmodel2/controls/flap_handle_deploy_ratio") \
    R(can,"sim/flightmodel2/misc/canopy_open_ratio") R(paused,"sim/time/paused") R(ext,"sim/graphics/view/view_is_external") R(cgy,"sim/aircraft/weight/acf_cgY_original") R(cgz,"sim/aircraft/weight/acf_cgZ_original") \
    R(tire,"sim/flightmodel2/gear/tire_rotation_speed_rad_sec") R(wow,"sim/flightmodel2/gear/on_ground") R(skid,"sim/flightmodel2/gear/tire_skid_ratio") R(gs,"sim/flightmodel/position/groundspeed") R(vy,"sim/flightmodel/position/local_vy") R(wet,"sim/weather/precipitation_on_aircraft_ratio") \
     R(on,"sim/operation/sound/sound_on") R(vm,"sim/operation/sound/master_volume_ratio") \
    R(vx,"sim/operation/sound/exterior_volume_ratio") R(vi,"sim/operation/sound/interior_volume_ratio") R(ve,"sim/operation/sound/engine_volume_ratio") R(vp,"sim/operation/sound/prop_volume_ratio") \
    R(vw,"sim/operation/sound/weather_volume_ratio") R(vg,"sim/operation/sound/ground_volume_ratio") R(vf,"sim/operation/sound/fan_volume_ratio") R(avi,"sim/cockpit2/switches/avionics_power_on") R(bus,"sim/cockpit2/electrical/bus_volts")
#define R(n,s) static XPLMDataRef r_##n;
REFS(R)
#undef R
static double geti(XPLMDataRef r, int k, double none) {      /* any type, element k of arrays */
    if (!r) return none;
    int t = XPLMGetDataRefTypes(r); float f = 0; int i = 0;
    if (t & xplmType_Double) return XPLMGetDatad(r);
    if (t & xplmType_Float) return XPLMGetDataf(r);
    if (t & xplmType_Int) return XPLMGetDatai(r);
    if (t & xplmType_FloatArray) { XPLMGetDatavf(r, &f, k, 1); return f; }
    if (t & xplmType_IntArray) { XPLMGetDatavi(r, &i, k, 1); return i; }
    return none;
}

static double get(XPLMDataRef r, double none) { return geti(r, 0, none); }

static float clampf(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static float mixf(float a, float b, float t) { return a+(b-a)*t; }
/* X-Plane attitude -> matrix, columns = right, up, aft in local axes */
static void attitude(float pitch, float roll, float head, float m[3][3]) {
    float k = M_PI/180, ct = cosf(pitch*k), st = sinf(pitch*k), cp = cosf(roll*k), sp = sinf(roll*k), ch = cosf(head*k), sh = sinf(head*k);
    for (int i = 0; i < 3; i++) {
        float x = i == 0, y = i == 1, z = i == 2, x1 = x*cp+y*sp, y1 = y*cp-x*sp, y2 = y1*ct-z*st, z2 = y1*st+z*ct;
        m[0][i] = x1*ch-z2*sh; m[1][i] = y2; m[2][i] = x1*sh+z2*ch;
    }
}
static float ear;                /* 1: the pilot's ears are under the headset. It takes away userVol[V_HEADSET] of the noise and even more of its treble, less of the clicks close by */
static void set(int i, float gain, float hf, float pitch) {
    int k = kind(i); float left = 1-userVol[V_HEADSET]*ear; if (k == V_CLICKS && i > LATCH_SHUT) left = powf(left, .42f);       /* the canopy latch is a loud one, it counts as noise */
    gain *= (k < 0 ? 1 : userVol[k])*left; hf *= powf(left, 1.25f); if (!(gain > 0)) gain = 0;
    if (filterf) { filterf(flt[i], AL_LOWPASS_GAINHF, clampf(hf, .01f, 1)); p_alSourcei(src[i], AL_DIRECT_FILTER, flt[i]); }
    else gain *= mixf(.5f, 1, hf);
    p_alSourcef(src[i], AL_GAIN, clampf(gain, 0, 1)); p_alSourcef(src[i], AL_PITCH, clampf(pitch, .2f, 3));
}

/* ---- the pilot's controls. A switch clicks when its value changes, whoever moves it, at its place in the cockpit (feet, as in blender/build.py) */
#define C2 "sim/cockpit2/"
typedef struct { const char *n; int kind; float x, y, z, steps, loud; } Ctl;          /* loud: 0 is 1 */
static const Ctl W[] = {
    {C2 "electrical/battery_on", SWITCH_A, -.80f, -.115f, 3.3f, 1, 0}, {C2 "electrical/generator_on", SWITCH_A, -.71f, -.115f, 3.3f, 1, 0}, {C2 "switches/avionics_power_on", SWITCH_A, -.62f, -.115f, 3.3f, 1, 0},
    {C2 "engine/actuators/fuel_pump_on", SWITCH_A, -.53f, -.115f, 3.3f, 1, 0}, {C2 "ice/ice_pitot_heat_on_pilot", SWITCH_A, -.44f, -.115f, 3.3f, 1, 0}, {C2 "switches/beacon_on", SWITCH_A, .565f, -.115f, 3.3f, 1, 0},
    {C2 "switches/navigation_lights_on", SWITCH_A, .635f, -.115f, 3.3f, 1, 0}, {C2 "switches/strobe_lights_on", SWITCH_A, .705f, -.115f, 3.3f, 1, 0}, {C2 "switches/taxi_light_on", SWITCH_A, .775f, -.115f, 3.3f, 1, 0},
    {C2 "switches/landing_lights_on", SWITCH_A, .845f, -.115f, 3.3f, 1, 0}, {C2 "engine/actuators/ignition_key", SWITCH_A, -.915f, -.115f, 3.3f, 1, 0}, {C2 "controls/gear_handle_down", LEVER_A, .465f, -.13f, 3.4f, 1, 0},
    {C2 "controls/flap_ratio", LEVER_A, -.955f, .10f, 4.78f, 2, 0}, {C2 "fuel/fuel_tank_selector", LEVER_A, .955f, -.07f, 3.98f, 1, 0}, {C2 "controls/parking_brake_ratio", LEVER_A, .955f, -.07f, 4.5f, 1, 0},
    {C2 "autopilot/altitude_dial_ft", DETENT_A, -.93f, .06f, 3.35f, .01f, 0}, {"denzy/cabin/headset", BUTTON_A, .95f, .30f, 4.7f, 1, 0}, {"denzy/cabin/shade", BUTTON_A, 0, 1.85f, 4.4f, 1, 0}, {"denzy/tablet/taps", BUTTON_A, .36f, -.17f, 3.83f, 1, .5f},
    {C2 "switches/instrument_brightness_ratio", DETENT_A, -.62f, -.232f, 3.3f, 20, .5f}, {C2 "switches/instrument_brightness_ratio[1]", DETENT_A, -.53f, -.232f, 3.3f, 20, .5f}, {C2 "switches/panel_brightness_ratio[1]", DETENT_A, -.44f, -.232f, 3.3f, 20, .5f},
    {"sim/operation/sound/radio_volume_ratio", DETENT_A, .955f, -.10f, 4.8f, 20, .5f}};
/* and these have only a command, which is passed on untouched */
static const Ctl WC[] = {{"sim/starters/engage_starter_1", BUTTON_A, -.715f, -.232f, 3.3f, 0, 0}, {"sim/autopilot/servos_off_any", BUTTON_A, -.02f, -.16f, 4.48f, 0, 0},
    {"sim/instruments/barometer_up", DETENT_A, .28f, -.23f, 3.35f, 0, 0}, {"sim/instruments/barometer_down", DETENT_A, .28f, -.23f, 3.35f, 0, 0},
    {"sim/flight_controls/pitch_trim_up", DETENT_A, -.975f, 0, 5.3f, 0, .6f}, {"sim/flight_controls/pitch_trim_down", DETENT_A, -.975f, 0, 5.3f, 0, .6f}};
#define NC (int)(sizeof WC/sizeof *WC)
static XPLMCommandRef wc[NC]; static int cp[NC];
static int oncmd(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; if (p == xplm_CommandBegin) cp[(intptr_t)r] = 1; return 1; }
#define NW (int)(sizeof W/sizeof *W)
static XPLMDataRef wr[NW]; static int wk[NW]; static float wv[NW]; static double age;
/* the G1000 has no values to watch, so listen to its commands. They are passed on untouched */
static const char *const GK[] = {"!ap", "!apr", "!bc", "!clr", "!com12", "!com_ff", "!cursor", "!direct", "!ent", "!fd", "!flc", "!fpl", "!hdg", "!hdg_sync", "!alt", "!menu", "!nav", "!nav12", "!nav_ff", "!nose_down", "!nose_up", "!pan_push", "!proc", "!vnv", "!vs",
    "!softkey1", "!softkey2", "!softkey3", "!softkey4", "!softkey5", "!softkey6", "!softkey7", "!softkey8", "!softkey9", "!softkey10", "!softkey11", "!softkey12", "baro_down", "baro_up", "com_inner_down", "com_inner_up", "com_outer_down", "com_outer_up", "crs_down", "crs_up",
    "cvol_dn", "cvol_up", "fms_inner_down", "fms_inner_up", "fms_outer_down", "fms_outer_up", "hdg_down", "hdg_up", "nav_inner_down", "nav_inner_up", "nav_outer_down", "nav_outer_up", "nvol_dn", "nvol_up", "range_down", "range_up"};
#define NG (int)(sizeof GK/sizeof *GK)
static XPLMCommandRef gc[2*NG]; static int pressed[2][2];          /* [screen][0 key, 1 knob] */
static int ongarmin(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; if (p == xplm_CommandBegin) { int i = (int)(intptr_t)r; pressed[i/NG][GK[i%NG][0] != '!'] = 1; } return 1; }
static void garmin(int on) {
    for (int i = 0; i < NC; i++) {
        if (on) { wc[i] = XPLMFindCommand(WC[i].n); if (wc[i]) XPLMRegisterCommandHandler(wc[i], oncmd, 1, (void *)(intptr_t)i); }
        else if (wc[i]) { XPLMUnregisterCommandHandler(wc[i], oncmd, 1, (void *)(intptr_t)i); wc[i] = NULL; }
    }
    for (int i = 0; i < 2*NG; i++) {
        if (on) { char b[80]; snprintf(b, sizeof b, "sim/GPS/g1000n%d_%s", i < NG ? 1 : 3, GK[i%NG]+(GK[i%NG][0] == '!')); gc[i] = XPLMFindCommand(b); if (gc[i]) XPLMRegisterCommandHandler(gc[i], ongarmin, 1, (void *)(intptr_t)i); }
        else if (gc[i]) { XPLMUnregisterCommandHandler(gc[i], ongarmin, 1, (void *)(intptr_t)i); gc[i] = NULL; }
    }
}
static float chance(void) { static unsigned s = 7; s = s*1103515245u+12345u; return (s >> 16 & 1023)/1023.f; }
static void once(int i, float loud) { amp[i] = loud; pit[i] = .95f+.10f*chance(); due[i] = 1; }
static void control(int kind, float x, float y, float z, float loud) {           /* kind: the first of a pair, use them in turn */
    static int turn; int i = kind+(turn ^= 1); at[i][0] = x*.3048f; at[i][1] = y*.3048f; at[i][2] = z*.3048f; once(i, loud > 0 ? loud : 1);
}
static int firstCreak, latched; static float flown[3], lastVy, lastG[3], lastCan;

static float lastDist = -1, rate, lastGear = -1, lastFlap = -1, gearRun, flapRun;
static float frame(float dt, float t2, int n, void *ref) {
    (void)t2; (void)n; (void)ref;
    if (!ready) return 0;
    if (dt <= 0 || dt > .5f) dt = .05f;
    XPLMCameraPosition_t cam; XPLMReadCameraPosition(&cam);
    float A[3][3], C[3][3], rel[3], body[3];
    attitude(get(r_the, 0), get(r_phi, 0), get(r_psi, 0), A); attitude(cam.pitch, cam.roll, cam.heading, C);
    rel[0] = get(r_x, 0)-cam.x; rel[1] = get(r_y, 0)-cam.y; rel[2] = get(r_z, 0)-cam.z;       /* plane seen from the camera */
    /* X-Plane puts the plane's position at its centre of gravity, given in feet from the reference point */
    float cg[3] = {0, get(r_cgy, -.4)*.3048, get(r_cgz, 4.42)*.3048};
    for (int i = 0; i < 3; i++) body[i] = cg[i]-(A[0][i]*rel[0]+A[1][i]*rel[1]+A[2][i]*rel[2]);       /* camera in plane axes */
    float dist = sqrtf(rel[0]*rel[0]+rel[1]*rel[1]+rel[2]*rel[2]);

    /* how much the camera is in the cabin: 1 inside, fading over 25 cm */
    static const float lo[3] = {-.36f, -.32f, .66f}, hi[3] = {.36f, .64f, 1.97f}; float out = 0;
    for (int i = 0; i < 3; i++) { float d = fmaxf(fmaxf(lo[i]-body[i], body[i]-hi[i]), 0); out += d*d; }
    float in = clampf(1-sqrtf(out)/.25f, 0, 1); if (get(r_ext, 1) < .5 && sqrtf(out) < .6f) in = 1;       /* cockpit views always count as inside */
    float open = clampf(get(r_can, 0), 0, 1); open = sqrtf(open);     /* a gap already lets a lot in */
    float hear = mixf(1, mixf(.09f, 1, open), in), bright = mixf(1, mixf(.10f, 1, open), in);        /* loudness / treble of outside sounds */
    float shut = in*(1-open);
    static XPLMDataRef hs; if (!hs) hs = XPLMFindDataRef("denzy/cabin/headset");         /* from DenzyTablet */
    ear += ((get(hs, 0) > 0 ? in : 0)-ear)*clampf(dt*6, 0, 1);

    /* doppler from the distance change; view jumps are ignored */
    if (lastDist >= 0) { float r = (dist-lastDist)/dt; if (fabsf(r) > 250) r = 0; rate += (r-rate)*clampf(dt*8, 0, 1); }
    lastDist = dist; float dop = dist < 6 ? 1 : 343/(343+clampf(rate, -170, 250)), far = 1/(1+dist/350);

    float eng = get(r_rpm, 0)*30/M_PI, prp = get(r_prp, 0)*30/M_PI, thr = clampf(get(r_thr, 0), 0, 1), ias = fmaxf(get(r_ias, 0), 0);
    int burn = get(r_burn, 0) > 0; float turn = clampf(eng/400, 0, 1);
    float vol = get(r_paused, 0) > 0 || get(r_on, 1) < .5 ? 0 : get(r_vm, 1)*mixf(get(r_vx, 1), get(r_vi, 1), in)*userVol[ALL];
    float ve = vol*get(r_ve, 1), vp = vol*get(r_vp, 1), vw = vol*get(r_vw, 1);
    float power = burn ? mixf(.55f, 1, thr)*clampf(.55f+eng/5500, 0, 1) : .07f;

    /* directions: exhaust is stronger behind and below, the prop in its own plane */
    float bl = dist+.01f, back = (body[2]-cg[2])/bl, down = -(body[1]-cg[1])/bl;
    float dex = mixf(clampf(.80f+.20f*back+.15f*down, .5f, 1.1f), 1, in), dpr = mixf(.60f+.40f*sqrtf(fmaxf(0, 1-back*back)), 1, in);
    float ep = eng/2000*dop, pp = prp/2000*dop;
    set(EXHAUST_L, .62f*ve*turn*power*hear*dex, bright*far, ep); set(EXHAUST_R, .62f*ve*turn*power*hear*dex, bright*far, ep*1.0015f);
    set(INTAKE, .50f*ve*turn*mixf(.5f, 1, power)*hear, bright*far, ep);
    float pr = clampf(prp/2600, 0, 1.2f); set(PROP, 1.0f*vp*pr*pr*mixf(.45f, 1, thr)*hear*dpr, bright*far, pp);
    set(STARTER, get(r_sta, 0) > 0 ? .9f*ve*fmaxf(hear, .4f) : 0, bright*far, clampf(eng/200, .75f, 1.3f)*dop);

    /* gear and flap motors run while something moves; they are bolted to the cabin so stay audible inside */
    float g = get(r_gear, 1), f = get(r_flap, 0);
    if (lastGear >= 0 && fabsf(g-lastGear) > 1e-5f) gearRun = .15f; else gearRun = fmaxf(0, gearRun-dt);
    if (lastFlap >= 0 && fabsf(f-lastFlap) > 1e-5f) flapRun = .15f; else flapRun = fmaxf(0, flapRun-dt);
    lastGear = g; lastFlap = f;
    set(GEAR, gearRun > 0 ? .55f*vol : 0, mixf(far, .45f, in), 1); set(FLAP, flapRun > 0 ? .45f*vol : 0, mixf(far, .5f, in), 1);

    /* air: hiss through the closed canopy, rush and buffeting when open, plus prop wash on the ground */
    float q = clampf(ias/150, 0, 1.4f); q *= q; float wash = burn ? .10f*pr*thr : 0, air = clampf(.10f*clampf(ias/25, 0, 1)+1.5f*q+wash, 0, 1);
    set(WIND_L, vw*in*open*.20f*air, clampf(.35f+ias/140, 0, 1), .85f+ias/500); set(WIND_R, vw*in*open*.20f*air, clampf(.35f+ias/140, 0, 1), .88f+ias/500);
    for (int i = 0; i < 3; i++) set(TIP_L+i, vw*(1-in)*clampf((i == 2 ? .6f : .45f)*q, 0, .8f), far, (.78f+.05f*i+ias/400)*dop);

    /* tyres: each wheel rumbles at its own place while it turns on the ground; some comes through the structure */
    float sk = 0, body_in = fmaxf(hear, .35f*in), dull = mixf(far, mixf(.12f, 1, open), in);
    for (int i = 0; i < 3; i++) {
        int down_ = geti(r_wow, i, 0) > 0; float v = down_ ? fabsf((float)geti(r_tire, i, 0))*(i ? .125f : .10f)*1.94f : 0;          /* knots */
        set(ROLL_N+i, vol*get(r_vg, 1)*(i ? .75f : .5f)*sqrtf(clampf(v/60, 0, 1))*body_in, dull, (.65f+clampf(v, 0, 100)/140)*(i == 1 ? 1 : 1.04f)*dop);
        if (down_ && i) sk = fmaxf(sk, geti(r_skid, i, 0)*clampf(get(r_gs, 0)/4, 0, 1));
    }
    set(SKID, vol*get(r_vg, 1)*.6f*clampf((sk-.15f)*1.5f, 0, 1)*body_in, dull, dop);
    /* rain drums on the plexiglass, harder the faster you fly; outside just the rain around */
    float wet = clampf(get(r_wet, 0), 0, 1); wet = wet > .004f ? .25f+.75f*sqrtf(wet) : 0;
    set(RAIN, vw*in*wet*mixf(.42f, .18f, open)*clampf(.75f+ias/300, 0, 1.2f), 1, .97f+ias/2500); set(RAIN_OUT, vw*wet*mixf(.75f, .35f*open, in), 1, 1);

    /* once-only sounds. For the first two seconds just look, loading a situation moves everything */
    age += dt; int live = age > 2; float vc = userVol[ALL]*(get(r_on, 1) < .5 ? 0 : get(r_vm, 1)*mixf(get(r_vx, 1), get(r_vi, 1), in));      /* clicks also while paused */
    for (int i = 0; i < NW; i++) {
        if (!wr[i] && (age < .1 || (live && !strncmp(W[i].n, "denzy", 5)))) { char b[96]; snprintf(b, sizeof b, "%s", W[i].n); char *q = strchr(b, '['); wk[i] = q ? atoi(q+1) : 0; if (q) *q = 0; wr[i] = XPLMFindDataRef(b); if (!wr[i]) continue; if (live) { wv[i] = roundf(geti(wr[i], wk[i], 0)*W[i].steps); continue; } }
        if (!wr[i]) continue;
        float v = roundf(geti(wr[i], wk[i], 0)*W[i].steps); if (live && v != wv[i]) control(W[i].kind, W[i].x, W[i].y, W[i].z, W[i].loud);
        wv[i] = v;
    }
    for (int s = 0; s < 2; s++) for (int k = 0; k < 2; k++) { if (pressed[s][k] && live) control(k ? DETENT_A : BUTTON_A, s ? .47f : -.47f, .31f, 3.35f, 0); pressed[s][k] = 0; }
    for (int i = 0; i < NC; i++) { if (cp[i] && live) control(WC[i].kind, WC[i].x, WC[i].y, WC[i].z, WC[i].loud); cp[i] = 0; }
    float cn = get(r_can, 0); if (latched && cn > .01f) { latched = 0; if (live) once(LATCH_OPEN, 1); }
    else if (!latched && cn < .04f && cn <= lastCan) { latched = 1; if (live) once(LATCH_SHUT, 1); }         /* the last bit goes very slowly */
    lastCan = cn;
    float vy = get(r_vy, 0), sink = fmaxf(0, -fminf(vy, lastVy)); lastVy = vy;
    for (int i = 0; i < 3; i++) {
        /* the doors close with the last bit of the leg's travel, both ways (blender/build.py door()) */
        float d = geti(r_gear, i, 1), l = lastG[i]; lastG[i] = d;
        if (live && ((d <= .001f && l > .001f) || (d >= .999f && l < .999f))) once(DOOR_N+i, d < .5f ? 1 : .7f);
        int down_ = geti(r_wow, i, 0) > 0;
        if (down_ && flown[i] > .4f && live) {
            float hit = clampf(.12f+sink/2.6f, 0, 1); once(TOUCH_N+i, hit);          /* 2.6 m/s, 500 ft/min: as loud as it gets */
            if (firstCreak) { once(CREAK, clampf(.15f+sink/2, 0, 1)); firstCreak = 0; }
        }
        flown[i] = down_ ? 0 : flown[i]+dt; if (flown[i] > 1.5f) firstCreak = 1;
    }
    float firm = fmaxf(hear, .55f*in), small = mixf(mixf(.10f, .6f, open), 1, in);          /* heard through the structure; small sounds in the cabin, from outside */
    for (int i = ONCE; i < NS; i++) {
        float g_ = i <= DOOR_R ? .75f*vol*firm : i <= TOUCH_R ? vol*get(r_vg, 1)*firm : i == CREAK ? .8f*vol*small : i <= LATCH_SHUT ? .55f*vc*mixf(.6f, 1, in) : i <= SWITCH_B ? .55f*vc*small : i <= LEVER_B ? .65f*vc*small : .4f*vc*small;
        set(i, g_*amp[i], i <= TOUCH_R ? mixf(far, mixf(.35f, 1, open), in) : i <= LATCH_SHUT && i > CREAK ? 1 : mixf(mixf(.2f, 1, open), 1, in), pit[i]);
    }
    set(CABIN_WIND, vw*clampf(.20f*q, 0, .35f)*shut, 1, .85f+ias/600);
    set(CABIN, .36f*ve*turn*mixf(.05f, 1, power)*in*mixf(1, .5f, open), 1, eng/2000);

    static float fan; fan += ((get(r_avi, 0) > 0 && get(r_bus, 28) > 8 ? 1 : 0)-fan)*clampf(dt*1.5f, 0, 1);           /* spins up and runs down */
    set(FAN, .5f*vol*get(r_vf, 1)*fan*mixf(mixf(.03f, .3f, open), 1, in), mixf(mixf(.2f, 1, open), 1, in), .4f+.6f*fan);

    /* a few lines in Log.txt to check the sound with */
    static int wasIn = -1, wasOpen = -1, notes; char m[300];
    int nowIn = in > .5f, nowOpen = open > .02f;
    if ((nowIn != wasIn || nowOpen != wasOpen) && notes < 40) {
        snprintf(m, sizeof m, "%s, canopy %s (camera %.2f %.2f %.2f)", nowIn ? "inside" : "outside", nowOpen ? "open" : "closed", body[0], body[1], body[2]); say(m); notes++; wasIn = nowIn; wasOpen = nowOpen; }

    float o[6] = {-C[0][2], -C[1][2], -C[2][2], C[0][1], C[1][1], C[2][1]};
    p_alListener3f(AL_POSITION, 0, 0, 0); p_alListenerfv(AL_ORIENTATION, o);
    for (int i = 0; i < NS; i++) if (!D[i].flat) {
        const float *b = at[i]; float w[3];
        for (int k = 0; k < 3; k++) w[k] = rel[k]+A[k][0]*(b[0]-cg[0])+A[k][1]*(b[1]-cg[1])+A[k][2]*(b[2]-cg[2]);
        p_alSource3f(src[i], AL_POSITION, w[0], w[1], w[2]);
        if (hasRadius) p_alSourcef(src[i], 0x1031, .45f*sqrtf(w[0]*w[0]+w[1]*w[1]+w[2]*w[2]));
    }
    for (int i = ONCE; i < NS; i++) if (due[i]) { p_alSourceStop(src[i]); p_alSourcePlay(src[i]); due[i] = 0; }
    return -1;
}
static float loop(float a, float b, int c, void *d) {
    if (!ready) return 1;
    alive(); enter(); float r = frame(a, b, c, d); leave(); return r;
}

static int start(void) {
    char path[1024], dir[1024], file[1400]; 
#if IBM
    char own[1024]; XPLMGetSystemPath(own); strncat(own, "Resources\\dlls\\64\\openal32.dll", sizeof own-strlen(own)-1); const char *names[] = {own, "openal32.dll"};        /* X-Plane brings one along */
#elif APL
    const char *names[] = {"/System/Library/Frameworks/OpenAL.framework/OpenAL", "OpenAL.framework/OpenAL"};
#else
    const char *names[] = {"libopenal.so.1", "libopenal.so"};
#endif
    for (int i = 0; i < 2 && !lib; i++) lib = dlopen(names[i], RTLD_NOW | RTLD_LOCAL);
    if (!lib) { say("OpenAL not found (install openal), no engine sound"); return 0; }
#define X(f) if (!(p_##f = (__typeof__(p_##f))dlsym(lib, #f))) { say("OpenAL is missing " #f); return 0; }
    ALF(X)
#undef X
    if (!(dev = p_alcOpenDevice(NULL)) || !(ctx = p_alcCreateContext(dev, NULL))) { say("cannot open the sound device"); return 0; }
    if (p_alcIsExtensionPresent(NULL, "ALC_EXT_thread_local_context")) { setThread = (PFNALCSETTHREADCONTEXTPROC)p_alcGetProcAddress(NULL, "alcSetThreadContext"); getThread = (PFNALCGETTHREADCONTEXTPROC)p_alcGetProcAddress(NULL, "alcGetThreadContext"); }
    if (!setThread || !getThread) setThread = NULL;
    XPLMGetPluginInfo(XPLMGetMyID(), NULL, path, NULL, NULL);                        /* .../plugins/DenzySound/64/lin.xpl, with \ on Windows */
    for (char *s = path; *s; s++) if (*s == '\\') *s = '/';
    for (int i = 0; i < 2; i++) { char *s = strrchr(path, '/'); if (s) *s = 0; }
    snprintf(dir, sizeof dir, "%s", path);
    snprintf(volfile, sizeof volfile, "%s/volume.txt", dir); FILE *f = fopen(volfile, "r"); for (int i = 0; i < NV; i++) { float v; userVol[i] = f && fscanf(f, "%f", &v) == 1 ? clampf(v, 0, i == V_HEADSET ? 1 : 3) : i == V_HEADSET ? .7f : 1; } if (f) fclose(f);
    enter(); p_alGetError();
    if (p_alcIsExtensionPresent(dev, "ALC_EXT_EFX")) {
        genFilters = (LPALGENFILTERS)p_alGetProcAddress("alGenFilters"); delFilters = (LPALDELETEFILTERS)p_alGetProcAddress("alDeleteFilters"); filteri = (LPALFILTERI)p_alGetProcAddress("alFilteri"); filterf = (LPALFILTERF)p_alGetProcAddress("alFilterf");
        if (genFilters && delFilters && filteri && filterf) { genFilters(NS, flt); for (int i = 0; i < NS; i++) { filteri(flt[i], AL_FILTER_TYPE, AL_FILTER_LOWPASS); filterf(flt[i], AL_LOWPASS_GAIN, 1); } } else filterf = NULL;
    }
    hasRadius = p_alIsExtensionPresent("AL_EXT_SOURCE_RADIUS");
    p_alGenBuffers(NS, buf); p_alGenSources(NS, src); p_alDistanceModel(AL_INVERSE_DISTANCE_CLAMPED); p_alDopplerFactor(0);
    for (int i = 0; i < NS; i++) {
        snprintf(file, sizeof file, "%s/sounds/%s", dir, D[i].file);
        if (!loadWav(file, buf[i])) { char m[1500]; snprintf(m, sizeof m, "cannot read %s", file); say(m); continue; }
        p_alSourcei(src[i], AL_BUFFER, buf[i]); p_alSourcei(src[i], AL_LOOPING, i < ONCE); p_alSourcef(src[i], AL_GAIN, 0);
        p_alSourcef(src[i], AL_REFERENCE_DISTANCE, D[i].ref); p_alSourcef(src[i], AL_MAX_DISTANCE, 20000); p_alSourcef(src[i], AL_ROLLOFF_FACTOR, 1);
        if (D[i].flat) p_alSourcei(src[i], AL_SOURCE_RELATIVE, 1);
        if (i == WIND_R || i == TIP_R) p_alSourcef(src[i], AL_SEC_OFFSET, 3.1f);
        if (i == TAIL) p_alSourcef(src[i], AL_SEC_OFFSET, 5.3f);
        if (i == ROLL_L || i == ROLL_R) p_alSourcef(src[i], AL_SEC_OFFSET, i == ROLL_L ? .9f : 1.9f);                      /* so left and right differ */
        if (i == EXHAUST_R) p_alSourcef(src[i], AL_SEC_OFFSET, .030f);
        if (i < ONCE) p_alSourcePlay(src[i]);
    }
    int e = p_alGetError(); leave();
    if (e) { say("OpenAL error while loading"); }
    for (int i = 0; i < NS; i++) { for (int k = 0; k < 3; k++) at[i][k] = D[i].pos[k]; amp[i] = 0; pit[i] = 1; due[i] = 0; }
    memset(wr, 0, sizeof wr); memset(flown, 0, sizeof flown); memset(pressed, 0, sizeof pressed); firstCreak = 0; latched = 1; lastCan = lastVy = 0; age = 0;
    lastDist = lastGear = lastFlap = -1; rate = 0; ready = 1; dogStart(); say("ready"); return 1;
}
static void stop(void) {
    ready = 0; dogStop();
    if (ctx) { enter(); p_alDeleteSources(NS, src); p_alDeleteBuffers(NS, buf); if (filterf) delFilters(NS, flt); if (prev == ctx) prev = NULL; leave(); p_alcDestroyContext(ctx); ctx = NULL; }
    if (dev) { p_alcCloseDevice(dev); dev = NULL; }
    setThread = NULL; filterf = NULL;
}
PLUGIN_API int XPluginStart(char *name, char *sig, char *desc) {
    strcpy(name, "DenzySound"); strcpy(sig, "denzy.denzyplane2.sound"); strcpy(desc, "3D sounds for the DenzyPlane 2");
    XPLMEnableFeature("XPLM_USE_NATIVE_PATHS", 1);
#define R(n,s) r_##n = XPLMFindDataRef(s); if (!r_##n) say("missing " s);
    REFS(R)
#undef R
    for (int i = 0; i < NV; i++) { char n[40]; snprintf(n, sizeof n, "denzy/sound/%s", VN[i]); vr[i] = XPLMRegisterDataAccessor(n, xplmType_Float, 1, 0, 0, g_vol, s_vol, 0, 0, 0, 0, 0, 0, 0, 0, &userVol[i], &userVol[i]); }
    garmin(1); XPLMRegisterFlightLoopCallback(loop, 1, NULL); return 1;
}
PLUGIN_API void XPluginStop(void) { for (int i = 0; i < NV; i++) XPLMUnregisterDataAccessor(vr[i]); garmin(0); XPLMUnregisterFlightLoopCallback(loop, NULL); }
PLUGIN_API int XPluginEnable(void) { if (!start()) stop(); return 1; }
PLUGIN_API void XPluginDisable(void) { stop(); }
PLUGIN_API void XPluginReceiveMessage(XPLMPluginID from, int msg, void *p) { (void)from; (void)msg; (void)p; }
