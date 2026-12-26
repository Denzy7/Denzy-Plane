/* Not from libacfutils, whose own glew.h wants a patched GLEW 1.13. One plain GLEW is enough here: all drawing is done on X-Plane's own thread */
#pragma once
#include <GL/glew.h>
#undef GLEW_ARB_gl_spirv
#define GLEW_ARB_gl_spirv 0         /* only the GLSL shaders are shipped */
#include "core.h"
#include "safe_alloc.h"
#include "tls.h"
