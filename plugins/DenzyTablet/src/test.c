/* Tries the tablet without X-Plane: taps buttons, checks what they did, writes the pages as pictures.
   Run it with: ctest --test-dir build */
#include "denzytablet.c"
#if IBM
#define realpath(a, b) _fullpath(b, a, 4096)
#endif
static struct { char n[96]; float v; int rw; XPLMGetDatai_f gi; XPLMSetDatai_f si; void *p; } D[400]; static int nd, avihere; static char cmds[4096]; static float now = 10;
#if IBM
#define E __declspec(dllexport)
#else
#define E __attribute__((visibility("default")))
#endif
#define P(r) ((int)(intptr_t)(r)-1)
E XPLMDataRef XPLMFindDataRef(const char *n) { for (int i = 0; i < nd; i++) if (!strcmp(D[i].n, n)) return (void *)(intptr_t)(i+1); if (!strncmp(n, "denzy", 5) || (!avihere && !strncmp(n, "avitab", 6))) return 0; snprintf(D[nd].n, 96, "%s", n); D[nd].rw = 1; return (void *)(intptr_t)(++nd); }
E XPLMDataTypeID XPLMGetDataRefTypes(XPLMDataRef r) { return D[P(r)].gi ? xplmType_Int : xplmType_Float; }
E int XPLMCanWriteDataRef(XPLMDataRef r) { return D[P(r)].rw; }
E float XPLMGetDataf(XPLMDataRef r) { return D[P(r)].v; }
E double XPLMGetDatad(XPLMDataRef r) { return D[P(r)].v; }
E int XPLMGetDatai(XPLMDataRef r) { return D[P(r)].gi ? D[P(r)].gi(D[P(r)].p) : D[P(r)].v; }
E void XPLMSetDataf(XPLMDataRef r, float v) { D[P(r)].v = v; }
E void XPLMSetDatai(XPLMDataRef r, int v) { if (D[P(r)].si) D[P(r)].si(D[P(r)].p, v); else D[P(r)].v = v; }
static float VM[16], PM[16];
E int XPLMGetDatavf(XPLMDataRef r, float *f, int o, int m) { (void)o; if (m == 16) { memcpy(f, strstr(D[P(r)].n, "world") ? VM : PM, 64); return 16; } *f = D[P(r)].v; return 1; }
E int XPLMGetDatavi(XPLMDataRef r, int *f, int o, int m) { (void)o; (void)m; *f = D[P(r)].v; return 1; }
E void XPLMSetDatavf(XPLMDataRef r, float *f, int o, int m) { (void)o; (void)m; D[P(r)].v = *f; }
E void XPLMSetDatavi(XPLMDataRef r, int *f, int o, int m) { (void)o; (void)m; D[P(r)].v = *f; }
E XPLMDataRef XPLMRegisterDataAccessor(const char *n, XPLMDataTypeID t, int w, XPLMGetDatai_f gi, XPLMSetDatai_f si, XPLMGetDataf_f a, XPLMSetDataf_f b, XPLMGetDatad_f c, XPLMSetDatad_f d, XPLMGetDatavi_f e, XPLMSetDatavi_f f, XPLMGetDatavf_f g, XPLMSetDatavf_f h, XPLMGetDatab_f i, XPLMSetDatab_f j, void *p, void *q) {
    (void)t; (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; (void)h; (void)i; (void)j; (void)q; snprintf(D[nd].n, 96, "%s", n); D[nd].rw = w; D[nd].gi = gi; D[nd].si = si; D[nd].p = p; return (void *)(intptr_t)(++nd); }
E void XPLMUnregisterDataAccessor(XPLMDataRef r) { (void)r; }
E XPLMCommandRef XPLMFindCommand(const char *n) { return strdup(n); }
E XPLMCommandRef XPLMCreateCommand(const char *n, const char *d) { (void)d; return strdup(n); }
static void log_(const char *a, XPLMCommandRef c) { strcat(cmds, a); strcat(cmds, c); strcat(cmds, " "); }
E void XPLMCommandOnce(XPLMCommandRef c) { log_("", c); }
E void XPLMCommandBegin(XPLMCommandRef c) { log_("+", c); }
E void XPLMCommandEnd(XPLMCommandRef c) { log_("-", c); }
E void XPLMRegisterCommandHandler(XPLMCommandRef c, XPLMCommandCallback_f f, int b, void *r) { (void)c; (void)f; (void)b; (void)r; }
E void XPLMUnregisterCommandHandler(XPLMCommandRef c, XPLMCommandCallback_f f, int b, void *r) { (void)c; (void)f; (void)b; (void)r; }
E void XPLMDebugString(const char *s) { fputs(s, stderr); }
E float XPLMGetElapsedTime(void) { return now; }
E XPLMPluginID XPLMGetMyID(void) { return 1; }
E XPLMPluginID XPLMFindPluginBySignature(const char *s) { (void)s; return avihere ? 5 : XPLM_NO_PLUGIN_ID; }
E void XPLMGetPluginInfo(XPLMPluginID i, char *n, char *p, char *s, char *d) { (void)i; (void)n; (void)s; (void)d; char b[4096]; if (p && realpath("../64", b)) snprintf(p, 1024, "%s/lin.xpl", b); }        /* realpath wants room for 4096 */
E void XPLMEnableFeature(const char *f, int e) { (void)f; (void)e; }
E XPLMMenuID XPLMFindPluginsMenu(void) { return NULL; }
E XPLMMenuID XPLMFindAircraftMenu(void) { return NULL; }
E XPLMMenuID XPLMCreateMenu(const char *n, XPLMMenuID p, int i, XPLMMenuHandler_f h, void *r) { (void)n; (void)p; (void)i; (void)h; (void)r; return NULL; }
E void XPLMDestroyMenu(XPLMMenuID m) { (void)m; }
E int XPLMAppendMenuItem(XPLMMenuID m, const char *n, void *r, int x) { (void)m; (void)n; (void)r; (void)x; return 0; }
E int XPLMRegisterDrawCallback(XPLMDrawCallback_f f, XPLMDrawingPhase p, int b, void *r) { (void)f; (void)p; (void)b; (void)r; return 1; }
E int XPLMUnregisterDrawCallback(XPLMDrawCallback_f f, XPLMDrawingPhase p, int b, void *r) { (void)f; (void)p; (void)b; (void)r; return 1; }
E void XPLMRegisterFlightLoopCallback(XPLMFlightLoop_f f, float t, void *p) { (void)f; (void)t; (void)p; }
E void XPLMUnregisterFlightLoopCallback(XPLMFlightLoop_f f, void *p) { (void)f; (void)p; }
E void XPLMSetGraphicsState(int a, int b, int c, int d, int e, int f, int g) { (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; (void)g; }
E void XPLMBindTexture2d(int a, int b) { (void)a; (void)b; }
E void XPLMGenerateTextureNumbers(int *a, int n) { (void)n; *a = 1; }

E void XPLMGetScreenBoundsGlobal(int *l, int *t, int *r, int *b) { *l = *b = 0; *r = 1920; *t = 1080; }
E XPLMWindowID XPLMCreateWindowEx(XPLMCreateWindow_t *p) { (void)p; return (void *)1; }
E void XPLMDestroyWindow(XPLMWindowID w) { (void)w; }
E void XPLMSetWindowGeometry(XPLMWindowID w, int l, int t, int r, int b) { (void)w; (void)l; (void)t; (void)r; (void)b; }
static int MX, MY;
E void XPLMGetMouseLocationGlobal(int *x, int *y) { *x = MX; *y = MY; }
E float XPLMMeasureString(XPLMFontID f, const char *s, int n) { (void)f; (void)s; return 6*n; }
E void XPLMDrawTranslucentDarkBox(int l, int t, int r, int b) { (void)l; (void)t; (void)r; (void)b; }
E void XPLMDrawString(float *c, int x, int y, char *s, int *w, XPLMFontID f) { (void)c; (void)x; (void)y; (void)w; (void)f; strcat(cmds, s); }
static int bad; static const char *dir;
static void ok(int c, const char *w) { printf("%s %s\n", c ? "ok  " : "FAIL", w); bad += !c; }
static void pic(const char *n) { char b[300]; snprintf(b, 300, "%s/%s.ppm", dir, n); refresh(); FILE *f = fopen(b, "wb"); fprintf(f, "P6 %d %d 255\n", W, H); for (int i = 0; i < W*H; i++) fwrite(px[0][0]+4*i, 1, 3, f); fclose(f); }
static void tap(int x, int y) { SET(CX, x); SET(CY, H-y); cmds[0] = 0; w_click(win, 0, 0, xplm_MouseDown, 0); w_click(win, 0, 0, xplm_MouseUp, 0); }
static void run_loop(int n) { while (n--) { now += .05f; loop(.05f, 0, 0, 0); } }
int main(int c, char **v) {
    dir = c > 1 ? v[1] : "/tmp"; char a[256], b[256], d[256]; XPluginStart(a, b, d); XPluginEnable();
    snprintf(prefs, sizeof prefs, "%s/tablet_prefs.txt", dir); remove(prefs); bright = kept = .8f;        /* not the ones you fly with */
    SET(GROUND, 1); SET(BRAKE, 1); SET(TIME, 34200); SET(MASS, 300); SET(FUELKG, 30); SET(HDG, 61); SET(OAT, 21); SET(FUELSEL, 4);
    ok(nl == 12, "12 checklists"); int items = 0, live = 0; for (int i = 0; i < nl; i++) for (int k = 0; k < L[i].n; k++) { items++; live += L[i].it[k].dref[0] != 0; } printf("     %d items, %d tick themselves\n", items, live);
    ok(isout(CHOCKS) && !isout(PILOT), "parked: chocks out, nobody in the seat"); pic("1check");
    tap(333, 520); ok(page == OUTSIDE, "bottom button opens Outside"); pic("2outside");
    tap(500, 80); ok(!isout(CHOCKS) && isout(TIES), "chocks away, the rest stays"); tap(700, 390); ok(!isout(TIES) && !isout(PLUGS) && isout(PILOT), "Ready to go");
    page = CHECK; ok(left(&L[0]) == 2, "outside list ticked itself, 2 left by hand"); tap(500, 46+5*39+10); ok(left(&L[0]) == 1, "tick by hand"); tap(700, 455); ok(cur == 1, "Next list"); pic("3check2");
    tap(200, 520); ok(page == PLANE, "Plane page"); tap(100, 80); ok(V(BATT) == 1, "battery on"); tap(100, 80); ok(V(BATT) == 0, "battery off"); tap(100, 80);
    SET(GEAR, 1); tap(100, 330); ok(!cmds[0], "gear refuses on the ground"); pic("4plane"); SET(GROUND, 0); SET(IAS, 95); tap(100, 330); ok(strstr(cmds, "gear_up") != 0, "gear up in the air");
    SET(IAS, 130); tap(530, 330); ok(!cmds[0], "flaps refuse at 130 kias"); tap(500, 240); ok(!cmds[0], "canopy refuses in the air"); tap(700, 330); ok(strstr(cmds, "none") == 0 && cmds[0], "fuel tank button never cuts the fuel");
    tap(14+81+10, 440); ok(fabsf(V(DIM0)-.5f) < .05f, "panel dimmer"); SET(GROUND, 1);
    SET(NAV, 1); SET(LAND, 1); SET(TAXI, 1); SET(CANOPY, 1); put(CHOCKS, 1); put(PCOVER, 1); put(PLUGS, 1); put(TIES, 1); put(TOWBAR, 1); page = OUTSIDE; pic("5outside2"); ok(isout(CHOCKS), "chocks out by hand with the battery on");
    SET(BURN, 1); run_loop(2); ok(!isout(CHOCKS) && !isout(PCOVER) && isout(PILOT), "engine on: everything away"); tap(500, 80); ok(!isout(CHOCKS), "and stays away");
    SET(IAS, 112); SET(ALTFT, 8540); SET(VVI, -320); SET(GS, 66); SET(TAS, 67); SET(FF, .0038f); SET(THR, .65f); SET(RPM, 2650); SET(WDIR, 40); SET(WSPD, 9); page = DATA; pic("6data");
    page = AVITAB; pic("7avi0"); avihere = 1; run_loop(3); ok(V(AVEN) == 1, "AviTab switched on"); tap(300, 200); ok(!strcmp(cmds, "+AviTab/click_left -AviTab/click_left "), "click passed on to AviTab");
    SET(CX, 300); SET(CY, 300); w_wheel(win, 0, 0, 0, 1, 0); ok(strstr(cmds, "wheel_up") != 0, "wheel passed on"); tap(50, 520); run_loop(2); ok(page == CHECK && V(AVEN) == 0, "back to checklists, AviTab off");
    SET(CX, -1); SET(CY, -1); ok(!w_click(win, 0, 0, xplm_MouseDown, 0) && !w_click(win, 0, 0, xplm_MouseUp, 0) && !w_wheel(win, 0, 0, 0, 1, 0), "clicks next to the tablet go through"); SET(CX, 300); SET(CY, 300);
    cur = 10; pic("8emerg"); SET(EXTERNAL, 0); onhold(0, xplm_CommandBegin, 0); run_loop(20); ok(pos == 1, "held up"); SET(EXTERNAL, 1); run_loop(1); ok(pos == 0, "back on its arm in outside views");
    /* outside: camera 10 m left of the plane looking right, plane heading 0 at 0,0,0 */
    SET(EXTERNAL, 1); SET(BURN, 0); SET(GS, 0); SET(GROUND, 1); SET(BATT, 0); SET(BRAKE, 1); SET(CGY, -.4f); SET(CGZ, 4.42f); SET(PSI, 0); SET(THE, 0); SET(PHI, 0); for (int i = 0; i < NOUT; i++) hand[i] = 0;
    memset(VM, 0, 64); VM[2] = -1; VM[5] = 1; VM[8] = 1; VM[14] = -10; VM[15] = 1; memset(PM, 0, 64); PM[0] = 1; PM[5] = 1920.f/1080; PM[10] = -1; PM[11] = -1; PM[14] = -1;
    float dp = 10-2.55f*.3048f; MX = 960+(int)((5.5f-4.42f)*.3048f/dp*960); MY = 540+(int)((-1.66f+.4f)*.3048f/dp*960);
    cmds[0] = 0; w_draw(win, 0); ok(strstr(cmds, "Chocks: click to remove") != 0, "mouse on the chocks from outside"); ok(w_click(win, MX, MY, xplm_MouseDown, 0) && w_click(win, MX, MY, xplm_MouseUp, 0) && !isout(CHOCKS) && isout(TIES), "click takes them away");
    ok(!w_click(win, MX, MY, xplm_MouseDown, 0) && !w_click(win, 100, 1000, xplm_MouseDown, 0), "other clicks go through"); put(CHOCKS, 1); SET(EXTERNAL, 0); SET(HX, 0); SET(HZ, .24f); w_draw(win, 0); ok(spot(MX, MY) < 0, "not from the seat"); SET(HX, -2); w_draw(win, 0); run_loop(1); ok(walk && spot(MX, MY) == CHOCKS, "on foot with WalkAround"); SET(HX, 0); SET(EXTERNAL, 1);
    SET(BURN, 1); w_draw(win, 0); ok(spot(MX, MY) < 0, "nothing to click with the engine on"); SET(EXTERNAL, 0);
    shade = 1; SET(BURN, 0); run_loop(20); ok(shadepos == 1, "sun visor comes down"); shade = 0; run_loop(20); ok(shadepos == 0, "and goes up");
    for (int i = 0; i < 5; i++) get(&TOY[i]);
    float lo = 0, hi = 0, big = 0; set(&TOY[0], 9); for (int i = 0; i < 100; i++) { run_loop(1); lo = fminf(lo, lean); big = fmaxf(big, fabsf(hips)); } ok(lo < -.6f && lean < -.5f, "dancer leans out of a right turn"); set(&TOY[0], 0); for (int i = 0; i < 20; i++) { run_loop(1); hi = fmaxf(hi, lean); } ok(hi > .2f, "swings on after it");
    run_loop(300); ok(fabsf(lean) < .02f && fabsf(hips) < .02f, "and comes to rest"); onhula(0, xplm_CommandBegin, 0); run_loop(3); ok(fabsf(lean) > .1f, "a tap sets her off"); SET(BURN, 1); run_loop(200); lo = hi = 0; for (int i = 0; i < 40; i++) { run_loop(1); lo = fminf(lo, hips); hi = fmaxf(hi, hips); } ok(hi > .15f && lo < -.15f && hi < .6f, "dances with the engine");
    tap(730, 520); ok(page == SETTINGS && stab == S_VISUAL, "Settings page"); pic("9settings0"); ok(!Z[Z_RAIN].r, "no rain plugin: nothing to switch"); tap(500, 80);
    for (int i = 0; i < NZ; i++) { Z[i].r = XPLMRegisterDataAccessor(Z[i].n, xplmType_Float, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0); set(&Z[i], 1); }
    tap(500, 80); ok(get(&Z[Z_RAIN]) == 0, "rain drops off"); tap(500, 80); ok(get(&Z[Z_RAIN]) == 1, "and on"); pic("9settings1"); set(&Z[Z_RAINOK], 0); tap(500, 80); ok(get(&Z[Z_RAIN]) == 1, "not with Vulkan");
    tap(100, 130); ok(stab == S_SOUND, "Sound tab"); tap(SX+190+145, 73); ok(fabsf(get(&Z[Z_ALL])-1) < .01f, "middle of the bar is 100%"); tap(SX+190+290+10, 52+70); ok(get(&Z[Z_ENGINE]) == 2, "end is 200%"); tap(SX+190-10, 5*52+70); tap(SX+190+145, 382); ok(fabsf(get(&Z[Z_HEADSET])-.5f) < .01f, "headset cuts half"); ok(get(&Z[Z_CLICKS]) == 0, "start is off"); pic("9settings2"); tap(SX+40, 440); ok(get(&Z[Z_ENGINE]) == 1 && get(&Z[Z_CLICKS]) == 1, "all to 100%");
    headset = 0; tap(100, 190); ok(stab == S_CABIN, "Cabin tab"); tap(SX+190+145, 73); ok(fabsf(V(DIM0)-.5f) < .01f, "panel light"); tap(500, 260); ok(shade == 1, "sun visor"); tap(500, 330); ok(headset == 1, "headset on"); onheadset(0, xplm_CommandBegin, 0); ok(!headset, "and off with the command"); tap(500, 330); pic("9settings3"); tap(500, 260);
    tap(100, 240); ok(stab == S_TABLET, "Tablet tab"); tap(SX+190+203, 73); ok(fabsf(bright-.7f) < .01f, "tablet brightness"); pic("9settings4"); tap(SX+50, 140); ok(away && !held, "taken out"); away = 0;
    XPluginDisable(); { FILE *f = fopen(prefs, "r"); float v = 0; int hs = 0; ok(f && fscanf(f, "brightness %f headset %d", &v, &hs) == 2 && fabsf(v-.7f) < .01f && hs == 1, "brightness and headset remembered"); if (f) fclose(f); } XPluginEnable(); page = DATA; cur = 5; for (int i = 0; i < 4; i++) { XPluginDisable(); XPluginStop(); XPluginStart(a, b, d); XPluginEnable(); } ok(ndr == 24 && page == CHECK && !cur && nl == 12, "plane reloaded 4 times: starts clean");
    printf("%d failed\n", bad); return bad;
}
