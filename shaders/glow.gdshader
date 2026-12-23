shader_type spatial;
// Rune light. "power" is set per instance: 0 = dormant carving, 1 = lit.
instance uniform float power = 1.0;
instance uniform vec4 tint : source_color = vec4(0.16, 1.0, 0.50, 1.0);
uniform float energy = 3.2;

void fragment() {
	float pulse = 0.85 + 0.15 * sin(TIME * 2.2 + NODE_POSITION_WORLD.x + NODE_POSITION_WORLD.z);
	ALBEDO = mix(vec3(0.10, 0.12, 0.13), tint.rgb * 0.5, power);
	ROUGHNESS = 0.55;
	EMISSION = tint.rgb * energy * power * pulse;
}
