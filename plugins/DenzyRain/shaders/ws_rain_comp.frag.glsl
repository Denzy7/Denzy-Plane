#version 120
#ifdef GL_ARB_shading_language_420pack
#extension GL_ARB_shading_language_420pack : require
#endif
#extension GL_EXT_gpu_shader4 : require

uniform sampler2D screenshot_tex;
uniform vec4 vp;
uniform vec2 wiper_pivot[2];
uniform float wiper_radius_outer[2];
uniform float wiper_radius_inner[2];
uniform float wiper_pos[2];
uniform sampler2D depth_tex;
uniform sampler2D norm_tex;
uniform int num_wipers;

varying vec2 tex_coord;
varying vec3 tex_norm;

vec4 get_pixel(inout vec2 pos)
{
    vec2 sz = vec2(textureSize2D(screenshot_tex, 0));
    pos /= sz;
    pos = clamp(pos, vec2(0.0), (vp.zw / sz) - vec2(0.001000000047497451305389404296875));
    return texture2D(screenshot_tex, pos);
}

float dir2hdg(vec2 v)
{
    if (v.y >= 0.0)
    {
        return asin(v.x / length(v));
    }
    else
    {
        if (v.x >= 0.0)
        {
            return 3.1415927410125732421875 - asin(v.x / length(v));
        }
        else
        {
            return (-3.1415927410125732421875) - asin(v.x / length(v));
        }
    }
}

bool check_wiper(int i)
{
    vec2 wiper2pos = tex_coord - wiper_pivot[i];
    float dist = length(wiper2pos);
    bool _126 = abs(dist - wiper_radius_outer[i]) < 0.00200000009499490261077880859375;
    bool _138;
    if (!_126)
    {
        _138 = abs(dist - wiper_radius_inner[i]) < 0.00200000009499490261077880859375;
    }
    else
    {
        _138 = _126;
    }
    if (_138)
    {
        return true;
    }
    vec2 param = wiper2pos;
    float hdg = dir2hdg(param);
    bool _151 = dist <= wiper_radius_outer[i];
    bool _159;
    if (_151)
    {
        _159 = dist >= wiper_radius_inner[i];
    }
    else
    {
        _159 = _151;
    }
    bool _171;
    if (_159)
    {
        _171 = abs(hdg - wiper_pos[i]) <= 0.01745329238474369049072265625;
    }
    else
    {
        _171 = _159;
    }
    if (_171)
    {
        return true;
    }
    return false;
}

void main()
{
    vec2 screenshot_sz = vec2(textureSize2D(screenshot_tex, 0));
    vec2 displace_lim = screenshot_sz.yx / vec2(10.0);
    float darkening_fact = max(displace_lim.x, displace_lim.y);
    float depth = texture2D(depth_tex, tex_coord).x;
    vec2 norm_v = (texture2D(norm_tex, tex_coord).xy * 2.0) - vec2(1.0);
    vec2 displace = norm_v * displace_lim;
    vec2 param = gl_FragCoord.xy + displace;
    vec4 _225 = get_pixel(param);
    vec4 bg_pixel = _225;
    float displace_fract = length(displace) / darkening_fact;
    bg_pixel *= (1.0 - ((displace_fract / 2.0) * (displace_fract / 2.0)));
    gl_FragData[0] = vec4(bg_pixel.xyz, 1.0);
    if (num_wipers > 0)
    {
        for (int i = 0; i < num_wipers; i++)
        {
            int param_1 = i;
            if (check_wiper(param_1))
            {
                gl_FragData[0] += vec4(0.60000002384185791015625, 0.0, 0.0, 0.0);
                break;
            }
        }
    }
}

