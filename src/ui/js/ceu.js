// Peregrino DNS - painel do céu com o falcão animado
/* =================================================================== */
/*  Céu com o falcão (canvas)                                          */
/* =================================================================== */
const Sky = (() => {
  const cv = document.getElementById('sky'), cx = cv.getContext('2d');
  let W = 0, H = 0, dpr = 1, t = 0;
  let mode = 'idle';               // idle | test | leave | enter
  let stars = [], parts = [], pos = null, speed = 0.4;
  const ang = Math.PI / 2 - .14;    // falcão voando para a direita, levemente subindo
  const dir = { x: Math.sin(ang), y: -Math.cos(ang) };

  function resize() {
    dpr = window.devicePixelRatio || 1;
    W = cv.clientWidth; H = cv.clientHeight;
    cv.width = W * dpr; cv.height = H * dpr;
    cx.setTransform(dpr, 0, 0, dpr, 0, 0); bg = null;
    stars = Array.from({ length: 110 }, () => ({
      x: Math.random() * W, y: Math.random() * H, r: Math.random() * 1.3 + .3,
      s: Math.random() * .9 + .3, p: Math.random() * 6.28 }));
    pos = null;
  }
  let prog = 0;
  // parado: no começo do painel, em cima do texto; no teste: avança junto com o progresso
  const restX = () => 26 + BIRD_W / 2;
  const home = () => mode === 'test'
    ? { x: restX() + (W * .80 - restX()) * prog, y: H * .43 }
    : { x: restX(), y: H * .43 };

  function sparkle(x, y, r, a) {
    cx.save(); cx.globalAlpha = a; cx.fillStyle = '#c7d7ff';
    cx.shadowColor = '#9db8ff'; cx.shadowBlur = 10;
    cx.beginPath();
    cx.moveTo(x, y - r); cx.quadraticCurveTo(x, y, x + r, y); cx.quadraticCurveTo(x, y, x, y + r);
    cx.quadraticCurveTo(x, y, x - r, y); cx.quadraticCurveTo(x, y, x, y - r); cx.fill();
    cx.restore();
  }

  // fundo: usa ui/fundo.png se existir; senão desenha Via Láctea e planetas
  const BGIMG = new Image(); BGIMG.onload = () => { bg = null; }; BGIMG.src = 'imagens/fundo.png';
  let bg = null;
  function buildBg() {
    bg = document.createElement('canvas'); bg.width = W * dpr; bg.height = H * dpr;
    const c = bg.getContext('2d'); c.scale(dpr, dpr);
    if (BGIMG.complete && BGIMG.naturalWidth) {
      const s = Math.max(W / BGIMG.naturalWidth, H / BGIMG.naturalHeight);
      const w = BGIMG.naturalWidth * s, h = BGIMG.naturalHeight * s;
      const FOCUS = .40;                                         // parte da imagem que fica no meio do painel
      const y = Math.min(0, Math.max(H - h, H / 2 - FOCUS * h));
      c.drawImage(BGIMG, (W - w) / 2, y, w, h);
      const sh = c.createLinearGradient(0, 0, W * .55, 0);       // escurece onde tem texto
      sh.addColorStop(0, 'rgba(6,10,20,.55)'); sh.addColorStop(1, 'rgba(6,10,20,0)');
      c.fillStyle = sh; c.fillRect(0, 0, W, H);
      return;
    }
    let g = c.createLinearGradient(0, 0, W, 0);
    g.addColorStop(0, '#070b16'); g.addColorStop(.55, '#0e1430'); g.addColorStop(1, '#1a1240');
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    // Via Láctea: faixa diagonal de luz e poeira de estrelas
    c.save(); c.translate(W * .55, H * .5); c.rotate(-.32);
    for (const [w, col] of [[150, 'rgba(120,110,200,.10)'], [90, 'rgba(170,160,230,.10)'], [40, 'rgba(230,220,255,.10)']]) {
      const b = c.createLinearGradient(0, -w, 0, w);
      b.addColorStop(0, 'rgba(0,0,0,0)'); b.addColorStop(.5, col); b.addColorStop(1, 'rgba(0,0,0,0)');
      c.fillStyle = b; c.fillRect(-W, -w, W * 2, w * 2);
    }
    for (let i = 0; i < 1400; i++) {
      const x = (Math.random() - .5) * W * 2, y = (Math.random() + Math.random() + Math.random() - 1.5) * 38;
      c.fillStyle = `rgba(${200 + Math.random() * 55 | 0},${200 + Math.random() * 55 | 0},255,${Math.random() * .5})`;
      c.fillRect(x, y, Math.random() < .9 ? .8 : 1.4, Math.random() < .9 ? .8 : 1.4);
    }
    c.restore();
    // nebulosas
    for (const [x, y, r, col] of [[W * .62, H * .45, 240, '90,110,255,.22'], [W * .92, H * .2, 260, '160,80,255,.22']]) {
      const n = c.createRadialGradient(x, y, 0, x, y, r);
      n.addColorStop(0, `rgba(${col})`); n.addColorStop(1, 'rgba(0,0,0,0)');
      c.fillStyle = n; c.fillRect(0, 0, W, H);
    }
    // planeta grande (canto direito, cortado pela borda)
    const px = W * .88, py = H * 1.18, pr = 150;
    c.save(); c.shadowColor = 'rgba(120,150,255,.6)'; c.shadowBlur = 30;
    g = c.createRadialGradient(px - 60, py - 90, 10, px, py, pr);
    g.addColorStop(0, '#7f8fe8'); g.addColorStop(.45, '#3b3f9c'); g.addColorStop(1, '#120f35');
    c.fillStyle = g; c.beginPath(); c.arc(px, py, pr, 0, 6.283); c.fill(); c.restore();
    c.save(); c.beginPath(); c.arc(px, py, pr, 0, 6.283); c.clip();
    for (let i = 0; i < 6; i++) {                                    // faixas de nuvem
      c.strokeStyle = `rgba(200,210,255,${.05 + Math.random() * .06})`; c.lineWidth = 6 + Math.random() * 10;
      c.beginPath(); c.ellipse(px, py - 40 + i * 22, pr * 1.2, 18, -.15, Math.PI, 2 * Math.PI); c.stroke();
    }
    c.restore();
    c.strokeStyle = 'rgba(150,180,255,.45)'; c.lineWidth = 2;          // atmosfera
    c.beginPath(); c.arc(px, py, pr + 1, Math.PI * 1.05, Math.PI * 1.95); c.stroke();
    // planeta com anel (esquerda, pequeno)
    const qx = W * .32, qy = H * .3, qr = 16;
    c.save(); c.translate(qx, qy); c.rotate(-.35);
    c.strokeStyle = 'rgba(230,190,140,.55)'; c.lineWidth = 2.5;
    c.beginPath(); c.ellipse(0, 0, qr * 2.1, qr * .55, 0, Math.PI, 2 * Math.PI); c.stroke();
    g = c.createRadialGradient(-6, -6, 2, 0, 0, qr);
    g.addColorStop(0, '#f3d3a3'); g.addColorStop(.6, '#b27a4a'); g.addColorStop(1, '#3d2414');
    c.fillStyle = g; c.beginPath(); c.arc(0, 0, qr, 0, 6.283); c.fill();
    c.beginPath(); c.ellipse(0, 0, qr * 2.1, qr * .55, 0, 0, Math.PI); c.stroke();
    c.restore();
    // planetinha azul distante
    g = c.createRadialGradient(W * .78 - 3, H * .2 - 3, 1, W * .78, H * .2, 7);
    g.addColorStop(0, '#bfe3ff'); g.addColorStop(1, '#1d4f8f');
    c.fillStyle = g; c.beginPath(); c.arc(W * .78, H * .2, 7, 0, 6.283); c.fill();
  }

  function background() {
    if (!bg || bg.width !== Math.round(W * dpr)) buildBg();
    cx.drawImage(bg, 0, 0, W, H);
    if (BGIMG.naturalWidth) return;
    sparkle(W * .17, H * .2, 6, .6 + .3 * Math.sin(t / 30));
    sparkle(W * .45, H * .12, 4, .5 + .4 * Math.sin(t / 25 + 1));
  }

  function drawStars() {
    const fast = speed > 1.5;
    for (const s of stars) {
      s.x -= dir.x * s.s * speed; s.y -= dir.y * s.s * speed;
      if (s.x < -20 || s.y > H + 20) {
        if (Math.random() < .5) { s.x = Math.random() * (W + 80); s.y = -10; }
        else { s.x = W + 10; s.y = Math.random() * H; }
      }
      if (fast) {
        const L = s.s * speed * 3;
        const g = cx.createLinearGradient(s.x, s.y, s.x + dir.x * L, s.y + dir.y * L);
        g.addColorStop(0, 'rgba(170,190,255,.7)'); g.addColorStop(1, 'rgba(170,190,255,0)');
        cx.strokeStyle = g; cx.lineWidth = s.r;
        cx.beginPath(); cx.moveTo(s.x, s.y); cx.lineTo(s.x + dir.x * L, s.y + dir.y * L); cx.stroke();
      } else {
        if (BGIMG.naturalWidth && s.y > H * .45) continue;   // sem estrelas em cima das nuvens
        const a = .35 + .65 * (.5 + .5 * Math.sin(t / 22 + s.p));
        cx.fillStyle = `rgba(200,215,255,${a * .8})`;
        cx.beginPath(); cx.arc(s.x, s.y, s.r, 0, 6.283); cx.fill();
      }
    }
  }

  const BIRD = new Image(); BIRD.src = 'imagens/falcao.png';
  const BIRD_W = 135;
  const WINGS = new Image(); WINGS.src = 'imagens/falcao_asas.png';
  const WING_FRAMES = 6;                                       // quadros da batida de asas
  let flap = 1, flapping = false, burst = 0, glideWait = 60;

  function bird(x, y, fast) {
    const w = BIRD_W, h = w * BIRD.naturalHeight / BIRD.naturalWidth;
    const tilt = -(Math.PI / 2 - ang) + Math.sin(t / 30) * (fast ? .02 : .05);
    // rastros de vento saindo das pontas das asas
    cx.save(); cx.translate(x, y); cx.rotate(tilt);
    const L = fast ? 160 : 60, a = fast ? .45 : .18;
    for (const [ox, oy] of [[-w * .36, -h * .42], [-w * .44, h * .18], [w * .1, -h * .48]]) {
      const g = cx.createLinearGradient(ox, oy, ox - L, oy);
      g.addColorStop(0, `rgba(225,230,255,${a})`); g.addColorStop(1, 'rgba(225,230,255,0)');
      cx.strokeStyle = g; cx.lineWidth = 1.6;
      cx.beginPath(); cx.moveTo(ox, oy); cx.quadraticCurveTo(ox - L * .5, oy + 4, ox - L, oy + 2); cx.stroke();
    }
    cx.shadowColor = 'rgba(140,150,255,.6)'; cx.shadowBlur = 24;
    if (WINGS.complete && WINGS.naturalWidth) {
      // Pássaro de verdade: bate as asas rápido (≈5 por segundo) e plana entre as batidas.
      const GLIDE = 1;                                          // quadro com as asas abertas na horizontal
      if (fast || mode === 'leave' || mode === 'enter') { flapping = true; burst = 99; }
      else if (burst > 2) burst = 2;                            // voltou a ficar parado: termina a batida e plana
      else if (!flapping && --glideWait <= 0) { flapping = true; burst = 2; }   // de vez em quando dá duas batidas
      let f0 = GLIDE, f1 = GLIDE, mix = 0;
      if (flapping) {
        const prev = flap;
        flap += mode === 'leave' ? .6 : .45;                    // ≈27 quadros por segundo
        if (Math.floor(flap / WING_FRAMES) > Math.floor(prev / WING_FRAMES)) burst--;   // completou uma batida
        if (burst <= 0 && Math.floor(flap) % WING_FRAMES === GLIDE) {
          flapping = false; glideWait = 120 + Math.random() * 120; flap = GLIDE;     // volta a planar
        }
        f0 = Math.floor(flap) % WING_FRAMES; f1 = (f0 + 1) % WING_FRAMES; mix = flap % 1;
      }
      const fw = WINGS.naturalWidth / WING_FRAMES, fh = WINGS.naturalHeight;
      const lift = flapping ? Math.sin(flap / WING_FRAMES * 6.283) * 2 : Math.sin(t / 40) * 1.5;
      const dw = w * 760 / 720, dh = dw * fh / fw;              // quadro tem margem em volta do falcão
      const X = -dw / 2, Y = -dh * .535 - lift;
      // mistura o quadro atual com o próximo: suaviza a batida (efeito de movimento)
      cx.drawImage(WINGS, f0 * fw, 0, fw, fh, X, Y, dw, dh);
      if (mix > .05) {
        cx.shadowBlur = 0; cx.globalAlpha = mix * .85;
        cx.drawImage(WINGS, f1 * fw, 0, fw, fh, X, Y, dw, dh);
        cx.globalAlpha = 1;
      }
    } else {
      cx.drawImage(BIRD, -w / 2, -h / 2, w, h);
    }
    cx.restore();
    // ar deslocado (partículas claras atrás)
    const n = fast ? 3 : 1;
    for (let i = 0; i < n; i++) {
      parts.push({ x: x - dir.x * w * .45 + (Math.random() - .5) * 30, y: y - dir.y * w * .45 + (Math.random() - .5) * h * .6,
        vx: -dir.x * (1 + Math.random() * speed * .6), vy: -dir.y * (1 + Math.random() * speed * .6) + (Math.random() - .5) * .4,
        l: .69, r: 2 + Math.random() * 3, air: true });
    }
  }

  // desenha o falcão (fast = batendo as asas rápido)
  function rocket(x, y, thrust) {
    if (BIRD.complete && BIRD.naturalWidth) bird(x, y, thrust > 1);
  }

  function drawParts() {
    for (const p of parts) { p.x += p.vx; p.y += p.vy; p.vx *= .985; p.vy *= .985; p.l -= .016; p.r += .32; }
    parts = parts.filter(p => p.l > 0);
    // fumaça (normal)
    for (const p of parts) {
      if (p.l > .78) continue;
      const a = Math.min(p.l, .78) * (p.air ? .22 : .32);
      const g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      g.addColorStop(0, p.air ? `rgba(225,228,255,${a})` : `rgba(150,155,170,${a})`); g.addColorStop(1, 'rgba(200,205,240,0)');
      cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, p.r, 0, 6.283); cx.fill();
    }
    // fogo (somando luz)
    cx.save(); cx.globalCompositeOperation = 'lighter';
    for (const p of parts) {
      if (p.l <= .7) continue;
      const k = (p.l - .7) / .3;
      const g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      g.addColorStop(0, `rgba(255,${150 + 80 * k | 0},${60 + 80 * k | 0},${.55 * k})`);
      g.addColorStop(1, 'rgba(255,90,30,0)');
      cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, p.r, 0, 6.283); cx.fill();
    }
    cx.restore();
  }

  function frame() {
    if (W !== cv.clientWidth || H !== cv.clientHeight) resize();
    t++;
    const target = mode === 'test' ? 6 : mode === 'leave' ? 14 : .4;
    speed += (target - speed) * .06;
    background(); drawStars(); drawParts();
    const h = home();
    if (!pos) pos = { ...h };
    if (mode === 'leave') {
      pos.x += dir.x * 14; pos.y += dir.y * 14;
      if (pos.y < -80 || pos.x > W + 120) { mode = 'enter'; const r = home(); pos = { x: -BIRD_W, y: r.y + 30 }; }
    } else {
      const e = mode === 'test' ? .035 : .05;
      pos.x += (h.x - pos.x) * e; pos.y += (h.y - pos.y) * e;
      if (mode === 'enter' && Math.abs(pos.x - h.x) < 2) mode = 'idle';
    }
    const bob = Math.sin(t / 26) * (mode === 'idle' ? 5 : 1.5);
    const shake = mode === 'test' ? (Math.random() - .5) * 1.4 : 0;
    rocket(pos.x + shake, pos.y + bob, mode === 'idle' ? .55 : 1.25);
  }
  let raf = 0, paused = false;
  function tick() {
    raf = 0;
    if (paused || document.hidden) return;
    frame();
    raf = requestAnimationFrame(tick);
  }
  function setPaused(v) {
    paused = !!v;
    if (!paused && !document.hidden && !raf) raf = requestAnimationFrame(tick);
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !paused && !raf) raf = requestAnimationFrame(tick);
  });
  raf = requestAnimationFrame(tick);
  return { set: m => { mode = m; if (m === 'test') prog = 0; }, progress: p => { prog = p; }, pause: setPaused };
})();
