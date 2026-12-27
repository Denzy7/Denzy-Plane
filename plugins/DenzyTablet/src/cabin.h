/* A new flight on the ground starts with the canopy open */
enum { CB_SWITCH, CB_RATIO, NCB };
static Ref CB[NCB] = {{"sim/cockpit2/switches/canopy_open", 0, 0}, {"sim/flightmodel/controls/canopy_ratio", 0, 0}};
static void welcome(void) { if (V(GROUND) > 0 && V(GS) < 2) { set(&CB[CB_SWITCH], 1); set(&CB[CB_RATIO], 1); } }
