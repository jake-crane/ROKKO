shader_type sky;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 moon_dir = vec3(0.45, 0.42, -0.8);
uniform float moon_size = 0.075;
uniform vec4 zenith : source_color = vec4(0.007, 0.012, 0.034, 1.0);
uniform vec4 horizon : source_color = vec4(0.040, 0.075, 0.115, 1.0);
uniform vec4 moon_color : source_color = vec4(0.86, 0.93, 1.0, 1.0);

float hash(vec3 p) { p = fract(p * 0.3183 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }

void sky() {
	vec3 d = EYEDIR, m = normalize(moon_dir);
	float up = max(d.y, 0.0);
	vec3 col = mix(horizon.rgb, zenith.rgb, pow(up, 0.42));
	float md = distance(d, m);
	col += moon_color.rgb * (0.24 * exp(-md * 5.5) + 0.045 * exp(-md * 1.7));
	if (!AT_CUBEMAP_PASS) {
		vec3 q = d * 190.0; vec3 c = floor(q);
		float h = hash(c);
		float s = step(0.9965, h) * smoothstep(0.55, 0.0, length(fract(q) - 0.5));
		col += s * vec3(0.7, 0.8, 1.0) * (0.6 + 0.4 * sin(TIME * 2.0 + h * 900.0)) * smoothstep(0.05, 0.35, d.y);
	}
	float disc = smoothstep(moon_size, moon_size * 0.96, md);
	vec3 r = normalize(cross(m, vec3(0.0, 1.0, 0.0))); vec3 u = cross(r, m);
	vec2 muv = vec2(dot(d, r), dot(d, u)) / moon_size;
	float crater = texture(noise_tex, muv * 0.16 + 0.3).r * 0.7 + texture(noise_tex, muv * 0.4).g * 0.3;
	col = mix(col, moon_color.rgb * mix(0.55, 1.5, crater) * sqrt(max(1.0 - dot(muv, muv) * 0.55, 0.0)) * 2.2, disc);
	if (d.y > 0.0) {
		vec2 cuv = d.xz / (d.y + 0.16);
		float a = texture(noise_tex, cuv * 0.045 + TIME * vec2(0.0011, 0.0004)).r;
		float b = texture(noise_tex, cuv * 0.13 - TIME * vec2(0.0016, -0.0005)).g;
		float cl = smoothstep(0.42, 0.95, a * 0.72 + b * 0.36) * smoothstep(0.0, 0.16, d.y);
		float lit = 0.06 + 0.95 * exp(-md * 3.2);
		vec3 cc = mix(vec3(0.020, 0.030, 0.052), vec3(0.42, 0.52, 0.66) * (1.25 - cl * 0.8), lit);
		col = mix(col, cc, cl * 0.86);
	} else {
		col = mix(col, horizon.rgb * 0.3, clamp(-d.y * 3.0, 0.0, 1.0));
	}
	COLOR = col;
}
