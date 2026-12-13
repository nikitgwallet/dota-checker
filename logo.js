/* Dota Checker — живой логотип «жидкий металл» (WebGL2).
   Шейдер — liquid-logo от Paper (paper.design), лицензия PolyForm Shield 1.0.0 (см. liquid_metal_LICENSE.txt).
   Карта рельефа логотипа посчитана заранее (уравнение Пуассона), поэтому старт мгновенный.
   Бережём видеокарту: ~30 кадров/с, пауза когда окно свёрнуто/скрыто, при «уменьшить движение» — один кадр. */
(function(){
const MASK="data:image/png;base64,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";
const VERT=`#version 300 es
precision mediump float;
in vec2 a_position;
out vec2 vUv;
void main(){vUv=.5*(a_position+1.);gl_Position=vec4(a_position,0.,1.);}`;
const FRAG=`#version 300 es
precision mediump float;

in vec2 vUv;
out vec4 fragColor;

uniform sampler2D u_image_texture;
uniform float u_time;
uniform float u_ratio;
uniform float u_img_ratio;
uniform float u_patternScale;
uniform float u_refraction;
uniform float u_edge;
uniform float u_patternBlur;
uniform float u_liquid;


#define TWO_PI 6.28318530718
#define PI 3.14159265358979323846


vec3 mod289(vec3 x) { return x - floor(x * (1. / 289.)) * 289.; }
vec2 mod289(vec2 x) { return x - floor(x * (1. / 289.)) * 289.; }
vec3 permute(vec3 x) { return mod289(((x*34.)+1.)*x); }
float snoise(vec2 v) {
    const vec4 C = vec4(0.211324865405187, 0.366025403784439, -0.577350269189626, 0.024390243902439);
    vec2 i = floor(v + dot(v, C.yy));
    vec2 x0 = v - i + dot(i, C.xx);
    vec2 i1;
    i1 = (x0.x > x0.y) ? vec2(1., 0.) : vec2(0., 1.);
    vec4 x12 = x0.xyxy + C.xxzz;
    x12.xy -= i1;
    i = mod289(i);
    vec3 p = permute(permute(i.y + vec3(0., i1.y, 1.)) + i.x + vec3(0., i1.x, 1.));
    vec3 m = max(0.5 - vec3(dot(x0, x0), dot(x12.xy, x12.xy), dot(x12.zw, x12.zw)), 0.);
    m = m*m;
    m = m*m;
    vec3 x = 2. * fract(p * C.www) - 1.;
    vec3 h = abs(x) - 0.5;
    vec3 ox = floor(x + 0.5);
    vec3 a0 = x - ox;
    m *= 1.79284291400159 - 0.85373472095314 * (a0*a0 + h*h);
    vec3 g;
    g.x = a0.x * x0.x + h.x * x0.y;
    g.yz = a0.yz * x12.xz + h.yz * x12.yw;
    return 130. * dot(m, g);
}

vec2 get_img_uv() {
    vec2 img_uv = vUv;
    img_uv -= .5;
    if (u_ratio > u_img_ratio) {
        img_uv.x = img_uv.x * u_ratio / u_img_ratio;
    } else {
        img_uv.y = img_uv.y * u_img_ratio / u_ratio;
    }
    float scale_factor = 1.;
    img_uv *= scale_factor;
    img_uv += .5;

    img_uv.y = 1. - img_uv.y;

    return img_uv;
}
vec2 rotate(vec2 uv, float th) {
    return mat2(cos(th), sin(th), -sin(th), cos(th)) * uv;
}
float get_color_channel(float c1, float c2, float stripe_p, vec3 w, float extra_blur, float b) {
    float ch = c2;
    float border = 0.;
    float blur = u_patternBlur + extra_blur;

    ch = mix(ch, c1, smoothstep(.0, blur, stripe_p));

    border = w[0];
    ch = mix(ch, c2, smoothstep(border - blur, border + blur, stripe_p));

    b = smoothstep(.2, .8, b);
    border = w[0] + .4 * (1. - b) * w[1];
    ch = mix(ch, c1, smoothstep(border - blur, border + blur, stripe_p));

    border = w[0] + .5 * (1. - b) * w[1];
    ch = mix(ch, c2, smoothstep(border - blur, border + blur, stripe_p));

    border = w[0] + w[1];
    ch = mix(ch, c1, smoothstep(border - blur, border + blur, stripe_p));

    float gradient_t = (stripe_p - w[0] - w[1]) / w[2];
    float gradient = mix(c1, c2, smoothstep(0., 1., gradient_t));
    ch = mix(ch, gradient, smoothstep(border - blur, border + blur, stripe_p));

    return ch;
}

float get_img_frame_alpha(vec2 uv, float img_frame_width) {
    float img_frame_alpha = smoothstep(0., img_frame_width, uv.x) * smoothstep(1., 1. - img_frame_width, uv.x);
    img_frame_alpha *= smoothstep(0., img_frame_width, uv.y) * smoothstep(1., 1. - img_frame_width, uv.y);
    return img_frame_alpha;
}

void main() {
    vec2 uv = vUv;
    uv.y = 1. - uv.y;
    uv.x *= u_ratio;

    float diagonal = uv.x - uv.y;

    float t = .001 * u_time;

    vec2 img_uv = get_img_uv();
    vec4 img = texture(u_image_texture, img_uv);

    vec3 color = vec3(0.);
    float opacity = 1.;

    vec3 color1 = vec3(.98, 0.98, 1.);
    vec3 color2 = vec3(.24, .28, .36 + .10 * smoothstep(.7, 1.3, uv.x + uv.y));

    float edge = img.r;


    vec2 grad_uv = uv;
    grad_uv -= .5;

    float dist = length(grad_uv + vec2(0., .2 * diagonal));

    grad_uv = rotate(grad_uv, (.25 - .2 * diagonal) * PI);

    float bulge = pow(1.8 * dist, 1.2);
    bulge = 1. - bulge;
    bulge *= pow(uv.y, .3);


    float cycle_width = u_patternScale;
    float thin_strip_1_ratio = .12 / cycle_width * (1. - .4 * bulge);
    float thin_strip_2_ratio = .07 / cycle_width * (1. + .4 * bulge);
    float wide_strip_ratio = (1. - thin_strip_1_ratio - thin_strip_2_ratio);

    float thin_strip_1_width = cycle_width * thin_strip_1_ratio;
    float thin_strip_2_width = cycle_width * thin_strip_2_ratio;

    opacity = 1. - smoothstep(.9 - .5 * u_edge, 1. - .5 * u_edge, edge);
    opacity *= get_img_frame_alpha(img_uv, 0.01);


    float noise = snoise(uv - t);

    edge += (1. - edge) * u_liquid * noise;

    float refr = 0.;
    refr += (1. - bulge);
    refr = clamp(refr, 0., 1.);

    float dir = grad_uv.x;


    dir += diagonal;

    dir -= 2. * noise * diagonal * (smoothstep(0., 1., edge) * smoothstep(1., 0., edge));

    bulge *= clamp(pow(uv.y, .1), .3, 1.);
    dir *= (.1 + (1.1 - edge) * bulge);

    dir *= smoothstep(1., .7, edge);

    dir += .18 * (smoothstep(.1, .2, uv.y) * smoothstep(.4, .2, uv.y));
    dir += .03 * (smoothstep(.1, .2, 1. - uv.y) * smoothstep(.4, .2, 1. - uv.y));

    dir *= (.5 + .5 * pow(uv.y, 2.));

    dir *= cycle_width;

    dir -= t;

    float refr_r = refr;
    refr_r += .03 * bulge * noise;
    float refr_b = 1.3 * refr;

    refr_r += 5. * (smoothstep(-.1, .2, uv.y) * smoothstep(.5, .1, uv.y)) * (smoothstep(.4, .6, bulge) * smoothstep(1., .4, bulge));
    refr_r -= diagonal;

    refr_b += (smoothstep(0., .4, uv.y) * smoothstep(.8, .1, uv.y)) * (smoothstep(.4, .6, bulge) * smoothstep(.8, .4, bulge));
    refr_b -= .2 * edge;

    refr_r *= u_refraction;
    refr_b *= u_refraction;

    vec3 w = vec3(thin_strip_1_width, thin_strip_2_width, wide_strip_ratio);
    w[1] -= .02 * smoothstep(.0, 1., edge + bulge);
    float stripe_r = mod(dir + refr_r, 1.);
    float r = get_color_channel(color1.r, color2.r, stripe_r, w, 0.02 + .03 * u_refraction * bulge, bulge);
    float stripe_g = mod(dir, 1.);
    float g = get_color_channel(color1.g, color2.g, stripe_g, w, 0.01 / (1. - diagonal), bulge);
    float stripe_b = mod(dir - refr_b, 1.);
    float b = get_color_channel(color1.b, color2.b, stripe_b, w, .01, bulge);

    color = vec3(r, g, b);

    color *= opacity;

    fragColor = vec4(color, opacity);
}
`;
const live=new Set();
const vis=typeof IntersectionObserver=="function"?new IntersectionObserver(es=>es.forEach(e=>{const a=e.target._lg;if(!a)return;a.vis=e.isIntersecting;if(a.vis){a.size();a.draw();a.wake()}})):null;
const ro=typeof ResizeObserver=="function"?new ResizeObserver(es=>es.forEach(e=>{const a=e.target._lg;if(a&&a.size())a.draw()})):null;
let maskImg=null;const maskWait=[];
function withMask(cb){if(maskImg&&maskImg.complete&&maskImg.naturalWidth)return cb(maskImg);maskWait.push(cb);if(maskImg)return;
  maskImg=new Image();maskImg.onload=()=>{maskWait.splice(0).forEach(f=>f(maskImg))};maskImg.src=MASK}
const reduce=()=>matchMedia("(prefers-reduced-motion: reduce)").matches;
function LiquidLogo(canvas,o){
  o=Object.assign({speed:.3,scale:2,refraction:.015,edge:.4,blur:.005,liquid:.07,fps:30,t0:1800},o||{});
  let gl=null;
  try{gl=canvas.getContext("webgl2",{premultipliedAlpha:true,alpha:true,antialias:true,powerPreference:"low-power"})}catch(e){}
  if(!gl)return null;
  const sh=(type,src)=>{const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){console.warn(gl.getShaderInfoLog(s));return null}return s};
  const vs=sh(gl.VERTEX_SHADER,VERT),fs=sh(gl.FRAGMENT_SHADER,FRAG);if(!vs||!fs)return null;
  const pr=gl.createProgram();gl.attachShader(pr,vs);gl.attachShader(pr,fs);gl.linkProgram(pr);
  if(!gl.getProgramParameter(pr,gl.LINK_STATUS))return null;
  gl.useProgram(pr);
  const U={};for(let i=0,n=gl.getProgramParameter(pr,gl.ACTIVE_UNIFORMS);i<n;i++){const nm=gl.getActiveUniform(pr,i).name;U[nm]=gl.getUniformLocation(pr,nm)}
  const buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
  const loc=gl.getAttribLocation(pr,"a_position");gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,2,gl.FLOAT,false,0,0);
  gl.uniform1f(U.u_edge,o.edge);gl.uniform1f(U.u_patternBlur,o.blur);gl.uniform1f(U.u_patternScale,o.scale);
  gl.uniform1f(U.u_refraction,o.refraction);gl.uniform1f(U.u_liquid,o.liquid);gl.uniform1f(U.u_img_ratio,1);
  let t=o.t0,last=0,raf=0,ready=false,paused=false;
  function size(){const r=canvas.getBoundingClientRect();if(!r.width)return false;const d=Math.min(2,devicePixelRatio||1);
    const w=Math.max(2,Math.round(r.width*d)),h=Math.max(2,Math.round(r.height*d));
    if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}gl.viewport(0,0,w,h);gl.uniform1f(U.u_ratio,w/h);return true}
  function draw(){if(!ready)return;gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.uniform1f(U.u_time,t);gl.drawArrays(gl.TRIANGLE_STRIP,0,4)}
  function loop(now){raf=0;if(paused||document.hidden||reduce()||api.vis===false)return;raf=requestAnimationFrame(loop);
    if(!last){last=now;return}const dt=now-last;if(dt<1000/o.fps-2)return;last=now;t+=Math.min(dt,100)*o.speed;draw()}
  function wake(){if(!paused&&!raf&&ready){last=0;raf=requestAnimationFrame(loop)}}
  function play(){paused=false;wake()}
  function pause(){paused=true;if(raf){cancelAnimationFrame(raf);raf=0}}
  withMask(img=>{const tex=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tex);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);gl.uniform1i(U.u_image_texture,0);
    ready=true;size();draw();canvas.classList.add("on");play()});
  const api={canvas,vis:true,play,pause,wake,draw,size,set time(v){t=v;draw()},get time(){return t},
    burst(ms){const s=o.speed;o.speed=s*4;setTimeout(()=>{o.speed=s},ms||900)}};
  live.add(api);canvas._lg=api;vis&&vis.observe(canvas);ro&&ro.observe(canvas);return api}
document.addEventListener("visibilitychange",()=>{if(!document.hidden)live.forEach(a=>a.wake())});
addEventListener("resize",()=>live.forEach(a=>{a.size();a.draw()}));
window.LiquidLogo=LiquidLogo;
})();
