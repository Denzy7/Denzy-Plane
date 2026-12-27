/* The tablet in the cockpit: checklists, switches, the covers and chocks outside, flight data, and AviTab if it is installed. Also moves the sun visor and the dancer.
   Draws its own 800x560 picture into the plane's panel texture. AviTab gets the top 800x480 of that place (see AviTab.json). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <math.h>
#include <stdint.h>
#if IBM
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif
#if APL
#include <OpenGL/gl.h>
#else
#include <GL/gl.h>
#endif
#include "XPLMDataAccess.h"
#include "XPLMDisplay.h"
#include "XPLMGraphics.h"
#include "XPLMMenus.h"
#include "XPLMPlugin.h"
#include "XPLMProcessing.h"
#include "XPLMUtilities.h"

#define W 800
#define H 560
#define TOP 480                       /* rows above the buttons at the bottom */
#define TW 1024
typedef unsigned char u8;
typedef struct { u8 r, g, b; } Col;
static void say(const char *m) { char b[1600]; snprintf(b, sizeof b, "DenzyTablet: %s\n", m); XPLMDebugString(b); }

/* ------------------------------------------------------------------ drawing into memory */
#if IBM
#define RODATA ".section .rdata,\"dr\"\n"
#elif APL
#define RODATA ".section __TEXT,__const\n"
#else
#define RODATA ".section .rodata\n"
#endif
__asm__(RODATA "denzy_font:\n.incbin \"" FONT_BIN "\"\n.text\n");
extern const u8 font_bin[] __asm__("denzy_font")
#if !IBM
    __attribute__((visibility("hidden")))
#endif
;
enum { SMALL, TEXT, BOLD, HEAD, BIG, NFONT };
static struct { int h, asc; const u8 *g[98]; } fnt[NFONT];
static u8 px[H][W][4], shown[H][W][4]; static int dirty = 1;
static const Col BG = {13, 18, 28}, CARD = {30, 40, 58}, LINE = {52, 66, 90}, INK = {232, 238, 245}, DIM = {140, 154, 176}, TEAL = {38, 166, 184}, GREEN = {52, 186, 104}, AMBER = {240, 170, 50}, RED = {212, 62, 56}, NAVY = {24, 58, 104};

static void fonts(void) {
    const u8 *p = font_bin;
    for (int f = 0; f < NFONT; f++) {
        fnt[f].h = p[0]; fnt[f].asc = p[1]; p += 6;
        for (int c = 0; c < 98; c++) { fnt[f].g[c] = p; p += 2+p[0]*fnt[f].h; }
    }
}
static inline void dot(int x, int y, Col c, int a) {
    if (x < 0 || y < 0 || x >= W || y >= H || a <= 0) return;
    if (a > 255) a = 255;
    u8 *q = px[y][x]; q[0] += (c.r-q[0])*a/255; q[1] += (c.g-q[1])*a/255; q[2] += (c.b-q[2])*a/255; q[3] = 255;
}
static void rrect(float x, float y, float w, float h, float r, Col c) {
    float cx = x+w/2, cy = y+h/2;
    for (int j = (int)y; j < y+h; j++) for (int i = (int)x; i < x+w; i++) {
        float dx = fabsf(i+.5f-cx)-w/2+r, dy = fabsf(j+.5f-cy)-h/2+r, d = hypotf(dx > 0 ? dx : 0, dy > 0 ? dy : 0)-r;
        if (dx <= 0 && dy <= 0) d = -1;
        dot(i, j, c, (int)(255*(.5f-d)));
    }
}
static void lineto(float x0, float y0, float x1, float y1, float w, Col c) {
    float dx = x1-x0, dy = y1-y0, L = dx*dx+dy*dy+1e-6f;
    for (int j = (int)(fminf(y0, y1)-w); j <= fmaxf(y0, y1)+w; j++) for (int i = (int)(fminf(x0, x1)-w); i <= fmaxf(x0, x1)+w; i++) {
        float t = ((i+.5f-x0)*dx+(j+.5f-y0)*dy)/L; t = t < 0 ? 0 : t > 1 ? 1 : t;
        dot(i, j, c, (int)(255*(w/2+.5f-hypotf(i+.5f-x0-t*dx, j+.5f-y0-t*dy))));
    }
}
static void shape(const float (*p)[2], int n, float ox, float oy, float k, Col c) {      /* filled outline, 4x4 samples */
    float a = 1e9f, b = -1e9f, l = 1e9f, r = -1e9f;
    for (int i = 0; i < n; i++) { float x = ox+k*p[i][0], y = oy+k*p[i][1]; a = fminf(a, y); b = fmaxf(b, y); l = fminf(l, x); r = fmaxf(r, x); }
    for (int j = (int)a; j <= b; j++) for (int i = (int)l; i <= r; i++) {
        int s = 0;
        for (int q = 0; q < 16; q++) {
            float x = (i+.125f+.25f*(q & 3)-ox)/k, y = (j+.125f+.25f*(q >> 2)-oy)/k; int in = 0;
            for (int u = 0, v = n-1; u < n; v = u++) if ((p[u][1] > y) != (p[v][1] > y) && x < (p[v][0]-p[u][0])*(y-p[u][1])/(p[v][1]-p[u][1])+p[u][0]) in = !in;
            s += in;
        }
        dot(i, j, c, s*16);
    }
}
static int glyph(const char **s) {
    const u8 *p = (const u8 *)*s; int c = *p;
    if (c == 0xC2 && p[1]) { (*s) += 2; return p[1] == 0xB0 ? 95 : 96; }
    if (c == 0xE2 && p[1] && p[2]) { (*s) += 3; return 97; }
    (*s)++; return c < 32 || c > 126 ? '?'-32 : c-32;
}
static int textw(int f, const char *s) { int w = 0; while (*s) w += fnt[f].g[glyph(&s)][1]; return w; }
/* al: 0 left, 1 centre, 2 right; y is the middle of the line. Squeezed out with ".." when wider than max */
static void text(int f, float x, float y, int al, Col c, int max, const char *s) {
    char b[160]; snprintf(b, sizeof b, "%s", s); size_t n = strlen(b);
    if (max > 0 && textw(f, b) > max) while (n > 3) { b[--n] = 0; b[n-1] = b[n-2] = '.'; if (textw(f, b) <= max) break; }
    int X = (int)(x-(al == 1 ? textw(f, b)/2.f : al == 2 ? textw(f, b) : 0)), Y = (int)(y-fnt[f].h/2.f); const char *p = b;
    while (*p) {
        const u8 *g = fnt[f].g[glyph(&p)];
        for (int j = 0; j < fnt[f].h; j++) for (int i = 0; i < g[0]; i++) dot(X+i, Y+j, c, g[2+j*g[0]+i]);
        X += g[1];
    }
}
static void textf(int f, float x, float y, int al, Col c, const char *s, ...) { char b[160]; va_list v; va_start(v, s); vsnprintf(b, sizeof b, s, v); va_end(v); text(f, x, y, al, c, 0, b); }

/* ------------------------------------------------------------------ numbers from X-Plane */
typedef struct { const char *n; XPLMDataRef r; int k; } Ref;
static Ref ref(const char *n) {                                    /* "a/b[0]" */
    char b[256]; snprintf(b, sizeof b, "%s", n); char *q = strchr(b, '['); Ref r = {n, NULL, 0};
    if (q) { r.k = atoi(q+1); *q = 0; }
    r.r = XPLMFindDataRef(b); return r;
}
static float get(Ref *r) {
    if (!r->r) { *r = ref(r->n); if (!r->r) return 0; }
    int t = XPLMGetDataRefTypes(r->r), i = 0; float f = 0;
    if (t & xplmType_Float) return XPLMGetDataf(r->r);
    if (t & xplmType_Double) return (float)XPLMGetDatad(r->r);
    if (t & xplmType_Int) return XPLMGetDatai(r->r);
    if (t & xplmType_FloatArray) { XPLMGetDatavf(r->r, &f, r->k, 1); return f; }
    if (t & xplmType_IntArray) { XPLMGetDatavi(r->r, &i, r->k, 1); return i; }
    return 0;
}
static void set(Ref *r, float v) {
    get(r); if (!r->r || !XPLMCanWriteDataRef(r->r)) return;
    int t = XPLMGetDataRefTypes(r->r), i = (int)lroundf(v);
    if (t & xplmType_Float) XPLMSetDataf(r->r, v); else if (t & xplmType_Int) XPLMSetDatai(r->r, i);
    else if (t & xplmType_FloatArray) XPLMSetDatavf(r->r, &v, r->k, 1); else if (t & xplmType_IntArray) XPLMSetDatavi(r->r, &i, r->k, 1);
}
static void run(const char *c) { XPLMCommandRef q = XPLMFindCommand(c); if (q) XPLMCommandOnce(q); }
#define C2 "sim/cockpit2/"
#define A2 C2 "engine/actuators/"
enum { BATT, ALT_, AVI, PUMP, NAV, BCN, STRB, PITOT, LAND, TAXI, CANOPY, BRAKE, FLAP, GEAR, FUELSEL, DIM0, DIM1, FLOOD, BURN, GS, EXTERNAL, GROUND, IAS, ALTFT, VVI, HDG, TAS, OAT, WDIR, WSPD, FUELKG, FF, MASS, RPM, THR, TIME, CX, CY, AVEN, AVBR, AVPW, RENDER, LX, LY, LZ, THE, PHI, PSI, CGY, CGZ, HX, HZ, ELEVM, WXDIR, WXSPD, PROPANG, IGNKEY, TACRAD, NREF };
static Ref R[NREF] = {{C2 "electrical/battery_on[0]", 0, 0}, {C2 "electrical/generator_on[0]", 0, 0}, {C2 "switches/avionics_power_on", 0, 0}, {A2 "fuel_pump_on[0]", 0, 0}, {C2 "switches/navigation_lights_on", 0, 0},
    {C2 "switches/beacon_on", 0, 0}, {C2 "switches/strobe_lights_on", 0, 0}, {C2 "ice/ice_pitot_heat_on_pilot", 0, 0}, {C2 "switches/landing_lights_on", 0, 0}, {C2 "switches/taxi_light_on", 0, 0}, {C2 "switches/canopy_open", 0, 0},
    {C2 "controls/parking_brake_ratio", 0, 0}, {C2 "controls/flap_ratio", 0, 0}, {C2 "controls/gear_handle_down", 0, 0}, {C2 "fuel/fuel_tank_selector", 0, 0}, {C2 "switches/instrument_brightness_ratio[0]", 0, 0},
    {C2 "switches/instrument_brightness_ratio[1]", 0, 0}, {C2 "switches/panel_brightness_ratio[1]", 0, 0}, {"sim/flightmodel2/engines/engine_is_burning_fuel[0]", 0, 0}, {"sim/flightmodel/position/groundspeed", 0, 0},
    {"sim/graphics/view/view_is_external", 0, 0}, {"sim/flightmodel/failures/onground_any", 0, 0}, {C2 "gauges/indicators/airspeed_kts_pilot", 0, 0}, {C2 "gauges/indicators/altitude_ft_pilot", 0, 0}, {C2 "gauges/indicators/vvi_fpm_pilot", 0, 0},
    {C2 "gauges/indicators/compass_heading_deg_mag", 0, 0}, {"sim/flightmodel/position/true_airspeed", 0, 0}, {"sim/weather/temperature_ambient_c", 0, 0}, {C2 "gauges/indicators/wind_heading_deg_mag", 0, 0}, {C2 "gauges/indicators/wind_speed_kts", 0, 0},
    {"sim/flightmodel/weight/m_fuel_total", 0, 0}, {C2 "engine/indicators/fuel_flow_kg_sec[0]", 0, 0}, {"sim/flightmodel/weight/m_total", 0, 0}, {C2 "engine/indicators/engine_speed_rpm[0]", 0, 0}, {A2 "throttle_ratio[0]", 0, 0},
    {"sim/time/local_time_sec", 0, 0}, {"sim/graphics/view/click_3d_x_pixels", 0, 0}, {"sim/graphics/view/click_3d_y_pixels", 0, 0}, {"avitab/panel_enabled", 0, 0}, {"avitab/brightness", 0, 0}, {"avitab/panel_powered", 0, 0}, {"sim/graphics/view/panel_render_type", 0, 0},
    {"sim/flightmodel/position/local_x", 0, 0}, {"sim/flightmodel/position/local_y", 0, 0}, {"sim/flightmodel/position/local_z", 0, 0}, {"sim/flightmodel/position/theta", 0, 0}, {"sim/flightmodel/position/phi", 0, 0}, {"sim/flightmodel/position/psi", 0, 0},
    {"sim/aircraft/weight/acf_cgY_original", 0, 0}, {"sim/aircraft/weight/acf_cgZ_original", 0, 0}, {"sim/graphics/view/pilots_head_x", 0, 0}, {"sim/graphics/view/pilots_head_z", 0, 0},
    {"sim/flightmodel/position/elevation", 0, 0}, {"sim/weather/wind_direction_degt", 0, 0}, {"sim/weather/wind_speed_kt", 0, 0}, {"sim/flightmodel2/engines/prop_rotation_angle_deg[0]", 0, 0}, {"sim/cockpit2/engine/actuators/ignition_key[0]", 0, 0}, {"sim/flightmodel/engine/POINT_tacrad[0]", 0, 0}};
#define V(i) get(&R[i])
#define SET(i,v) set(&R[i], v)

/* ------------------------------------------------------------------ chocks, covers, pilot: shown by themselves when parked, or by hand */
enum { CHOCKS, TIES, PCOVER, PLUGS, TOWBAR, PILOT, NOUT };
static const char *ONAME[NOUT] = {"Chocks", "Tie-downs", "Pitot cover", "Inlet plugs", "Tow bar", "Pilot"}, *OREF[NOUT] = {"chocks", "tiedowns", "pitot_cover", "inlet_plugs", "towbar", "pilot"};
static int hand[NOUT];                                             /* 1 out, -1 away, 0 by itself. The 3D model reads this */
static int still(void) { return !V(BURN) && V(GS) < .5f && V(GROUND) > 0; }
static int parked(void) { return !V(BATT) && !V(BURN) && V(BRAKE) > .5f && V(GS) < .5f; }
static int isout(int i) { return hand[i] ? hand[i] > 0 : i == PILOT ? !parked() : parked(); }
static void put(int i, int on) { if (still()) hand[i] = on == (i == PILOT ? !parked() : parked()) ? 0 : on ? 1 : -1; }

static float lim(float v, float m) { return v > m ? m : v < -m ? -m : v; }
/* ------------------------------------------------------------------ taking them away by clicking on them from outside, also with the WalkAround plugin */
static const struct { int i; float a[3], b[3], r; } SPOT[] = {     /* feet from the Plane Maker reference point (x right, y up, z aft): a line and how thick it is, see blender/extras.py */
    {CHOCKS, {-2.55f, -1.66f, 5.15f}, {-2.55f, -1.66f, 5.85f}, .30f}, {CHOCKS, {2.55f, -1.66f, 5.15f}, {2.55f, -1.66f, 5.85f}, .30f},
    {TIES, {-5.0f, -.35f, 4.62f}, {-5.45f, -1.80f, 4.0f}, .15f}, {TIES, {5.0f, -.35f, 4.62f}, {5.45f, -1.80f, 4.0f}, .15f}, {TIES, {-5.0f, -.4f, 4.62f}, {-5.0f, -.95f, 4.64f}, .12f}, {TIES, {5.0f, -.4f, 4.62f}, {5.0f, -.95f, 4.64f}, .12f},
    {TIES, {0, -.35f, 10.9f}, {0, -1.70f, 11.75f}, .15f}, {PCOVER, {-5.6f, -.42f, 4.05f}, {-5.6f, -.42f, 4.42f}, .12f}, {PCOVER, {-5.6f, -.45f, 4.14f}, {-5.6f, -1.10f, 4.16f}, .12f},
    {PLUGS, {-.44f, .02f, .18f}, {-.44f, -.60f, .2f}, .18f}, {PLUGS, {.44f, .02f, .18f}, {.44f, -.60f, .2f}, .18f}, {TOWBAR, {0, -1.68f, 1.5f}, {0, -2.0f, -1.75f}, .15f}};
/* WalkAround stays in the cockpit view and moves the head of the pilot out of the plane */
static int walk; static int walking(void) { return !V(EXTERNAL) && (fabsf(V(HX)) > .8f || fabsf(V(HZ)-.24f) > 1.5f); }
#include "looks.h"
#include "calc.h"
#include "cabin.h"
static float view[16], proj[16]; static int seen, point = -1;      /* the camera of the last frame, what the mouse is on */
static void mul(const float *m, const float *v, float *o) { for (int i = 0; i < 4; i++) o[i] = m[i]*v[0]+m[4+i]*v[1]+m[8+i]*v[2]+m[12+i]*v[3]; }
static int screen(const float *feet, float *sx, float *sy, float *w) {      /* a point on the plane (feet from the reference point) on the screen, w: how far away */
    int l, t, r, b; float p[3] = {feet[0]*.3048f, (feet[1]-V(CGY))*.3048f, (feet[2]-V(CGZ))*.3048f}, q[4], e[4], c[4], ct = cosf(V(THE)*.0174533f), st = sinf(V(THE)*.0174533f), cp = cosf(V(PHI)*.0174533f), sp = sinf(V(PHI)*.0174533f), cs = cosf(V(PSI)*.0174533f), ss = sinf(V(PSI)*.0174533f);
    float x = p[0]*cp+p[1]*sp, y = p[1]*cp-p[0]*sp, y2 = y*ct-p[2]*st, z = y*st+p[2]*ct;                 /* roll, pitch, heading */
    q[0] = V(LX)+x*cs-z*ss; q[1] = V(LY)+y2; q[2] = V(LZ)+x*ss+z*cs; q[3] = 1; XPLMGetScreenBoundsGlobal(&l, &t, &r, &b);
    mul(view, q, e); mul(proj, e, c); *w = c[3]; if (c[3] < .1f) return 0;
    *sx = l+(c[0]/c[3]+1)*.5f*(r-l); *sy = b+(c[1]/c[3]+1)*.5f*(t-b); return 1;
}
static float wide(float feet, float w) { int l, t, r, b; XPLMGetScreenBoundsGlobal(&l, &t, &r, &b); return feet*.3048f*proj[0]/w*.5f*(r-l); }
#include "hands.h"
static float hit_at, hit_r, hit_a;                                 /* where along it the mouse is; on a blade: feet from the hub, and its angle */
static int spot(int mx, int my) {                                  /* what is under the mouse: a cover, or NOUT + something to check. -1 for nothing */
    if (!seen || !(V(EXTERNAL) || walking()) || !still()) return -1;
    int best = -1, ns = sizeof SPOT/sizeof *SPOT; float near_ = 1, deep = 1e9f, x, y, w;
    for (int k = 0; k < ns+NLOOK; k++) {
        const float *A = k < ns ? SPOT[k].a : LOOK[k-ns].a, *B = k < ns ? SPOT[k].b : LOOK[k-ns].b, R_ = k < ns ? SPOT[k].r : LOOK[k-ns].r; int id = k < ns ? SPOT[k].i : NOUT+k-ns;
        if ((k < ns && !isout(id)) || (k == ns && best >= 0)) { if (k < ns) continue; break; }      /* covers go first */
        int prop = k >= ns && LOOK[k-ns].k == W_PROP;
        for (int j = 0; j < (prop ? 21 : 13); j++) {
            float p[3], rad = .35f+.95f*(j%7)/6, a = 120*(j/7)+blade(); for (int i = 0; i < 3; i++) p[i] = A[i]+(B[i]-A[i])*j/12;
            if (prop) { p[0] = -rad*sinf(a*.0174533f); p[1] = -.05f+rad*cosf(a*.0174533f); p[2] = -.45f; }
            if (!screen(p, &x, &y, &w) || w > (k < ns ? 40 : 15)) continue;
            float d = hypotf(x-mx, y-my)/fmaxf(wide(prop ? .16f : R_, w), k < ns ? 12 : 9);
            if (d < 1 && (w < deep-1 || (d < near_ && w < deep+1))) { near_ = d; deep = w; best = id; hit_at = j/12.f; hit_r = rad; hit_a = a; }
        }
    }
    return best;
}

/* ------------------------------------------------------------------ checklists */
typedef struct { char what[48], how[48], dref[128]; Ref r; char op; float a, b; int tick; } Item;
typedef struct { char name[32]; Item it[10]; int n; } List;
static List L[14]; static int nl, cur;
static void load_lists(const char *file) {
    FILE *f = fopen(file, "r"); char s[512]; nl = 0;
    if (!f) { say("checklists.txt not found"); return; }
    while (fgets(s, sizeof s, f)) {
        s[strcspn(s, "\r\n")] = 0;
        if (!strncmp(s, "sw_checklist:", 13) && nl < 14) { char *e = strchr(s+13, ':'); if (e) *e = 0; memset(&L[nl], 0, sizeof L[0]); snprintf(L[nl++].name, 32, "%s", s+13); }
        else if (!strncmp(s, "sw_item:", 8) && nl && L[nl-1].n < 10) {
            Item *i = &L[nl-1].it[L[nl-1].n++]; char *t = s+8, *d = strchr(t, ':'), *v = NULL;
            if (d) { *d++ = 0; v = strchr(d, ':'); if (v) *v++ = 0; }
            char *h = strchr(t, '|'); if (h) *h++ = 0;
            snprintf(i->what, sizeof i->what, "%s", t); snprintf(i->how, sizeof i->how, "%s", h ? h : "");
            if (v) {
                snprintf(i->dref, sizeof i->dref, "%s", d); char *q = strchr(v, '|'); i->op = '=';
                if (*v == '<' || *v == '>' || *v == '!') i->op = *v++;
                i->a = strtof(v, NULL); if (q) { i->op = '|'; i->b = strtof(q+1, NULL); }
            }
        }
    }
    fclose(f);
}
static int sensed(Item *i) {
    if (!i->dref[0]) return 0;
    if (!i->r.n) i->r = ref(i->dref);
    float v = get(&i->r); if (!i->r.r) return 0;
    switch (i->op) { case '<': return v < i->a; case '>': return v > i->a; case '!': return fabsf(v-i->a) > .001f; case '|': return v >= i->a && v <= i->b; default: return fabsf(v-i->a) < .001f; }
}
static int done(Item *i) { return i->tick || sensed(i); }
static int left(List *l) { int n = 0; for (int k = 0; k < l->n; k++) n += !done(&l->it[k]); return n; }

/* ------------------------------------------------------------------ pages */
static int headset;                                    /* worn: 1, on its hook: 0 */
static int shade;                                      /* sun visor down */
enum { CHECK, PLANE, OUTSIDE, DATA, CALC, AVITAB, SETTINGS, NPAGE };
static int page = CHECK, tapx = -1, tapy = -1, held, away; static float pos, bright = .8f, msgt; static char msg[80];
static int avitab(void) { return XPLMFindPluginBySignature("org.solhost.folko.avitab") != XPLM_NO_PLUGIN_ID; }
static void note(const char *m) { snprintf(msg, sizeof msg, "%s", m); msgt = XPLMGetElapsedTime()+4; }
static int tapped(float x, float y, float w, float h) { return tapx >= x && tapx < x+w && tapy >= y && tapy < y+h; }
static int tile(float x, float y, float w, float h, const char *a, const char *b, int on, Col c) {
    Col k = on && c.r == AMBER.r ? BG : INK; rrect(x, y, w, h, 10, on ? c : CARD); text(BOLD, x+w/2, y+(b ? h*.36f : h/2), 1, k, (int)w-10, a);
    if (b) text(SMALL, x+w/2, y+h*.72f, 1, on ? k : DIM, (int)w-10, b);
    return tapped(x, y, w, h);
}
static void p_check(void) {
    if (!nl) { text(TEXT, W/2.f, 240, 1, DIM, 0, "checklists.txt is missing from the aircraft folder"); return; }
    float h = 432.f/nl;
    for (int i = 0; i < nl; i++) {
        float y = 46+i*h; int e = L[i].name[0] && L[i].name[1] >= 'A' && L[i].name[1] <= 'Z', ok = !e && !left(&L[i]);
        if (i == cur) rrect(8, y, 204, h-3, 7, e ? RED : TEAL);
        text(i == cur ? BOLD : TEXT, 18, y+h/2-2, 0, i == cur ? INK : e ? RED : ok ? GREEN : DIM, ok ? 164 : 188, L[i].name);
        if (ok) { lineto(190, y+h/2-1, 195, y+h/2+4, 3, i == cur ? INK : GREEN); lineto(195, y+h/2+4, 204, y+h/2-7, 3, i == cur ? INK : GREEN); }
        if (tapped(8, y, 204, h)) cur = i;
    }
    List *l = &L[cur]; int next = 1;
    for (int i = 0; i < l->n; i++) {
        Item *t = &l->it[i]; float y = 46+i*39; int ok = done(t);
        if (tapped(222, y, 570, 39) && !sensed(t)) { t->tick = !t->tick; ok = t->tick; }
        rrect(222, y, 570, 36, 7, CARD);
        if (!ok && next) { rrect(222, y, 5, 36, 2, AMBER); next = 0; }
        rrect(236, y+7, 22, 22, 6, ok ? GREEN : LINE); if (!ok) rrect(238, y+9, 18, 18, 4, BG);
        if (ok) { lineto(241, y+18, 246, y+23, 3, INK); lineto(246, y+23, 254, y+12, 3, INK); }
        text(TEXT, 270, y+18, 0, ok ? DIM : INK, 220, t->what); text(BOLD, 782, y+18, 2, ok ? GREEN : AMBER, 285, t->how);
    }
    int n = left(l); textf(SMALL, 230, 458, 0, DIM, n ? "%d to go" : "All done", n);
    if (tile(470, 440, 150, 36, "Clear ticks", NULL, 0, CARD)) for (int i = 0; i < l->n; i++) l->it[i].tick = 0;
    if (cur < nl-1 && tile(630, 440, 162, 36, "Next list", NULL, !n, TEAL)) cur++;
}
static void p_plane(void) {
    static const struct { int r; const char *n; } T[12] = {{BATT, "Battery"}, {ALT_, "Alternator"}, {AVI, "Avionics"}, {PUMP, "Fuel pump"}, {NAV, "Nav lights"}, {BCN, "Beacon"}, {STRB, "Strobes"}, {PITOT, "Pitot heat"},
        {LAND, "Landing light"}, {TAXI, "Taxi light"}, {CANOPY, "Canopy"}, {BRAKE, "Parking brake"}};
    for (int i = 0; i < 12; i++) {
        float x = 10+(i%4)*196, y = 48+(i/4)*80; int on = V(T[i].r) > .5f, r = T[i].r;
        if (tile(x, y, 190, 73, T[i].n, r == CANOPY ? on ? "OPEN" : "CLOSED" : r == BRAKE ? on ? "SET" : "RELEASED" : on ? "ON" : "OFF", on, r == CANOPY || r == BRAKE ? AMBER : GREEN)) {
            if (r == CANOPY) { if (!on && !V(GROUND)) note("The canopy opens on the ground only"); else run("sim/flight_controls/canopy_toggle"); }
            else SET(r, !on);
        }
    }
    int g = V(GEAR) > .5f, f = (int)V(FUELSEL); char b[32];
    if (tile(10, 290, 190, 80, "Gear", g ? "DOWN" : "UP", g, GREEN)) {
        if (g && V(GROUND)) note("Gear stays down on the ground"); else if (!g && V(IAS) > 120) note("Too fast: gear below 120 kias"); else run(g ? "sim/flight_controls/landing_gear_up" : "sim/flight_controls/landing_gear_down");
    }
    snprintf(b, sizeof b, "%d%%", (int)lroundf(100*V(FLAP))); rrect(206, 290, 386, 80, 10, CARD); text(BOLD, 399, 319, 1, INK, 0, "Flaps"); text(SMALL, 399, 348, 1, DIM, 0, b);
    if (tile(212, 296, 100, 68, "Up", NULL, 1, LINE)) run("sim/flight_controls/flaps_up");
    if (tile(486, 296, 100, 68, "Down", NULL, 1, LINE)) { if (V(IAS) > 100) note("Too fast: flaps below 100 kias"); else run("sim/flight_controls/flaps_down"); }
    static const char *FS[5] = {"CUT OFF", "LEFT", "CENTRE", "RIGHT", "BOTH"};
    if (tile(598, 290, 190, 80, "Fuel tank", FS[f < 0 || f > 4 ? 0 : f], f > 0, f ? GREEN : RED)) run(f == 4 ? "sim/fuel/fuel_selector_lft" : f == 1 ? "sim/fuel/fuel_selector_rgt" : "sim/fuel/fuel_selector_all");      /* never cuts the fuel */
    static const struct { int r; const char *n; } D[4] = {{DIM0, "Panel"}, {DIM1, "Avionics"}, {FLOOD, "Flood"}, {-1, "Tablet"}};
    for (int i = 0; i < 4; i++) {                /* dimmers: tap along the bar */
        float x = 10+i*196, v = D[i].r < 0 ? bright : V(D[i].r);
        if (tapped(x, 382, 190, 90)) { v = (tapx-x-14)/162; v = v < 0 ? 0 : v > 1 ? 1 : v; if (D[i].r < 0) bright = v < .15f ? .15f : v; else SET(D[i].r, v); }
        rrect(x, 382, 190, 90, 10, CARD); text(BOLD, x+95, 408, 1, INK, 0, D[i].n); rrect(x+14, 436, 162, 14, 7, LINE); if (v > .05f) rrect(x+14, 436, 162*v, 14, 7, AMBER);
    }
}
static void p_outside(void) {
    /* the plane from above, in feet: x across, y aft */
    static const float body[][2] = {{0, -.5f}, {.45f, .3f}, {.9f, 1.5f}, {1.15f, 3.2f}, {1.2f, 5}, {1.0f, 6.6f}, {.6f, 8.6f}, {.3f, 10.6f}, {.1f, 12}, {-.1f, 12}, {-.3f, 10.6f}, {-.6f, 8.6f}, {-1.0f, 6.6f}, {-1.2f, 5}, {-1.15f, 3.2f}, {-.9f, 1.5f}, {-.45f, .3f}},
        wing[][2] = {{0, 3.4f}, {1.2f, 3.6f}, {7.3f, 4.2f}, {7.45f, 5.0f}, {1.2f, 6.2f}, {0, 6.3f}, {-1.2f, 6.2f}, {-7.45f, 5.0f}, {-7.3f, 4.2f}, {-1.2f, 3.6f}}, tail[][2] = {{0, 9.9f}, {2.6f, 10.6f}, {2.6f, 11.5f}, {0, 11.9f}, {-2.6f, 11.5f}, {-2.6f, 10.6f}},
        glass[][2] = {{0, 2.4f}, {.6f, 2.9f}, {.85f, 4.0f}, {.85f, 5.4f}, {.55f, 6.5f}, {-.55f, 6.5f}, {-.85f, 5.4f}, {-.85f, 4.0f}, {-.6f, 2.9f}};
    float ox = 215, oy = 92, k = 26; rrect(10, 48, 410, 424, 10, CARD);
#define X(v) (ox+k*(v))
#define Y(v) (oy+k*(v))
#define N(a) (sizeof a/sizeof a[0])
    Col w = {205, 212, 222}, sh = {170, 180, 194}, gl = {70, 96, 124};
    shape(wing, N(wing), ox, oy, k, sh); shape(tail, N(tail), ox, oy, k, sh); shape(body, N(body), ox, oy, k, w); shape(glass, N(glass), ox, oy, k, gl); lineto(X(0), Y(8.8f), X(0), Y(12), 5, NAVY); lineto(X(-1.35f), Y(-.4f), X(1.35f), Y(-.4f), 4, DIM);
    if (V(CANOPY) > .5f) { for (int i = 0; i < 9; i++) { int j = (i+1)%9; lineto(X(glass[i][0]+1.1f), Y(glass[i][1]), X(glass[j][0]+1.1f), Y(glass[j][1]), 3, AMBER); } }
    if (isout(PILOT)) { rrect(X(-.5f), Y(4.9f), k, .7f*k, 8, (Col){90, 130, 190}); rrect(X(-.27f), Y(5.0f), .54f*k, .6f*k, 7, RED); }
    if (V(NAV) > 0) { rrect(X(-7.6f), Y(4.3f), 9, 9, 4, RED); rrect(X(7.4f), Y(4.3f), 9, 9, 4, GREEN); }
    if (V(LAND) > 0) lineto(X(-.27f), Y(-.3f), X(-1.0f), Y(-1.4f), 5, AMBER);
    if (V(TAXI) > 0) lineto(X(.27f), Y(-.3f), X(1.0f), Y(-1.4f), 5, AMBER);
    for (int s = -1; s <= 1; s += 2) {
        if (isout(CHOCKS)) { rrect(X(s*2.5f)-9, Y(5.0f), 18, 7, 2, AMBER); rrect(X(s*2.5f)-9, Y(5.8f), 18, 7, 2, AMBER); }
        if (isout(TIES)) { lineto(X(s*5), Y(4.6f), X(s*6.1f), Y(3.1f), 3, (Col){150, 128, 84}); rrect(X(s*6.1f)-4, Y(3.1f)-4, 8, 8, 4, DIM); }
        if (isout(PLUGS)) rrect(X(s*.42f)-5, Y(.15f), 10, 10, 5, RED);
    }
    if (isout(TIES)) lineto(X(0), Y(11.9f), X(0), Y(13.2f), 3, (Col){150, 128, 84});
    if (isout(PCOVER)) lineto(X(-5.6f), Y(3.6f), X(-5.6f), Y(4.4f), 7, RED);
    if (isout(TOWBAR)) { lineto(X(0), Y(.2f), X(0), Y(-1.2f), 4, RED); lineto(X(-.35f), Y(-1.2f), X(.35f), Y(-1.2f), 4, RED); }
    int ok = still();
    for (int i = 0; i < NOUT; i++) {
        int on = isout(i); float x = 430+(i%2)*183, y = 48+(i/2)*78;
        if (tile(x, y, 177, 71, ONAME[i], i == PILOT ? on ? "IN THE SEAT" : "AWAY" : on ? "OUT" : "AWAY", on, ok ? i == PILOT ? GREEN : RED : LINE)) { if (ok) put(i, !on); else note("Stop, and turn the engine off first"); }
    }
    int op = V(CANOPY) > .5f, li = V(NAV) > 0 && V(BCN) > 0 && V(STRB) > 0 && V(LAND) > 0 && V(TAXI) > 0;
    if (tile(430, 282, 177, 71, "Canopy", op ? "OPEN" : "CLOSED", op, AMBER)) { if (!op && !V(GROUND)) note("The canopy opens on the ground only"); else run("sim/flight_controls/canopy_toggle"); }
    if (tile(613, 282, 177, 71, "All lights", li ? "ON" : V(BATT) ? "OFF" : "NEEDS BATTERY", li, GREEN)) { int q[5] = {NAV, BCN, STRB, LAND, TAXI}; for (int i = 0; i < 5; i++) SET(q[i], !li); }
    if (tile(430, 362, 177, 60, "Park it", NULL, 1, LINE)) { if (ok) for (int i = 0; i < NOUT; i++) put(i, i != PILOT); else note("Stop, and turn the engine off first"); }
    if (tile(613, 362, 177, 60, "Ready to go", NULL, 1, TEAL)) { if (ok) for (int i = 0; i < NOUT; i++) put(i, i == PILOT); else note("Already on the way"); }
    text(SMALL, 610, 450, 1, DIM, 0, "Only for looks. Goes away with the engine on");
}
static void p_data(void) {
    float ff = V(FF), kg = V(FUELKG), gal = kg/2.72f; char b[9][24]; int t = ff > 1e-5f ? (int)(kg/ff/60) : -1;
    snprintf(b[0], 24, "%d", (int)lroundf(V(IAS))); snprintf(b[1], 24, "%d", (int)lroundf(V(ALTFT)/10)*10); snprintf(b[2], 24, "%+d", (int)lroundf(V(VVI)/50)*50);
    snprintf(b[3], 24, "%03d\302\260", (int)lroundf(V(HDG)+360) % 360); snprintf(b[4], 24, "%d", (int)lroundf(V(GS)*1.944f)); snprintf(b[5], 24, "%d%%", (int)lroundf(100*V(THR)));
    snprintf(b[6], 24, "%.1f", gal); if (t >= 0 && t < 6000) snprintf(b[7], 24, "%d:%02d", t/60, t%60); else snprintf(b[7], 24, "--"); snprintf(b[8], 24, "%d", (int)lroundf(V(MASS)*2.2046f));
    static const char *n[9] = {"AIRSPEED kias", "ALTITUDE ft", "CLIMB ft/min", "HEADING", "GROUND SPEED kt", "THROTTLE", "FUEL gal", "FUEL LASTS h:min", "WEIGHT lb"};
    for (int i = 0; i < 9; i++) {
        float x = 10+(i%3)*160, y = 48+(i/3)*112; int bad = (i == 6 && gal < 2) || (i == 8 && V(MASS)*2.2046f > 721);
        rrect(x, y, 154, 105, 10, CARD); text(BIG, x+77, y+46, 1, bad ? RED : INK, 0, b[i]); text(SMALL, x+77, y+85, 1, DIM, 0, n[i]);
    }
    rrect(10, 384, 474, 88, 10, CARD); textf(TEXT, 26, 408, 0, INK, "Wind %03d\302\260 at %d kt", (int)lroundf(V(WDIR)+360) % 360, (int)lroundf(V(WSPD)));
    textf(TEXT, 26, 446, 0, INK, "Outside %d\302\260C", (int)lroundf(V(OAT))); textf(TEXT, 470, 408, 2, INK, "%d ktas", (int)lroundf(V(TAS)*1.944f)); textf(TEXT, 470, 446, 2, INK, "%d rpm", (int)lroundf(V(RPM)/10)*10);
    static const char *S[10][2] = {{"Raise the nose", "68"}, {"Climb", "95"}, {"Cruise 80%", "127"}, {"Approach", "80"}, {"Stall, clean", "65"}, {"Stall, flaps", "62"}, {"Flaps, max", "100"}, {"Gear, max", "120"}, {"Never above", "190"}, {"Weight, max", "720 lb"}};
    rrect(490, 48, 300, 424, 10, CARD); text(BOLD, 506, 70, 0, TEAL, 0, "SPEEDS kias");
    for (int i = 0; i < 10; i++) { text(TEXT, 506, 104+i*38, 0, INK, 0, S[i][0]); text(BOLD, 776, 104+i*38, 2, i == 8 ? RED : i == 6 || i == 7 ? AMBER : INK, 0, S[i][1]); }
}
/* ------------------------------------------------------------------ planner: what the plane will do today. calc.h has the sums */
static Plan plan = {700, 0, 15, 0, 6500, .8f, 0}; static int planned;
static void plan_now(void) {                                       /* the plane, the place and the weather as they are */
    float a = (V(WXDIR)-V(PSI))*.0174533f, e = V(ELEVM)/.3048f-(V(GROUND) > 0 ? 0 : LV(L_AGL)/.3048f);
    plan.lb = V(MASS)*2.2046f; plan.elev = e; plan.temp = V(OAT)+(V(GROUND) > 0 ? 0 : .00198f*LV(L_AGL)/.3048f); plan.wind = V(WXSPD)*1.944f*cosf(a);       /* named kt, but it is m/s */
    if (!planned) plan.cruise = ceilf((e+1500)/1000)*1000+500;
    planned = 1;
}
static float limit(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static void row(float y, const char *n, const char *v, float *x, float step, float lo, float hi) {     /* a number with - and + */
    rrect(10, y, 330, 52, 10, CARD); text(TEXT, 22, y+26, 0, DIM, 134, n);
    for (int i = 0; i < 2; i++) { float X = i ? 288 : 160; rrect(X, y+5, 46, 42, 9, LINE); lineto(X+15, y+26, X+31, y+26, 3, INK); if (i) lineto(X+23, y+18, X+23, y+34, 3, INK);
        if (tapped(X-4, y, 54, 52)) *x = limit((i ? floorf(*x/step+1.001f) : ceilf(*x/step-1.001f))*step, lo, hi); }
    text(BOLD, 247, y+26, 1, INK, 80, v);
}
static void fact(float x, float y, float w, const char *n, const char *v, Col c) { text(SMALL, x+w/2, y+44, 1, DIM, (int)w, n); text(HEAD, x+w/2, y+18, 1, c, (int)w, v); }
static float tidy(float v, float s) { return roundf(v/s)*s; }
static void p_calc(void) {
    if (!planned) plan_now();
    plan.gal = V(FUELKG)/2.72f; char b[6][24]; Perf r;
    if (tapped(10, 398, 330, 74)) plan_now();
    snprintf(b[0], 24, "%d", (int)lroundf(plan.lb)); snprintf(b[1], 24, "%d", (int)lroundf(plan.elev)); snprintf(b[2], 24, "%d\302\260C", (int)lroundf(plan.temp));
    int w = (int)lroundf(plan.wind); snprintf(b[3], 24, "%d kt", abs(w)); snprintf(b[4], 24, "%d", (int)lroundf(plan.cruise)); snprintf(b[5], 24, "%d%%", (int)lroundf(100*plan.thr));
    row(46, "Weight, lb", b[0], &plan.lb, 10, 540, 760); row(104, "Runway at, ft", b[1], &plan.elev, 500, 0, 10000); row(162, "Temperature", b[2], &plan.temp, 5, -30, 50); row(220, w < 0 ? "Wind behind" : "Wind ahead", b[3], &plan.wind, 5, -15, 30);
    row(278, "Cruise at, ft", b[4], &plan.cruise, 500, 1000, 14500); row(336, "Throttle", b[5], &plan.thr, .05f, .55f, 1);
    tile(10, 398, 330, 74, "As it is now", "Weight, place and weather", 1, TEAL);
    r = perform(&plan); int heavy = plan.lb > 720.5f, high = r.da > 9000; const float X = 350, C = 146;
    rrect(X, 46, 440, 134, 10, CARD); text(BOLD, X+14, 66, 0, TEAL, 0, "TAKEOFF"); textf(SMALL, X+426, 66, 2, heavy ? RED : DIM, heavy ? "Too heavy: 720 lb at most" : "1 notch of flaps, nose up at %d", (int)r.vr);
    char s[24]; snprintf(s, 24, "%d ft", (int)tidy(r.roll, 50)); fact(X, 82, C, "On the ground", s, INK); snprintf(s, 24, "%d ft", (int)tidy(r.over50, 50)); fact(X+C, 82, C, "50 ft high after", s, INK); snprintf(s, 24, "%d ft", (int)(ceilf(r.over50*1.3f/100)*100)); fact(X+2*C, 82, C, "Runway to have", s, AMBER);
    textf(SMALL, X+14, 160, 0, high || r.climb < 300 ? AMBER : DIM, "The air is like at %d ft. Climbs %d ft/min at 95 kias", (int)tidy(r.da, 100), (int)fmaxf(0, tidy(r.climb, 10)));
    rrect(X, 188, 440, 160, 10, CARD); text(BOLD, X+14, 208, 0, TEAL, 0, "CRUISE"); 
    if (plan.cruise < plan.elev+500) textf(TEXT, X+220, 268, 1, AMBER, "Too low for this runway height");
    else if (!r.level) textf(TEXT, X+220, 268, 1, AMBER, "Can't hold %d ft at %d%%: add power", (int)lroundf(plan.cruise), (int)lroundf(100*plan.thr));
    else {
        textf(SMALL, X+426, 208, 2, r.climb_top < 200 ? AMBER : DIM, "Still climbs %d ft/min up there", (int)tidy(r.climb_top, 10));
        snprintf(s, 24, "%d ktas", (int)lroundf(r.ktas)); fact(X, 224, C, "Speed", s, INK); snprintf(s, 24, "%d kias", (int)lroundf(r.kias)); fact(X+C, 224, C, "On the gauge", s, INK); snprintf(s, 24, "%.1f gal/h", r.gph); fact(X+2*C, 224, C, "Fuel", s, INK);
        int m = (int)(r.hours*60); textf(TEXT, X+14, 312, 0, INK, "%.1f gal lasts %d:%02d", plan.gal, m/60, m%60); textf(TEXT, X+426, 312, 2, INK, "%d nm", (int)tidy(r.nm, 5)); textf(SMALL, X+14, 334, 0, DIM, "Distance without wind, 30 minutes of fuel kept");
    }
    rrect(X, 356, 440, 116, 10, CARD); text(BOLD, X+14, 376, 0, TEAL, 0, "LANDING"); textf(SMALL, X+426, 376, 2, DIM, "Full flaps, approach at %d kias", (int)r.vapp);
    snprintf(s, 24, "%d ft", (int)tidy(r.land_roll, 50)); fact(X, 392, C, "On the ground", s, INK); snprintf(s, 24, "%d ft", (int)tidy(r.land, 50)); fact(X+C, 392, C, "With the flare", s, INK); snprintf(s, 24, "%d ft", (int)(ceilf(r.land*1.3f/100)*100)); fact(X+2*C, 392, C, "Runway to have", s, AMBER);
    text(SMALL, X+14, 458, 0, DIM, 420, "From test flights in X-Plane. Dry, paved runway");
}
/* ------------------------------------------------------------------ settings: tabs on the left, what belongs to the tab on the right. The rain and sound plugins keep their own settings, here they are only shown and changed */
enum { S_VISUAL, S_SOUND, S_CABIN, S_TABLET, NSET }; static int stab;
static const char *STAB[NSET] = {"Visual effects", "Sound", "Cabin", "Tablet"};
enum { Z_RAIN, Z_RAINOK, Z_ALL, Z_ENGINE, Z_WIND, Z_RAINVOL, Z_WHEELS, Z_CLICKS, Z_HEADSET, NZ };
static Ref Z[NZ] = {{"denzy/rain/drops", 0, 0}, {"denzy/rain/works", 0, 0}, {"denzy/sound/all", 0, 0}, {"denzy/sound/engine", 0, 0}, {"denzy/sound/wind", 0, 0}, {"denzy/sound/rain", 0, 0}, {"denzy/sound/wheels", 0, 0}, {"denzy/sound/clicks", 0, 0}, {"denzy/sound/headset", 0, 0}};
#define SX 222
#define SW 570
static int onoff(float y, const char *a, const char *b, int on, int works) {      /* one line with a switch, 1 when tapped */
    rrect(SX, y, SW, 66, 10, CARD); text(BOLD, SX+16, y+22, 0, works ? INK : DIM, 420, a); text(SMALL, SX+16, y+48, 0, DIM, 440, b);
    rrect(SX+SW-92, y+16, 76, 34, 17, on && works ? GREEN : LINE); rrect(SX+SW-(on && works ? 46 : 88), y+20, 26, 26, 13, INK); text(SMALL, SX+SW-(on && works ? 68 : 40), y+33, 1, on && works ? INK : DIM, 0, on && works ? "ON" : "OFF");
    return works && tapped(SX, y, SW, 66);
}
static float slider(float y, const char *a, float v, float top) {                 /* tap along the bar. The new value, or -1 */
    float x = SX+190, w = 290, n = -1; if (tapped(x-14, y, w+28, 48)) { n = (tapx-x)/w; n = roundf((n < 0 ? 0 : n > 1 ? 1 : n)*20)/20*top; v = n; }
    rrect(SX, y, SW, 48, 10, CARD); text(BOLD, SX+16, y+24, 0, INK, 160, a); rrect(x, y+17, w, 14, 7, LINE); float k = v/top; k = k < 0 ? 0 : k > 1 ? 1 : k; if (k > .03f) rrect(x, y+17, w*k, 14, 7, TEAL);
    rrect(x+w*k-9, y+15, 18, 18, 9, INK); textf(BOLD, SX+SW-16, y+24, 2, INK, "%d%%", (int)lroundf(v*100)); return n;
}
static void p_settings(void) {
    for (int i = 0; i < NSET; i++) { float y = 46+i*58; rrect(8, y, 204, 52, 10, i == stab ? TEAL : CARD); text(i == stab ? BOLD : TEXT, 24, y+26, 0, i == stab ? INK : DIM, 176, STAB[i]); if (tapped(8, y, 204, 58)) stab = i; }
    float v; for (int i = 0; i < NZ; i++) get(&Z[i]);
    if (stab == S_VISUAL) {
        int in = Z[Z_RAIN].r != NULL, ok = in && get(&Z[Z_RAINOK]) > 0, on = get(&Z[Z_RAIN]) > 0;
        if (onoff(46, "Rain drops on the glass", !in ? "plugins/DenzyRain is not installed" : !ok ? "Needs OpenGL, X-Plane is using Vulkan" : "Costs some frame rate while there are drops", on, ok)) set(&Z[Z_RAIN], !on);
        static const char *N_[NFX][2] = {{"Fog and frost on the glass", "Damp, cold mornings. A warm engine clears it"}, {"Exhaust smoke", "A puff when it starts, more when it is cold"}, {"Dirt and insects", "Builds up as you fly. Rain washes some off"}, {"Scratches in the sun", "Rings of light when you look toward the sun"}};
        for (int i = 0; i < NFX; i++) if (onoff(118+i*72, N_[i][0], N_[i][1], fx[i], 1)) { fx[i] = !fx[i]; fresh_ = 0; weather(0); }
        if (tile(SX, 408, 280, 62, "Wash the plane", bugs < .04f && dust < .04f ? "IT IS CLEAN" : "DIRT AND INSECTS OFF", bugs >= .04f || dust >= .04f, TEAL)) { if (still()) { wash(); weather(0); } else note("Stop, and turn the engine off first"); }
        if (tile(SX+290, 408, 280, 62, "Wipe the glass", fog < .04f && frost < .04f ? "IT IS CLEAR" : "FOG AND FROST OFF", fog >= .04f || frost >= .04f, TEAL)) { wipe(); weather(0); }
    } else if (stab == S_SOUND) {
        static const char *n[6] = {"All", "Engine", "Wind", "Rain", "Gear, wheels", "Clicks"};
        if (!Z[Z_ALL].r) text(TEXT, SX+SW/2, 72, 1, DIM, 0, "plugins/DenzySound is not installed");
        else {
            for (int i = 0; i < 6; i++) if ((v = slider(46+i*52, n[i], get(&Z[Z_ALL+i]), 2)) >= 0) set(&Z[Z_ALL+i], v);
            if ((v = slider(358, "Headset cuts", get(&Z[Z_HEADSET]), 1)) >= 0) set(&Z[Z_HEADSET], v);
            if (tile(SX, 416, 190, 50, "Back to normal", NULL, 1, LINE)) { for (int i = 0; i < 6; i++) set(&Z[Z_ALL+i], 1); set(&Z[Z_HEADSET], .7f); }
            text(SMALL, SX+206, 441, 0, DIM, 360, "On top of X-Plane's own volumes");
        }
    } else if (stab == S_CABIN) {
        static const struct { int r; const char *n; } D[3] = {{DIM0, "Panel light"}, {DIM1, "Avionics"}, {FLOOD, "Flood light"}};
        for (int i = 0; i < 3; i++) if ((v = slider(46+i*60, D[i].n, V(D[i].r), 1)) >= 0) SET(D[i].r, v);
        if (onoff(226, "Sun visor", "Or click on it, over the windshield", shade, 1)) shade = !shade;
        if (onoff(298, "Headset", "Or click on it, on the right wall. How much it cuts: Sound", headset, 1)) headset = !headset;
    } else {
        if ((v = slider(46, "Brightness", bright, 1)) >= 0) bright = v < .15f ? .15f : v;
        if (tile(SX, 112, 230, 60, "Take it off its arm", NULL, 1, LINE)) { away = 1; held = 0; }
        text(SMALL, SX+246, 142, 0, DIM, 320, "Click the empty holder to put it back");
    }
}
static void p_avitab(void) {
    text(HEAD, W/2.f, 200, 1, INK, 0, avitab() ? "Starting AviTab" : "AviTab is not installed");
    if (!avitab()) { text(TEXT, W/2.f, 250, 1, DIM, 0, "It adds charts, maps and airport info."); text(TEXT, W/2.f, 284, 1, DIM, 0, "Put it in Resources/plugins and restart X-Plane."); }
}
static void draw_page(void) {
    static const char *P[NPAGE] = {"Checks", "Plane", "Outside", "Flight", "Planner", "AviTab", "Settings"};
    for (int i = 0; i < W*H; i++) { u8 *q = px[0][0]+4*i; q[0] = BG.r; q[1] = BG.g; q[2] = BG.b; q[3] = 255; }
    if (tapy >= TOP) { page = tapx*NPAGE/W; msgt = 0; tapx = tapy = -1; }
    int t = (int)V(TIME);
    text(BOLD, 14, 22, 0, INK, 0, "5Y-DEN"); textf(BOLD, W-14, 22, 2, INK, "%02d:%02d", t/3600%24, t/60%60);
    (page == CHECK ? p_check : page == PLANE ? p_plane : page == OUTSIDE ? p_outside : page == DATA ? p_data : page == CALC ? p_calc : page == SETTINGS ? p_settings : p_avitab)();
    if (msgt > XPLMGetElapsedTime()) { rrect(190, 4, 420, 36, 8, AMBER); text(BOLD, W/2.f, 22, 1, BG, 410, msg); } else text(BOLD, W/2.f, 22, 1, DIM, 0, P[page]);
    for (int i = 0; i < NPAGE; i++) { float w = (float)W/NPAGE; rrect(i*w+4, TOP+6, w-8, H-TOP-12, 12, i == page ? TEAL : CARD); text(BOLD, i*w+w/2, (TOP+H)/2.f, 1, i == page ? INK : i == AVITAB && !avitab() ? LINE : DIM, 0, P[i]); }
    tapx = tapy = -1;
}
static void refresh(void) {
    if (tapx >= 0) draw_page();                       /* once to act on the tap, once to show the result */
    draw_page(); if (memcmp(px, shown, sizeof px)) { memcpy(shown, px, sizeof px); dirty = 1; }
}

/* ------------------------------------------------------------------ X-Plane side */
static int avi_on(void) { return page == AVITAB && avitab(); }
static XPLMMenuID menu; static int tex, cam_ext, sent; static XPLMCommandRef avclick;
static int onpanel(XPLMDrawingPhase p, int b, void *u) {
    (void)p; (void)b; (void)u;
    if (!tex) { XPLMGenerateTextureNumbers(&tex, 1); XPLMBindTexture2d(tex, 0); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, TW, TW, 0, GL_RGBA, GL_UNSIGNED_BYTE, NULL); dirty = 1; }
    XPLMSetGraphicsState(0, 1, 0, 0, 0, 0, 0); XPLMBindTexture2d(tex, 0);
    if (dirty) { glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, shown); dirty = 0; }
    float y1 = avi_on() ? H-TOP : H, v = H/(float)TW, t = avi_on() ? TOP/(float)TW : 0, s = W/(float)TW;
    float b_ = .3f+.7f*bright; glColor4f(b_, b_, b_, 1); glBegin(GL_QUADS);
    glTexCoord2f(0, v); glVertex2f(0, 0); glTexCoord2f(0, t); glVertex2f(0, y1); glTexCoord2f(s, t); glVertex2f(W, y1); glTexCoord2f(s, v); glVertex2f(W, 0); glEnd();
    return 1;
}
static void aviclick(int down) {
    if (!avclick) avclick = XPLMFindCommand("AviTab/click_left");
    if (!avclick || down == sent) return;
    if (down) XPLMCommandBegin(avclick); else XPLMCommandEnd(avclick);
    sent = down;
}
static int over(float *x, float *y) {                /* is the mouse on the screen of the tablet, and where */
    *x = V(CX); *y = H-V(CY); return !away && !V(EXTERNAL) && *x >= 0 && *x < W && *y >= 0 && *y < H;
}
static int taps;          /* counted for the click in DenzySound */
static void touch(int down) {
    float x, y;
    if (!down) { aviclick(0); return; }
    if (!over(&x, &y)) return;
    taps++;
    if (avi_on() && y < TOP) { aviclick(1); return; }
    tapx = (int)x; tapy = (int)y; refresh();
}
/* X-Plane only tells where the mouse is on the panel, not that it was clicked: a see-through window over everything catches the clicks on the tablet and lets all others through */
static XPLMWindowID win; static int caught;
static void w_draw(XPLMWindowID w, void *r) {
    (void)w; (void)r; static XPLMDataRef vm, pm; int x, y; seen = 0; point = -1;
    if (!(V(EXTERNAL) || walking()) || !still()) return;
    if (!vm) { vm = XPLMFindDataRef("sim/graphics/view/world_matrix"); pm = XPLMFindDataRef("sim/graphics/view/projection_matrix_3d"); }
    if (!vm || !pm) return;
    XPLMGetDatavf(vm, view, 0, 16); XPLMGetDatavf(pm, proj, 0, 16); seen = 1; XPLMGetMouseLocationGlobal(&x, &y);
    if ((point = grab >= 0 ? NOUT+grab : spot(x, y)) < 0) return;
    char s[80]; float c[] = {1, 1, 1}; if (point < NOUT) snprintf(s, sizeof s, "%s: click to remove", ONAME[point]); else found(point-NOUT, s, sizeof s); int n = (int)XPLMMeasureString(xplmFont_Proportional, s, (int)strlen(s));
    XPLMDrawTranslucentDarkBox(x+14, y+20, x+26+n, y+2); XPLMDrawString(c, x+20, y+7, s, NULL, xplmFont_Proportional);
}
static int w_click(XPLMWindowID w, int mx, int my, XPLMMouseStatus s, void *r) {
    (void)w; (void)r; float x, y; int i;
    if (s == xplm_MouseDown && (i = spot(mx, my)) >= 0) { if (i < NOUT) put(i, 0); else { seen_[i-NOUT] = 1; taps++; if (moves(i-NOUT)) hold(i-NOUT, hit_at, hit_r, hit_a); } caught = 2; return 1; }
    if (s == xplm_MouseDrag && caught == 2) { if (grab >= 0) drag(mx, my); return 1; }
    if (s == xplm_MouseUp && caught == 2) { caught = 0; grab = -1; return 1; }
    if (s == xplm_MouseDown) { caught = over(&x, &y); if (caught) touch(1); }
    else if (s == xplm_MouseUp && caught) { touch(0); caught = 0; return 1; }
    return caught;
}
static int w_right(XPLMWindowID w, int mx, int my, XPLMMouseStatus s, void *r) { (void)w; (void)mx; (void)my; (void)s; (void)r; return 0; }
static void w_key(XPLMWindowID w, char k, XPLMKeyFlags f, char v, void *r, int l) { (void)w; (void)k; (void)f; (void)v; (void)r; (void)l; }
static XPLMCursorStatus w_cursor(XPLMWindowID w, int mx, int my, void *r) { (void)w; (void)mx; (void)my; (void)r; float x, y; return point >= 0 || over(&x, &y) ? xplm_CursorArrow : xplm_CursorDefault; }
static int w_wheel(XPLMWindowID w, int mx, int my, int wh, int n, void *r) {
    (void)w; (void)mx; (void)my; (void)r; float x, y; if (wh || !over(&x, &y)) return 0;
    if (avi_on() && y < TOP) for (int i = 0; i < abs(n) && i < 5; i++) run(n > 0 ? "AviTab/wheel_up" : "AviTab/wheel_down");
    return 1;
}
static void cover(void) {
    int l, t, r, b; static int L0, T0, R0, B0; XPLMGetScreenBoundsGlobal(&l, &t, &r, &b);
    if (!win) {
        XPLMCreateWindow_t c = {sizeof c, l, t, r, b, 1, w_draw, w_click, w_key, w_cursor, w_wheel, NULL, xplm_WindowDecorationNone, xplm_WindowLayerFlightOverlay, w_right};
        win = XPLMCreateWindowEx(&c);
    } else if (l != L0 || t != T0 || r != R0 || b != B0) XPLMSetWindowGeometry(win, l, t, r, b);
    L0 = l; T0 = t; R0 = r; B0 = b;
}
/* ------------------------------------------------------------------ sun visor and the dancer on the glareshield. Only for looks */
static Ref TOY[5] = {{"sim/flightmodel/position/R", 0, 0}, {"sim/flightmodel/position/P", 0, 0}, {"sim/flightmodel/forces/g_side", 0, 0}, {"sim/flightmodel/forces/g_nrml", 0, 0}, {"sim/time/paused", 0, 0}};
static float shadepos, lean, leanv, hips, hipsv, dance, gwas;
static void spring(float *x, float *v, float to, float hz, float damp, float dt) { float w = 6.2832f*hz; *v += (w*w*(to-*x)-2*damp*w**v)*dt; *x = lim(*x+*v*dt, 1); if (fabsf(*x) >= 1) *v *= -.3f; }
static void toys(float dt) {
    shadepos = shade ? fminf(1, shadepos+dt*2.2f) : fmaxf(0, shadepos-dt*2.2f);
    if (get(&TOY[4]) > 0) return;
    /* she stands on a spring: leans out of the turn, swings on after it, bobs in bumps, and dances a little with the engine */
    float to = lim(-get(&TOY[0])/9-get(&TOY[1])/90, .8f)+lim(get(&TOY[2])*1.5f, .5f), g = get(&TOY[3]);
    if (gwas) hipsv += lim((g-gwas)*3, 2);
    gwas = g; if (V(BURN) > 0) { dance += dt*6.2832f*.9f; if (dance > 6.2832f) dance -= 6.2832f; }
    float swing = V(BURN) > 0 ? .28f*sinf(dance) : 0;
    for (int i = 0; i < 4; i++) { spring(&lean, &leanv, to, 1.5f, .10f, dt/4); spring(&hips, &hipsv, swing-to*.5f+lean*.6f, 2.1f, .12f, dt/4); }
}
static float loop(float dt, float a, int n, void *u) {
    (void)a; (void)n; (void)u; static float t, real; static int was_still = 1; int out = !still(); real = dt;
    for (int i = 0; i < NOUT; i++) if (out) hand[i] = 0;                                 /* on the move: everything away, pilot in */
    float want = held && !V(EXTERNAL); walk = walking(); cam_ext = V(EXTERNAL) > 0;
    if (dt > .1f) dt = .1f;
    pos = want > pos ? fminf(want, pos+dt*2.5f) : fmaxf(want, pos-dt*2.5f); if (cam_ext) pos = 0;
    toys(dt); hands(dt); head();
    int av = avi_on();
    if (R[AVEN].r || avitab()) { if ((V(AVEN) > 0) != av) SET(AVEN, av); if (av) { SET(AVPW, 1); SET(AVBR, bright); } }
    if (!av) aviclick(0);
    if (get(&TOY[4]) <= 0) { static float q; if (fresh_ && (settle += real) < 2) q = 0;                        /* a new flight: wait until X-Plane has put the plane down */
        else if ((q += real) > .2f || fresh_) { if (fresh_) { weather(fminf(q, 2)); welcome(); } else weather(fminf(q, 2)); q = 0; } } sunring();
    if (!was_still && !out && !V(BATT)) memset(seen_, 0, sizeof seen_);                    /* parked after a flight: look it over again */
    if (out) was_still = 0; else if (!V(BATT)) was_still = 1;
    if ((t += dt) > .25f) { t = 0; cover(); if (!away) refresh(); }
    return -1;
}
/* datarefs for the 3D model, joysticks and other plugins */
static int g_int(void *p) { return *(int *)p; }
static void s_hand(void *p, int v) { if (still()) *(int *)p = v > 0 ? 1 : v < 0 ? -1 : 0; }
static int g_out(void *p) { return isout((int)(intptr_t)p); }
static void s_out(void *p, int v) { put((int)(intptr_t)p, v > 0); }
static float g_flt(void *p) { return *(float *)p; }
static float g_light(void *p) { (void)p; return bright; }
static void s_bright(void *p, float v) { (void)p; bright = v < .15f ? .15f : v > 1 ? 1 : v; }
static char prefs[1100]; static char kept[200];                      /* brightness, headset, effects and dirt are remembered */
static void s_unit(void *p, float v) { *(float *)p = unit(v); }
static void s_page(void *p, int v) { (void)p; if (v >= 0 && v < NPAGE) { page = v; refresh(); } }
static void s_bool(void *p, int v) { *(int *)p = v > 0; }
static XPLMDataRef dr[64]; static int ndr;
static void own(const char *n, XPLMGetDatai_f g, XPLMSetDatai_f s, XPLMGetDataf_f gf, XPLMSetDataf_f sf, void *p) {
    dr[ndr++] = XPLMRegisterDataAccessor(n, gf ? xplmType_Float : xplmType_Int, s || sf, g, s, gf, sf, 0, 0, 0, 0, 0, 0, 0, 0, p, p);
}
static void tick_next(void) { if (!nl) return; List *l = &L[cur]; for (int i = 0; i < l->n; i++) if (!done(&l->it[i])) { l->it[i].tick = 1; refresh(); return; } if (cur < nl-1) cur++; refresh(); }
static int onhold(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; (void)r; if (p == xplm_CommandBegin) { taps++; held = !held; if (held) away = 0; } return 1; }
static int onaway(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; (void)r; if (p == xplm_CommandBegin) { away = !away; held = 0; } return 1; }
static int onnext(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; (void)r; if (p == xplm_CommandBegin) tick_next(); return 1; }
static int onhula(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; (void)r; if (p == xplm_CommandBegin) { leanv += lean > 0 ? -7 : 7; hipsv += 14; } return 1; }
static int onheadset(XPLMCommandRef c, XPLMCommandPhase p, void *r) { (void)c; (void)r; if (p == xplm_CommandBegin) headset = !headset; return 1; }
#define NK 5
static struct { const char *n, *d; XPLMCommandCallback_f f; XPLMCommandRef r; } K[NK] = {{"denzy/tablet/hold", "Tablet: hold it up / put it back", onhold, 0}, {"denzy/tablet/remove", "Tablet: take it out / put it in", onaway, 0}, {"denzy/tablet/check_next", "Tablet: tick the next checklist item", onnext, 0}, {"denzy/cabin/hula", "Tap the dancer", onhula, 0}, {"denzy/cabin/wear_headset", "Headset on / back on its hook", onheadset, 0}};
static void onmenu(void *m, void *i) { (void)m; XPLMCommandOnce(K[(intptr_t)i].r); }

PLUGIN_API int XPluginStart(char *name, char *sig, char *desc) {
    strcpy(name, "DenzyTablet"); strcpy(sig, "denzy.plane2.tablet"); strcpy(desc, "Tablet with checklists for Denzy Plane 2");
    XPLMEnableFeature("XPLM_USE_NATIVE_PATHS", 1); fonts();
    /* reloading the plane can start this again with the old memory: begin from nothing */
    win = NULL; caught = ndr = tex = held = away = sent = cur = page = 0; pos = msgt = 0; avclick = NULL; menu = NULL; seen = 0; point = -1; memset(hand, 0, sizeof hand); memset(shown, 0, sizeof shown); for (int i = 0; i < NREF; i++) R[i].r = NULL;
    for (int i = 0; i < 5; i++) TOY[i].r = NULL;
    taps = stab = headset = 0; for (int i = 0; i < NZ; i++) Z[i].r = NULL;
    for (int i = 0; i < NL; i++) LR[i].r = NULL;
    for (int i = 0; i < NCB; i++) CB[i].r = NULL;
    memset(turn, 0, sizeof turn); turn_r = spin = pull = 0; grab = -1; had = out_walking = 0;
    fog = frost = bugs = dust = smoke = warm = glare = 0; planned = 0; wasburn = 1; settle = 0; fresh_ = 1; memset(seen_, 0, sizeof seen_); for (int i = 0; i < NFX; i++) fx[i] = 1;
    kept[0] = 0; shade = 0; shadepos = lean = leanv = hips = hipsv = dance = gwas = 0;
    char p[1024]; XPLMGetPluginInfo(XPLMGetMyID(), NULL, p, NULL, NULL);          /* <plane>/plugins/DenzyTablet/64/lin.xpl, with \ on Windows */
    for (char *q = p; *q; q++) if (*q == '\\') *q = '/';
    for (int i = 0; i < 4; i++) { char *q = strrchr(p, '/'); if (q) *q = 0; if (i == 1) snprintf(prefs, sizeof prefs, "%s/tablet_prefs.txt", p); }
    FILE *f = fopen(prefs, "r"); float v; char w[32]; if (f) { while (fscanf(f, "%31s %f", w, &v) == 2) { if (!strcmp(w, "brightness")) s_bright(0, v); if (!strcmp(w, "headset")) headset = v > 0; if (!strcmp(w, "bugs")) bugs = unit(v); if (!strcmp(w, "dust")) dust = unit(v); if (!strncmp(w, "fx", 2) && w[2] >= '0' && w[2] < '0'+NFX) fx[w[2]-'0'] = v > 0; } fclose(f); }
    strncat(p, "/checklists.txt", sizeof p-strlen(p)-1); load_lists(p);
    static char nm[2*NOUT][64];
    for (int i = 0; i < NOUT; i++) {
        snprintf(nm[i], 64, "denzy/ground/%s", OREF[i]); own(nm[i], g_out, s_out, 0, 0, (void *)(intptr_t)i);
        snprintf(nm[NOUT+i], 64, "denzy/ground/by_hand/%s", OREF[i]); own(nm[NOUT+i], g_int, s_hand, 0, 0, &hand[i]);
    }
    static int one = 1;
    own("denzy/tablet/working", g_int, 0, 0, 0, &one); own("denzy/ground/walking", g_int, 0, 0, 0, &walk); own("denzy/tablet/away", g_int, s_bool, 0, 0, &away); own("denzy/tablet/page", g_int, s_page, 0, 0, &page);
    own("denzy/tablet/held", 0, 0, g_flt, 0, &pos); own("denzy/tablet/brightness", 0, 0, g_light, s_bright, 0);
    own("denzy/tablet/taps", g_int, 0, 0, 0, &taps); own("denzy/cabin/headset", g_int, s_bool, 0, 0, &headset); own("denzy/cabin/shade", g_int, s_bool, 0, 0, &shade); own("denzy/cabin/shade_pos", 0, 0, g_flt, 0, &shadepos); own("denzy/cabin/hula_lean", 0, 0, g_flt, 0, &lean); own("denzy/cabin/hula_hips", 0, 0, g_flt, 0, &hips);
    own("denzy/looks/fog", g_int, 0, 0, 0, &fogn); own("denzy/looks/frost", g_int, 0, 0, 0, &frostn); own("denzy/looks/bugs", g_int, 0, 0, 0, &bugsn); own("denzy/looks/dust", g_int, 0, 0, 0, &dustn); own("denzy/looks/smoke", 0, 0, puff, 0, 0);
    static float *const G[6] = {&glare, &sunx, &suny, &sunz, &sunh, &sunp}; static const char *GN[6] = {"denzy/looks/glare", "denzy/looks/glare_x", "denzy/looks/glare_y", "denzy/looks/glare_z", "denzy/looks/glare_heading", "denzy/looks/glare_pitch"}; for (int i = 0; i < 6; i++) own(GN[i], 0, 0, g_flt, 0, G[i]);
    own("denzy/looks/fog_amount", 0, 0, g_flt, s_unit, &fog); own("denzy/looks/frost_amount", 0, 0, g_flt, s_unit, &frost); own("denzy/looks/bugs_amount", 0, 0, g_flt, s_unit, &bugs); own("denzy/looks/dust_amount", 0, 0, g_flt, s_unit, &dust); own("denzy/looks/smoke_amount", 0, 0, g_flt, s_unit, &smoke);
    static char wn[NWALK][32]; for (int i = 0; i < NWALK; i++) { snprintf(wn[i], 32, "denzy/walkaround/%s", WREF[i]); own(wn[i], g_walk, 0, 0, 0, (void *)(intptr_t)i); }
    static float *const T[5] = {&turn[H_AILERON], &turn_r, &turn[H_ELEVATOR], &turn[H_RUDDER], &turn[H_PROP]}; static const char *TN[5] = {"aileron_left", "aileron_right", "elevator", "rudder", "prop"}; static char tn[5][48];
    for (int i = 0; i < 5; i++) { snprintf(tn[i], 48, "denzy/walkaround/turn/%s", TN[i]); own(tn[i], 0, 0, g_flt, 0, T[i]); }
    int it = XPLMAppendMenuItem(XPLMFindAircraftMenu() ? XPLMFindAircraftMenu() : XPLMFindPluginsMenu(), "Tablet", NULL, 0);
    menu = XPLMCreateMenu("Tablet", XPLMFindAircraftMenu() ? XPLMFindAircraftMenu() : XPLMFindPluginsMenu(), it, onmenu, NULL);
    for (long i = 0; i < NK; i++) { K[i].r = XPLMCreateCommand(K[i].n, K[i].d); XPLMRegisterCommandHandler(K[i].r, K[i].f, 1, NULL); if (i < 3) XPLMAppendMenuItem(menu, K[i].d+8, (void *)(intptr_t)i, 0); }
    return 1;
}
PLUGIN_API int XPluginEnable(void) { refresh(); XPLMRegisterDrawCallback(onpanel, xplm_Phase_Gauges, 0, NULL); XPLMRegisterFlightLoopCallback(loop, 1, NULL); return 1; }
PLUGIN_API void XPluginDisable(void) {
    aviclick(0); if (avitab()) SET(AVEN, 0);
    char b[200]; snprintf(b, sizeof b, "brightness %.2f\nheadset %d\nfx0 %d\nfx1 %d\nfx2 %d\nfx3 %d\nbugs %.3f\ndust %.3f\n", bright, headset, fx[0], fx[1], fx[2], fx[3], bugs, dust);
    if (strcmp(b, kept)) { FILE *f = fopen(prefs, "w"); if (f) { fputs(b, f); fclose(f); strcpy(kept, b); } }
    if (win) { XPLMDestroyWindow(win); win = NULL; }
    XPLMUnregisterDrawCallback(onpanel, xplm_Phase_Gauges, 0, NULL); XPLMUnregisterFlightLoopCallback(loop, NULL);
}
PLUGIN_API void XPluginStop(void) {
    for (int i = 0; i < NK; i++) XPLMUnregisterCommandHandler(K[i].r, K[i].f, 1, NULL);
    for (int i = 0; i < ndr; i++) XPLMUnregisterDataAccessor(dr[i]);
    ndr = 0;
    if (menu) XPLMDestroyMenu(menu);
}
PLUGIN_API void XPluginReceiveMessage(XPLMPluginID f, int m, void *p) { (void)p; if (f == XPLM_PLUGIN_XPLANE && m == XPLM_MSG_AIRPORT_LOADED) { fresh_ = 1; settle = 0; warm = smoke = 0; wasburn = 1; planned = 0; memset(seen_, 0, sizeof seen_); } }
