shader_type spatial;
// World-space triplanar stone with moss on upward faces and damp streaks near the ground.
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D orm_tex : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform float tile = 0.33;
uniform float normal_strength = 1.0;
uniform vec4 tint : source_color = vec4(1.0);
uniform float moss : hint_range(0.0, 1.0) = 0.5;
uniform vec4 moss_color : source_color = vec4(0.12, 0.17, 0.09, 1.0);
uniform float damp : hint_range(0.0, 1.0) = 0.35;
varying vec3 wp;
varying vec3 wn;

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wn = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 n = normalize(wn);
	vec3 b = pow(abs(n), vec3(7.0));
	b /= b.x + b.y + b.z;
	vec2 ux = vec2(wp.z, -wp.y) * tile, uy = wp.xz * tile, uz = vec2(wp.x, -wp.y) * tile;
	vec3 alb = texture(albedo_tex, ux).rgb * b.x + texture(albedo_tex, uy).rgb * b.y + texture(albedo_tex, uz).rgb * b.z;
	vec3 orm = texture(orm_tex, ux).rgb * b.x + texture(orm_tex, uy).rgb * b.y + texture(orm_tex, uz).rgb * b.z;
	vec2 tx = texture(normal_tex, ux).xy * 2.0 - 1.0;
	vec2 ty = texture(normal_tex, uy).xy * 2.0 - 1.0;
	vec2 tz = texture(normal_tex, uz).xy * 2.0 - 1.0;
	vec3 bump = vec3(0.0, tx.y, tx.x) * b.x + vec3(ty.x, 0.0, -ty.y) * b.y + vec3(tz.x, tz.y, 0.0) * b.z;
	vec3 nn = normalize(n + bump * normal_strength);
	vec3 macro = texture(noise_tex, wp.xz * 0.021 + wp.y * 0.017).rgb;
	float m = texture(noise_tex, wp.xz * 0.23 + wp.y * 0.11).g;
	float mossy = smoothstep(0.45, 0.85, nn.y * 0.75 + m * 0.55 - (1.0 - moss) * 0.6) * step(0.001, moss);
	alb *= tint.rgb * mix(0.72, 1.18, macro.r);
	alb = mix(alb, moss_color.rgb * (0.55 + 0.9 * orm.r * m), mossy);
	float wet = damp * smoothstep(0.35, 0.75, macro.g);
	ALBEDO = alb * mix(1.0, 0.72, wet);
	ROUGHNESS = clamp(mix(orm.g, 0.98, mossy) - wet * 0.38, 0.12, 1.0);
	AO = orm.r * COLOR.r;
	AO_LIGHT_AFFECT = 0.35;
	SPECULAR = 0.4;
	NORMAL = normalize((VIEW_MATRIX * vec4(nn, 0.0)).xyz);
}
