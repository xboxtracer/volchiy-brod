shader_type spatial;
render_mode cull_disabled, depth_draw_opaque;

uniform vec4 base_color : source_color = vec4(0.18, 0.34, 0.20, 1.0);
uniform vec4 tip_color : source_color = vec4(0.42, 0.58, 0.27, 1.0);
varying float blade_height;

void vertex() {
    blade_height = clamp(VERTEX.y / 0.42, 0.0, 1.0);
    vec3 instance_origin = MODEL_MATRIX[3].xyz;
    float phase = TIME * 1.65 + dot(instance_origin.xz, vec2(1.17, 0.83));
    VERTEX.x += blade_height * (sin(phase) * 0.016 + sin(phase * 2.31) * 0.008);
}

void fragment() {
    ALBEDO = mix(base_color.rgb, tip_color.rgb, blade_height);
    ROUGHNESS = 0.96;
    SPECULAR = 0.10;
}
