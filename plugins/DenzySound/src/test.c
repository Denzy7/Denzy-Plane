/* Stands in for X-Plane: loads lin.xpl, feeds it a situation, and lets OpenAL record the result.
   test lin.xpl seconds camx camy camz(m from the Plane Maker reference point; the plane's position is its CG, as in X-Plane) heading(camera) name=value ...   (names are the ends of dataref paths)
   name=value@s changes it to value after s seconds, and command@s sends a command */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "XPLMCamera.h"
#include "XPLMDataAccess.h"
#include "XPLMPlugin.h"
#include "XPLMProcessing.h"
#include "XPLMUtilities.h"
#define E __attribute__((visibility("default")))
static struct { char n[128]; float v; } r[128]; static int nr; static XPLMFlightLoop_f cb; static char *xpl; static XPLMCameraPosition_t cam;
static char **av; static int ac;
E XPLMDataRef XPLMFindDataRef(const char *n) { snprintf(r[nr].n, 128, "%s", n); r[nr].v = strstr(n, "/sound/") || strstr(n, "is_external") ? 1 : strstr(n, "cgY_orig") ? -.4 : strstr(n, "cgZ_orig") ? 4.42 : 0;
    for (int i = 7; i < ac; i++) { char *q = strchr(av[i], '='); if (!q || strchr(q, '@')) continue; size_t l = q-av[i], m = strlen(n); if (m >= l && !strncmp(n+m-l, av[i], l)) r[nr].v = atof(q+1); } return &r[nr++]; }
E XPLMDataTypeID XPLMGetDataRefTypes(XPLMDataRef d) { (void)d; return xplmType_Float; }
E float XPLMGetDataf(XPLMDataRef d) { return ((typeof(&r[0]))d)->v; }
E double XPLMGetDatad(XPLMDataRef d) { return XPLMGetDataf(d); }
E int XPLMGetDatai(XPLMDataRef d) { return XPLMGetDataf(d); }
E int XPLMGetDatavf(XPLMDataRef d, float *f, int o, int m) { (void)o; (void)m; *f = XPLMGetDataf(d); return 1; }
E int XPLMGetDatavi(XPLMDataRef d, int *f, int o, int m) { (void)o; (void)m; *f = XPLMGetDataf(d); return 1; }
static struct { char n[80]; XPLMCommandCallback_f f; void *p; } q[300]; static int nq;
E XPLMCommandRef XPLMFindCommand(const char *n) { snprintf(q[nq].n, 80, "%s", n); return &q[nq++]; }
E void XPLMRegisterCommandHandler(XPLMCommandRef c, XPLMCommandCallback_f f, int b, void *p) { (void)b; ((typeof(&q[0]))c)->f = f; ((typeof(&q[0]))c)->p = p; }
E void XPLMUnregisterCommandHandler(XPLMCommandRef c, XPLMCommandCallback_f f, int b, void *p) { (void)f; (void)b; (void)p; ((typeof(&q[0]))c)->f = NULL; }
static void later(float t0, float t1) {
    for (int i = 7; i < ac; i++) {
        char *w = strchr(av[i], '@'), *e = strchr(av[i], '='); if (!w || atof(w+1) < t0 || atof(w+1) >= t1) continue;
        size_t l = (e ? e : w)-av[i], m;
        for (int k = 0; e && k < nr; k++) if ((m = strlen(r[k].n)) >= l && !strncmp(r[k].n+m-l, av[i], l)) r[k].v = atof(e+1);
        for (int k = 0; !e && k < nq; k++) if ((m = strlen(q[k].n)) >= l && !strncmp(q[k].n+m-l, av[i], l) && q[k].f) q[k].f(&q[k], xplm_CommandBegin, q[k].p);
    }
}
/* the plugin's own datarefs: only set with set/name=value@s, e.g. set/clicks=0@5 */
static struct { char n[64]; XPLMSetDataf_f f; void *p; } own[16]; static int no;
E XPLMDataRef XPLMRegisterDataAccessor(const char *n, XPLMDataTypeID t, int w, XPLMGetDatai_f gi, XPLMSetDatai_f si, XPLMGetDataf_f a, XPLMSetDataf_f b, XPLMGetDatad_f c, XPLMSetDatad_f d, XPLMGetDatavi_f e, XPLMSetDatavi_f f, XPLMGetDatavf_f g, XPLMSetDatavf_f h, XPLMGetDatab_f i, XPLMSetDatab_f j, void *p, void *q_) {
    (void)t; (void)w; (void)gi; (void)si; (void)a; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; (void)j; (void)p; snprintf(own[no].n, 64, "%s", n); own[no].f = b; own[no].p = q_; return &own[no++]; }
E void XPLMUnregisterDataAccessor(XPLMDataRef r) { (void)r; }
static void later2(float t0, float t1) { for (int i = 7; i < ac; i++) { char *w = strchr(av[i], '@'), *e = strchr(av[i], '='); if (strncmp(av[i], "set/", 4) || !w || !e || atof(w+1) < t0 || atof(w+1) >= t1) continue; for (int k = 0; k < no; k++) if (!strncmp(own[k].n+12, av[i]+4, e-av[i]-4)) own[k].f(own[k].p, atof(e+1)); } }
E void XPLMDebugString(const char *s) { fputs(s, stderr); }
E void XPLMReadCameraPosition(XPLMCameraPosition_t *c) { *c = cam; }
E void XPLMEnableFeature(const char *f, int e) { (void)f; (void)e; }
E XPLMPluginID XPLMGetMyID(void) { return 1; }
E void XPLMGetPluginInfo(XPLMPluginID i, char *n, char *p, char *s, char *d) { (void)i; (void)n; (void)s; (void)d; if (p) realpath(xpl, p); }
E void XPLMRegisterFlightLoopCallback(XPLMFlightLoop_f f, float t, void *p) { (void)t; (void)p; cb = f; }
E void XPLMUnregisterFlightLoopCallback(XPLMFlightLoop_f f, void *p) { (void)f; (void)p; cb = NULL; }
int main(int c, char **v) {
    ac = c; av = v; xpl = v[1]; cam.x = atof(v[3]); cam.y = atof(v[4])+.4*.3048; cam.z = atof(v[5])-4.42*.3048; cam.heading = atof(v[6]); cam.zoom = 1;
    void *h = dlopen(xpl, RTLD_NOW); if (!h) { puts(dlerror()); return 1; }
    char b[3][256]; int (*st)(char *, char *, char *) = dlsym(h, "XPluginStart"), (*en)(void) = dlsym(h, "XPluginEnable"); void (*di)(void) = dlsym(h, "XPluginDisable"), (*sp)(void) = dlsym(h, "XPluginStop");
    if (!st(b[0], b[1], b[2]) || !en()) return 2;
    if (getenv("RELOAD")) { di(); en(); }
    for (int i = 0, n = atof(v[2])*50; i < n; i++) { later(i*.02f, i*.02f+.02f); later2(i*.02f, i*.02f+.02f); cb(.02f, .02f, i, NULL); usleep(20000); if (i == n/2 && getenv("STALL")) sleep(atoi(getenv("STALL"))); }      /* STALL=2: no calls for 2 s, as in X-Plane's flight configuration screen */
    di(); sp(); return 0;
}
