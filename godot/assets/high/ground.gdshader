shader_type spatial;

// R: local value, GB: signed slopes in world XZ, packed around 0.5.
uniform sampler2D gravel : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D moss : repeat_enable, filter_linear_mipmap_anisotropic;
varying vec3 ground;

void vertex() {
    ground = VERTEX;
}

void fragment() {
    vec2 p = ground.xz;
    vec3 stone = texture(gravel, p / 3.2).rgb;
    vec3 turf = texture(moss, p / 2.7).rgb;
    float patches = texture(moss, p / 16.0).r - 0.5;
    // UV.x is signed distance to the winding centreline in metres.
    float distance_x = abs(UV.x + patches * 0.21);
    float edge = distance_x + patches * 1.45 + (turf.r - 0.5) * 0.62;
    float road = 1.0 - smoothstep(1.24, 2.05, edge);
    float rut = 1.0 - smoothstep(0.02, 0.24, abs(distance_x - 0.74));
    vec3 layer = mix(turf, stone, road);
    vec3 soil = mix(vec3(0.37, 0.28, 0.21), vec3(0.57, 0.45, 0.32), stone.r);
    vec3 grass = mix(vec3(0.19, 0.27, 0.205), vec3(0.38, 0.39, 0.215), clamp(0.42 + patches * 2.0, 0.0, 1.0));
    vec3 base = mix(grass, soil * (1.0 - 0.24 * rut), road);
    float frost = smoothstep(2.0, 4.1, ground.y + 2.0 * patches + turf.r);
    ALBEDO = mix(base, vec3(0.68, 0.74, 0.77), frost) * (0.56 + 0.83 * layer.r + patches * 0.33);
    vec2 slope = (layer.gb - 0.5) * 0.86;
    NORMAL = normalize(NORMAL + VIEW_MATRIX[0].xyz * slope.x + VIEW_MATRIX[2].xyz * slope.y);
    ROUGHNESS = 0.94 - 0.32 * rut;
    SPECULAR = 0.22;
}
