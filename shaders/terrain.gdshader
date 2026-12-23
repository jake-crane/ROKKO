shader_type spatial;
// COLOR.r = paving amount, COLOR.g = baked darkening. Slopes turn to rock automatically.
uniform sampler2D ground_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ground_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ground_o : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D cobble_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D cobble_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D cobble_o : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_o : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
varying vec3 wp;
varying vec3 wn;

void vertex() { wp = VERTEX; wn = NORMAL; }

void fragment() {
	vec3 n = normalize(wn);
	vec3 macro = texture(noise_tex, wp.xz * 0.013).rgb;
	float mid = texture(noise_tex, wp.xz * 0.09).g;
	vec2 g = wp.xz * 0.27, c = wp.xz * 0.24;
	vec4 oc = texture(cobble_o, c);
	vec3 go = texture(ground_o, g).rgb;
	// Paving sinks into the soil unevenly instead of fading out.
	float pave = smoothstep(0.42, 0.58, COLOR.r + (mid - 0.5) * 0.55 + (oc.r - 0.6) * 0.35);
	vec3 alb = mix(texture(ground_a, g).rgb * mix(1.35, 2.0, macro.r), texture(cobble_a, c).rgb * mix(0.75, 1.1, macro.g), pave);
	vec3 orm = mix(go, oc.rgb, pave);
	vec2 tn = mix(texture(ground_n, g).xy, texture(cobble_n, c).xy, pave) * 2.0 - 1.0;
	vec3 bump = vec3(tn.x, 0.0, -tn.y);
	float puddle = smoothstep(0.66, 0.80, macro.g * 0.65 + mid * 0.45) * smoothstep(0.96, 0.995, n.y) * mix(0.5, 1.0, pave);
	float slope = smoothstep(0.80, 0.66, n.y + (mid - 0.5) * 0.18);
	if (slope > 0.001) {
		vec3 b = pow(abs(n), vec3(5.0)); b /= b.x + b.y + b.z;
		float t = 0.16;
		vec2 ux = vec2(wp.z, -wp.y) * t, uy = wp.xz * t, uz = vec2(wp.x, -wp.y) * t;
		vec3 ra = texture(rock_a, ux).rgb * b.x + texture(rock_a, uy).rgb * b.y + texture(rock_a, uz).rgb * b.z;
		vec3 ro = texture(rock_o, ux).rgb * b.x + texture(rock_o, uy).rgb * b.y + texture(rock_o, uz).rgb * b.z;
		vec2 tx = texture(rock_n, ux).xy * 2.0 - 1.0, ty = texture(rock_n, uy).xy * 2.0 - 1.0, tz = texture(rock_n, uz).xy * 2.0 - 1.0;
		vec3 rb = vec3(0.0, tx.y, tx.x) * b.x + vec3(ty.x, 0.0, -ty.y) * b.y + vec3(tz.x, tz.y, 0.0) * b.z;
		alb = mix(alb, ra * mix(0.6, 1.0, macro.r), slope); orm = mix(orm, ro, slope); bump = mix(bump, rb * 1.3, slope);
	}
	puddle *= 1.0 - slope;
	vec3 nn = normalize(n + bump * (1.0 - puddle * 0.93));
	ALBEDO = alb * mix(1.0, 0.38, puddle);
	ROUGHNESS = clamp(mix(orm.g, 0.06, puddle), 0.05, 1.0);
	SPECULAR = mix(0.4, 0.6, puddle);
	AO = orm.r * COLOR.g;
	AO_LIGHT_AFFECT = 0.3;
	NORMAL = normalize((VIEW_MATRIX * vec4(nn, 0.0)).xyz);
}
