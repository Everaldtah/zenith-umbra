// Builds public/anim/lite.glb: the clips the web edition plays, cut out of the packs whose licences allow a public page to
// serve them (Quaternius UAL 1 & 2: CC0; Tripo: the project's own generations). No Mixamo, no Kevin Iglesias.
//   node scripts/build-lite-anim.mjs
import fs from 'node:fs';
const DIR = 'public/anim/';
const WANT = {
  'UAL1.glb': ['Jog_Fwd_Loop', 'Sprint_Loop', 'Roll', 'Jump_Loop'],
  'UAL2.glb': ['Sword_Regular_A', 'Sword_Regular_B', 'Sword_Regular_C'],
  'tripo.glb': ['TR_Idle', 'TR_Run_Left'],
};
const NC = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, BY = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const out = [];
for (const [file, names] of Object.entries(WANT)) {
  const b = fs.readFileSync(DIR + file), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n);
  const g = { asset: { version: '2.0', generator: 'build-lite-anim' }, scene: j.scene ?? 0, scenes: j.scenes, nodes: j.nodes.map(({ mesh, skin, ...x }) => x), animations: [], accessors: [], bufferViews: [], buffers: [] };
  const parts = [], memo = new Map(); let at = 0;
  const acc = i => {
    if (memo.has(i)) return memo.get(i);
    const a = j.accessors[i], v = j.bufferViews[a.bufferView], el = NC[a.type] * BY[a.componentType], st = v.byteStride || el, o = (v.byteOffset || 0) + (a.byteOffset || 0);
    const d = Buffer.alloc(Math.ceil(a.count * el / 4) * 4);
    for (let k = 0; k < a.count; k++) bin.copy(d, k * el, o + k * st, o + k * st + el);
    g.bufferViews.push({ buffer: 0, byteOffset: at, byteLength: a.count * el }); parts.push(d); at += d.length;
    g.accessors.push({ ...a, bufferView: g.bufferViews.length - 1, byteOffset: 0 });
    memo.set(i, g.accessors.length - 1); return g.accessors.length - 1;
  };
  for (const name of names) {
    const a = j.animations.find(x => x.name === name); if (!a) throw new Error(`${file}: no ${name}`);
    const ch = a.channels.filter(c => c.target.path !== 'scale' && !/thumb|index|middle|ring|pinky/i.test(j.nodes[c.target.node].name));
    g.animations.push({ name, channels: ch.map((c, k) => ({ ...c, sampler: k })), samplers: ch.map(c => ({ ...a.samplers[c.sampler], input: acc(a.samplers[c.sampler].input), output: acc(a.samplers[c.sampler].output) })) });
  }
  g.buffers = [{ byteLength: at }];
  let js = Buffer.from(JSON.stringify(g)); js = Buffer.concat([js, Buffer.alloc((4 - js.length % 4) % 4, 32)]);
  const h = Buffer.alloc(20), t = Buffer.alloc(8);
  h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + at, 8); h.writeUInt32LE(js.length, 12); h.write('JSON', 16);
  t.writeUInt32LE(at, 0); t.write('BIN\0', 4);
  const name = `lite_${file.toLowerCase()}`; fs.writeFileSync(DIR + name, Buffer.concat([h, js, t, ...parts])); out.push(name);
  console.log(name, ((28 + js.length + at) / 1024 | 0) + ' KB');
}
