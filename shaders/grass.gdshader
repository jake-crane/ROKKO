shader_type spatial;
render_mode cull_disabled, depth_prepass_alpha;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 root_color : source_color = vec4(0.05, 0.06, 0.05, 1.0);
uniform vec4 tip_color : source_color = vec4(0.30, 0.34, 0.24, 1.0);
global uniform vec3 player_position;
varying float hue;

void vertex() {
	vec3 w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float t = 1.0 - UV.y;
	vec2 gust = textureLod(noise_tex, w.xz * 0.025 + TIME * vec2(0.045, 0.02), 0.0).rg - 0.5;
	vec2 bend = gust * 0.62 + vec2(sin(TIME * 2.3 + w.x * 2.1), cos(TIME * 1.9 + w.z * 1.7)) * 0.035;
	vec3 away = w - player_position;
	float near = clamp(1.0 - length(away) / 1.15, 0.0, 1.0);
	bend += normalize(away.xz + vec2(0.001)) * near * 0.9;
	w.xz += bend * t * t * 0.55;
	w.y -= (length(bend) * 0.16 + near * 0.28) * t * t;
	VERTEX = (inverse(MODEL_MATRIX) * vec4(w, 1.0)).xyz;
	NORMAL = normalize(inverse(mat3(MODEL_MATRIX)) * vec3(bend.x * 0.4, 1.0, bend.y * 0.4));
	hue = textureLod(noise_tex, w.xz * 0.05, 0.0).g;
}

void fragment() {
	float t = 1.0 - UV.y;
	vec3 tip = mix(tip_color.rgb, vec3(0.36, 0.31, 0.20), hue * 0.6);
	ALBEDO = mix(root_color.rgb, tip, t * t);
	ROUGHNESS = 0.85;
	SPECULAR = 0.15;
	BACKLIGHT = tip * 0.35 * t;
	AO = 0.35 + 0.65 * t;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
