/* Moving the ailerons, elevator, rudder and propeller by hand on a parked plane: hold the mouse on them from outside, or on foot with WalkAround, and drag.
   Only what you see moves (blender/build.py adds these angles to the 3D parts). X-Plane's own controls and the way it flies are never touched.
   One exception: with the ignition key on, a good swing turns the real propeller too, and X-Plane decides if the engine catches (mixture, fuel) */
enum { H_AILERON, H_ELEVATOR, H_RUDDER, H_PROP, NH };
static float turn[NH], turn_r; static int grab = -1; static float g_at, g_r, pull, spin;      /* spin: how fast the propeller turns, degrees a second; pull: how far the mouse is ahead of it */
/* degrees, down and right are plus; the right aileron goes the other way. What is held, where along it, how far from the hub */
static const float TOP_UP[NH] = {20, 25, 20}, TOP_DN[NH] = {15, 18, 20}, ARM[NH] = {.30f, .40f, .47f};      /* as far as the real ones go; feet from hinge to hand */
static int hand_of(int i) { return LOOK[i].k == W_PROP ? H_PROP : LOOK[i].d < 2 ? H_AILERON : LOOK[i].d == 2 ? H_ELEVATOR : H_RUDDER; }
static int moves(int i) { return LOOK[i].k == W_PROP || LOOK[i].k == W_CONTROLS; }
static void part(int i, float deg, float *p) {                     /* where the held point is, feet, if that part stood at deg */
    int h = hand_of(i); float a = deg*.0174533f, c = ARM[h];
    if (h == H_PROP) { p[0] = -g_r*sinf(a); p[1] = -.05f+g_r*cosf(a); p[2] = -.45f; return; }
    for (int k = 0; k < 3; k++) p[k] = LOOK[i].a[k]+(LOOK[i].b[k]-LOOK[i].a[k])*g_at;
    if (h == H_AILERON && LOOK[i].d == 1) a = -a;
    p[h == H_RUDDER ? 0 : 1] += h == H_RUDDER ? c*sinf(a) : -c*sinf(a); p[2] -= c*(1-cosf(a));
}
static float blade(void) { return V(PROPANG)+turn[H_PROP]; }
static void hold(int i, float at, float r, float a) { grab = i; g_at = at; g_r = r; pull = 0; if (hand_of(i) == H_PROP) g_at = a; }      /* the propeller: at which angle it was taken */
static void drag(int mx, int my) {                                 /* turn it until the held point is under the mouse */
    int h = hand_of(grab); float d = h == H_PROP ? g_at+pull : turn[h];
    for (int n = 0; n < 6; n++) {
        float p[3], x, y, x1, y1, w; part(grab, d, p); if (!screen(p, &x, &y, &w)) return;
        part(grab, d+1, p); if (!screen(p, &x1, &y1, &w)) return;
        x1 -= x; y1 -= y; d += lim(((mx-x)*x1+(my-y)*y1)/fmaxf(x1*x1+y1*y1, .25f), 20);
        if (h != H_PROP) d = d < -TOP_UP[h] ? -TOP_UP[h] : d > TOP_DN[h] ? TOP_DN[h] : d;
    }
    if (h == H_PROP) pull = lim(d-g_at, 90); else turn[h] = d;      /* it is heavy: hands() brings it there */
}
#define SWING 140                                                  /* degrees a second */
static void propeller(float dt) {
    if (!still()) { spin = pull = 0; return; }
    int held_ = grab >= 0 && hand_of(grab) == H_PROP; if (!held_) pull = 0;
    for (int i = 0; i < 4; i++) {
        float t = dt/4, s;
        if (held_) spin += (pull*150-spin*22)*t;                    /* follows the hand a little late */
        else { spin -= spin*.35f*t; s = 110*t; spin = fabsf(spin) <= s ? 0 : spin-(spin > 0 ? s : -s); }      /* let go: runs on until the engine's friction stops it */
        spin = lim(spin, 600); s = spin*t; turn[H_PROP] = fmodf(turn[H_PROP]+s+360, 360); if (held_) { g_at += s; pull -= s; }
    }
    if (spin < -SWING && V(IGNKEY) > 0) { SET(TACRAD, 14); spin = pull = 0; if (held_) grab = -1; }      /* 134 rpm, it catches from about 100. The angle goes down as it runs. Hands off! */
}
static void hands(float dt) {                                      /* let go: they fall back, the propeller runs on for a bit */
    if (grab >= 0 && !still()) grab = -1;
    propeller(dt);
    for (int h = 0; h < H_PROP; h++) if (grab < 0 || hand_of(grab) != h) turn[h] = fabsf(turn[h]) < .05f ? 0 : turn[h]*expf(-dt*5);
    turn_r = -turn[H_AILERON];
}
