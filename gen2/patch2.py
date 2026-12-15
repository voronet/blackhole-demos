import re, sys
f = 'gen2/blackhole2a_nav.html'
t = open(f, encoding='utf-8').read()

def rep(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit('Anchor mismatch (%d found, %d expected): %s' % (n, count, old[:80]))
    t = t.replace(old, new)

def rrep(pat, new, count=1, flags=0):
    global t
    m = re.findall(pat, t, flags)
    if len(m) != count:
        sys.exit('Regex mismatch (%d found): %s' % (len(m), pat[:80]))
    t = re.sub(pat, lambda _m: new if isinstance(new, str) else new(_m), t, flags=flags)

# --- opacity setting ---
rep('#navfull.on{opacity:.5}', '#navfull.on{opacity:var(--navop,.5)}')
rep('<div class="slab"><span>short</span><span>long</span></div>',
    '''<div class="slab"><span>short</span><span>long</span></div>
  <div class="row"><span>Steering overlay opacity</span><span class="val" id="v-navop">0.50</span></div>
  <input type="range" id="s-navop" min="0.1" max="1" step="0.05" value="0.5">''')
rep("bindSlider('s-traj',  'v-traj',  x => { params.trajOrbits = x; });",
    "bindSlider('s-traj',  'v-traj',  x => { params.trajOrbits = x; });\n"
    "bindSlider('s-navop', 'v-navop', x => { document.documentElement.style.setProperty('--navop', x); });")

# --- remove zoom (overlay is locked to the camera FOV) ---
rep('<kbd>N</kbd> full nav &nbsp; <kbd>+</kbd><kbd>&minus;</kbd> / wheel zoom', '<kbd>N</kbd> steering overlay')
rep('trajOrbits:2.0, full:false, fullZoom:1.0 };', 'trajOrbits:2.0, full:false };')
rep("if (k === '+' || k === '='){ params.fullZoom = clamp(params.fullZoom / 1.15, 0.2, 6); }", '')
rep("if (k === '-' || k === '_'){ params.fullZoom = clamp(params.fullZoom * 1.15, 0.2, 6); }", '')
rep('if (params.full) params.fullZoom = clamp(params.fullZoom * Math.exp(e.deltaY * 0.001), 0.2, 6);', '')

# --- camera: identical to the probe's real camera, but no lensing / aberration ---
rep('if (full) viewDist = Math.max(3 * S.rs, 1.9 * D) * params.fullZoom;', 'if (full) viewDist = Math.max(D, S.rs);')
rep('tgt = [0, 0, 0];', '')
rep('eye = V.add(V.mul(hd, Math.sin(0.95) * viewDist), [0, Math.cos(0.95) * viewDist, 0]);', '')
rep('const cam = makeCam(eye, tgt, worldUp, full ? 60 : 78, w, h);',
    'const cam = full ? { eye:p, fwd:camFwd, right:camRight, up:camUp, f:(h*0.5)/FOV_SCALE, w, h, eps:0.05*S.rs }\n'
    '                   : makeCam(eye, p, worldUp, 78, w, h);')
rrep(r'const eps\s*=\s*cam\.f \* 0\.02;', 'const eps = cam.eps !== undefined ? cam.eps : cam.f * 0.02;', 2)

# --- declutter in first-person mode ---
rep('const hh = viewDist * 0.55;', 'const hh = full ? 0 : viewDist * 0.55;')
rep('const pc = projPt(cam, [0,0,0]);', 'const pc = full ? null : projPt(cam, [0,0,0]);')
rrep(r"(const foot = \[p\[0\], 0, p\[2\]\];.*?mctx\.fillText\('Z ' \+ zs \+ ' rs', ml\[0\] \+ dpr\*4, ml\[1\]\);\s*\})",
     lambda m: 'if (!full){ ' + m.group(1) + ' }', 1, re.S)
rep('for (let i=0; i<P.length; i+=10)', 'for (let i=0; i<P.length; i+=(full ? 40 : 10))')
rep('drawTrajectory(cam, dpr, lw);', 'drawTrajectory(cam, dpr, full ? lw * 1.8 : lw);')
rep('if (speed > 1e-6) arrow(V.norm(probe.v)', 'if (!full && speed > 1e-6) arrow(V.norm(probe.v)')
rep('arrow(V.norm(qRot(probe.q, [0,0,-1])), viewDist * 0.3, hdgCol);',
    'if (!full) arrow(V.norm(qRot(probe.q, [0,0,-1])), viewDist * 0.3, hdgCol);')

# --- true-size horizon / photon sphere ---
rep('/* ---- predicted trajectory ---- */', r'''/* ---- true-size spheres (no lensing) ---- */
  if (full && D > S.rs * 1.001){
    const nrm = V.mul(p, -1 / D);
    let t1 = V.cross(nrm, [0,1,0]);
    if (V.len(t1) < 1e-4) t1 = V.cross(nrm, [1,0,0]);
    t1 = V.norm(t1);
    const t2 = V.cross(nrm, t1);
    const limb = (R, stroke, fill, width, dash) => {
      if (R >= D * 0.9995) return;
      const a = Math.asin(R / D), ca = Math.cos(a), sa = Math.sin(a);
      const q2 = []; let ok = true;
      for (let i=0; i<=96; i++){
        const ph = i / 96 * Math.PI * 2;
        const dir = V.add(V.mul(nrm, ca), V.mul(V.add(V.mul(t1, Math.cos(ph)), V.mul(t2, Math.sin(ph))), sa));
        const q = projPt(cam, V.add(p, dir));
        if (!q) ok = false;
        q2.push(q);
      }
      mctx.setLineDash(dash ? [dpr*4, dpr*4] : []);
      mctx.lineWidth = width; mctx.strokeStyle = stroke;
      mctx.beginPath();
      let on = false;
      for (const q of q2){
        if (!q){ on = false; continue; }
        if (!on){ mctx.moveTo(q[0], q[1]); on = true; } else mctx.lineTo(q[0], q[1]);
      }
      if (fill && ok){ mctx.fillStyle = fill; mctx.fill(); }
      mctx.stroke();
      mctx.setLineDash([]);
    };
    limb(S.rs, 'rgba(255,183,101,0.95)', 'rgba(0,0,0,0.6)', Math.max(1.5, dpr*1.6), false);
    limb(3 * S.M, 'rgba(255,183,101,0.45)', null, Math.max(1, dpr), true);
  }

  /* ---- predicted trajectory ---- */''')

# --- steering markers ---
rep('/* ---- BH marker ---- */', r'''/* ---- steering markers (true directions) ---- */
  if (full){
    const toScr = d => {
      const z = V.dot(d, cam.fwd), x = V.dot(d, cam.right), y = V.dot(d, cam.up);
      if (z > 1e-3){
        const sx = w*0.5 + x / z * cam.f, sy = h*0.5 - y / z * cam.f;
        if (sx > 0 && sx < w && sy > 0 && sy < h) return { x:sx, y:sy, vis:true };
      }
      let ex = x, ey = -y;
      const l = Math.hypot(ex, ey) || 1; ex /= l; ey /= l;
      const mg = dpr * 40, rx = w*0.5 - mg, ry = h*0.5 - mg;
      const k = 1 / Math.sqrt(ex*ex/(rx*rx) + ey*ey/(ry*ry));
      return { x: w*0.5 + ex*k, y: h*0.5 + ey*k, vis:false, ex, ey };
    };
    const mark = (d, lbl, col, kind) => {
      const s = toScr(d);
      mctx.strokeStyle = col; mctx.fillStyle = col;
      mctx.lineWidth = Math.max(1.5, dpr * 1.6);
      mctx.font = Math.round(dpr*7.5*fs) + 'px ui-monospace,monospace';
      if (s.vis){
        const r = dpr * 10;
        mctx.textAlign = 'left';
        mctx.beginPath(); mctx.arc(s.x, s.y, r, 0, Math.PI*2); mctx.stroke();
        mctx.beginPath();
        if (kind === 'pro'){
          mctx.moveTo(s.x - r*1.9, s.y); mctx.lineTo(s.x - r, s.y);
          mctx.moveTo(s.x + r, s.y);     mctx.lineTo(s.x + r*1.9, s.y);
          mctx.moveTo(s.x, s.y - r);     mctx.lineTo(s.x, s.y - r*1.8);
        } else if (kind === 'retro'){
          const q = r * 0.62;
          mctx.moveTo(s.x-q, s.y-q); mctx.lineTo(s.x+q, s.y+q);
          mctx.moveTo(s.x-q, s.y+q); mctx.lineTo(s.x+q, s.y-q);
        } else {
          mctx.moveTo(s.x - r*1.5, s.y); mctx.lineTo(s.x + r*1.5, s.y);
          mctx.moveTo(s.x, s.y - r*1.5); mctx.lineTo(s.x, s.y + r*1.5);
        }
        mctx.stroke();
        if (kind === 'pro'){ mctx.beginPath(); mctx.arc(s.x, s.y, dpr*1.8, 0, Math.PI*2); mctx.fill(); }
        mctx.fillText(lbl, s.x + r*2 + dpr*4, s.y + dpr*3);
      } else {
        const a = dpr * 11, bx = s.ex, by = s.ey;
        mctx.beginPath();
        mctx.moveTo(s.x + bx*a*0.6, s.y + by*a*0.6);
        mctx.lineTo(s.x - bx*a*0.6 - by*a*0.7, s.y - by*a*0.6 + bx*a*0.7);
        mctx.lineTo(s.x - bx*a*0.6 + by*a*0.7, s.y - by*a*0.6 - bx*a*0.7);
        mctx.closePath(); mctx.fill();
        mctx.textAlign = 'center';
        mctx.fillText(lbl, s.x - bx*dpr*38, s.y - by*dpr*22 + dpr*3);
      }
    };

    mark(V.mul(p, -1), 'BH ' + (D / S.rs).toFixed(1) + ' rs', 'rgba(255,183,101,0.95)', 'bh');
    const spd = V.len(probe.v);
    if (spd > 1e-5){
      const vh = V.mul(probe.v, 1 / spd);
      mark(vh, 'VEL', 'rgba(110,255,140,0.95)', 'pro');
      mark(V.mul(vh, -1), 'RETRO', 'rgba(110,255,140,0.6)', 'retro');
      const aV = Math.acos(clamp(V.dot(cam.fwd, vh), -1, 1)) * 180 / Math.PI;
      const aB = Math.acos(clamp(-V.dot(cam.fwd, p) / D, -1, 1)) * 180 / Math.PI;
      mctx.textAlign = 'center';
      mctx.fillStyle = 'rgba(232,226,212,0.9)';
      mctx.font = Math.round(dpr*8*fs) + 'px ui-monospace,monospace';
      mctx.fillText('HDG\u2192VEL ' + aV.toFixed(1) + '\u00b0     HDG\u2192BH ' + aB.toFixed(1) + '\u00b0', w*0.5, h - dpr*44);
    }

    if (traj.valid){
      const P = traj.pts;
      let mi = 0, mr = 1e9;
      for (let i=0; i<P.length; i++){ const rr = V.len(P[i]); if (rr < mr){ mr = rr; mi = i; } }
      if (mi > 2 && mi < P.length - 1){
        const ps = projPt(cam, P[mi]);
        if (ps && ps[0] > 0 && ps[0] < w && ps[1] > 0 && ps[1] < h){
          const d = dpr * 6;
          mctx.strokeStyle = mctx.fillStyle = 'rgba(255,183,101,0.95)';
          mctx.lineWidth = Math.max(1.5, dpr * 1.4);
          mctx.beginPath();
          mctx.moveTo(ps[0], ps[1]-d); mctx.lineTo(ps[0]+d, ps[1]);
          mctx.lineTo(ps[0], ps[1]+d); mctx.lineTo(ps[0]-d, ps[1]); mctx.closePath();
          mctx.stroke();
          mctx.textAlign = 'left';
          mctx.font = Math.round(dpr*7.5*fs) + 'px ui-monospace,monospace';
          mctx.fillText('PERI ' + (mr / S.rs).toFixed(2) + ' rs', ps[0] + d + dpr*4, ps[1] - dpr*4);
        }
      }
    }
  }

  /* ---- BH marker ---- */''')

open(f, 'w', encoding='utf-8').write(t)
print('ok')