shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
instance uniform vec4 tint : source_color = vec4(0.16, 1.0, 0.50, 1.0);

void fragment() {
	vec2 p = (UV - vec2(0.5, 0.47)) * vec2(1.0, 1.0);
	float r = length(p) * 2.4;
	float a = atan(p.y, p.x);
	float tw = a / TAU + 0.55 * log(r + 0.12) - TIME * 0.055;
	// Two samples a half-turn out of phase hide the angular seam.
	float s1 = texture(noise_tex, vec2(tw * 2.0, r * 0.35 + TIME * 0.09)).r;
	float s2 = texture(noise_tex, p * 0.9 + vec2(TIME * 0.03, -TIME * 0.05) + s1 * 0.12).g;
	float arms = 0.5 + 0.5 * sin((a * 3.0 + 7.0 * log(r + 0.12) - TIME * 1.7) + s2 * 3.0);
	float glow = pow(arms, 2.2) * (0.35 + 0.8 * s1) + 0.25 * s2;
	float core = exp(-r * 2.6);
	float rim = smoothstep(0.62, 1.05, r);
	vec3 deep = tint.rgb * tint.rgb * 0.045;
	vec3 c = deep + tint.rgb * glow * mix(0.75, 1.6, rim) + mix(tint.rgb, vec3(1.0), 0.6) * core * 1.5;
	ALBEDO = c;
}
