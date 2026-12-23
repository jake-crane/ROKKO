shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, shadows_disabled, depth_draw_never;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(0.16, 1.0, 0.50, 1.0);
instance uniform float strength = 1.0;
instance uniform float band = 0.0; // 0 = tall beam, 1 = flat shock ring

void fragment() {
	float n = texture(noise_tex, vec2(UV.x * 2.0, UV.y * 0.6 + TIME * 0.35)).g;
	float edge = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 1.6);
	float tall = pow(UV.y, 1.4) * edge;
	float ring = pow(UV.y, 2.0);
	ALBEDO = tint.rgb * (0.5 + n * 1.2) * mix(tall, ring, band) * strength;
}
