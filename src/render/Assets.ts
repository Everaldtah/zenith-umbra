// Asset loading: rigged hero GLBs (Draco + WebP), prop GLBs, textures. Quality tier picks the texture set.
import * as THREE from 'three';
import { FULL } from '../edition';
import { GLTFLoader, type GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';

/** a painted eye found on the model (assetgen/blender/eyes.py), model space: centre, facing, width / height, lid + lash sRGB */
export interface EyeInfo { p: number[]; n: number[]; w: number; h: number; skin: number[]; lash: number[] }
export interface ModelInfo { height: number; tris: number; bones: string[]; source?: string; colliders?: Record<string, number>; eyes?: EyeInfo[] }
export interface Manifest { models: Record<string, ModelInfo>; props: Record<string, { height: number; frame?: 'authored' }>; textures: string[]; }

const draco = new DRACOLoader();
draco.setDecoderPath(`${(import.meta as any).env?.BASE_URL ?? '/'}draco/`);
const loader = new GLTFLoader();
loader.setDRACOLoader(draco);
const texLoader = new THREE.TextureLoader();

let manifest: Manifest | null = null;
const cache = new Map<string, Promise<GLTF | null>>();
const texCache = new Map<string, THREE.Texture>();

export const BASE = (import.meta as any).env?.BASE_URL ?? '/';

export async function loadManifest(): Promise<Manifest> {
  if (manifest) return manifest;
  try {
    const r = await fetch(`${BASE}models/manifest.json`, { cache: 'no-cache' });
    manifest = r.ok ? await r.json() : null;
  } catch { manifest = null; }
  manifest ??= { models: {}, props: {}, textures: [] };
  return manifest;
}

export function hasModel(id: string) { return !!manifest?.models[id]; }
export function modelInfo(id: string): ModelInfo | undefined { return manifest?.models[id]; }
export function hasProp(id: string) { return !!manifest?.props[id]; }
/** a prop modelled in Blender in the exact frame the game holds it in (assetgen weapons): mounted as authored, never
 *  re-oriented by the PCA fit that image-to-3D props need */
export function authoredProp(id: string) { return manifest?.props[id]?.frame === 'authored'; }

function load(url: string): Promise<GLTF | null> {
  let p = cache.get(url);
  if (!p) {
    p = loader.loadAsync(url).catch(e => { console.warn('model load failed', url, e); return null; });
    cache.set(url, p);
  }
  return p;
}

const DEV = !!(import.meta as any).env?.DEV;
/** dev only: ?hd puts every hero in high detail (captures, benchmarks) */
const HD_ALL = DEV && typeof location !== 'undefined' && new URLSearchParams(location.search).has('hd');
/** dev only: ?nohd keeps even the close-ups on the match models (before / after comparisons) */
const HD_OFF = DEV && typeof location !== 'undefined' && new URLSearchParams(location.search).has('nohd');
/** the desktop edition's high-detail heroes (manifest `hd`): the Windows app ships them in models/hd, the dev server reads
 * them where the publisher writes them */
const hdUrl = (id: string) => DEV ? `${BASE}assetgen/out/models_hd/${id}.glb` : `${BASE}models/hd/${id}.glb`;
/** the first-person hand models (manifest `fpArms`): arms + hands only, from the full-resolution generation */
const fpUrl = (id: string) => DEV ? `${BASE}assetgen/out/models_fp/${id}.glb` : `${BASE}models/fparms/${id}.glb`;

/**
 * A fresh, independently animatable copy of a hero model (skinned meshes rebound), or null. `hd`: the high-detail mesh
 * for close-ups - the first-person viewmodel, the Hero Viewer (desktop edition; falls back to the match model)
 */
export async function heroModel(id: string, hd: boolean | 'fp' = false): Promise<THREE.Object3D | null> {
  await loadManifest();
  if (!hasModel(id)) return null;
  const info = manifest?.models[id] as (ModelInfo & { hd?: boolean; fpArms?: boolean }) | undefined;
  const wantFp = FULL && !HD_OFF && hd === 'fp' && !!info?.fpArms;
  const wantHd = FULL && !HD_OFF && (!!hd || HD_ALL) && !!info?.hd;
  const gFp = wantFp ? await load(fpUrl(id)) : null;
  const g = gFp ?? (wantHd ? await load(hdUrl(id)) : null) ?? await load(`${BASE}models/${id}.glb`);
  if (!g) return null;
  const c = SkeletonUtils.clone(g.scene);
  // an arms-only hand model: its bounds are the arms', not the body's - the view sizes it by the full body instead
  // (every rigged hero spans y 0 .. its manifest height in model units)
  if (gFp) c.userData.fullBody = { minY: 0, maxY: info?.height ?? 1.8 };
  c.traverse(o => {
    const m = o as THREE.Mesh;
    if (m.isMesh) { m.castShadow = true; m.receiveShadow = false; m.frustumCulled = false; }
  });
  return c;
}

/** a rebound copy of a rigged effect model in public/models that has no manifest entry (the Koryu spirit dragons) */
export async function riggedModel(id: string): Promise<THREE.Object3D | null> {
  const g = await load(`${BASE}models/${id}.glb`);
  return g ? SkeletonUtils.clone(g.scene) : null;
}

export async function propModel(id: string): Promise<THREE.Object3D | null> {
  await loadManifest();
  if (!hasProp(id)) return null;
  const g = await load(`${BASE}models/${id}.glb`);
  if (!g) return null;
  const c = g.scene.clone(true);
  c.traverse(o => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  return c;
}

export function texture(path: string, repeat = true, srgb = true): THREE.Texture {
  let t = texCache.get(path);
  if (!t) {
    t = texLoader.load(`${BASE}${path}`, undefined, undefined, () => { /* missing texture: material keeps its colour */ });
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; }
    t.anisotropy = 8;
    texCache.set(path, t);
  }
  return t;
}

/** a texture the asset manifest lists (call after loadManifest) */
export function hasTexture(path: string): boolean { return !!manifest?.textures.includes(path); }

export async function exists(path: string): Promise<boolean> {
  await loadManifest();
  return !!manifest?.textures.includes(path);
}
