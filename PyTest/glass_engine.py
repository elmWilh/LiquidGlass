import pygame
from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader
import numpy as np
import cv2
import ctypes

class GlassPanel:
    """Объект UI-панели с параметрами и логикой коллизии"""
    def __init__(self, x=0.5, y=0.5, w=0.4, h=0.3, radius=0.1):
        self.x, self.y = x, y
        self.w, self.h = w, h
        self.radius = radius
        # Стилизация
        self.blur_mix = 0.6
        self.chroma = 0.2
        self.darkness = 0.1
        self.distortion = 3.0
        self.border_color = (1.0, 1.0, 1.0, 0.4) # RGBA светлой рамки

    def is_inside(self, mx, my, sw, sh):
        """Проверка: попал ли курсор в границы панели (включая скругление)"""
        # Переводим экранные пиксели в координаты 0.0 - 1.0
        px, py = mx / sw, my / sh
        # Математика SDF для прямоугольника (упрощенно для CPU)
        dx = abs(px - self.x) - self.w / 2 + self.radius * (self.w)
        dy = abs(py - self.y) - self.h / 2 + self.radius * (self.h)
        # Если мы внутри прямоугольника (с учетом небольшого заступа)
        return dx < self.radius and dy < self.radius

class GlassRenderer:
    def __init__(self, width, height, bg_path):
        self.width, self.height = width, height
        self.tex_sharp, self.tex_blurred = self._prepare_textures(bg_path)
        self.shader = self._init_shader()
        self.vbo = self._init_geometry()

    def _prepare_textures(self, path):
        img = cv2.imread(path)
        if img is None: raise FileNotFoundError("Положи background.jpg в папку!")
        img = cv2.resize(img, (self.width, self.height))
        
        # Генерируем текстуру блюра (Downscale 1/4 -> Blur -> Upscale)
        small = cv2.resize(img, (self.width // 4, self.height // 4))
        blurred = cv2.GaussianBlur(small, (0, 0), 15)
        blurred = cv2.resize(blurred, (self.width, self.height))

        def load_gl_tex(data):
            data = cv2.cvtColor(data, cv2.COLOR_BGR2RGB)
            data = np.flipud(data)
            tid = glGenTextures(1)
            glBindTexture(GL_TEXTURE_2D, tid)
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, self.width, self.height, 0, GL_RGB, GL_UNSIGNED_BYTE, data)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            return tid

        return load_gl_tex(img), load_gl_tex(blurred)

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
        uniform float radius, b_mix, chroma, dark, dist;
        uniform vec4 b_color;

        float sdRoundedRect(vec2 p, vec2 b, float r) {
            vec2 q = abs(p - res * center) - b + r;
            return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
        }

        void main() {
            vec2 pixel_pos = uv * res;
            vec2 half_size = (res * size) / 2.0;
            float sdf = sdRoundedRect(pixel_pos, half_size, radius * min(res.x, res.y));
            
            float mask = 1.0 - smoothstep(-1.0, 1.5, sdf);
            
            if (mask < 0.01) {
                color = texture(tex_sharp, uv);
            } else {
                // Преломление
                vec2 norm = normalize(pixel_pos - res * center);
                float edge_dist = smoothstep(0.0, 0.15, abs(sdf)/res.x);
                vec2 r_uv = uv + (norm * (1.0 - edge_dist) * dist / res.x);
                
                vec3 s_col = texture(tex_sharp, r_uv).rgb;
                vec3 b_col = texture(tex_blurred, r_uv).rgb;
                vec3 final = mix(s_col, b_col, b_mix);
                
                // Эффект призмы (Chroma)
                if(chroma > 0.0) {
                    float s = chroma * 0.01;
                    final.r = texture(tex_sharp, r_uv + vec2(s, 0.0)).r;
                    final.b = texture(tex_sharp, r_uv - vec2(s, 0.0)).b;
                }
                
                // Тонкая рамка по краю (Stroke)
                float border = smoothstep(2.0, 0.0, abs(sdf)); 
                final = mix(final * (1.0 - dark), b_color.rgb, border * b_color.a);
                
                color = mix(texture(tex_sharp, uv), vec4(final, 1.0), mask);
            }
        }
        """
        return compileProgram(compileShader(v_src, GL_VERTEX_SHADER), compileShader(f_src, GL_FRAGMENT_SHADER))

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
            glUniform1f(glGetUniformLocation(self.shader, "dist"), p.distortion)
            glUniform4f(glGetUniformLocation(self.shader, "b_color"), *p.border_color)

            glActiveTexture(GL_TEXTURE0)
            glBindTexture(GL_TEXTURE_2D, self.tex_sharp)
            glActiveTexture(GL_TEXTURE1)
            glBindTexture(GL_TEXTURE_2D, self.tex_blurred)
            
            glUniform1i(glGetUniformLocation(self.shader, "tex_sharp"), 0)
            glUniform1i(glGetUniformLocation(self.shader, "tex_blurred"), 1)

            glEnableVertexAttribArray(0)
            glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(0))
            glEnableVertexAttribArray(1)
            glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(8))
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)