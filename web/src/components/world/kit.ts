import * as THREE from 'three'
import { ConvexGeometry } from 'three/examples/jsm/geometries/ConvexGeometry.js'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import type { MaterialName, Materials } from './materials'

/** The parts bin: chamfered boxes, a batcher for props, and an instancer for blocks. */

/** Texture tiles per unit. */
const TILE = 0.55

/** Projects texture coordinates straight onto each face, so the grain is one size everywhere. */
export function boxUv(geometry: THREE.BufferGeometry, scale = TILE): THREE.BufferGeometry {
  const safeScale = Number.isFinite(scale) && scale > 0 ? scale : TILE
  const g = geometry.index ? geometry.toNonIndexed() : geometry
  const p = g.getAttribute('position')
  if (!p) return g
  if (!g.getAttribute('normal')) g.computeVertexNormals()
  const n = g.getAttribute('normal')
  const uv = new Float32Array(p.count * 2)
  for (let i = 0; i + 2 < p.count; i += 3) {
    const nx = Math.abs(n.getX(i) + n.getX(i + 1) + n.getX(i + 2))
    const ny = Math.abs(n.getY(i) + n.getY(i + 1) + n.getY(i + 2))
    const nz = Math.abs(n.getZ(i) + n.getZ(i + 1) + n.getZ(i + 2))
    for (let k = i; k < i + 3; k++) {
      const [u, v] = ny >= nx && ny >= nz ? [p.getX(k), p.getZ(k)] : nx > nz ? [p.getZ(k), p.getY(k)] : [p.getX(k), p.getY(k)]
      uv[k * 2] = u * safeScale
      uv[k * 2 + 1] = v * safeScale
    }
  }
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2))
  return g
}

/** A box with its edges cut, 44 triangles: the shape almost everything here is made of. */
export function chamfer(w: number, h: number, d: number, cut = 0.06): THREE.BufferGeometry {
  if (!Number.isFinite(w) || !Number.isFinite(h) || !Number.isFinite(d) || w <= 0 || h <= 0 || d <= 0) {
    return new THREE.BufferGeometry()
  }
  const safeCut = Number.isFinite(cut) ? Math.max(0, cut) : 0
  const c = Math.max(0, Math.min(safeCut, w * 0.3, h * 0.3, d * 0.3))
  const points: THREE.Vector3[] = []
  for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) {
    const [hx, hy, hz] = [(x * w) / 2, (y * h) / 2, (z * d) / 2]
    points.push(
      new THREE.Vector3(hx, hy - y * c, hz - z * c),
      new THREE.Vector3(hx - x * c, hy, hz - z * c),
      new THREE.Vector3(hx - x * c, hy - y * c, hz),
    )
  }
  return boxUv(new ConvexGeometry(points))
}

const finiteOr = (value: number, fallback: number) => (Number.isFinite(value) ? value : fallback)

/** Collects many small coloured pieces and hands back one mesh per material. */
export class Batch {
  private parts = new Map<MaterialName, THREE.BufferGeometry[]>()
  /** Applied to everything added, so props can be built around their own origin. */
  readonly at = new THREE.Matrix4()

  private pushGeometry(
    material: MaterialName,
    geometry: THREE.BufferGeometry,
    owned: boolean,
    color: THREE.ColorRepresentation,
    x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, gain = 1,
  ) {
    const srcPos = geometry.getAttribute('position')
    if (!srcPos || srcPos.count === 0) return this
    const g = geometry.index ? geometry.toNonIndexed() : owned ? geometry : geometry.clone()
    if (!g.getAttribute('normal')) g.computeVertexNormals()
    if (!g.getAttribute('uv')) boxUv(g)
    const c = new THREE.Color(color).multiplyScalar(Math.max(0, finiteOr(gain, 1)))
    const count = g.getAttribute('position').count
    const colors = new Float32Array(count * 3)
    for (let i = 0; i < count; i++) colors.set([c.r, c.g, c.b], i * 3)
    g.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    for (const name of Object.keys(g.attributes)) if (!['position', 'normal', 'uv', 'color'].includes(name)) g.deleteAttribute(name)
    const m = new THREE.Matrix4()
      .makeRotationFromEuler(new THREE.Euler(finiteOr(rx, 0), finiteOr(ry, 0), finiteOr(rz, 0)))
      .setPosition(finiteOr(x, 0), finiteOr(y, 0), finiteOr(z, 0))
    g.applyMatrix4(m.premultiply(this.at))
    const list = this.parts.get(material) ?? []
    list.push(g)
    this.parts.set(material, list)
    return this
  }

  add(material: MaterialName, geometry: THREE.BufferGeometry, color: THREE.ColorRepresentation, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, gain = 1) {
    return this.pushGeometry(material, geometry, false, color, x, y, z, rx, ry, rz, gain)
  }

  box(material: MaterialName, color: THREE.ColorRepresentation, w: number, h: number, d: number, x = 0, y = 0, z = 0, ry = 0, rx = 0, rz = 0) {
    return this.pushGeometry(material, chamfer(w, h, d, 0.04), true, color, x, y, z, rx, ry, rz)
  }

  geometry(material: MaterialName) {
    const list = this.parts.get(material)
    if (!list?.length) return new THREE.BufferGeometry()
    return mergeGeometries(list) ?? new THREE.BufferGeometry()
  }

  dispose() {
    for (const list of this.parts.values()) {
      for (const g of list) g.dispose()
    }
    this.parts.clear()
  }

  build(materials: Materials): THREE.Group {
    const group = new THREE.Group()
    for (const [name, list] of this.parts) {
      const merged = mergeGeometries(list)
      if (!merged) continue
      const mesh = new THREE.Mesh(merged, materials[name])
      mesh.castShadow = name !== 'glow' && name !== 'glass'
      mesh.receiveShadow = name !== 'glow'
      if (name === 'glass') mesh.renderOrder = 2
      group.add(mesh)
    }
    return group
  }
}

/** Collects placements of one shape, then draws them all at once. */
export class Blocks {
  private at: THREE.Matrix4[] = []
  private colors: THREE.Color[] = []

  constructor(private geometry: THREE.BufferGeometry, private shadows = true) {}

  get size() { return this.at.length }

  add(x: number, y: number, z: number, sx: number, sy: number, sz: number, color: THREE.Color, ry = 0, tilt = 0) {
    if (
      !Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z) ||
      !Number.isFinite(sx) || !Number.isFinite(sy) || !Number.isFinite(sz) ||
      sx <= 0 || sy <= 0 || sz <= 0
    ) return
    const safeRy = finiteOr(ry, 0)
    const safeTilt = finiteOr(tilt, 0)
    this.at.push(new THREE.Matrix4().compose(
      new THREE.Vector3(x, y, z),
      new THREE.Quaternion().setFromEuler(new THREE.Euler(safeTilt, safeRy, safeTilt * 0.7)),
      new THREE.Vector3(sx, sy, sz),
    ))
    this.colors.push(color.clone())
  }

  build(material: THREE.Material) {
    const mesh = new THREE.InstancedMesh(this.geometry, material, this.at.length)
    this.at.forEach((m, i) => {
      mesh.setMatrixAt(i, m)
      mesh.setColorAt(i, this.colors[i])
    })
    if (this.at.length > 0) {
      mesh.instanceMatrix.needsUpdate = true
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
      mesh.computeBoundingSphere()
    }
    mesh.castShadow = this.shadows
    mesh.receiveShadow = true
    return mesh
  }

  clear() {
    this.at.length = 0
    this.colors.length = 0
    return this
  }
}
