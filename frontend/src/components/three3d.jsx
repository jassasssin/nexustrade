import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

/**
 * Generic three.js host: creates the renderer/scene/camera, wires resize + the
 * animation loop, and disposes everything on unmount. If WebGL isn't available it
 * renders `fallback` instead, so the app never breaks on machines without a GPU.
 *
 * `init(ctx)` must return { frame(t, dt), resize?(w, h), dispose?() }.
 */
export function ThreeCanvas({ init, className = "", fallback = null, testid }) {
  const ref = useRef(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = ref.current;
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    } catch {
      setFailed(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 300);
    const api = init({ THREE, scene, camera, renderer, el });

    const resize = () => {
      const w = el.clientWidth || 1, h = el.clientHeight || 1;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      api.resize && api.resize(w, h);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    let raf, last = performance.now(), disposed = false;
    const t0 = last;
    const loop = (now) => {
      if (disposed) return;
      raf = requestAnimationFrame(loop);
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      api.frame((now - t0) / 1000, dt);
      renderer.render(scene, camera);
    };
    raf = requestAnimationFrame(loop);

    return () => {
      disposed = true;
      cancelAnimationFrame(raf);
      ro.disconnect();
      api.dispose && api.dispose();
      scene.traverse((o) => {
        if (o.geometry) o.geometry.dispose();
        if (o.material) (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => m.dispose());
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (failed) return fallback;
  return <div ref={ref} className={className} data-testid={testid} style={{ position: "absolute", inset: 0 }} />;
}

/* ───────────────────────────────────────────────────────────
 * 1) Login backdrop: a living "market terrain" with floating candlesticks
 * ─────────────────────────────────────────────────────────── */
export function initLoginScene({ scene, camera }) {
  scene.fog = new THREE.FogExp2(0x03060b, 0.016);
  camera.position.set(0, 8.5, 18);

  const N = 40, S = 0.54, COUNT = N * N;
  const geo = new THREE.BoxGeometry(0.4, 1, 0.4);
  geo.translate(0, 0.5, 0);
  const mesh = new THREE.InstancedMesh(geo, new THREE.MeshBasicMaterial({ toneMapped: false }), COUNT);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(COUNT * 3), 3);
  mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
  scene.add(mesh);

  const dummy = new THREE.Object3D();
  const low = new THREE.Color(0x2146c9), mid = new THREE.Color(0x35f0cf), high = new THREE.Color(0xb7a8ff), tmp = new THREE.Color();

  // floating candlesticks
  const candles = [];
  for (let i = 0; i < 14; i++) {
    const bull = i % 3 !== 0;
    const col = bull ? 0x2de2c0 : 0xff5c7c;
    const g = new THREE.Group();
    const h = 0.8 + Math.random() * 1.8;
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.5, h, 0.5), new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.85 }));
    const wick = new THREE.Mesh(new THREE.BoxGeometry(0.06, h + 1.6, 0.06), new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0.85 }));
    g.add(wick, body);
    g.position.set((Math.random() - 0.5) * 30, 4 + Math.random() * 6, -10 - Math.random() * 12);
    g.userData = { base: g.position.y, ph: Math.random() * 6, sp: 0.4 + Math.random() * 0.6 };
    scene.add(g);
    candles.push(g);
  }

  // drifting particles
  const PN = 520, ppos = new Float32Array(PN * 3);
  for (let i = 0; i < PN; i++) { ppos[i * 3] = (Math.random() - 0.5) * 50; ppos[i * 3 + 1] = Math.random() * 16; ppos[i * 3 + 2] = (Math.random() - 0.5) * 40 - 4; }
  const pgeo = new THREE.BufferGeometry();
  pgeo.setAttribute("position", new THREE.BufferAttribute(ppos, 3));
  const pts = new THREE.Points(pgeo, new THREE.PointsMaterial({ size: 0.075, color: 0x7fe9ff, transparent: true, opacity: 0.7, blending: THREE.AdditiveBlending, depthWrite: false }));
  scene.add(pts);

  return {
    frame(t, dt) {
      let k = 0;
      for (let ix = 0; ix < N; ix++) {
        for (let iz = 0; iz < N; iz++) {
          const x = (ix - N / 2) * S, z = (iz - N / 2) * S;
          const wave = (0.5 + 0.5 * Math.sin(x * 0.46 + t * 0.9)) * (0.5 + 0.5 * Math.cos(z * 0.4 - t * 0.7));
          const bump = Math.exp(-(x * x + (z + 2) * (z + 2)) / 36) * (0.55 + 0.45 * Math.sin(t * 1.25));
          const h = 0.14 + wave * 3.0 + bump * 4.2;
          dummy.position.set(x, 0, z);
          dummy.scale.set(1, h, 1);
          dummy.updateMatrix();
          mesh.setMatrixAt(k, dummy.matrix);
          const n = Math.min(1, h / 5.6);
          if (n < 0.5) tmp.copy(low).lerp(mid, n * 2); else tmp.copy(mid).lerp(high, (n - 0.5) * 2);
          mesh.setColorAt(k, tmp);
          k++;
        }
      }
      mesh.instanceMatrix.needsUpdate = true;
      mesh.instanceColor.needsUpdate = true;
      candles.forEach((c) => {
        c.position.y = c.userData.base + Math.sin(t * c.userData.sp + c.userData.ph) * 0.6;
        c.rotation.y = t * 0.15 * c.userData.sp;
      });
      const p = pgeo.attributes.position.array;
      for (let i = 0; i < PN; i++) { p[i * 3 + 1] += dt * (0.25 + (i % 5) * 0.08); if (p[i * 3 + 1] > 16) p[i * 3 + 1] = 0; }
      pgeo.attributes.position.needsUpdate = true;
      camera.position.x = Math.sin(t * 0.085) * 6.5;
      camera.position.y = 8.5 + Math.sin(t * 0.05) * 1.1;
      camera.lookAt(0, 1.2, 0);
    },
  };
}

/* ───────────────────────────────────────────────────────────
 * 2) Dashboard hero: a globe of exchanges with live trade arcs
 * ─────────────────────────────────────────────────────────── */
const EXCHANGES = [
  ["NYSE", 40.7, -74.0], ["NASDAQ", 37.4, -122.1], ["LSE", 51.5, -0.1], ["Frankfurt", 50.1, 8.7],
  ["NSE", 19.1, 72.9], ["SGX", 1.35, 103.8], ["HKEX", 22.3, 114.2], ["TSE", 35.7, 139.7],
  ["ASX", -33.9, 151.2], ["B3", -23.5, -46.6], ["JSE", -26.2, 28.0], ["DFM", 25.2, 55.3],
];

const ll2v = (lat, lon, r) => {
  const phi = ((90 - lat) * Math.PI) / 180, th = ((lon + 180) * Math.PI) / 180;
  return new THREE.Vector3(-r * Math.sin(phi) * Math.cos(th), r * Math.cos(phi), r * Math.sin(phi) * Math.sin(th));
};

export function initGlobe({ scene, camera, el }) {
  const R = 2.6;
  camera.position.set(0, 0.6, 7.6);
  camera.lookAt(0, 0, 0);
  const group = new THREE.Group();
  group.rotation.z = 0.22;
  group.rotation.x = 0.28;
  scene.add(group);

  group.add(new THREE.Mesh(new THREE.SphereGeometry(R * 0.992, 48, 48), new THREE.MeshBasicMaterial({ color: 0x050b17 })));
  group.add(new THREE.LineSegments(
    new THREE.WireframeGeometry(new THREE.SphereGeometry(R * 1.002, 28, 18)),
    new THREE.LineBasicMaterial({ color: 0x4cc9f0, transparent: true, opacity: 0.07 })
  ));

  // land mask: great-circle "blobs" roughly where the continents are, roughened with noise
  const CONTINENTS = [
    [47, -100, 30], [-14, -60, 24], [52, 15, 15], [6, 20, 28], [48, 90, 36],
    [22, 78, 12], [5, 110, 13], [-25, 134, 15], [64, -42, 9],
  ];
  const land = (lat, lon) => {
    const a = (lat * Math.PI) / 180, b = (lon * Math.PI) / 180;
    let best = -1;
    for (const [cl, co, r] of CONTINENTS) {
      const ca = (cl * Math.PI) / 180, cb = (co * Math.PI) / 180;
      const d = (Math.acos(Math.min(1, Math.sin(a) * Math.sin(ca) + Math.cos(a) * Math.cos(ca) * Math.cos(b - cb))) * 180) / Math.PI;
      best = Math.max(best, 1 - d / r);
    }
    return best + 0.22 * Math.sin(7 * a + 3 * b) * Math.cos(5 * b - 2 * a);
  };
  const pos = [];
  const total = 11000, ga = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < total; i++) {
    const y = 1 - (i / (total - 1)) * 2, rr = Math.sqrt(1 - y * y), th = ga * i;
    const lat = (Math.asin(y) * 180) / Math.PI;
    // sign matches ll2v() below (x = sinφ·cosλ, z = −sinφ·sinλ), so dots and exchange markers agree
    const lon = -(Math.atan2(Math.sin(th) * rr, Math.cos(th) * rr) * 180) / Math.PI;
    if (land(lat, lon) > 0.05) pos.push(Math.cos(th) * rr * R, y * R, Math.sin(th) * rr * R);
  }
  const dg = new THREE.BufferGeometry();
  dg.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  group.add(new THREE.Points(dg, new THREE.PointsMaterial({ size: 0.04, color: 0x62d8ff, transparent: true, opacity: 0.95, depthWrite: false })));

  const atm = new THREE.Mesh(
    new THREE.SphereGeometry(R * 1.2, 48, 48),
    new THREE.ShaderMaterial({
      transparent: true, side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false,
      vertexShader: "varying vec3 vN; void main(){ vN = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: "varying vec3 vN; void main(){ float i = pow(0.74 - dot(vN, vec3(0.0,0.0,1.0)), 3.2); gl_FragColor = vec4(0.28, 0.72, 0.95, 1.0) * i; }",
    })
  );
  scene.add(atm);

  const markers = EXCHANGES.map(([, lat, lon], i) => {
    const p = ll2v(lat, lon, R * 1.005);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 12), new THREE.MeshBasicMaterial({ color: i % 2 ? 0x2de2c0 : 0xffffff }));
    dot.position.copy(p);
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.07, 0.085, 28), new THREE.MeshBasicMaterial({ color: 0x2de2c0, transparent: true, opacity: 0.8, side: THREE.DoubleSide, depthWrite: false }));
    ring.position.copy(p);
    ring.lookAt(p.clone().multiplyScalar(2));
    group.add(dot, ring);
    return { ring, ph: i * 0.9, p };
  });

  const arcs = [];
  const spawn = (t) => {
    const a = Math.floor(Math.random() * EXCHANGES.length);
    let b = Math.floor(Math.random() * EXCHANGES.length);
    if (b === a) b = (b + 1) % EXCHANGES.length;
    const p1 = markers[a].p, p2 = markers[b].p;
    const dist = p1.distanceTo(p2);
    const ctrl = p1.clone().add(p2).multiplyScalar(0.5).normalize().multiplyScalar(R * (1.05 + dist * 0.17));
    const curve = new THREE.QuadraticBezierCurve3(p1, ctrl, p2);
    const pts = curve.getPoints(70);
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    const col = Math.random() > 0.5 ? 0x2de2c0 : 0x8b7bff;
    const line = new THREE.Line(g, new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false }));
    g.setDrawRange(0, 0);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.055, 10, 10), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    group.add(line, head);
    arcs.push({ line, head, curve, g, born: t, life: 2.4 + Math.random() * 1.4 });
  };

  // manual drag-to-spin with inertia
  let dragging = false, lastX = 0, vel = 0;
  const down = (e) => { dragging = true; lastX = e.clientX; el.style.cursor = "grabbing"; };
  const move = (e) => { if (dragging) { vel = (e.clientX - lastX) * 0.006; group.rotation.y += vel; lastX = e.clientX; } };
  const up = () => { dragging = false; el.style.cursor = "grab"; };
  el.style.cursor = "grab";
  el.addEventListener("pointerdown", down);
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);

  let nextSpawn = 0;
  return {
    frame(t, dt) {
      if (!dragging) { group.rotation.y += (0.12 * dt) + vel; vel *= 0.94; }
      if (t > nextSpawn && arcs.length < 9) { spawn(t); nextSpawn = t + 0.35 + Math.random() * 0.4; }
      markers.forEach((m) => {
        const k = ((t * 0.9 + m.ph) % 2.2) / 2.2;
        m.ring.scale.setScalar(1 + k * 2.4);
        m.ring.material.opacity = 0.85 * (1 - k);
      });
      for (let i = arcs.length - 1; i >= 0; i--) {
        const a = arcs[i];
        const p = (t - a.born) / a.life;
        a.g.setDrawRange(0, Math.floor(71 * Math.min(1, p * 1.15)));
        a.head.position.copy(a.curve.getPoint(Math.min(1, p)));
        a.head.visible = p < 1;
        a.line.material.opacity = p < 1 ? 0.9 : Math.max(0, 0.9 - (p - 1) * 2.2);
        if (p > 1.45) {
          group.remove(a.line, a.head);
          a.g.dispose(); a.line.material.dispose(); a.head.geometry.dispose(); a.head.material.dispose();
          arcs.splice(i, 1);
        }
      }
    },
    dispose() {
      el.removeEventListener("pointerdown", down);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    },
  };
}

/* ───────────────────────────────────────────────────────────
 * 3) Market 3D: liquidity landscape built from live order-book snapshots
 *    x = price level (bids left, asks right), z = time (front = now), height = size
 * ─────────────────────────────────────────────────────────── */
export const TERRAIN_COLS = 16;
export const TERRAIN_ROWS = 34;

export function initTerrain({ scene, camera, renderer }, dataRef) {
  const COLS = TERRAIN_COLS, ROWS = TERRAIN_ROWS, SX = 0.78, SZ = 0.66;
  scene.fog = new THREE.FogExp2(0x040810, 0.022);
  camera.position.set(8, 13.5, 29);

  scene.add(new THREE.AmbientLight(0x8fa8d6, 0.9));
  const key = new THREE.DirectionalLight(0xffffff, 1.35); key.position.set(6, 14, 9); scene.add(key);
  const rim = new THREE.PointLight(0x8b7bff, 55, 60); rim.position.set(-10, 6, -8); scene.add(rim);
  const fill = new THREE.PointLight(0x2de2c0, 38, 60); fill.position.set(10, 5, 6); scene.add(fill);

  const geo = new THREE.BoxGeometry(SX * 0.8, 1, SZ * 0.8);
  geo.translate(0, 0.5, 0);
  const mesh = new THREE.InstancedMesh(geo, new THREE.MeshStandardMaterial({ roughness: 0.38, metalness: 0.25 }), COLS * ROWS);
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(COLS * ROWS * 3), 3);
  scene.add(mesh);

  const gw = COLS * SX + 4, gd = ROWS * SZ + 4;
  const grid = new THREE.GridHelper(Math.max(gw, gd), 28, 0x2a4a7a, 0x16243d);
  grid.position.set(0, -0.01, (ROWS * SZ) / 2 - 1);
  grid.material.transparent = true; grid.material.opacity = 0.5;
  scene.add(grid);

  // glowing spread divider (a vertical sheet running along the time axis at the bid/ask boundary)
  const div = new THREE.Mesh(
    new THREE.PlaneGeometry(ROWS * SZ + 2, 6),
    new THREE.MeshBasicMaterial({ color: 0x4cc9f0, transparent: true, opacity: 0.55, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  div.position.set(0, 3, (ROWS * SZ) / 2 - 1);
  div.rotation.y = Math.PI / 2;
  scene.add(div);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.07;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 0.45;
  controls.maxPolarAngle = Math.PI * 0.485;
  controls.minDistance = 8;
  controls.maxDistance = 38;
  controls.target.set(0, 0.8, (ROWS * SZ) / 2 - 1.5);

  const cur = new Float32Array(COLS * ROWS), tgt = new Float32Array(COLS * ROWS);
  const dummy = new THREE.Object3D();
  const bid = new THREE.Color(0x2de2c0), ask = new THREE.Color(0xff5c7c), tmp = new THREE.Color(), white = new THREE.Color(0xffffff);
  let lastVersion = -1;

  return {
    frame(t, dt) {
      const d = dataRef.current;
      if (d && d.version !== lastVersion) {
        lastVersion = d.version;
        tgt.fill(0);
        d.history.forEach((snap, r) => {
          if (r >= ROWS) return;
          snap.bids.forEach((l, k) => { if (k < COLS / 2) tgt[r * COLS + (COLS / 2 - 1 - k)] = l.qty; });
          snap.asks.forEach((l, k) => { if (k < COLS / 2) tgt[r * COLS + (COLS / 2 + k)] = l.qty; });
        });
      }
      const ease = 1 - Math.pow(0.0009, dt);
      let i = 0;
      for (let r = 0; r < ROWS; r++) {
        for (let c = 0; c < COLS; c++, i++) {
          cur[i] += (tgt[i] - cur[i]) * ease;
          const h = Math.max(0.04, (cur[i] / 1100) * 4.4);
          dummy.position.set((c - COLS / 2 + 0.5) * SX, 0, (ROWS - 1 - r) * SZ);
          dummy.scale.set(1, h, 1);
          dummy.updateMatrix();
          mesh.setMatrixAt(i, dummy.matrix);
          tmp.copy(c < COLS / 2 ? bid : ask);
          const age = 1 - (r / ROWS) * 0.72;
          tmp.multiplyScalar(0.35 + 0.65 * age);
          if (r === 0) tmp.lerp(white, 0.22 + 0.12 * Math.sin(t * 3));
          mesh.setColorAt(i, tmp);
        }
      }
      mesh.instanceMatrix.needsUpdate = true;
      mesh.instanceColor.needsUpdate = true;
      div.material.opacity = 0.35 + 0.2 * Math.sin(t * 2.2);
      controls.update();
    },
    dispose() { controls.dispose(); },
  };
}
