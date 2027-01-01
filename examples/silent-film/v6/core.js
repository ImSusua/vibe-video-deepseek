/* ===== core.js · 帧驱动引擎（纯函数 seek，可随机寻帧） ===== */
const BAR = 2.12564;                 // 112.907 BPM，一小节秒数
const $ = id => document.getElementById(id);
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const pr = (t, a, b) => cl((t - a) / (b - a));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const eo5 = x => 1 - Math.pow(1 - cl(x), 5);
const ei = x => { x = cl(x); return x * x * x; };
const eio = x => { x = cl(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
const lerp = (a, b, p) => a + (b - a) * p;
const px = v => v.toFixed(2) + 'px';

/* 底图缓推（Ken Burns） */
function KB(plate, lt, dur, s0, s1, dx = 0, dy = 0) {
  const p = cl(lt / dur);
  const s = lerp(s0, s1, eio(p));
  const x = lerp(dx, -dx, p), y = lerp(dy, -dy, p);
  plate.style.transform = `scale(${s.toFixed(4)}) translate(${x.toFixed(3)}%,${y.toFixed(3)}%)`;
}
/* 遮罩上推（逐行）
 * 旧写法 translateY((1-eo(p))*110%) 的 110% 是相对「文字自身高度」，
 * 当 .mr 容器比文字高（如 height:330px 装 297px 的字）时，初始位置只有 1.1×字高，
 * 仍有 10–40% 的字露在遮罩里——还没到入场时间就露出一截。
 * 现在按「容器高度 + 余量」用 px 位移，且 p<=0 直接 visibility:hidden 兜底。 */
function rise(el, p, dy = 110) {
  const c = el.firstElementChild;
  if (!c) return;
  const q = cl(p);
  if (q <= 0) { el.style.visibility = 'hidden'; c.style.transform = 'translateY(0px)'; return; }
  el.style.visibility = 'visible';
  const h = Math.max(el.clientHeight, c.offsetHeight) + 16;
  c.style.transform = `translateY(${((1 - eo(q)) * h).toFixed(2)}px)`;
}
/* 透明度 */
function op(el, p) { el.style.opacity = cl(p).toFixed(3); }
/* 位移动画（y 方向，px） */
function moveY(el, p, from = 30) { el.style.transform = `translateY(${((1 - eo(p)) * from).toFixed(2)}px)`; }
/* 缩放入场 */
function pop(el, p, s0 = 1.22, s1 = 1, blur0 = 10) {
  const p2 = cl(p); const s = lerp(s0, s1, eo5(p2));
  el.style.transform = `scale(${s.toFixed(4)})`;
  el.style.filter = p2 < 1 ? `blur(${((1 - p2) * blur0).toFixed(2)}px)` : 'none';
}
function stampIn(el, p) {
  const p2 = cl(p), s = lerp(1.6, 1, eo5(p2));
  el.style.opacity = cl(p2 * 3).toFixed(3);
  el.style.transform = `rotate(-7deg) scale(${s.toFixed(4)})`;
}
function fmtNum(v, dec = 0) { return dec ? v.toFixed(dec) : String(Math.round(v)); }

/*
 * initFilm(SHOTS, opts)
 * SHOTS: [{el, a, b, fn(lt,dur,t)}]  a/b 单位秒（可为 T(n) = n*BAR）
 * opts: { flash:[{t,amp,d}], shake:[{t,amp,d}], whip:{idx:true} }
 */
function initFilm(SHOTS, opts = {}) {
  const stage = $('stage'), flash = $('flash'), leak = $('leak');
  const flashes = opts.flash || [], shakes = opts.shake || [], whips = opts.whip || {};

  function render(ms) {
    const t = ms / 1000;
    let cur = 0;
    for (let i = 0; i < SHOTS.length; i++) if (t >= SHOTS[i].a - 1e-6) cur = i;

    SHOTS.forEach((s, i) => {
      const on = i === cur;
      s.el.classList.toggle('on', on);
      s.el.style.opacity = on ? 1 : 0;
      s.el.style.zIndex = on ? 1 : 0;
      if (on && whips[i] && t - s.a < 0.34) {
        const p = eo((t - s.a) / 0.34);
        s.el.style.transform = `translateX(${((1 - p) * 140).toFixed(2)}px)`;
        s.el.style.filter = p < 1 ? `blur(${((1 - p) * 6).toFixed(2)}px)` : 'none';
      } else if (on) {
        s.el.style.transform = 'none';
        s.el.style.filter = 'none';
      }
      if (on && i > 0 && whips[i] && t - s.a < 0.34) {
        const prev = SHOTS[i - 1].el;
        prev.classList.add('on');
        prev.style.opacity = 1;
        prev.style.zIndex = 0;
        const p = eo((t - s.a) / 0.34);
        prev.style.transform = `translateX(${(-p * 140).toFixed(2)}px)`;
      }
    });

    if (cur >= 0 && cur < SHOTS.length) {
      const s = SHOTS[cur];
      s.fn(Math.max(0, t - s.a), s.b - s.a, t);
    }

    let f = 0;
    for (const e of flashes) if (t >= e.t && t < e.t + e.d) f = Math.max(f, e.amp * (1 - (t - e.t) / e.d));
    flash.style.opacity = f.toFixed(3);

    let sh = 0;
    for (const e of shakes) if (t >= e.t && t < e.t + e.d) {
      const p = (t - e.t) / e.d;
      sh = Math.max(sh, e.amp * Math.pow(1 - p, 2) * Math.sin((t - e.t) * 88));
    }
    stage.style.transform = sh ? `translate(${(sh * 0.7).toFixed(2)}px,${(sh * -0.4).toFixed(2)}px)` : 'none';

    leak.style.opacity = (0.08 + 0.04 * Math.sin(t * 0.8)).toFixed(3);
    const gx = (Math.floor(t * 24) * 37) % 300, gy = (Math.floor(t * 24) * 53) % 300;
    $('grain').style.backgroundPosition = `${gx}px ${gy}px`;
    $('dust').style.backgroundPosition = `${Math.floor(t * 7) * 11}px ${Math.floor(t * 5) * 7}px`;
  }

  window.__setT = ms => render(ms);
  window.__SHOTS = SHOTS.map(s => ({ a: s.a, b: s.b }));
  window.__DUR = SHOTS.length ? SHOTS[SHOTS.length - 1].b : 0;

  // 等图片与字体就绪
  const plates = [...document.querySelectorAll('.plate')];
  const urls = plates.map(e => { const m = e.style.backgroundImage.match(/url\(["']?(.*?)["']?\)/); return m ? m[1] : null; }).filter(Boolean);
  const loadImg = u => new Promise(res => { const im = new Image(); im.onload = im.onerror = res; im.src = u; });
  Promise.all(urls.map(loadImg)).then(() => document.fonts.ready).then(() => {
    render(0); window.__ready = true;
  });
  setTimeout(() => { render(0); window.__ready = true; }, 5000);
}
