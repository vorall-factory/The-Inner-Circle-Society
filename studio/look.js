// first pictures: one hero in his city
import { T, sc, cam, gl } from "./core.js";
import { render } from "./post.js";
import * as w from "./world.js";
import { person, act, extra } from "./folk.js";
import { BAND, TOWN, neighbor, tag } from "./band.js";
const s = window.SHOW, P = s.who.map((q) => { const p = person(sc, BAND[q[0]] || TOWN[q[0]] || neighbor(+q[0].slice(1))); p.r.position.set(q[1], q[2], q[3]); p.r.rotation.y = q[4]; if (q[6]) tag(p.r, q[6][0], q[6][1], p.high + 0.72); return [p, q[5]]; });
w.reflect(sc);
window.draw = (t = 1) => { for (const [p, o] of P) act(p, t, o); cam.near = 0.1; cam.far = 400; cam.fov = s.fov; cam.position.set(...s.from); cam.up.set(Math.sin(s.roll || 0), Math.cos(s.roll || 0), 0); cam.lookAt(...s.look); cam.updateProjectionMatrix(); w.light(s.at?.[0] ?? -4, s.at?.[1] ?? 0, s.at?.[2] || 16, s.time || "day"); w.face(s.from, [0, 1.4, 0.4], s.time); w.bulb.position.set(1.5, 4.5, 2.5); if (s.time == "night") w.bulb.color.set(0xc4b8ff); w.dome.position.set(...s.from); w.live(t, s.from[0], s.from[2]); render(); return gl.domElement.toDataURL("image/jpeg", 0.95); };
window.ready = 1;
// only the people, white on black: to blur the street behind them
window.mask = () => { const keep = new Set(); for (const [p] of P) p.r.traverse((o) => keep.add(o)); const hid = [], up = new Set(); for (const [p] of P) { let q = p.r; while (q) { up.add(q); q = q.parent; } } sc.traverse((o) => { if (!keep.has(o) && !up.has(o) && o.visible) { hid.push(o); } }); hid.forEach((o) => (o.visible = false)); const f = sc.fog, bg = sc.background; sc.fog = null; sc.background = new T.Color(0); sc.overrideMaterial = new T.MeshBasicMaterial({ color: 0xffffff }); gl.setRenderTarget(null); gl.setClearColor(0, 1); gl.clear(); gl.render(sc, cam); const u = gl.domElement.toDataURL("image/png"); sc.overrideMaterial = null; sc.fog = f; sc.background = bg; hid.forEach((o) => (o.visible = true)); return u; };
