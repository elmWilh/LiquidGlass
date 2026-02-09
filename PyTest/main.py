import pygame
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import cv2
import ctypes

class GlassPanel:
    """Объект панели с физическими свойствами стекла"""
    def __init__(self, x=0.5, y=0.5, w=0.4, h=0.3, radius=0.1):
        self.x, self.y = x, y
        self.w, self.h = w, h
        self.radius = radius
        # Apple Style Settings
        self.blur_mix = 0.8       # Насколько сильно размыто
        self.chroma = 0.3         # Радуга по краям
        self.darkness = 0.05      # Затемнение (в iOS оно минимально)
        self.magnification = 1.8  # Эффект выпуклой линзы (зум фона)
        self.rim_light = 0.4      # Яркость тонкого канта

    def is_inside(self, mx, my, sw, sh):
        px, py = mx / sw, my / sh
        dx = abs(px - self.x) - self.w / 2 + self.radius * self.w
        dy = abs(py - self.y) - self.h / 2 + self.radius * self.h
        return dx < self.radius and dy < self.radius

class GlassRenderer:
    def __init__(self, width, height, bg_path):
        self.width, self.height = width, height
        self.tex_sharp, self.tex_blurred = self._prepare_textures(bg_path)
        self.shader = self._init_shader()
        self.vbo = self._init_geometry()

    def _prepare_textures(self, path):
        img = cv2.imread(path)
        if img is None: raise FileNotFoundError("Нужен background.jpg!")
        img = cv2.resize(img, (self.width, self.height))
        
        # Оптимизированный блюр через downscale
        small = cv2.resize(img, (self.width // 4, self.height // 4))
        blurred = cv2.GaussianBlur(small, (0, 0), 12)
        blurred = cv2.resize(blurred, (self.width, self.height))

        def to_gl(data):
            data = cv2.cvtColor(data, cv2.COLOR_BGR2RGB)
            data = np.flipud(data)
            tid = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tid)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, self.width, self.height, 0, GL_RGB, GL_UNSIGNED_BYTE, data)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            return tid

        return to_gl(img), to_gl(blurred)

    def _init_shader(self):
        v_src = """
        #version 330 core
        layout(location = 0) in vec2 pos;
        layout(location = 1) in vec2 t_coord;
        out vec2 uv;
        void main() {
            gl_Position = vec4(pos, 0.0, 1.0);
            uv = vec2(t_coord.x, 1.0 - t_coord.y);
        }
        """
        f_src = """
        #version 330 core
        in vec2 uv;
        out vec4 color;
        uniform sampler2D tex_sharp, tex_blurred;
        uniform vec2 res, center, size;
        uniform float radius, b_mix, chroma, dark, mag, rim;

        float noise(vec2 p) {
            return fract(sin(dot(p, vec2(12.9, 78.2))) * 43758.5);
        }

        float sdRoundedRect(vec2 p, vec2 b, float r) {
            vec2 q = abs(p - res * center) - b + r;
            return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
        }

        void main() {
            vec2 p_pos = uv * res;
            vec2 h_size = (res * size) / 2.0;
            float sdf = sdRoundedRect(p_pos, h_size, radius * min(res.x, res.y));
            
            // 1. Мягкая тень (Drop Shadow)
            float shadow = clamp(1.0 - smoothstep(-30.0, 60.0, sdf), 0.0, 1.0);
            vec3 scene = texture(tex_sharp, uv).rgb * (1.0 - shadow * 0.35);

            float mask = 1.0 - smoothstep(-1.0, 1.5, sdf);
            
            if (mask < 0.01) {
                color = vec4(scene, 1.0);
            } else {
                // 2. Эффект выпуклой линзы (Magnification)
                vec2 to_c = uv - center;
                vec2 lens_uv = uv - to_c * (mag * 0.1 * mask);

                // Смешивание текстур
                vec3 s_col = texture(tex_sharp, lens_uv).rgb;
                vec3 b_col = texture(tex_blurred, lens_uv).rgb;
                vec3 glass = mix(s_col, b_col, b_mix);

                // 3. Хроматика
                if(chroma > 0.0) {
                    float s = chroma * 0.008 * mask;
                    glass.r = texture(tex_sharp, lens_uv + vec2(s, 0.0)).r;
                    glass.b = texture(tex_sharp, lens_uv - vec2(s, 0.0)).b;
                }

                // 4. Глянец и Текстура
                glass += (noise(uv * 500.0) - 0.5) * 0.015; // Мелкое зерно
                glass += vec3(0.08) * (1.0 - length(to_c) * 2.0); // Центровое осветление

                // 5. Финальная отделка
                glass *= (1.0 - dark);
                float border = smoothstep(1.8, 0.0, abs(sdf));
                glass = mix(glass, vec3(1.0), border * rim); // Rim light

                color = mix(vec4(scene, 1.0), vec4(glass, 1.0), mask);
            }
        }
        """
        return compileProgram(compileShader(v_src, GL_VERTEX_SHADER), 
                              compileShader(f_src, GL_FRAGMENT_SHADER))

    def _init_geometry(self):
        quad = np.array([-1,-1,0,0, -1,1,0,1, 1,-1,1,0, 1,1,1,1], dtype=np.float32)
        vbo = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, vbo)
        glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
        return vbo

    def render(self, panels):
        glClear(GL_COLOR_BUFFER_BIT)
        glUseProgram(self.shader)
        glUniform2f(glGetUniformLocation(self.shader, "res"), self.width, self.height)

        for p in panels:
            glUniform2f(glGetUniformLocation(self.shader, "center"), p.x, p.y)
            glUniform2f(glGetUniformLocation(self.shader, "size"), p.w, p.h)
            glUniform1f(glGetUniformLocation(self.shader, "radius"), p.radius)
            glUniform1f(glGetUniformLocation(self.shader, "b_mix"), p.blur_mix)
            glUniform1f(glGetUniformLocation(self.shader, "chroma"), p.chroma)
            glUniform1f(glGetUniformLocation(self.shader, "dark"), p.darkness)
            glUniform1f(glGetUniformLocation(self.shader, "mag"), p.magnification)
            glUniform1f(glGetUniformLocation(self.shader, "rim"), p.rim_light)

            glActiveTexture(GL_TEXTURE0)
            glBindTexture(GL_TEXTURE_2D, self.tex_sharp)
            glActiveTexture(GL_TEXTURE1)
            glBindTexture(GL_TEXTURE_2D, self.tex_blurred)
            glUniform1i(glGetUniformLocation(self.shader, "tex_sharp"), 0)
            glUniform1i(glGetUniformLocation(self.shader, "tex_blurred"), 1)

            glBindBuffer(GL_ARRAY_BUFFER, self.vbo)
            glEnableVertexAttribArray(0)
            glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(0))
            glEnableVertexAttribArray(1)
            glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(8))
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)