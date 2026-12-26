#version 120
#ifdef GL_ARB_shading_language_420pack
#extension GL_ARB_shading_language_420pack : require
#endif
#extension GL_EXT_gpu_shader4 : require

uniform vec2 screenshot_tex_sz;
uniform vec4 vp;
uniform sampler2D ws_tex;
uniform sampler2D depth_tex;
uniform sampler2D screenshot_tex;

varying vec2 tex_coord;
varying vec3 tex_norm;

vec4 get_pixel(inout vec2 pos)
{
    pos /= screenshot_tex_sz;
    pos = clamp(pos, vec2(0.0), (vp.zw / screenshot_tex_sz) - vec2(0.001000000047497451305389404296875));
    return texture2D(ws_tex, pos);
}

void main()
{
    vec4 depth_val = texture2D(depth_tex, tex_coord);
    float depth = depth_val.x;
    float depth_rat = depth / 1.0;
    vec2 param = (gl_FragCoord.xy - vp.xy) + (vec2(-2.0) * depth_rat);
    vec4 _74 = get_pixel(param);
    vec2 param_1 = (gl_FragCoord.xy - vp.xy) + (vec2(-1.0, -2.0) * depth_rat);
    vec4 _88 = get_pixel(param_1);
    vec2 param_2 = (gl_FragCoord.xy - vp.xy) + (vec2(0.0, -2.0) * depth_rat);
    vec4 _102 = get_pixel(param_2);
    vec2 param_3 = (gl_FragCoord.xy - vp.xy) + (vec2(1.0, -2.0) * depth_rat);
    vec4 _116 = get_pixel(param_3);
    vec2 param_4 = (gl_FragCoord.xy - vp.xy) + (vec2(2.0, -2.0) * depth_rat);
    vec4 _130 = get_pixel(param_4);
    vec2 param_5 = (gl_FragCoord.xy - vp.xy) + (vec2(-2.0, -1.0) * depth_rat);
    vec4 _143 = get_pixel(param_5);
    vec2 param_6 = (gl_FragCoord.xy - vp.xy) + (vec2(-1.0) * depth_rat);
    vec4 _156 = get_pixel(param_6);
    vec2 param_7 = (gl_FragCoord.xy - vp.xy) + (vec2(0.0, -1.0) * depth_rat);
    vec4 _169 = get_pixel(param_7);
    vec2 param_8 = (gl_FragCoord.xy - vp.xy) + (vec2(1.0, -1.0) * depth_rat);
    vec4 _183 = get_pixel(param_8);
    vec2 param_9 = (gl_FragCoord.xy - vp.xy) + (vec2(2.0, -1.0) * depth_rat);
    vec4 _196 = get_pixel(param_9);
    vec2 param_10 = (gl_FragCoord.xy - vp.xy) + (vec2(-2.0, 0.0) * depth_rat);
    vec4 _209 = get_pixel(param_10);
    vec2 param_11 = (gl_FragCoord.xy - vp.xy) + (vec2(-1.0, 0.0) * depth_rat);
    vec4 _222 = get_pixel(param_11);
    vec2 param_12 = (gl_FragCoord.xy - vp.xy) + (vec2(0.0) * depth_rat);
    vec4 _234 = get_pixel(param_12);
    vec2 param_13 = (gl_FragCoord.xy - vp.xy) + (vec2(1.0, 0.0) * depth_rat);
    vec4 _248 = get_pixel(param_13);
    vec2 param_14 = (gl_FragCoord.xy - vp.xy) + (vec2(2.0, 0.0) * depth_rat);
    vec4 _261 = get_pixel(param_14);
    vec2 param_15 = (gl_FragCoord.xy - vp.xy) + (vec2(-2.0, 1.0) * depth_rat);
    vec4 _274 = get_pixel(param_15);
    vec2 param_16 = (gl_FragCoord.xy - vp.xy) + (vec2(-1.0, 1.0) * depth_rat);
    vec4 _287 = get_pixel(param_16);
    vec2 param_17 = (gl_FragCoord.xy - vp.xy) + (vec2(0.0, 1.0) * depth_rat);
    vec4 _300 = get_pixel(param_17);
    vec2 param_18 = (gl_FragCoord.xy - vp.xy) + (vec2(1.0) * depth_rat);
    vec4 _313 = get_pixel(param_18);
    vec2 param_19 = (gl_FragCoord.xy - vp.xy) + (vec2(2.0, 1.0) * depth_rat);
    vec4 _326 = get_pixel(param_19);
    vec2 param_20 = (gl_FragCoord.xy - vp.xy) + (vec2(-2.0, 2.0) * depth_rat);
    vec4 _339 = get_pixel(param_20);
    vec2 param_21 = (gl_FragCoord.xy - vp.xy) + (vec2(-1.0, 2.0) * depth_rat);
    vec4 _352 = get_pixel(param_21);
    vec2 param_22 = (gl_FragCoord.xy - vp.xy) + (vec2(0.0, 2.0) * depth_rat);
    vec4 _365 = get_pixel(param_22);
    vec4 _367 = ((((((((((((((((((((((_74 * 0.00999999977648258209228515625) + (_88 * 0.0199999995529651641845703125)) + (_102 * 0.039999999105930328369140625)) + (_116 * 0.0199999995529651641845703125)) + (_130 * 0.00999999977648258209228515625)) + (_143 * 0.0199999995529651641845703125)) + (_156 * 0.039999999105930328369140625)) + (_169 * 0.07999999821186065673828125)) + (_183 * 0.039999999105930328369140625)) + (_196 * 0.0199999995529651641845703125)) + (_209 * 0.039999999105930328369140625)) + (_222 * 0.07999999821186065673828125)) + (_234 * 0.1599999964237213134765625)) + (_248 * 0.07999999821186065673828125)) + (_261 * 0.039999999105930328369140625)) + (_274 * 0.0199999995529651641845703125)) + (_287 * 0.039999999105930328369140625)) + (_300 * 0.07999999821186065673828125)) + (_313 * 0.039999999105930328369140625)) + (_326 * 0.0199999995529651641845703125)) + (_339 * 0.00999999977648258209228515625)) + (_352 * 0.0199999995529651641845703125)) + (_365 * 0.039999999105930328369140625);
    vec2 param_23 = (gl_FragCoord.xy - vp.xy) + (vec2(1.0, 2.0) * depth_rat);
    vec4 _378 = get_pixel(param_23);
    vec2 param_24 = (gl_FragCoord.xy - vp.xy) + (vec2(2.0) * depth_rat);
    vec4 _391 = get_pixel(param_24);
    gl_FragData[0] = (_367 + (_378 * 0.0199999995529651641845703125)) + (_391 * 0.00999999977648258209228515625);
}

