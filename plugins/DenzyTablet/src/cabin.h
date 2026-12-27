/* The pilot's head stays under the canopy when you move the view, and a new flight on the ground starts with the canopy open */
enum { CB_VIEW, CB_VR, CB_SWITCH, CB_RATIO, NCB };
static Ref CB[NCB] = {{"sim/graphics/view/view_type", 0, 0}, {"sim/graphics/VR/enabled", 0, 0}, {"sim/cockpit2/switches/canopy_open", 0, 0}, {"sim/flightmodel/controls/canopy_ratio", 0, 0}};
static const float CZ_[7] = {2.8f, 3.1f, 3.4f, 4.2f, 5, 5.8f, 6.2f}, CW_[7] = {.72f, .84f, .90f, .90f, .90f, .90f, .90f}, CT_[7] = {.99f, 1.19f, 1.38f, 1.79f, 1.96f, 1.91f, 1.79f};      /* feet: half width and height of the glass, 3 cm inside it (canopy() in blender/build.py) */
static float along(const float *t, float z) { int i = 0; while (i < 5 && z > CZ_[i+1]) i++; float u = (z-CZ_[i])/(CZ_[i+1]-CZ_[i]); return t[i]+(t[i+1]-t[i])*u; }
static void indoors(float *p) {                                    /* the nearest place for the head, feet from the reference point */
    p[2] = p[2] < 2.9f ? 2.9f : p[2] > 6.1f ? 6.1f : p[2]; float w = along(CW_, p[2]), top = along(CT_, p[2]), lo = p[2] > 3.6f ? -.5f : p[2] < 3.3f ? .92f : .92f-(p[2]-3.3f)/.3f*1.42f;      /* not down through the glareshield */
    if (p[1] < lo) p[1] = lo;
    if (p[1] <= .63f) { p[0] = lim(p[0], w); return; }
    float k = powf(powf(fabsf(p[0])/w, 2.33f)+powf((p[1]-.63f)/(top-.63f), 2.33f), 1/2.33f); if (k > 1) { p[0] /= k; p[1] = .63f+(p[1]-.63f)/k; }
}
static int out_walking, had; static float was[3];
static float apart(const float *a, const float *b) { return sqrtf((a[0]-b[0])*(a[0]-b[0])+(a[1]-b[1])*(a[1]-b[1])+(a[2]-b[2])*(a[2]-b[2])); }
static void head(void) {
    if (lroundf(get(&CB[CB_VIEW])) != 1026 || get(&CB[CB_VR]) > 0) { had = 0; return; }
    float p[3] = {V(HX)/.3048f, LV(L_HY)/.3048f+V(CGY), V(HZ)/.3048f+V(CGZ)}, q[3] = {p[0], p[1], p[2]}; indoors(q); float far_ = apart(p, q);
    if (far_ < .01f) out_walking = 0;
    else if (had ? apart(p, was) > 3 : far_ > 3) out_walking = 1;   /* the keys move it bit by bit. WalkAround puts it outside in one step: let it go */
    if (!out_walking && far_ >= .01f) { SET(HX, q[0]*.3048f); set(&LR[L_HY], (q[1]-V(CGY))*.3048f); SET(HZ, (q[2]-V(CGZ))*.3048f); memcpy(p, q, sizeof p); }
    memcpy(was, p, sizeof was); had = 1;
}
static void welcome(void) { if (V(GROUND) > 0 && V(GS) < 2) { set(&CB[CB_SWITCH], 1); set(&CB[CB_RATIO], 1); } }
