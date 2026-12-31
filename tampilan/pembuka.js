/* Layar pembuka: foto asli dengan riak air dan awan yang bergerak pelan (WebGL). */
const VS = "attribute vec2 a; void main() { gl_Position = vec4(a, 0., 1.); }";
const FS = `
precision highp float;
uniform sampler2D F; uniform vec2 R, G; uniform float T;
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return noise(p) * .55 + noise(p * 2.1 + 4.) * .30 + noise(p * 4.3 + 9.) * .15; }
const float HZ = .500;                       // garis cakrawala pada foto, dari atas
void main() {
  // isi layar penuh tanpa mengubah perbandingan foto, dengan dorongan kamera yang pelan
  vec2 p = vec2(gl_FragCoord.x, R.y - gl_FragCoord.y) / R;
  float layar = R.x / R.y, foto = G.x / G.y;
  vec2 s = layar > foto ? vec2(1., foto / layar) : vec2(layar / foto, 1.);
  s *= 1. - .055 * (1. - exp(-T * .09));
  vec2 pusat = vec2(.47, .52);
  vec2 u = clamp(pusat, s * .5, 1. - s * .5) + (p - .5) * s;

  float d = u.y - HZ;
  vec3 c;
  if (d > 0.) {
    // riak: makin dekat ke kamera, gelombang makin besar
    float z = 1. / (d + .035);
    vec2 q = vec2((u.x - .5) * z * 1.6, z * 2.4);
    float n1 = fbm(q * vec2(1.3, 1.6) + vec2(T * .10, T * .55)) - .5;
    float n2 = fbm(q * vec2(2.6, 3.4) + vec2(-T * .22, T * .95) + 7.) - .5;
    float pasir = smoothstep(-.015, .05, (.845 + u.x * .36) - u.y);         // pantai di kiri bawah tetap diam
    float kuat = smoothstep(.0, .05, d) * pasir;
    vec2 geser = vec2(n1 * .020 + n2 * .008, n2 * .030 + n1 * .014) * (.10 + d * 1.9) * kuat * mix(.10, 1., smoothstep(.12, .26, d));   // di sekitar perahu hampir diam
    c = texture2D(F, u + geser).rgb;
    float terang = dot(c, vec3(.3, .5, .2));
    c *= 1. + (n1 + n2) * .55 * kuat * smoothstep(.06, .40, terang);
    c += vec3(1., .62, .38) * smoothstep(.17, .34, n1 * .6 + n2 * .6) * smoothstep(.12, .5, terang) * .30 * kuat;
  } else {
    // awan bergeser sangat pelan; perbukitan tetap diam
    float m = smoothstep(.41, .28, u.y) * .016 * sin(T * .06);
    c = texture2D(F, u + vec2(m, -m * .15)).rgb;
  }
  gl_FragColor = vec4(c, 1.);
}`;

export default function ({ parentElement, data }) {
  const akar = parentElement.querySelector(".pembuka");
  akar.querySelector(".ket").textContent = data.ket;
  if (akar.dataset.siap) return;
  akar.dataset.siap = "1";

  const foto = akar.querySelector("img"), cv = akar.querySelector("canvas");
  const bersih = [];
  foto.crossOrigin = "anonymous";
  foto.onload = () => {
    akar.classList.add("termuat");
    const gl = cv.getContext("webgl", { antialias: false, powerPreference: "low-power" });
    if (!gl) return;                          // tanpa WebGL: foto diam tetap tampil
    try {
      const pr = gl.createProgram();
      for (const [jenis, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) {
        const s = gl.createShader(jenis); gl.shaderSource(s, src); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
        gl.attachShader(pr, s);
      }
      gl.linkProgram(pr); gl.useProgram(pr);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const a = gl.getAttribLocation(pr, "a"); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, foto);
      for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]])
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      const u = (n) => gl.getUniformLocation(pr, n), uR = u("R"), uT = u("T");
      gl.uniform2f(u("G"), foto.naturalWidth, foto.naturalHeight);

      const diam = matchMedia("(prefers-reduced-motion: reduce)");
      let skala = Math.min(devicePixelRatio || 1, 1.5), waktu = 0, lalu = 0, lambat = 0, tampak = true, id = 0;
      const gambar = () => {
        const w = Math.max(1, Math.round(cv.clientWidth * skala)), h = Math.max(1, Math.round(cv.clientHeight * skala));
        if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; gl.viewport(0, 0, w, h); }
        gl.uniform2f(uR, w, h); gl.uniform1f(uT, waktu); gl.drawArrays(gl.TRIANGLES, 0, 3);
      };
      const putar = (kini) => {
        id = 0;
        const jeda = kini - lalu;
        if (jeda > 30) {                      // paling banyak sekitar 30 gambar per detik
          if (lalu) {
            waktu += Math.min(jeda, 100) / 1000;
            lambat = jeda > 55 && jeda < 1000 ? lambat + 1 : Math.max(0, lambat - 1);
            if (lambat > 12 && skala > .5) { skala *= .8; lambat = 0; }     // komputer berat: turunkan resolusi
          }
          lalu = kini; gambar();
        }
        jalan();
      };
      const jalan = () => { if (!id && tampak && !document.hidden && !diam.matches) id = requestAnimationFrame(putar); };
      const io = new IntersectionObserver(([e]) => { tampak = e.isIntersecting; lalu = 0; jalan(); }); io.observe(cv);
      const ro = new ResizeObserver(gambar); ro.observe(cv);
      const lihat = () => { lalu = 0; jalan(); }; document.addEventListener("visibilitychange", lihat);
      gambar(); cv.classList.add("hidup"); jalan();
      bersih.push(() => { tampak = false; cancelAnimationFrame(id); io.disconnect(); ro.disconnect();
        document.removeEventListener("visibilitychange", lihat); gl.getExtension("WEBGL_lose_context")?.loseContext(); });
    } catch (e) { console.error("Pembuka tidak dapat dianimasikan:", e.message); }
  };
  foto.src = data.foto;
  return () => bersih.forEach((f) => f());
}
