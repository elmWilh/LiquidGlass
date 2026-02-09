const canvas = document.getElementById('glcanvas');
canvas.width = window.innerWidth;
canvas.height = window.innerHeight;
const gl = canvas.getContext('webgl');

if (!gl) alert('WebGL not supported');

function createShader(gl, type, source){
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS))
        console.error(gl.getShaderInfoLog(shader));
    return shader;
}

function createProgram(gl, vsSource, fsSource){
    const program = gl.createProgram();
    const vs = createShader(gl, gl.VERTEX_SHADER, vsSource);
    const fs = createShader(gl, gl.FRAGMENT_SHADER, fsSource);
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS))
        console.error(gl.getProgramInfoLog(program));
    return program;
}

// Vertex shader
const vsSource = `
attribute vec2 aPos;
attribute vec2 aUV;
varying vec2 vUV;
void main() {
  gl_Position = vec4(aPos, 0.0, 1.0);
  vUV = aUV;
}`;

// Fragment shader
const fsSource = `
precision mediump float;
varying vec2 vUV;
uniform sampler2D bgTex;
uniform vec2 resolution;
uniform vec2 center;
uniform float radius;
uniform float strength;

void main(){
    vec2 pos = vUV * resolution;
    vec2 c = center * resolution;
    float dist = length(pos - c);

    if(dist < radius){
        vec2 normal = normalize(pos - c);
        float factor = smoothstep(radius, radius*0.9, dist);
        vec2 refractUV = vUV + normal * factor * strength / resolution;

        vec3 col = texture2D(bgTex, refractUV).rgb;
        gl_FragColor = vec4(col,1.0);
    } else {
        gl_FragColor = texture2D(bgTex, vUV);
    }
}`;

const program = createProgram(gl, vsSource, fsSource);
gl.useProgram(program);

// Fullscreen quad
const vertices = new Float32Array([
  -1,-1, 0,0,
  1,-1, 1,0,
  -1,1, 0,1,
  1,1, 1,1
]);

const buffer = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);

const aPos = gl.getAttribLocation(program, 'aPos');
gl.enableVertexAttribArray(aPos);
gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 16, 0);

const aUV = gl.getAttribLocation(program, 'aUV');
gl.enableVertexAttribArray(aUV);
gl.vertexAttribPointer(aUV, 2, gl.FLOAT, false, 16, 8);

// Load background texture
const bgTex = gl.createTexture();
const img = new Image();
img.src = 'background.jpg'; // Положи своё фото в проект
img.onload = () => {
    gl.bindTexture(gl.TEXTURE_2D, bgTex);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.bindTexture(gl.TEXTURE_2D, null);
    render();
};

const uRes = gl.getUniformLocation(program, 'resolution');
const uCenter = gl.getUniformLocation(program, 'center');
const uRadius = gl.getUniformLocation(program, 'radius');
const uStrength = gl.getUniformLocation(program, 'strength');
const uBgTex = gl.getUniformLocation(program, 'bgTex');

let center = [0.5,0.5];
let radius = 150;
let strength = 100;

canvas.addEventListener('mousemove', e => {
    center = [e.clientX / canvas.width, 1.0 - e.clientY / canvas.height];
    render();
});

function render(){
    gl.viewport(0,0,canvas.width, canvas.height);
    gl.clearColor(0,0,0,1);
    gl.clear(gl.COLOR_BUFFER_BIT);

    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, bgTex);
    gl.uniform1i(uBgTex, 0);

    gl.uniform2f(uRes, canvas.width, canvas.height);
    gl.uniform2fv(uCenter, center);
    gl.uniform1f(uRadius, radius);
    gl.uniform1f(uStrength, strength);

    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
}
