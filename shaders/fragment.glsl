precision highp float;

varying vec2 uv;
uniform sampler2D uTexture;
uniform vec2 uResolution;
uniform vec2 uCenter;

const float strength = 185.0;
const float direction = -0.18;
const float edge_width = 0.175;
const float darkness = 0.2;
const float blur_strength = 1.0;
const float chroma_strength = 0.27;
const vec2 square_size = vec2(0.6, 0.6);
const float corner_radius = 0.5;

float rounded_rect_sdf(vec2 pos, vec2 half_size, float radius) {
    vec2 d = abs(pos - uResolution * uCenter) - half_size + vec2(radius);
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - radius;
}

const float weights[5] = float[](0.227027, 0.1945946, 0.1216216, 0.054054, 0.016216);
vec3 gaussian_blur(vec2 uv, float blur_size, vec2 dir) {
    vec3 col = texture2D(uTexture, uv).rgb * weights[0];
    for(int i=1; i<5; i++){
        vec2 offset = dir * blur_size * float(i);
        col += texture2D(uTexture, uv + offset).rgb * weights[i];
        col += texture2D(uTexture, uv - offset).rgb * weights[i];
    }
    return col;
}

void main() {
    vec2 pos = uv * uResolution;
    vec2 half_size = uResolution * square_size / 2.0;
    float sdf = rounded_rect_sdf(pos, half_size, corner_radius * min(half_size.x, half_size.y));
    float mask = 1.0 - smoothstep(-2.0, 1.0, sdf);

    vec3 baseColor = texture2D(uTexture, uv).rgb;

    if(mask > 0.01){
        float edge_dist = abs(sdf) / max(uResolution.x, uResolution.y);
        float refract_factor = 1.0 - smoothstep(0.0, edge_width, edge_dist);
        vec2 normal = normalize(pos - uResolution * uCenter);
        vec2 refract_uv = uv + normal * refract_factor * strength * direction / uResolution;

        // Chromatic
        float chroma_offset = chroma_strength * 5.0 / uResolution.x;
        vec3 chroma_color;
        chroma_color.r = texture2D(uTexture, refract_uv + vec2(chroma_offset,0.0)).r;
        chroma_color.g = texture2D(uTexture, refract_uv).g;
        chroma_color.b = texture2D(uTexture, refract_uv - vec2(chroma_offset,0.0)).b;

        // Blur
        float blur_size = blur_strength * 20.0 / uResolution.x;
        vec3 blurred_h = gaussian_blur(refract_uv, blur_size, vec2(1.0,0.0));
        vec3 blurred = gaussian_blur(refract_uv, blur_size, vec2(0.0,1.0));

        vec3 final_color = mix(chroma_color, blurred, blur_strength);
        final_color *= 1.0 - darkness;

        gl_FragColor = vec4(mix(baseColor, final_color, mask), 1.0);
    } else {
        gl_FragColor = vec4(baseColor,1.0);
    }
}
