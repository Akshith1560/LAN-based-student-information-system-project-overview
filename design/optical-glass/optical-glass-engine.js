/* Smoked Optical Glass II — Original Public-Domain 2D SDF Liquid Glass Engine
 * Zero external dependencies, zero CDN requests, 60 fps adaptive pixel shader,
 * keyboard-accessible & prefers-reduced-motion aware.
 */
(function (global) {
  "use strict";

  const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);
  const lerp = (a, b, t) => a + (b - a) * t;
  const smoothstep = (e0, e1, x) => {
    const t = clamp((x - e0) / (e1 - e0 || 1e-6), 0, 1);
    return t * t * (3 - 2 * t);
  };
  const seg = (t, a, b) => clamp((t - a) / (b - a || 1e-6), 0, 1);
  const easeInOutCubic = (t) =>
    t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;

  /* 2D Signed Distance Field primitives (public-domain Inigo Quilez math) */
  function sdCircle(px, py, cx, cy, r) {
    const dx = px - cx;
    const dy = py - cy;
    return Math.hypot(dx, dy) - r;
  }

  function sdRoundBox(px, py, cx, cy, hw, hh, r) {
    const dx = Math.abs(px - cx) - hw + r;
    const dy = Math.abs(py - cy) - hh + r;
    const ox = dx > 0 ? dx : 0;
    const oy = dy > 0 ? dy : 0;
    const inside = Math.min(Math.max(dx, dy), 0);
    return Math.hypot(ox, oy) + inside - r;
  }

  function sdCapsuleH(px, py, cx, cy, halfSpan, r) {
    const ax = clamp(px - cx, -halfSpan, halfSpan);
    return Math.hypot(px - cx - ax, py - cy) - r;
  }

  function smin(a, b, k) {
    if (k <= 0.001) return Math.min(a, b);
    const h = clamp(0.5 + (0.5 * (b - a)) / k, 0, 1);
    return b * (1 - h) + a * h - k * h * (1 - h);
  }

  class Spring {
    constructor(val, stiffness = 220, damping = 22) {
      this.val = val;
      this.target = val;
      this.vel = 0;
      this.k = stiffness;
      this.d = damping;
    }
    snap(v) {
      this.val = v;
      this.target = v;
      this.vel = 0;
    }
    step(dt, reduced) {
      if (reduced) {
        this.val = this.target;
        this.vel = 0;
        return this.val;
      }
      const h = Math.min(dt, 0.032);
      const a = -this.k * (this.val - this.target) - this.d * this.vel;
      this.vel += a * h;
      this.val += this.vel * h;
      if (Math.abs(this.val - this.target) < 0.001 && Math.abs(this.vel) < 0.001) {
        this.val = this.target;
        this.vel = 0;
      }
      return this.val;
    }
  }

  /* Optional Web Audio subtle UI feedback (muted by default) */
  const Sound = {
    enabled: false,
    ctx: null,
    ensure() {
      if (!this.enabled) return null;
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      if (!this.ctx) this.ctx = new AC();
      if (this.ctx.state === "suspended") this.ctx.resume().catch(() => {});
      return this.ctx;
    },
    tone(freq, dur = 0.08, gain = 0.035, type = "sine", slideTo = null) {
      const ctx = this.ensure();
      if (!ctx) return;
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = type;
      osc.frequency.setValueAtTime(freq, now);
      if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, now + dur);
      g.gain.setValueAtTime(0.0001, now);
      g.gain.exponentialRampToValueAtTime(gain, now + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(g).connect(ctx.destination);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    },
    click() { this.tone(620, 0.045, 0.025, "triangle", 420); },
    chime() {
      this.tone(587.33, 0.16, 0.03, "sine", 880);
      setTimeout(() => this.tone(880, 0.24, 0.028, "sine", 1174.66), 55);
    },
    whoosh() { this.tone(240, 0.14, 0.02, "sine", 520); },
  };

  /* Real-time SDF Optical Glass Rasterizer (hi-clarity smoked glass + Fresnel rim + chromatic edge) */
  function createGlassSurface(canvas, width, height, scale = 0.5) {
    const rw = Math.max(1, Math.round(width * scale));
    const rh = Math.max(1, Math.round(height * scale));
    const off = document.createElement("canvas");
    off.width = rw;
    off.height = rh;
    const octx = off.getContext("2d", { willReadFrequently: false });
    const img = octx.createImageData(rw, rh);
    const data = img.data;

    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");

    function render(sdf, opts) {
      const tint = opts.tint || [12, 18, 28]; // base smoked body RGB
      const glow = opts.glow || [56, 189, 248]; // active optical glow RGB
      const glowAmt = opts.glowAmt || 0; // 0..1
      const bounds = opts.bounds || [0, 0, width, height];
      const invS = 1 / scale;
      const eps = 1.6;
      const lx = -0.58;
      const ly = -0.78;
      const x0 = Math.max(0, Math.floor((bounds[0] - 28) * scale));
      const y0 = Math.max(0, Math.floor((bounds[1] - 28) * scale));
      const x1 = Math.min(rw, Math.ceil((bounds[2] + 28) * scale));
      const y1 = Math.min(rh, Math.ceil((bounds[3] + 28) * scale));

      data.fill(0);

      for (let py = y0; py < y1; py++) {
        const wy = (py + 0.5) * invS;
        let idx = (py * rw + x0) * 4;
        for (let px = x0; px < x1; px++, idx += 4) {
          const wx = (px + 0.5) * invS;
          const d = sdf(wx, wy);

          if (d > 26) continue;

          if (d >= 0) {
            // Soft ambient shadow + active chromatic bloom outside glass
            const bloom = Math.exp(-d * 0.14) * glowAmt * 0.42;
            const sh = Math.exp(-d * 0.19) * 0.34;
            const alpha = clamp(bloom + sh, 0, 1);
            if (alpha < 0.008) continue;
            if (bloom > sh * 0.35) {
              data[idx] = clamp(glow[0] * (bloom / alpha), 0, 255);
              data[idx + 1] = clamp(glow[1] * (bloom / alpha), 0, 255);
              data[idx + 2] = clamp(glow[2] * (bloom / alpha), 0, 255);
            } else {
              data[idx] = 0;
              data[idx + 1] = 0;
              data[idx + 2] = 0;
            }
            data[idx + 3] = Math.round(alpha * 255);
            continue;
          }

          // Inside glass: smooth bevel normal (kills medial-axis V-wedge artifact!)
          const gx = sdf(wx + eps, wy) - sdf(wx - eps, wy);
          const gy = sdf(wx, wy + eps) - sdf(wx, wy - eps);
          const glen = Math.hypot(gx, gy) || 1;
          const bevelMask = smoothstep(-15, -0.5, d); // 0 in flat interior, 1 along outer curved bezel
          const nx = (gx / glen) * bevelMask;
          const ny = (gy / glen) * bevelMask;
          const nz = Math.sqrt(Math.max(0.08, 1 - (nx * nx + ny * ny)));

          // Smoked velvety core + razor-thin optical rim + subtle directional sheen
          const rimThin = Math.exp(d * 0.95); // crisp ~1-2px optical lip
          const rimSoft = Math.exp(d * 0.34) * bevelMask; // curved glass bevel highlight
          const topDir = clamp(-(nx * lx + ny * ly), 0, 1);
          const botDir = clamp(nx * lx + ny * ly, 0, 1);
          const vertGrad = clamp(1 - (wy / height), 0, 1);
          const rimSpec = rimThin * (0.28 + 0.58 * topDir + 0.22 * botDir);
          const bevelSheen = rimSoft * (0.14 + 0.36 * topDir);
          const specDot = bevelMask * Math.pow(Math.max(0, nx * lx + ny * ly + nz * 0.35), 14) * 0.34;
          const fres = Math.pow(1 - nz, 2.2) * bevelMask;

          // Subtle chromatic dispersion along opposite bevel edges
          const chrom = rimThin * (0.26 + glowAmt * 0.24);
          const dispR = chrom * Math.max(0, nx * 0.85 + ny * 0.5);
          const dispB = chrom * Math.max(0, -nx * 0.85 - ny * 0.5);

          // Rich dark smoked interior tinted cleanly by active glow state
          const br = lerp(tint[0], glow[0] * 0.52, glowAmt);
          const bg = lerp(tint[1], glow[1] * 0.52, glowAmt);
          const bb = lerp(tint[2], glow[2] * 0.52, glowAmt);
          const innerLift = 0.62 + vertGrad * 0.32 + glowAmt * 0.16;

          const r = br * innerLift + lerp(200, glow[0], glowAmt * 0.68) * bevelSheen + 255 * (rimSpec * 0.68 + specDot) + 255 * dispR * 0.55;
          const g = bg * innerLift + lerp(218, glow[1], glowAmt * 0.68) * bevelSheen + 255 * (rimSpec * 0.72 + specDot) + 255 * fres * 0.08;
          const b = bb * innerLift + lerp(244, glow[2], glowAmt * 0.68) * bevelSheen + 255 * (rimSpec * 0.78 + specDot) + 255 * dispB * 0.72;

          const aa = smoothstep(0, -1.5, d);
          data[idx] = clamp(Math.round(r), 0, 255);
          data[idx + 1] = clamp(Math.round(g), 0, 255);
          data[idx + 2] = clamp(Math.round(b), 0, 255);
          data[idx + 3] = Math.round(aa * 242);
        }
      }

      octx.putImageData(img, 0, 0);
      ctx.clearRect(0, 0, width, height);
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(off, 0, 0, width, height);
      return ctx;
    }

    return { render, ctx, width, height };
  }

  /* Particle burst helper */
  function createParticles() {
    const list = [];
    return {
      burst(x, y, color = "#6ee7b7", count = 10) {
        for (let i = 0; i < count; i++) {
          const ang = -Math.PI / 2 + (Math.random() - 0.5) * 2.2;
          const spd = 28 + Math.random() * 68;
          list.push({
            x: x + (Math.random() - 0.5) * 44,
            y: y + (Math.random() - 0.5) * 16,
            vx: Math.cos(ang) * spd,
            vy: Math.sin(ang) * spd - 14,
            r: 1.4 + Math.random() * 2.2,
            life: 0,
            max: 0.7 + Math.random() * 0.55,
            color,
          });
        }
      },
      draw(ctx, dt, reduced) {
        if (reduced) { list.length = 0; return; }
        for (let i = list.length - 1; i >= 0; i--) {
          const p = list[i];
          p.life += dt;
          if (p.life >= p.max) { list.splice(i, 1); continue; }
          p.x += p.vx * dt;
          p.y += p.vy * dt;
          p.vy += 42 * dt;
          const a = 1 - p.life / p.max;
          ctx.save();
          ctx.globalAlpha = a * a;
          ctx.fillStyle = p.color;
          ctx.beginPath();
          ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }
      },
    };
  }

  /* Syntax-highlighted SDF snippets for the macOS-style inspector window */
  const SPECS = [
    {
      id: "otp",
      num: 1,
      file: "otp.js",
      title: "OTP Fusion",
      sub: "4 smoked-glass tiles melting via smin into 1 verified emerald capsule",
      hint: "Click tiles or type 4 digits · Auto-demo enabled",
      code: `// 4 smoked-glass tiles melting into 1 capsule
const spread = lerp(1.0, 0.24, easeInOutCubic(f));
const k = lerp(0, 28, smoothstep(0.06, 0.65, f));
const r = lerp(13, 28, smoothstep(0, 1, f));

const sdf = (px, py) => {
  let d = 1e6;
  for (const tc of tiles)
    d = smin(d, sdRoundBox(px, py, tc.x, CY, hw, hh, r), k);
  return lerp(d, sdCapsuleH(px, py, CX, CY, w, h), f);
};
this.applyGlass(sdf, bounds);`,
    },
    {
      id: "tabs",
      num: 2,
      file: "tabs.js",
      title: "Liquid Tabs",
      sub: "Velocity-stretched mercury glass lens gliding across navigation",
      hint: "Click any tab or press ← / →",
      code: `// Velocity-stretched mercury drop & outer bulge
const x = this.posSpr.step(dt);
const speed = Math.abs(this.posSpr.vel);
const stretch = clamp(speed * 0.045, 0, 20);
const bulge = 2.6 + clamp(speed * 0.011, 0, 6.2);

const sdf = (px, py) => {
  const track = sdCapsuleH(px, py, CX, CY, TRACK_W, H);
  const lens = sdCapsuleH(px, py, x, CY, 16 + stretch, 21 + bulge);
  return smin(track, lens, 20);
};
this.applyGlass(sdf, bounds);`,
    },
    {
      id: "react",
      num: 3,
      file: "react.js",
      title: "Reaction Dock",
      sub: "5 magnetic crystal orbs with neighbor repulsion & merge burst",
      hint: "Hover orbs to repel neighbors · Click to react",
      code: `// 5 magnetic crystal orbs with neighbor repulsion
const repel = (i < hot ? -8 : 8) / Math.abs(i - hot || 1);
const ox = lerp(CX, orb.ax + repel, p);
const oy = lerp(PILL_Y, orb.ay - (isHot ? 11 : 0), p);
const r = lerp(11, isHot ? 23.5 : 17.5, p);

const sdf = (px, py) => {
  let d = sdCapsuleH(px, py, CX, PILL_Y, W, H);
  for (const o of orbs) if (p > 0.03)
    d = smin(d, sdCircle(px, py, o.ox, o.oy, o.r), 10 * p);
  return d;
};`,
    },
    {
      id: "biometric",
      num: 4,
      file: "biometric.js",
      title: "Face ID Unlock",
      sub: "Square biometric lens with cyan laser scan & ripple pill morph",
      hint: "Click lens to scan & unlock",
      code: `// Square biometric lens laser scan & pill morph
const hw = this.hwSpr.step(dt);
const hh = this.hhSpr.step(dt);
const scanY = CY + Math.sin(t * 6.4 - 1.2) * 20;
const ripple = Math.sin(seg(t, 0.05, 1.02) * Math.PI) * 5.2;

const sdf = (px, py) => {
  let d = sdRoundBox(px, py, CX, CY, hw, hh, r);
  if (ripple > 0.2)
    d = smin(d, sdCircle(px, py, CX, scanY, r2), 22);
  return d;
};`,
    },
    {
      id: "rate",
      num: 5,
      file: "rate.js",
      title: "Liquid Rating",
      sub: "Scrub-to-rate molten gold Gaussian dome wave across 5 stars",
      hint: "Drag across stars or click any star",
      code: `// Scrub-to-rate molten gold Gaussian dome wave
const wx = this.waveXSpr.step(dt);
const lift = clamp(this.liftSpr.step(dt), 0, 1.2);
const wave = lift * Math.exp(-(dx * dx) / 900) * 5.2;

const sdf = (px, py) => {
  const d = sdCapsuleH(px, py, CX, CY, W, BASE_H);
  const dome = sdCircle(px, py, wx, CY - 8 * lift, 24 + 6 * lift);
  return smin(d, dome, 26);
};`,
    },
    {
      id: "split",
      num: 6,
      file: "split.js",
      title: "Split Confirm",
      sub: "Horizontal glass fission: 1 deploy pill splits into Cancel / Confirm",
      hint: "Click Deploy v2.4 -> Confirm or Cancel",
      code: `// Horizontal glass fission: 1 pill -> 2 buttons
const sep = Math.max(0, this.sepSpr.step(dt));
const frac = clamp(sep / 74, 0, 1);
const k = lerp(30, 6, smoothstep(0.36, 0.88, frac));

const sdf = (px, py) => {
  const left = sdCapsuleH(px, py, CX - sep, CY, w, H);
  const right = sdCapsuleH(px, py, CX + sep, CY, w, H);
  return smin(left, right, k);
};
neckGlow.style.opacity = Math.sin(frac * Math.PI);`,
    },
    {
      id: "download",
      num: 7,
      file: "download.js",
      title: "Live Download",
      sub: "Orb condensation, cyan progress ring & bottom liquid droplet",
      hint: "Click Download · 48 MB to run transfer",
      code: `// Circular orb condensation & droplet progress ring
const wave = Math.abs(Math.sin(phase * Math.PI * 2));
const dropY = CY + 24 + wave * 16;
const dropR = wave * 9.5;

const sdf = (px, py) => {
  let d = sdCapsuleH(px, py, CX, CY, w - br, h - br);
  if (dropR > 1) d = smin(d, sdCircle(px, py, CX, dropY, dropR), 18);
  return d;
};
ring.setAttribute("stroke-dashoffset", RING_C * (1 - p));`,
    },
    {
      id: "bookmark",
      num: 8,
      file: "bookmark.js",
      title: "Magnetic Save",
      sub: "Bottom-edge gravity stretch budding into Saved + Design tag pill",
      hint: "Click Save to pull & bud collection tag",
      code: `// Bottom-edge gravity stretch & collection tag bud
const pull = clamp(this.pullSpr.step(dt), 0, 1.15);
const tag = lerp(34, 12, smoothstep(0.45, 0.9, tagProg));

const sdf = (px, py) => {
  let d = sdCapsuleH(px, py, pillCx, CY, W, H);
  if (pull > 0.08) d = smin(d, sdCircle(px, py, rx, py2, 15.5), 20);
  if (tagProg > 0.03) d = smin(d, sdRoundBox(px, py, tx, CY, 48, 22, r), 16);
  return d;
};`,
    },
    {
      id: "call",
      num: 9,
      file: "call.js",
      title: "Dynamic Call",
      sub: "Live breathing emerald call chamber + detached ruby hang-up orb",
      hint: "Click to answer / hang up call demo",
      code: `// Live emerald call chamber + detached ruby orb
const orb = clamp(this.orbSpr.step(dt), 0, 1.1);
const orbX = lerp(CX + w * 0.5 - 24, CX + 114, orb);
const k = lerp(36, 7.5, smoothstep(0.42, 0.8, orb));

const sdf = (px, py) => {
  let d = sdCapsuleH(px, py, pillCx, CY, w, H + breathe);
  if (orb > 0.03) d = smin(d, sdCircle(px, py, orbX, CY, orbR), k);
  return d;
};`,
    },
  ];

  /* Simple SVG icons (inline, offline) */
  const ICON = {
    check: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5 9.5 17 19 7"/></svg>',
    heart: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21s-7.2-4.6-9.4-8.8C.9 8.7 3.2 5 6.8 5c2.1 0 3.7 1.1 5.2 2.8C13.5 6.1 15.1 5 17.2 5c3.6 0 5.9 3.7 4.2 7.2C19.2 16.4 12 21 12 21z"/></svg>',
    heartOut: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 21s-7.2-4.6-9.4-8.8C.9 8.7 3.2 5 6.8 5c2.1 0 3.7 1.1 5.2 2.8C13.5 6.1 15.1 5 17.2 5c3.6 0 5.9 3.7 4.2 7.2C19.2 16.4 12 21 12 21z"/></svg>',
    face: '<svg width="34" height="34" viewBox="0 0 36 36" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" aria-hidden="true"><path d="M6 12V9a3 3 0 0 1 3-3h3M24 6h3a3 3 0 0 1 3 3v3M30 24v3a3 3 0 0 1-3 3h-3M12 30H9a3 3 0 0 1-3-3v-3"/><path d="M13 14v2M23 14v2M18 14v5.5h-1.8M13.5 23.5c2.5 2 6.5 2 9 0"/></svg>',
    star: '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4 6.2 20.5l1.1-6.5L2.6 9.4l6.5-.9L12 2.6z"/></svg>',
    starOut: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.4 6.2 20.5l1.1-6.5L2.6 9.4l6.5-.9L12 2.6z"/></svg>',
    bolt: '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13 2 4 14h6l-1 8 9-12h-6l1-8z"/></svg>',
    dl: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11m0 0-4-4m4 4 4-4M5 19h14"/></svg>',
    bookmark: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" aria-hidden="true"><path d="M6 4h12v17l-6-4-6 4V4z"/></svg>',
    bookmarkFill: '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 4h12v17l-6-4-6 4V4z"/></svg>',
    phoneDown: '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4.2 14.9c4.7-3.4 10.9-3.4 15.6 0l1.4-2.1c-5.4-4.2-13-4.2-18.4 0l1.4 2.1zM7 15.8v2.5c0 .7-.5 1.2-1.2 1.2H3.6c-.7 0-1.2-.5-1.2-1.2v-2.1l4.6-.4zm10 0 4.6.4v2.1c0 .7-.5 1.2-1.2 1.2h-2.2c-.7 0-1.2-.5-1.2-1.2v-2.5z"/></svg>',
  };

  /* Helper to mount an interactive SDF widget into a container */
  function mountWidget(container, id, opts = {}) {
    const W = 360;
    const H = 190;
    const CX = W / 2;
    const CY = H / 2 + 12;
    const pxPct = (x) => `${((x / W) * 100).toFixed(3)}%`;
    const pyPct = (y) => `${((y / H) * 100).toFixed(3)}%`;
    const compact = !!opts.compact;
    const scale = compact ? 0.4 : 0.56;
    const autoDemo = opts.autoDemo !== false;
    const isReduced = () =>
      !!(opts.forceReduced) ||
      (global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches);

    container.innerHTML = "";
    container.className = "og-widget";
    const canvas = document.createElement("canvas");
    canvas.className = "og-sdf-canvas";
    canvas.setAttribute("aria-hidden", "true");
    const status = document.createElement("div");
    status.className = "og-widget-status";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    const ui = document.createElement("div");
    ui.className = "og-widget-ui";
    container.append(canvas, status, ui);

    const glass = createGlassSurface(canvas, W, H, scale);
    const particles = createParticles();
    let timer = 0;
    let alive = true;
    let rafId = 0;
    let last = performance.now();
    let frameFn = () => {};

    /* ---------- 1. OTP FUSION ---------- */
    if (id === "otp") {
      const digits = ["4", "8", "2", "9"];
      let filled = 0;
      let fuse = new Spring(0, 120, 18);
      let phase = 0; // 0 typing, 1 fused
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-label", "Replay OTP Fusion animation");
      btn.style.cssText = "all:unset;position:absolute;inset:0;cursor:pointer;";
      const row = document.createElement("div");
      row.style.cssText = `position:absolute;left:0;right:0;top:${pyPct(CY)};height:44px;transform:translateY(-50%);display:flex;align-items:center;justify-content:center;pointer-events:none;font-weight:700;font-size:20px;font-variant-numeric:tabular-nums;`;
      const tiles = digits.map((d) => {
        const s = document.createElement("span");
        s.style.cssText = "position:absolute;top:50%;width:44px;height:44px;transform:translate(-50%,-50%);display:grid;place-items:center;transition:opacity 180ms;";
        s.textContent = d;
        row.appendChild(s);
        return s;
      });
      const badge = document.createElement("div");
      badge.style.cssText = "position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);display:flex;align-items:center;gap:8px;font-size:15px;font-weight:700;color:#fff;opacity:0;pointer-events:none;white-space:nowrap;";
      badge.innerHTML = ICON.check + "<span>Verified</span>";
      row.appendChild(badge);
      ui.append(row, btn);

      const triggerReset = () => { filled = 0; phase = 0; fuse.target = 0; timer = 0; status.textContent = "Entering code"; Sound.click(); };
      btn.onclick = () => (phase === 1 ? triggerReset() : (filled = 4, phase = 1, fuse.target = 1, status.textContent = "Code matched", particles.burst(CX, CY, "#6ee7b7", 14), Sound.chime()));

      frameFn = (dt, t) => {
        if (autoDemo) {
          timer += dt;
          if (phase === 0) {
            const nextFill = Math.min(4, Math.floor(timer * 3.1) + 1);
            if (nextFill !== filled) filled = nextFill;
            status.textContent = filled < 4 ? `Digit ${filled} of 4` : "Code matched";
            if (timer > 1.35) {
              phase = 1;
              fuse.target = 1;
              particles.burst(CX, CY, "#6ee7b7", 14);
              Sound.chime();
            }
          } else if (timer > 3.9) {
            triggerReset();
          }
        }
        const f = clamp(fuse.step(dt, isReduced()), 0, 1);
        const spread = lerp(1.0, 0.2, easeInOutCubic(f));
        const k = lerp(0, 28, smoothstep(0.06, 0.65, f));
        const r = lerp(13, 28, smoothstep(0, 1, f));
        const xs = [-84, -28, 28, 84].map((o) => CX + o * spread);

        tiles.forEach((el, i) => {
          el.style.left = pxPct(xs[i]);
          el.style.opacity = String(i < filled ? clamp(1 - f * 1.45, 0, 1) : 0);
        });
        badge.style.opacity = String(clamp((f - 0.55) / 0.35, 0, 1));
        badge.style.transform = `translate(-50%,-50%) scale(${lerp(0.88, 1, smoothstep(0.55, 1, f))})`;

        const sdf = (px, py) => {
          let d = 1e6;
          for (let i = 0; i < 4; i++) {
            d = smin(d, sdRoundBox(px, py, xs[i], CY, 23, 25, r), k);
          }
          const pill = sdCapsuleH(px, py, CX, CY, 62, 27);
          return lerp(d, pill, smoothstep(0.35, 1, f));
        };
        const ctx = glass.render(sdf, { tint: [18, 24, 34], glow: [16, 185, 129], glowAmt: smoothstep(0.25, 1, f), bounds: [30, CY - 42, W - 30, CY + 42] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 2. LIQUID TABS ---------- */
    else if (id === "tabs") {
      const labels = ["Feed", "Explore", "Reels", "You"];
      const xs = [CX - 102, CX - 34, CX + 34, CX + 102];
      let active = 2;
      const posSpr = new Spring(xs[active], 210, 19);
      const track = document.createElement("div");
      track.setAttribute("role", "tablist");
      track.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;width:${((272 / W) * 100).toFixed(2)}%;height:${((48 / H) * 100).toFixed(2)}%;transform:translate(-50%,-50%);display:grid;grid-template-columns:repeat(4,1fr);align-items:center;`;
      const btns = labels.map((lb, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.setAttribute("role", "tab");
        b.setAttribute("aria-selected", String(i === active));
        b.textContent = lb;
        b.style.cssText = "all:unset;cursor:pointer;text-align:center;font-size:13px;font-weight:600;height:100%;display:grid;place-items:center;transition:color 140ms,transform 140ms;";
        b.onclick = () => select(i, true);
        b.onkeydown = (e) => {
          if (e.key === "ArrowRight") select((active + 1) % 4, true);
          if (e.key === "ArrowLeft") select((active + 3) % 4, true);
        };
        track.appendChild(b);
        return b;
      });
      ui.appendChild(track);

      const select = (i, user) => {
        active = i;
        posSpr.target = xs[i];
        status.textContent = labels[i];
        btns.forEach((b, k) => b.setAttribute("aria-selected", String(k === i)));
        if (user) { timer = 0; Sound.whoosh(); }
      };
      status.textContent = labels[active];

      frameFn = (dt) => {
        if (autoDemo) {
          timer += dt;
          if (timer > 1.7) { timer = 0; select((active + 1) % 4, false); }
        }
        const x = posSpr.step(dt, isReduced());
        const speed = Math.abs(posSpr.vel);
        const stretch = clamp(speed * 0.045, 0, 20);
        const bulge = 2.4 + clamp(speed * 0.01, 0, 6.2);

        btns.forEach((b, i) => {
          const dist = Math.abs(xs[i] - x);
          const near = clamp(1 - dist / 46, 0, 1);
          b.style.color = near > 0.45 ? "#ffffff" : "rgba(210,220,235,0.68)";
          b.style.transform = `scale(${1 + near * 0.09})`;
        });

        const sdf = (px, py) => {
          const tShape = sdCapsuleH(px, py, CX, CY, 114, 24);
          const lens = sdCapsuleH(px, py, x, CY, 16 + stretch, 21 + bulge);
          return smin(tShape, lens, 18);
        };
        glass.render(sdf, { tint: [15, 19, 28], glow: [148, 210, 255], glowAmt: clamp(0.18 + speed * 0.002, 0.18, 0.55), bounds: [24, CY - 40, W - 24, CY + 40] });
      };
    }

    /* ---------- 3. REACTION DOCK ---------- */
    else if (id === "react") {
      const orbDefs = [
        { label: "Heart", sym: "♥", col: "#fb7185", rgb: [244, 63, 94] },
        { label: "Fire", sym: "🔥", col: "#fb923c", rgb: [249, 115, 22] },
        { label: "Bolt", sym: "⚡", col: "#facc15", rgb: [234, 179, 8] },
        { label: "Spark", sym: "✦", col: "#c084fc", rgb: [168, 85, 247] },
        { label: "Star", sym: "★", col: "#38bdf8", rgb: [14, 165, 233] },
      ];
      let open = 1;
      let hot = 1;
      let count = 42;
      let reacted = false;
      const pSpr = new Spring(1, 160, 17);
      const flashSpr = new Spring(0, 140, 16);
      const orbY = CY - 48;
      const pillY = CY + 24;
      const orbXs = orbDefs.map((_, i) => CX + (i - 2) * 52);

      const pillBtn = document.createElement("button");
      pillBtn.type = "button";
      pillBtn.style.cssText = `all:unset;position:absolute;top:${pyPct(pillY)};left:50%;width:${((108 / W) * 100).toFixed(2)}%;height:${((44 / H) * 100).toFixed(2)}%;transform:translate(-50%,-50%);display:flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;font-size:15px;font-weight:700;color:#fff;font-variant-numeric:tabular-nums;`;
      const heartWrap = document.createElement("span");
      heartWrap.style.cssText = "display:grid;place-items:center;color:#fb7185;";
      heartWrap.innerHTML = ICON.heartOut;
      const countEl = document.createElement("span");
      countEl.textContent = String(count);
      pillBtn.append(heartWrap, countEl);
      pillBtn.onclick = () => {
        if (pSpr.target > 0.5) fireReaction(hot);
        else { pSpr.target = 1; flashSpr.target = 0; status.textContent = orbDefs[hot].label; timer = 0; }
      };

      const orbBtns = orbDefs.map((o, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.setAttribute("aria-label", `React with ${o.label}`);
        b.textContent = o.sym;
        b.style.cssText = `all:unset;position:absolute;width:36px;height:36px;display:grid;place-items:center;font-size:18px;color:${o.col};cursor:pointer;transition:transform 140ms,opacity 160ms;`;
        b.onpointerenter = () => { hot = i; status.textContent = o.label; Sound.click(); };
        b.onclick = () => fireReaction(i);
        return b;
      });

      const fireReaction = (i) => {
        hot = i;
        reacted = true;
        count += 1;
        countEl.textContent = String(count);
        heartWrap.innerHTML = ICON.heart;
        heartWrap.style.color = "#ffffff";
        pSpr.target = 0;
        flashSpr.snap(1);
        flashSpr.target = 0.65;
        status.textContent = `${orbDefs[i].label} +1`;
        particles.burst(CX, pillY, orbDefs[i].col, 14);
        Sound.chime();
        timer = 0;
      };

      ui.append(pillBtn, ...orbBtns);
      status.textContent = orbDefs[hot].label;

      frameFn = (dt) => {
        if (autoDemo) {
          timer += dt;
          if (pSpr.target > 0.5 && timer > 1.8) fireReaction((hot + 1) % 5);
          else if (pSpr.target < 0.5 && timer > 2.2) {
            pSpr.target = 1;
            flashSpr.target = 0;
            heartWrap.innerHTML = ICON.heartOut;
            heartWrap.style.color = "#fb7185";
            status.textContent = orbDefs[hot].label;
            timer = 0;
          }
        }
        const p = clamp(pSpr.step(dt, isReduced()), 0, 1.05);
        const flash = clamp(flashSpr.step(dt, isReduced()), 0, 1);

        const coords = orbDefs.map((_, i) => {
          const isHot = i === hot;
          const repel = i === hot ? 0 : ((i < hot ? -7 : 7) / Math.max(1, Math.abs(i - hot)));
          const ox = lerp(CX, orbXs[i] + repel, p);
          const oy = lerp(pillY, orbY - (isHot ? 9 : 0), p);
          const r = lerp(10, isHot ? 22 : 16.5, p);
          orbBtns[i].style.left = pxPct(ox);
          orbBtns[i].style.top = pyPct(oy);
          orbBtns[i].style.opacity = String(clamp(p * 1.4, 0, 1));
          orbBtns[i].style.transform = `translate(-50%,-50%) scale(${isHot ? 1.18 : 0.94})`;
          orbBtns[i].style.pointerEvents = p > 0.4 ? "auto" : "none";
          return { ox, oy, r };
        });

        const sdf = (px, py) => {
          let d = sdCapsuleH(px, py, CX, pillY, 34, 22);
          if (p > 0.04) {
            for (const c of coords) d = smin(d, sdCircle(px, py, c.ox, c.oy, c.r), 10 * clamp(1 - Math.abs(p - 0.35), 0.15, 1));
          }
          return d;
        };
        const ctx = glass.render(sdf, { tint: [22, 16, 26], glow: reacted ? [244, 63, 94] : orbDefs[hot].rgb, glowAmt: flash, bounds: [28, orbY - 34, W - 28, pillY + 34] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 4. FACE ID UNLOCK ---------- */
    else if (id === "biometric") {
      let state = 0; // 0 scanning, 1 unlocked
      const hwSpr = new Spring(38, 130, 17);
      const hhSpr = new Spring(38, 130, 17);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-label", "Run Face ID Unlock demo");
      btn.style.cssText = "all:unset;position:absolute;inset:0;cursor:pointer;";
      const iconEl = document.createElement("div");
      iconEl.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:34px;height:34px;display:grid;place-items:center;color:#e2e8f0;pointer-events:none;`;
      iconEl.innerHTML = ICON.face;
      const laser = document.createElement("div");
      laser.style.cssText = `position:absolute;left:50%;transform:translate(-50%,-50%);width:${((56 / W) * 100).toFixed(2)}%;height:2px;background:linear-gradient(90deg,transparent,#22d3ee,transparent);box-shadow:0 0 12px #22d3ee;pointer-events:none;`;
      const unlocked = document.createElement("div");
      unlocked.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);display:flex;align-items:center;gap:8px;font-size:15px;font-weight:700;color:#fff;opacity:0;pointer-events:none;white-space:nowrap;`;
      unlocked.innerHTML = ICON.check + "<span>Unlocked</span>";
      ui.append(iconEl, laser, unlocked, btn);

      const unlock = () => { state = 1; hwSpr.target = 86; hhSpr.target = 27; timer = 0; status.textContent = "Identity confirmed"; particles.burst(CX, CY, "#6ee7b7", 14); Sound.chime(); };
      const scan = () => { state = 0; hwSpr.target = 38; hhSpr.target = 38; timer = 0; status.textContent = "Scanning"; Sound.click(); };
      btn.onclick = () => (state === 0 ? unlock() : scan());
      status.textContent = "Scanning";

      frameFn = (dt, t) => {
        if (autoDemo) {
          timer += dt;
          if (state === 0 && timer > 2.0) unlock();
          else if (state === 1 && timer > 2.1) scan();
        }
        const hw = hwSpr.step(dt, isReduced());
        const hh = hhSpr.step(dt, isReduced());
        const prog = clamp((hw - 38) / 48, 0, 1);
        const scanY = CY + Math.sin(t * 5.8) * 20;
        const ripple = state === 0 ? Math.abs(Math.sin(t * 3.1)) * 4.5 : 0;

        iconEl.style.opacity = String(clamp(1 - prog * 1.9, 0, 1));
        laser.style.opacity = String(state === 0 ? 0.92 : 0);
        laser.style.top = pyPct(scanY);
        unlocked.style.opacity = String(clamp((prog - 0.52) / 0.4, 0, 1));

        const sdf = (px, py) => {
          let d = sdRoundBox(px, py, CX, CY, hw, hh, lerp(16, 27, prog));
          if (ripple > 0.25) d = smin(d, sdCircle(px, py, CX, scanY, 10 + ripple), 18);
          return d;
        };
        const ctx = glass.render(sdf, { tint: [15, 21, 30], glow: state === 1 ? [16, 185, 129] : [34, 211, 238], glowAmt: state === 1 ? prog : 0.28, bounds: [CX - 110, CY - 50, CX + 110, CY + 50] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 5. LIQUID RATING ---------- */
    else if (id === "rate") {
      let score = 4;
      let dragging = false;
      let rated = false;
      const wSpr = new Spring(106, 140, 18);
      const wxSpr = new Spring(CX + 46, 200, 18);
      const liftSpr = new Spring(0, 160, 15);
      const starXs = [-88, -44, 0, 44, 88].map((o) => CX + o);
      const wrap = document.createElement("div");
      wrap.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;width:${((236 / W) * 100).toFixed(2)}%;height:${((56 / H) * 100).toFixed(2)}%;transform:translate(-50%,-50%);display:flex;align-items:center;justify-content:center;cursor:ew-resize;`;
      const starEls = starXs.map((sx, i) => {
        const b = document.createElement("button");
        b.type = "button";
        b.setAttribute("aria-label", `Rate ${i + 1} of 5`);
        const relX = ((sx - (CX - 118)) / 236) * 100;
        b.style.cssText = `all:unset;position:absolute;left:${relX.toFixed(2)}%;top:50%;transform:translate(-50%,-50%);width:32px;height:32px;display:grid;place-items:center;cursor:pointer;transition:color 120ms,transform 100ms;`;
        b.innerHTML = ICON.starOut;
        b.onclick = () => { score = i + 1; wxSpr.target = starXs[i]; status.textContent = `${score} / 5`; Sound.click(); if (rated) { rated = false; wSpr.target = 106; } };
        wrap.appendChild(b);
        return b;
      });
      const pillLabel = document.createElement("div");
      pillLabel.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);display:flex;align-items:center;gap:7px;font-size:15px;font-weight:700;color:#fff;opacity:0;pointer-events:none;font-variant-numeric:tabular-nums;white-space:nowrap;`;
      pillLabel.innerHTML = `<span style="color:#fde047;display:grid;">${ICON.star}</span><span>5.0 · Rated</span>`;

      const commit = () => { rated = true; wSpr.target = 68; liftSpr.target = 0; pillLabel.querySelector("span:last-child").textContent = `${score}.0 · Rated`; status.textContent = "Thank you"; particles.burst(CX, CY, "#fbbf24", 12); Sound.chime(); timer = 0; };
      wrap.onpointerdown = (e) => { dragging = true; rated = false; wSpr.target = 106; liftSpr.target = 1; wrap.setPointerCapture(e.pointerId); };
      wrap.onpointermove = (e) => {
        if (!dragging) return;
        const rect = ui.getBoundingClientRect();
        const px = ((e.clientX - rect.left) / rect.width) * W;
        wxSpr.target = clamp(px, starXs[0], starXs[4]);
        score = clamp(Math.round((wxSpr.target - starXs[0]) / 44) + 1, 1, 5);
        status.textContent = `${score} / 5`;
      };
      wrap.onpointerup = () => { if (dragging) { dragging = false; commit(); } };
      ui.append(wrap, pillLabel);
      status.textContent = `${score} / 5`;

      frameFn = (dt) => {
        if (autoDemo && !dragging) {
          timer += dt;
          if (!rated) {
            const p = clamp(timer / 1.7, 0, 1);
            score = clamp(Math.floor(p * 5) + 1, 1, 5);
            wxSpr.target = lerp(starXs[0], starXs[4], p);
            liftSpr.target = 1;
            status.textContent = `${score} / 5`;
            if (timer > 1.85) commit();
          } else if (timer > 2.2) {
            rated = false;
            wSpr.target = 106;
            timer = 0;
          }
        }
        const hw = wSpr.step(dt, isReduced());
        const wx = wxSpr.step(dt, isReduced());
        const lift = clamp(liftSpr.step(dt, isReduced()), 0, 1.2);
        const ratedP = clamp((106 - hw) / 38, 0, 1);

        starEls.forEach((el, i) => {
          const dx = starXs[i] - wx;
          const wave = lift * Math.exp(-(dx * dx) / 900) * 5.2;
          const lit = i < score;
          el.innerHTML = lit ? ICON.star : ICON.starOut;
          el.style.color = lit ? "#fbbf24" : "rgba(226,232,240,0.42)";
          el.style.transform = `translate(-50%,-50%) translateY(${-wave.toFixed(2)}px) scale(${1 + wave * 0.03})`;
          el.style.opacity = String(clamp(1 - ratedP * 1.9, 0, 1));
        });
        pillLabel.style.opacity = String(clamp((ratedP - 0.55) / 0.35, 0, 1));

        const sdf = (px, py) => {
          const base = sdCapsuleH(px, py, CX, CY, hw, 25);
          if (lift < 0.05) return base;
          const dome = sdCircle(px, py, wx, CY - 9 * lift, 22 + 5 * lift);
          return smin(base, dome, 26);
        };
        const ctx = glass.render(sdf, { tint: [22, 18, 12], glow: [245, 158, 11], glowAmt: clamp(0.18 + ratedP * 0.72 + lift * 0.25, 0, 1), bounds: [24, CY - 46, W - 24, CY + 40] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 6. SPLIT CONFIRM ---------- */
    else if (id === "split") {
      let mode = 0; // 0 idle, 1 split, 2 deployed
      const sepSpr = new Spring(0, 150, 17);
      const neck = document.createElement("div");
      neck.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:${((56 / W) * 100).toFixed(2)}%;height:12px;border-radius:99px;background:radial-gradient(circle,rgba(110,231,183,0.7),transparent 72%);opacity:0;pointer-events:none;`;
      const mainBtn = document.createElement("button");
      mainBtn.type = "button";
      mainBtn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:${((164 / W) * 100).toFixed(2)}%;height:44px;display:flex;align-items:center;justify-content:center;gap:8px;font-size:14px;font-weight:700;color:#fff;cursor:pointer;white-space:nowrap;`;
      mainBtn.innerHTML = `<span style="color:#facc15;display:grid;">${ICON.bolt}</span><span>Deploy v2.4</span>`;
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.textContent = "Cancel";
      cancelBtn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:${pxPct(CX - 70)};transform:translate(-50%,-50%);width:${((104 / W) * 100).toFixed(2)}%;height:44px;display:grid;place-items:center;font-size:13px;font-weight:650;color:#e2e8f0;cursor:pointer;opacity:0;pointer-events:none;`;
      const okBtn = document.createElement("button");
      okBtn.type = "button";
      okBtn.textContent = "Confirm";
      okBtn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:${pxPct(CX + 70)};transform:translate(-50%,-50%);width:${((104 / W) * 100).toFixed(2)}%;height:44px;display:grid;place-items:center;font-size:13px;font-weight:700;color:#fff;cursor:pointer;opacity:0;pointer-events:none;`;
      ui.append(neck, mainBtn, cancelBtn, okBtn);

      const toSplit = () => { mode = 1; sepSpr.target = 70; status.textContent = "Confirm deploy?"; Sound.whoosh(); timer = 0; };
      const toDone = () => { mode = 2; sepSpr.target = 0; status.textContent = "Release shipped"; particles.burst(CX, CY, "#6ee7b7", 14); Sound.chime(); timer = 0; };
      const toIdle = () => { mode = 0; sepSpr.target = 0; status.textContent = "Ready"; mainBtn.innerHTML = `<span style="color:#facc15;display:grid;">${ICON.bolt}</span><span>Deploy v2.4</span>`; timer = 0; };
      mainBtn.onclick = () => (mode === 0 ? toSplit() : mode === 2 ? toIdle() : null);
      cancelBtn.onclick = () => { toIdle(); Sound.click(); };
      okBtn.onclick = toDone;
      status.textContent = "Ready";

      frameFn = (dt) => {
        if (autoDemo) {
          timer += dt;
          if (mode === 0 && timer > 1.4) toSplit();
          else if (mode === 1 && timer > 2.0) toDone();
          else if (mode === 2 && timer > 2.0) toIdle();
        }
        const sep = Math.max(0, sepSpr.step(dt, isReduced()));
        const frac = clamp(sep / 70, 0, 1);
        const k = lerp(30, 5.5, smoothstep(0.36, 0.88, frac));

        neck.style.opacity = String(Math.sin(frac * Math.PI) * 0.85);
        cancelBtn.style.opacity = String(clamp((frac - 0.35) / 0.5, 0, 1));
        okBtn.style.opacity = String(clamp((frac - 0.35) / 0.5, 0, 1));
        cancelBtn.style.pointerEvents = mode === 1 ? "auto" : "none";
        okBtn.style.pointerEvents = mode === 1 ? "auto" : "none";
        mainBtn.style.opacity = String(clamp(1 - frac * 2, 0, 1));
        if (mode === 2 && frac < 0.2) mainBtn.innerHTML = `${ICON.check}<span>Deployed</span>`;

        const sdf = (px, py) => {
          const hw = lerp(60, 32, frac);
          const left = sdCapsuleH(px, py, CX - sep, CY, hw, 24);
          const right = sdCapsuleH(px, py, CX + sep, CY, hw, 24);
          return smin(left, right, k);
        };
        const glowAmt = mode === 2 ? 0.92 : frac * 0.55;
        const ctx = glass.render(sdf, { tint: [15, 22, 24], glow: [16, 185, 129], glowAmt, bounds: [18, CY - 40, W - 18, CY + 40] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 7. LIVE DOWNLOAD ---------- */
    else if (id === "download") {
      const CIRC = 2 * Math.PI * 22;
      let phase = 0; // 0 idle, 1 downloading, 2 saved
      let prog = 0;
      const hwSpr = new Spring(72, 140, 18);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-label", "Start Live Download demo");
      btn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:${((196 / W) * 100).toFixed(2)}%;height:56px;display:flex;align-items:center;justify-content:center;gap:8px;font-size:14px;font-weight:650;color:#fff;cursor:pointer;white-space:nowrap;`;
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("width", "60");
      svg.setAttribute("height", "60");
      svg.setAttribute("viewBox", "0 0 60 60");
      svg.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%) rotate(-90deg);opacity:0;pointer-events:none;`;
      svg.innerHTML = `<circle cx="30" cy="30" r="22" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="3.5"/><circle cx="30" cy="30" r="22" fill="none" stroke="#22d3ee" stroke-width="3.5" stroke-linecap="round" stroke-dasharray="${CIRC.toFixed(1)}" stroke-dashoffset="${CIRC.toFixed(1)}"/>`;
      const ring = svg.querySelectorAll("circle")[1];
      const pctEl = document.createElement("span");
      pctEl.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);font-size:13px;font-weight:700;color:#e0f2fe;opacity:0;pointer-events:none;font-variant-numeric:tabular-nums;`;
      ui.append(svg, pctEl, btn);

      const start = () => { phase = 1; prog = 0; hwSpr.target = 0; status.textContent = "Downloading"; btn.style.opacity = "0"; Sound.whoosh(); timer = 0; };
      const done = () => { phase = 2; hwSpr.target = 64; status.textContent = "Checksum OK"; btn.innerHTML = `${ICON.check}<span>Saved · 48 MB</span>`; btn.style.opacity = "1"; particles.burst(CX, CY, "#6ee7b7", 14); Sound.chime(); timer = 0; };
      const reset = () => { phase = 0; hwSpr.target = 72; status.textContent = "Ready"; btn.innerHTML = `${ICON.dl}<span>Download · 48 MB</span>`; btn.style.opacity = "1"; timer = 0; };
      btn.onclick = () => (phase === 0 ? start() : phase === 2 ? reset() : null);
      reset();

      frameFn = (dt, t) => {
        if (phase === 1) {
          prog = clamp(prog + dt * 0.56, 0, 1);
          ring.setAttribute("stroke-dashoffset", String(CIRC * (1 - prog)));
          pctEl.textContent = `${Math.round(prog * 100)}%`;
          if (prog >= 1) done();
        } else if (autoDemo) {
          timer += dt;
          if (phase === 0 && timer > 1.3) start();
          else if (phase === 2 && timer > 2.2) reset();
        }
        const hw = Math.max(0, hwSpr.step(dt, isReduced()));
        const isOrb = phase === 1;
        svg.style.opacity = isOrb ? "1" : "0";
        pctEl.style.opacity = isOrb ? "1" : "0";
        const wave = isOrb ? Math.abs(Math.sin(t * 4.4)) : 0;
        const dropY = CY + 22 + wave * 14;
        const dropR = wave * 8.5;

        const sdf = (px, py) => {
          let d = sdCapsuleH(px, py, CX, CY, hw, isOrb ? 31 : 25);
          if (dropR > 1.2) d = smin(d, sdCircle(px, py, CX, dropY, dropR), 16);
          return d;
        };
        const glow = phase === 2 ? [16, 185, 129] : [34, 211, 238];
        const ctx = glass.render(sdf, { tint: [14, 20, 28], glow, glowAmt: phase === 2 ? 0.9 : isOrb ? 0.48 : 0.08, bounds: [CX - 110, CY - 46, CX + 110, CY + 54] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 8. MAGNETIC SAVE ---------- */
    else if (id === "bookmark") {
      let saved = false;
      const pullSpr = new Spring(0, 170, 14);
      const tagSpr = new Spring(0, 140, 17);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:${((124 / W) * 100).toFixed(2)}%;height:44px;display:flex;align-items:center;justify-content:center;gap:8px;font-size:14px;font-weight:700;color:#fff;cursor:pointer;white-space:nowrap;`;
      const tag = document.createElement("div");
      tag.style.cssText = `position:absolute;top:${pyPct(CY)};left:${pxPct(CX + 64)};transform:translate(-50%,-50%);display:flex;align-items:center;gap:6px;font-size:13px;font-weight:600;color:#e2e8f0;opacity:0;pointer-events:none;white-space:nowrap;`;
      tag.innerHTML = `<span style="width:7px;height:7px;border-radius:50%;background:#facc15;box-shadow:0 0 8px #facc15;"></span><span>Design</span>`;
      ui.append(btn, tag);

      const toggle = () => {
        saved = !saved;
        if (saved) {
          pullSpr.snap(1.0);
          pullSpr.target = 0;
          tagSpr.target = 1;
          btn.innerHTML = `<span style="color:#fde047;display:grid;">${ICON.bookmarkFill}</span><span>Saved</span>`;
          status.textContent = "Added to collection";
          particles.burst(CX + 56, CY, "#c084fc", 12);
          Sound.chime();
        } else {
          tagSpr.target = 0;
          btn.innerHTML = `${ICON.bookmark}<span>Save</span>`;
          status.textContent = "Bookmark study";
          Sound.click();
        }
        timer = 0;
      };
      btn.innerHTML = `${ICON.bookmark}<span>Save</span>`;
      btn.onclick = toggle;
      status.textContent = "Bookmark study";

      frameFn = (dt) => {
        if (autoDemo) {
          timer += dt;
          if (!saved && timer > 1.5) toggle();
          else if (saved && timer > 2.4) toggle();
        }
        const pull = clamp(pullSpr.step(dt, isReduced()), 0, 1.15);
        const tp = clamp(tagSpr.step(dt, isReduced()), 0, 1);
        const pillCx = lerp(CX, CX - 56, tp);
        const tx = lerp(CX + 12, CX + 64, tp);
        btn.style.left = pxPct(pillCx);
        tag.style.left = pxPct(tx);
        tag.style.opacity = String(clamp((tp - 0.4) / 0.45, 0, 1));

        const sdf = (px, py) => {
          let d = sdCapsuleH(px, py, pillCx, CY, 36, 24);
          if (pull > 0.08) d = smin(d, sdCircle(px, py, pillCx, CY + 22 + pull * 16, 13 * pull + 3), 18);
          if (tp > 0.04) d = smin(d, sdRoundBox(px, py, tx, CY, 44 * tp + 6, 21, 18), lerp(28, 7, smoothstep(0.4, 0.9, tp)));
          return d;
        };
        const ctx = glass.render(sdf, { tint: [22, 16, 30], glow: [139, 92, 246], glowAmt: tp * 0.85, bounds: [24, CY - 40, W - 24, CY + 54] });
        particles.draw(ctx, dt, isReduced());
      };
    }

    /* ---------- 9. DYNAMIC CALL ---------- */
    else if (id === "call") {
      let state = 1; // 1 connected, 0 ended
      let elapsed = 1;
      const orbSpr = new Spring(1, 150, 17);
      const chamber = document.createElement("div");
      chamber.style.cssText = `position:absolute;top:${pyPct(CY)};left:${pxPct(CX - 35)};transform:translate(-50%,-50%);width:${((160 / W) * 100).toFixed(2)}%;height:44px;display:flex;align-items:center;justify-content:center;gap:9px;font-size:13px;font-weight:700;color:#fff;pointer-events:none;font-variant-numeric:tabular-nums;white-space:nowrap;`;
      const waveBars = `<span style="display:inline-flex;align-items:center;gap:2.5px;height:16px;">${[0, 1, 2, 3, 4].map(() => `<i style="width:2.5px;height:8px;border-radius:2px;background:#34d399;display:block;"></i>`).join("")}</span>`;
      chamber.innerHTML = `<span style="width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 10px #34d399;"></span>${waveBars}<span class="og-call-t">0:01</span>`;
      const bars = chamber.querySelectorAll("i");
      const timeEl = chamber.querySelector(".og-call-t");
      const endBtn = document.createElement("button");
      endBtn.type = "button";
      endBtn.setAttribute("aria-label", "End or restart call demo");
      endBtn.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:${pxPct(CX + 100)};transform:translate(-50%,-50%);width:42px;height:42px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#fb7185,#e11d48 65%,#881337);box-shadow:0 0 22px rgba(244,63,94,0.65),inset 0 1px 1px rgba(255,255,255,0.45);display:grid;place-items:center;color:#fff;cursor:pointer;`;
      endBtn.innerHTML = ICON.phoneDown;
      const ended = document.createElement("div");
      ended.style.cssText = `position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);display:flex;align-items:center;gap:8px;font-size:13px;font-weight:700;color:#e2e8f0;opacity:0;pointer-events:none;font-variant-numeric:tabular-nums;white-space:nowrap;`;
      ended.innerHTML = `<span style="width:7px;height:7px;border-radius:50%;background:#ef4444;box-shadow:0 0 8px #ef4444;"></span><span>Ended · 0:03</span>`;
      const reopen = document.createElement("button");
      reopen.type = "button";
      reopen.setAttribute("aria-label", "Restart call demo");
      reopen.style.cssText = `all:unset;position:absolute;top:${pyPct(CY)};left:50%;transform:translate(-50%,-50%);width:140px;height:44px;cursor:pointer;display:none;`;
      ui.append(chamber, endBtn, ended, reopen);

      const hangup = () => {
        state = 0;
        orbSpr.target = 0;
        const sec = String(Math.floor(elapsed)).padStart(2, "0");
        ended.querySelector("span:last-child").textContent = `Ended · 0:${sec}`;
        status.textContent = "Call ended";
        reopen.style.display = "block";
        endBtn.style.pointerEvents = "none";
        Sound.click();
        timer = 0;
      };
      const restart = () => {
        state = 1;
        elapsed = 1;
        orbSpr.target = 1;
        status.textContent = "Aria · Connected";
        reopen.style.display = "none";
        endBtn.style.pointerEvents = "auto";
        Sound.whoosh();
        timer = 0;
      };
      endBtn.onclick = hangup;
      reopen.onclick = restart;
      status.textContent = "Aria · Connected";

      frameFn = (dt, t) => {
        if (state === 1) {
          elapsed += dt;
          timeEl.textContent = `0:${String(Math.floor(elapsed)).padStart(2, "0")}`;
          bars.forEach((b, i) => {
            const h = isReduced() ? 9 : 4 + Math.abs(Math.sin(t * 7.2 + i * 0.9)) * 12;
            b.style.height = `${h.toFixed(1)}px`;
          });
        }
        if (autoDemo) {
          timer += dt;
          if (state === 1 && timer > 3.2) hangup();
          else if (state === 0 && timer > 2.2) restart();
        }
        const orb = clamp(orbSpr.step(dt, isReduced()), 0, 1.05);
        const pillCx = lerp(CX, CX - 35, orb);
        const hw = lerp(48, 60, orb);
        const breathe = state === 1 && !isReduced() ? Math.sin(t * 2.8) * 1.6 : 0;
        const orbX = lerp(CX, CX + 100, orb);
        const k = lerp(24, 6, smoothstep(0.4, 0.85, orb));

        chamber.style.opacity = String(clamp(orb * 1.45, 0, 1));
        endBtn.style.opacity = String(clamp((orb - 0.25) / 0.6, 0, 1));
        endBtn.style.left = pxPct(orbX);
        chamber.style.left = pxPct(pillCx);
        ended.style.opacity = String(clamp(1 - orb * 2.1, 0, 1));

        const sdf = (px, py) => {
          let d = sdCapsuleH(px, py, pillCx, CY, hw, 24 + breathe);
          if (orb > 0.05) d = smin(d, sdCircle(px, py, orbX, CY, 22 * orb), k);
          return d;
        };
        glass.render(sdf, { tint: [12, 22, 18], glow: state === 1 ? [16, 185, 129] : [239, 68, 68], glowAmt: state === 1 ? 0.56 : 0.14, bounds: [20, CY - 40, W - 20, CY + 40] });
      };
    }

    const tick = (now) => {
      if (!alive) return;
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      frameFn(dt, now / 1000);
      rafId = requestAnimationFrame(tick);
    };
    rafId = requestAnimationFrame(tick);

    return {
      destroy() {
        alive = false;
        cancelAnimationFrame(rafId);
      },
    };
  }

  global.OpticalGlass = {
    SPECS,
    Sound,
    mountWidget,
    math: { clamp, lerp, smoothstep, seg, sdCircle, sdRoundBox, sdCapsuleH, smin, Spring },
  };
})(window);
