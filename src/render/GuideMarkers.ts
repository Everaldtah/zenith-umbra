// The Intro Guide's world markers (docs/minerva_intro_guide.md §3): a glowing cyan ring on the floor with a soft vertical
// beam where the guide wants the player to go (gold once reached), and the objective drill's zone ring. Drawn from the
// guide's state each frame (IntroGuide.marker / zone).
import * as THREE from 'three';
import { ZONE, type IntroGuide } from '../game/tutorial';

const CYAN = new THREE.Color('#5ff2ff'), GOLD = new THREE.Color('#ffd23f');

function ring(): { g: THREE.Group; ring: THREE.Mesh; beam: THREE.Mesh } {
  const g = new THREE.Group();
  // unit radius, scaled per marker; additive so it glows on any floor
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.86, 1, 64), new THREE.MeshBasicMaterial({ color: CYAN, transparent: true, opacity: 0.9, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  ring.rotation.x = -Math.PI / 2; ring.position.y = 0.04;
  // the beam: an open cylinder fading upward (blended additively, a darker vertex colour is a fainter beam)
  const geo = new THREE.CylinderGeometry(1, 1, 6, 48, 1, true);
  const col = new Float32Array(geo.attributes.position.count * 3);
  for (let i = 0; i < geo.attributes.position.count; i++) { const k = 1 - (geo.attributes.position.getY(i) + 3) / 6; col.set([k, k, k], i * 3); }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const beam = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: CYAN, vertexColors: true, transparent: true, opacity: 0.22, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  beam.position.y = 3;
  g.add(ring, beam);
  g.visible = false;
  return { g, ring, beam };
}

export class GuideMarkers {
  group = new THREE.Group();
  private mark = ring();
  private zone = ring();
  constructor(scene: THREE.Scene) {
    this.zone.beam.visible = false;            // (the zone is a floor ring alone: a beam 8 m wide would wall the view)
    this.group.add(this.mark.g, this.zone.g);
    scene.add(this.group);
  }
  update(g: IntroGuide, time: number) {
    const m = g.marker, z = g.zone, floor = (x: number, zz: number) => Math.max(0, g.w.level.groundAt(x, zz, 2));
    this.mark.g.visible = !!m;
    if (m) {
      const col = g.reached ? GOLD : CYAN, pulse = 1 + Math.sin(time * 4) * 0.04;
      this.mark.g.position.set(m.x, floor(m.x, m.z), m.z);
      this.mark.ring.scale.setScalar(m.r * pulse); this.mark.beam.scale.set(m.r * 0.55, 1, m.r * 0.55);
      (this.mark.ring.material as THREE.MeshBasicMaterial).color.copy(col); (this.mark.beam.material as THREE.MeshBasicMaterial).color.copy(col);
    }
    this.zone.g.visible = !!z;
    if (z) {
      // the zone fills gold as it's held
      const k = Math.min(1, g.zoneT / ZONE.secs);
      this.zone.g.position.set(z.x, floor(z.x, z.z), z.z);
      this.zone.ring.scale.setScalar(z.r);
      (this.zone.ring.material as THREE.MeshBasicMaterial).color.copy(CYAN).lerp(GOLD, k);
    }
  }
  dispose(scene: THREE.Scene) {
    scene.remove(this.group);
    this.group.traverse(o => { const me = o as THREE.Mesh; if (me.isMesh) { me.geometry.dispose(); (me.material as THREE.Material).dispose(); } });
  }
}
