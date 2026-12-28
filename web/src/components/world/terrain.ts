import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'
import { Batch, Blocks, chamfer } from './kit'
import { BRIDGES, BRIDGE_WIDTH, byId, PARTITIONS, PLATFORMS, PROPS, SHAFT_RADIUS, type Platform, type PlatformId, type PropKind } from './layout'
import { flowMaterial, type Materials, type Shared } from './materials'
import {
  blueprintBoard, planBoard, ringBoard, seeded, signBoard, textBoard, windowBoard, writing, type Board, type Fonts,
} from './textures'

/** The built world: stone laid block by block, conduits, stations and their furniture. */

const FLOOR = ['#4a4650', '#55505a', '#413e48', '#5d5661', '#4b4a56']
const TRIM = ['#8a7462', '#94806c', '#7d6a5b', '#a08a72']
const WALL = ['#5a5058', '#655a60', '#504751', '#6f6264']

const PAVER = 0.86

function masonry(materials: Materials, conduits: [number, number, number][][]) {
  const random = seeded(4)
  const pick = (set: string[]) => {
    const c = new THREE.Color(set[Math.floor(random() * set.length)])
    return c.multiplyScalar(0.82 + random() * 0.36)
  }
  const jitter = (n: number) => (random() - 0.5) * n
  // Laid in lots, one per terrace or span, so what is off screen isn't drawn.
  const slabShape = chamfer(1, 1, 1, 0.07)
  const brickShape = chamfer(1, 1, 1, 0.1)
  const lots: Blocks[] = []
  let slabs!: Blocks
  let bricks!: Blocks
  let hidden!: Blocks
  const lot = () => {
    slabs = new Blocks(slabShape)
    bricks = new Blocks(brickShape)
    hidden = new Blocks(brickShape, false)
    lots.push(slabs, bricks, hidden)
  }

  /** A row of blocks from one length to another, broken at random. */
  const course = (from: number, to: number, min: number, max: number, put: (mid: number, len: number) => void) => {
    let s = from
    while (s < to - 0.01) {
      let len = min + random() * (max - min)
      if (to - s - len < min) len = to - s
      put(s + len / 2, len)
      s += len
    }
  }

  const floor = (x0: number, x1: number, z0: number, z1: number, height: (x: number, z: number) => number, skip?: (x: number, z: number) => boolean) => {
    const rows = Math.round((z1 - z0) / PAVER)
    const depth = (z1 - z0) / rows
    for (let r = 0; r < rows; r++) {
      const z = z0 + (r + 0.5) * depth
      course(x0, x1, 0.7, 1.35, (x, len) => {
        if (skip?.(x, z)) return
        slabs.add(x, height(x, z) - 0.2 + jitter(0.035), z, len - 0.035, 0.4, depth - 0.035, pick(FLOOR), 0, jitter(0.014))
      })
    }
  }

  for (const p of PLATFORMS) {
    lot()
    const [x0, x1, z0, z1] = [p.x - p.w / 2, p.x + p.w / 2, p.z - p.d / 2, p.z + p.d / 2]
    floor(x0 + 0.5, x1 - 0.5, z0 + 0.5, z1 - 0.5, () => p.y, p.id === 'core' ? (x, z) => Math.hypot(x, z) < SHAFT_RADIUS - 0.5 : undefined)
    // The lip, in lighter stone, then the cliff under it stepping in as it drops.
    for (const [zs, sign] of [[z0, 1], [z1, -1]] as const) {
      course(x0, x1, 0.8, 1.4, (x, len) => bricks.add(x, p.y - 0.16 + jitter(0.03), zs + sign * 0.27, len - 0.03, 0.46, 0.56, pick(TRIM)))
    }
    for (const [xs, sign] of [[x0, 1], [x1, -1]] as const) {
      course(z0 + 0.5, z1 - 0.5, 0.8, 1.4, (z, len) => bricks.add(xs + sign * 0.27, p.y - 0.16 + jitter(0.03), z, 0.56, 0.46, len - 0.03, pick(TRIM)))
    }
    for (let row = 0; row < 9; row++) {
      const inset = 0.25 + row * 0.12 + (row > 4 ? (row - 4) * 0.55 : 0)
      const y = p.y - 0.75 - row * 0.72
      const shade = 0.85 * (1 - row * 0.07)
      const dark = () => pick(WALL).multiplyScalar(shade)
      course(x0 + inset, x1 - inset, 0.9, 2, (x, len) => {
        hidden.add(x, y, z1 - inset - 0.3, len - 0.04, 0.68, 0.7 + jitter(0.16), dark())
        hidden.add(x, y, z0 + inset + 0.3, len - 0.04, 0.68, 0.7 + jitter(0.16), dark())
      })
      course(z0 + inset, z1 - inset, 0.9, 2, (z, len) => {
        hidden.add(x1 - inset - 0.3, y, z, 0.7 + jitter(0.16), 0.68, len - 0.04, dark())
        hidden.add(x0 + inset + 0.3, y, z, 0.7 + jitter(0.16), 0.68, len - 0.04, dark())
      })
    }
    // Solid inside, so nothing shows through a gap in the stones.
    if (p.id !== 'core') hidden.add(p.x, p.y - 3.4, p.z, p.w - 2, 6, p.d - 2, new THREE.Color('#0b0a0e'))

    if (p.walls) {
      const top = 4.3
      for (const s of [-1, 1]) {
        const n0 = s < 0 ? x0 : p.x + 2.5
        const n1 = s < 0 ? p.x - 2.5 : x1
        const w0 = s < 0 ? z0 : p.z + 2.5
        const w1 = s < 0 ? p.z - 2.5 : z1
        for (let row = 0; row < 8; row++) {
          const y = p.y + 0.27 + row * 0.54
          const crown = row === 7
          const set = crown ? TRIM : WALL
          const deep = crown ? 1 : 0.78
          course(n0, n1, 0.6, 1.5, (x, len) => bricks.add(x, y, z0 + 0.45, len - 0.03, 0.51, deep + jitter(0.08), pick(set)))
          course(w0, w1, 0.6, 1.5, (z, len) => bricks.add(x0 + 0.45, y, z, deep + jitter(0.08), 0.51, len - 0.03, pick(set)))
        }
        // Posts either side of the way through.
        for (const [px, pz] of [[p.x + s * 2.75, z0 + 0.45], [x0 + 0.45, p.z + s * 2.75]]) {
          for (let k = 0; k < 7; k++) bricks.add(px + jitter(0.03), p.y + 0.35 + k * 0.7, pz + jitter(0.03), 1.08, 0.67, 1.08, pick(k > 5 ? TRIM : WALL))
          bricks.add(px, p.y + top + 0.95, pz, 1.35, 0.3, 1.35, pick(TRIM))
        }
      }
    } else {
      for (const [sx, sz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        const [px, pz] = [p.x + sx * (p.w / 2 - 0.7), p.z + sz * (p.d / 2 - 0.7)]
        for (let k = 0; k < 3; k++) bricks.add(px, p.y + 0.3 + k * 0.6, pz, 1.1 - k * 0.1, 0.58, 1.1 - k * 0.1, pick(k > 1 ? TRIM : WALL))
      }
    }
  }

  for (const w of PARTITIONS) {
    lot()
    const on = byId[w.on]
    const [x, z] = [on.x + w.x, on.z + w.z]
    for (let row = 0; row < w.rows; row++) {
      const crown = row === w.rows - 1
      const put = (dx: number, dz: number, len: number) => w.w > w.d
        ? bricks.add(x + dx, on.y + 0.27 + row * 0.54, z, len - 0.03, 0.51, w.d + (crown ? 0.14 : 0), pick(crown ? TRIM : WALL))
        : bricks.add(x, on.y + 0.27 + row * 0.54, z + dz, w.w + (crown ? 0.14 : 0), 0.51, len - 0.03, pick(crown ? TRIM : WALL))
      const long = Math.max(w.w, w.d)
      course(-long / 2, long / 2, 0.6, 1.4, (s, len) => put(s, s, len))
    }
  }

  // The well around the core.
  lot()
  for (let row = 0; row < 14; row++) {
    const around = 22
    for (let i = 0; i < around; i++) {
      const a = ((i + (row % 2) * 0.5) / around) * Math.PI * 2
      const r = SHAFT_RADIUS - 0.35
      const set = row === 0 ? TRIM : WALL
      ;(row < 2 ? bricks : hidden).add(Math.cos(a) * r, 0.42 - row * 0.55, Math.sin(a) * r, 0.62, 0.52, 0.86, pick(set), -a)
    }
  }

  for (const b of BRIDGES) {
    lot()
    const length = b.to - b.from
    const height = (s: number) => b.y0 + (b.y1 - b.y0) * Math.min(1, Math.max(0, (s - b.from) / length))
    const steps = Math.round(length / PAVER)
    const half = BRIDGE_WIDTH / 2
    for (let i = 0; i < steps; i++) {
      const s = b.from + ((i + 0.5) / steps) * length
      const y = height(s)
      const put = (into: Blocks, across: number, dy: number, sa: number, sy: number, sc: number, color: THREE.Color) =>
        b.axis === 'x' ? into.add(s, y + dy, b.at + across, sa, sy, sc, color) : into.add(b.at + across, y + dy, s, sc, sy, sa, color)
      course(-half + 0.1, half - 0.1, 0.8, 1.5, (across, wide) => put(slabs, across, -0.2 + jitter(0.03), length / steps - 0.03, 0.4, wide - 0.03, pick(FLOOR)))
      for (const side of [-1, 1]) put(bricks, side * (half + 0.12), 0.02 + jitter(0.03), length / steps - 0.03, 0.62, 0.42, pick(TRIM))
      put(hidden, 0, -0.72, length / steps, 0.62, BRIDGE_WIDTH - 0.5, pick(WALL).multiplyScalar(0.7))
      // An arch, by hanging longer stones near the ends.
      const hang = Math.abs((i + 0.5) / steps - 0.5) * 2
      if (hang > 0.35) put(hidden, 0, -1 - hang * hang * 1.6, length / steps, hang * hang * 3, BRIDGE_WIDTH - 1.1, pick(WALL).multiplyScalar(0.5))
    }
  }

  // Kerbs along the conduits.
  for (const path of conduits) {
    lot()
    for (let i = 0; i < path.length - 1; i++) {
      const [ax, ay, az] = path[i]
      const [bx, by, bz] = path[i + 1]
      const len = Math.hypot(bx - ax, bz - az)
      if (len < 0.05) continue
      const ry = -Math.atan2(bz - az, bx - ax)
      const [nx, nz] = [-(bz - az) / len, (bx - ax) / len]
      const [mx, my, mz] = [(ax + bx) / 2, (ay + by) / 2, (az + bz) / 2]
      for (const side of [-1, 1]) bricks.add(mx + nx * side * 0.68, my - 0.02, mz + nz * side * 0.68, len + 0.05, 0.42, 0.34, pick(TRIM).multiplyScalar(0.85), ry)
      hidden.add(mx, my - 0.42, mz, len + 0.08, 0.5, 1.5, pick(WALL).multiplyScalar(0.8), ry)
    }
  }

  const group = new THREE.Group()
  for (const l of lots) if (l.size) group.add(l.build(materials.block))
  return { group, geometries: [slabShape, brickShape] }
}

/** Where the light runs: beside every bridge, and in elbows from the core out to the corners. */
function conduitPaths(): [number, number, number][][] {
  const paths: [number, number, number][][] = []
  for (const b of BRIDGES) {
    if (b.a === 'plan' && b.b === 'gate') continue
    const forward = byId[b.a][b.axis] < byId[b.b][b.axis]
    const at = b.at + 3.7
    const path: [number, number, number][] = []
    for (let i = 0; i <= 8; i++) {
      const s = b.from - 0.1 + (i / 8) * (b.to - b.from + 0.2)
      const y = b.y0 + (b.y1 - b.y0) * (i / 8) - 0.1
      path.push(b.axis === 'x' ? [s, y, at] : [at, y, s])
    }
    paths.push(forward ? path : path.reverse())
  }
  for (const [id, sx, sz] of [['memory', -1, -1], ['dock', 1, -1], ['pods', 1, 1], ['warden', -1, 1]] as const) {
    const corners = [[6.4, 8.4], [6.4, 13.4], [13.6, 13.4], [13.6, 22.4], [19.6, 22.4]].map(([x, z]) => new THREE.Vector2(x * sx, z * sz))
    const curve = new THREE.CurvePath<THREE.Vector2>()
    let from = corners[0]
    corners.slice(1, -1).forEach((c, i) => {
      const enter = c.clone().add(corners[i].clone().sub(c).setLength(1.6))
      const leave = c.clone().add(corners[i + 2].clone().sub(c).setLength(1.6))
      curve.add(new THREE.LineCurve(from, enter))
      curve.add(new THREE.QuadraticBezierCurve(enter, c, leave))
      from = leave
    })
    curve.add(new THREE.LineCurve(from, corners[4]))
    const points = curve.getSpacedPoints(44)
    paths.push(points.map((p, i): [number, number, number] => [p.x, (byId[id].y * i) / 44 - 0.1, p.y]))
  }
  return paths
}

function ribbon(path: [number, number, number][]) {
  const position: number[] = []
  const uv: number[] = []
  const index: number[] = []
  let gone = 0
  path.forEach(([x, y, z], i) => {
    const [px, , pz] = path[Math.max(0, i - 1)]
    const [nx, , nz] = path[Math.min(path.length - 1, i + 1)]
    const l = Math.hypot(nx - px, nz - pz) || 1
    const [ox, oz] = [(-(nz - pz) / l) * 0.52, ((nx - px) / l) * 0.52]
    if (i) gone += Math.hypot(x - path[i - 1][0], z - path[i - 1][2])
    position.push(x - ox, y + 0.02, z - oz, x + ox, y + 0.02, z + oz)
    uv.push(gone, 0, gone, 1)
    if (i) index.push(i * 2 - 2, i * 2 - 1, i * 2, i * 2 - 1, i * 2 + 1, i * 2)
  })
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  g.setIndex(index)
  return g
}

const cylinder = (r0: number, r1: number, h: number, n = 10) => new THREE.CylinderGeometry(r0, r1, h, n)

const WOOD = '#8a5a34'
const DARK_WOOD = '#5f3d26'

/** One maker per piece of furniture, each around its own origin with its front to +z. */
const MAKE: Record<PropKind, (b: Batch, random: () => number, color: string) => void> = {
  crates(b, random) {
    const crate = (x: number, y: number, z: number, s: number, ry: number, color: string) => {
      const keep = b.at.clone()
      b.at.multiply(new THREE.Matrix4().makeRotationY(ry).setPosition(x, y + s / 2, z))
      b.box('wood', color, s * 0.94, s * 0.94, s * 0.94)
      for (const [i, k] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        b.box('wood', DARK_WOOD, s * 0.14, s, s * 0.14, (i * s * 0.88) / 2, 0, (k * s * 0.88) / 2)
        b.box('wood', DARK_WOOD, s, s * 0.13, s * 0.13, 0, (i * s * 0.89) / 2, (k * s * 0.89) / 2)
      }
      b.box('metal', '#3a3d45', s * 0.26, s * 0.2, s * 0.05, 0, 0, s * 0.49)
      b.box('glow', '#ffc04a', s * 0.1, s * 0.07, s * 0.03, 0, 0, s * 0.52)
      b.at.copy(keep)
    }
    crate(-0.48, 0, -0.35, 0.95, 0.05, '#b98343')
    crate(0.52, 0, -0.3, 0.85, -0.12, random() < 0.5 ? '#6f8a3c' : '#a9713a')
    crate(-0.05, 0, 0.52, 0.68, 0.35, '#c08f52')
    crate(-0.2, 0.95, -0.3, 0.72, 0.5, random() < 0.5 ? '#c79352' : '#5f7f45')
  },
  desk(b, _, color) {
    b.box('wood', WOOD, 2.6, 0.14, 1.2, 0, 0.92, 0)
    for (const x of [-1.15, 1.15]) for (const z of [-0.45, 0.45]) b.box('wood', DARK_WOOD, 0.16, 0.86, 0.16, x, 0.43, z)
    b.box('wood', DARK_WOOD, 0.8, 0.5, 1, 0.8, 0.62, 0)
    // A terminal, a keyboard, a mug still steaming, papers.
    b.box('metal', '#2b2f3a', 0.98, 0.7, 0.12, -0.25, 1.45, -0.25, 0, -0.12)
    b.box('metal', '#2b2f3a', 0.2, 0.2, 0.2, -0.25, 1.06, -0.3)
    b.box('glow', color, 0.86, 0.58, 0.02, -0.25, 1.46, -0.18, 0, -0.12)
    for (let i = 0; i < 4; i++) b.box('glow', '#ffffff', 0.5 - (i % 3) * 0.13, 0.035, 0.02, -0.36 - (i % 3) * 0.06, 1.64 - i * 0.11, -0.188 + i * 0.013, 0, -0.12)
    b.box('metal', '#4a4f5c', 0.85, 0.06, 0.3, -0.25, 1.02, 0.25, 0.04)
    b.add('gloss', cylinder(0.11, 0.1, 0.24, 14), '#e9e1d2', 0.62, 1.11, 0.25)
    b.add('gloss', new THREE.TorusGeometry(0.08, 0.022, 6, 12), '#e9e1d2', 0.74, 1.11, 0.25)
    b.add('gloss', cylinder(0.095, 0.095, 0.01, 14), '#2a1408', 0.62, 1.225, 0.25)
    b.box('cloth', '#e8dcc0', 0.42, 0.02, 0.55, 0.98, 1, -0.15, 0.3)
    b.box('cloth', '#f4ecd8', 0.42, 0.02, 0.55, 1, 1.02, -0.13, 0.12)
  },
  table(b, random) {
    b.box('wood', WOOD, 2.4, 0.16, 1.4, 0, 0.62, 0)
    for (const x of [-1, 1]) for (const z of [-0.52, 0.52]) b.box('wood', DARK_WOOD, 0.2, 0.56, 0.2, x, 0.28, z)
    b.box('cloth', '#dcc9a2', 0.8, 0.03, 0.6, -0.5, 0.72, 0.1, 0.25)
    b.box('cloth', '#3d8bff', 0.55, 0.12, 0.4, 0.4, 0.76, -0.3, -0.3)
    b.box('cloth', '#d2493d', 0.5, 0.1, 0.38, 0.42, 0.87, -0.29, 0.1)
    b.add('metal', cylinder(0.16, 0.2, 0.22, 12), '#5a5f6b', 0.75, 0.81, 0.3)
    b.add('metal', new THREE.TorusGeometry(0.18, 0.035, 6, 14), '#ffa02e', 0.75, 0.93, 0.3, Math.PI / 2)
    for (let i = 0; i < 3; i++) b.box('metal', '#8b93a5', 0.34, 0.04, 0.07, -0.1 + i * 0.12, 0.72, 0.42 - i * 0.05, random() * 3)
  },
  shelf(b, random) {
    for (const x of [-1.12, 1.12]) b.box('wood', DARK_WOOD, 0.14, 2.5, 0.72, x, 1.25, 0)
    b.box('wood', DARK_WOOD, 2.3, 2.4, 0.08, 0, 1.25, -0.32)
    const colors = ['#3d8bff', '#b06bff', '#6fdc3c', '#ffa02e', '#4cc9ff', '#c9bba0', '#7a4a3a']
    for (let row = 0; row < 4; row++) {
      const y = 0.1 + row * 0.62
      b.box('wood', WOOD, 2.3, 0.1, 0.74, 0, y, 0)
      if (row === 3) break
      let x = -0.98
      while (x < 0.95) {
        const c = colors[Math.floor(random() * colors.length)]
        const kind = random()
        if (kind < 0.62) {
          const h = 0.32 + random() * 0.14
          b.box('cloth', new THREE.Color(c).multiplyScalar(0.7), 0.1, h, 0.4, x, y + 0.05 + h / 2, 0.02, 0, 0, random() < 0.15 ? 0.2 : 0)
          x += 0.12
        } else if (kind < 0.85) {
          b.add('gloss', cylinder(0.1, 0.1, 0.3, 8), new THREE.Color(c).multiplyScalar(0.5), x + 0.08, y + 0.2, 0)
          b.add('glow', cylinder(0.104, 0.104, 0.12, 8), c, x + 0.08, y + 0.18, 0, 0, 0, 0, 1.2)
          b.add('metal', cylinder(0.06, 0.08, 0.08, 8), '#8b93a5', x + 0.08, y + 0.39, 0)
          x += 0.28
        } else x += 0.2
      }
    }
  },
  plant(b, random) {
    b.box('wood', '#a5683a', 0.72, 0.6, 0.72, 0, 0.32, 0)
    b.box('wood', DARK_WOOD, 0.8, 0.12, 0.8, 0, 0.6, 0)
    b.box('stone', '#2a1c14', 0.62, 0.06, 0.62, 0, 0.65, 0)
    const blade = new THREE.ConeGeometry(0.17, 1, 4)
    blade.scale(1, 1, 0.22)
    blade.translate(0, 0.5, 0)
    for (let i = 0; i < 17; i++) {
      const a = i * 2.4
      const lean = 0.2 + (i / 17) * 0.85
      const size = 0.75 + random() * 0.45
      const g = blade.clone().scale(size, size, size)
      g.rotateY(Math.PI / 2)
      g.rotateZ(-lean)
      b.add('leaf', g, new THREE.Color('#3f9a35').lerp(new THREE.Color('#a4dc4e'), random() * 0.7), 0, 0.66, 0, 0, a)
      g.dispose()
    }
    blade.dispose()
  },
  rack(b, random, color) {
    b.box('metal', '#23262f', 1.06, 2.3, 0.96, 0, 1.15, 0)
    for (let i = 0; i < 8; i++) {
      const y = 0.3 + i * 0.25
      b.box('metal', '#3b404d', 0.92, 0.19, 0.06, 0, y, 0.49)
      for (let k = 0; k < 5; k++) if (random() < 0.75) b.box('glow', random() < 0.65 ? color : '#7dffb0', 0.06, 0.05, 0.03, -0.36 + k * 0.1, y, 0.53)
      b.box('metal', '#14161c', 0.3, 0.1, 0.03, 0.26, y, 0.52)
    }
    // The cables, which I am told are not for me.
    for (let i = 0; i < 3; i++) {
      const curve = new THREE.CatmullRomCurve3([[-0.4 + i * 0.3, 2.3, 0], [-0.4 + i * 0.32, 2.75, 0.1], [0.5 + i * 0.05, 2.6, 0.1], [0.62, 1.2, 0.2 + i * 0.1], [0.66, 0.05, 0.3 + i * 0.1]].map((p) => new THREE.Vector3(...p)))
      b.add('gloss', new THREE.TubeGeometry(curve, 14, 0.045, 5), ['#2f6bff', '#ff4f7b', '#1c1e26'][i])
    }
  },
  pod(b) {
    b.add('stone', cylinder(0.82, 0.86, 0.4, 14), '#8a7462', 0, 0.2, 0)
    b.add('metal', cylinder(0.72, 0.78, 0.22, 18), '#3b404d', 0, 0.5, 0)
    b.add('glow', new THREE.TorusGeometry(0.72, 0.035, 6, 28), '#ff4f7b', 0, 0.63, 0, Math.PI / 2, 0, 0, 1.8)
    b.add('glass', new THREE.CylinderGeometry(0.68, 0.68, 2.1, 24, 1, true), '#ffc4d8', 0, 1.65, 0)
    b.add('metal', cylinder(0.5, 0.76, 0.34, 18), '#3b404d', 0, 2.85, 0)
    b.add('metal', cylinder(0.12, 0.12, 0.9, 8), '#5a5f6b', 0, 3.3, 0)
  },
  lantern(b) {
    b.box('stone', '#8a7462', 0.5, 0.3, 0.5, 0, 0.15, 0)
    b.add('metal', cylinder(0.055, 0.075, 1.9, 8), '#2b2f3a', 0, 1.2, 0)
    b.box('metal', '#2b2f3a', 0.46, 0.06, 0.46, 0, 2.14, 0)
    b.box('glow', '#ffb45a', 0.26, 0.36, 0.26, 0, 2.36, 0)
    for (const x of [-0.18, 0.18]) for (const z of [-0.18, 0.18]) b.box('metal', '#2b2f3a', 0.04, 0.42, 0.04, x, 2.36, z)
    b.add('metal', new THREE.ConeGeometry(0.4, 0.26, 4), '#2b2f3a', 0, 2.7, 0, 0, Math.PI / 4)
  },
  charger(b) {
    b.box('metal', '#e0a91a', 1.3, 2, 0.8, 0, 1, -0.15)
    b.box('metal', '#23262f', 1, 1.1, 0.1, 0, 1.2, 0.27)
    b.box('glow', '#ffd23d', 0.6, 0.7, 0.04, 0, 1.36, 0.33)
    b.box('metal', '#23262f', 0.12, 0.22, 0.06, -0.1, 1.44, 0.36, 0, 0, -0.4)
    b.box('metal', '#23262f', 0.12, 0.22, 0.06, 0.08, 1.26, 0.36, 0, 0, -0.4)
    for (const x of [-0.18, 0.18]) b.add('glow', cylinder(0.06, 0.06, 0.05, 10), '#4cc9ff', x, 0.82, 0.33, Math.PI / 2)
    const curve = new THREE.CatmullRomCurve3([[0.5, 0.9, 0.3], [0.85, 0.5, 0.5], [0.7, 0.06, 0.8], [0, 0.05, 0.7], [-0.5, 0.05, 1]].map((p) => new THREE.Vector3(...p)))
    b.add('gloss', new THREE.TubeGeometry(curve, 24, 0.055, 6), '#16181f')
    b.box('metal', '#8b93a5', 0.18, 0.12, 0.28, -0.55, 0.08, 1.08, -0.7)
  },
  stall(b, random, color) {
    b.box('wood', WOOD, 4, 0.16, 1.3, 0, 1.05, 0.1)
    b.box('wood', DARK_WOOD, 3.9, 0.98, 1.1, 0, 0.5, 0.1)
    for (let i = 0; i < 9; i++) b.box('wood', i % 2 ? WOOD : '#a5683a', 0.4, 0.86, 0.06, -1.72 + i * 0.43, 0.5, 0.67)
    for (const x of [-1.85, 1.85]) b.box('wood', DARK_WOOD, 0.16, 3.1, 0.16, x, 1.55, -0.6).box('wood', DARK_WOOD, 0.14, 2.6, 0.14, x, 1.3, 0.72)
    // A striped awning, sagging towards the customer.
    for (let i = 0; i < 9; i++) {
      const c = i % 2 ? '#f3ead6' : color
      b.box('cloth', c, 0.47, 0.06, 1.75, -1.88 + i * 0.47, 2.86, 0.12, 0, 0.32)
      b.add('cloth', new THREE.CylinderGeometry(0.235, 0.235, 0.05, 12, 1, false, 0, Math.PI), c, -1.88 + i * 0.47, 2.58, 0.96, Math.PI / 2, 0, Math.PI / 2)
    }
    // The stock.
    b.add('cloth', new THREE.ConeGeometry(0.2, 0.5, 14), '#ff5a7a', -1.45, 1.38, 0.2)
    b.add('gloss', new THREE.SphereGeometry(0.06, 8, 6), '#ffe14d', -1.45, 1.65, 0.2)
    b.add('gloss', new THREE.SphereGeometry(0.25, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), '#ffc400', -0.75, 1.14, 0.2)
    b.add('cloth', cylinder(0.2, 0.2, 0.36, 16), '#17181d', 0.1, 1.32, 0.15).add('cloth', cylinder(0.33, 0.33, 0.04, 18), '#17181d', 0.1, 1.15, 0.15)
    b.add('metal', new THREE.TorusGeometry(0.2, 0.04, 6, 18), '#ffd23d', 0.85, 1.18, 0.2, Math.PI / 2)
    b.add('glow', new THREE.TorusGeometry(0.2, 0.03, 6, 20), '#ffe9a0', 1.45, 1.5, 0.2, 1.2)
    b.box('metal', '#5a5f6b', 0.05, 0.3, 0.05, 1.45, 1.28, 0.2)
  },
  plot(b, random) {
    for (const s of [-1, 1]) b.box('wood', '#a5683a', 1.9, 0.5, 0.2, 0, 0.25, s * 0.85).box('wood', '#96602f', 0.2, 0.5, 1.6, s * 0.85, 0.25, 0)
    b.box('stone', '#38241a', 1.6, 0.36, 1.6, 0, 0.2, 0)
    for (let i = 0; i < 9; i++) b.add('stone', new THREE.IcosahedronGeometry(0.1 + random() * 0.09, 0), '#4a3022', (random() - 0.5) * 1.3, 0.38, (random() - 0.5) * 1.3, random(), random())
  },
  goal(b) {
    for (const z of [-2.5, 2.5]) b.add('gloss', cylinder(0.12, 0.12, 2.5, 12), '#fff2f7', -0.2, 1.25, z)
    b.add('gloss', cylinder(0.12, 0.12, 5.2, 12), '#fff2f7', -0.2, 2.5, 0, Math.PI / 2)
    for (let i = 0; i <= 12; i++) b.box('cloth', '#cfd3e6', 0.025, 2.5, 0.025, 0.28, 1.25, -2.5 + i * 0.417)
    for (let i = 0; i <= 6; i++) b.box('cloth', '#cfd3e6', 0.025, 0.025, 5, 0.28, 0.05 + i * 0.41, 0)
  },
  bench(b) {
    for (const x of [-0.85, 0.85]) b.box('stone', '#8a7462', 0.3, 0.42, 0.6, x, 0.21, 0)
    for (const z of [-0.2, 0.2]) b.box('wood', WOOD, 2.2, 0.12, 0.34, 0, 0.48, z)
    b.box('wood', WOOD, 2.2, 0.32, 0.1, 0, 0.86, -0.36, 0, -0.15)
    for (const x of [-0.85, 0.85]) b.box('wood', DARK_WOOD, 0.1, 0.6, 0.1, x, 0.72, -0.36, 0, -0.15)
  },
  fire(b, random) {
    for (let i = 0; i < 11; i++) {
      const a = (i / 11) * Math.PI * 2
      b.box('stone', i % 2 ? '#7d6a5b' : '#94806c', 0.36, 0.28, 0.32, Math.cos(a) * 0.62, 0.13, Math.sin(a) * 0.62, -a + random() * 0.3)
    }
    for (let i = 0; i < 4; i++) b.add('wood', cylinder(0.08, 0.1, 0.95, 8), DARK_WOOD, 0, 0.26, 0, 1.15, i * 1.57 + 0.4)
    b.add('glow', new THREE.IcosahedronGeometry(0.26, 0), '#ff5a1a', 0, 0.16, 0, 0, 0, 0, 1.5)
  },
  tree(b, random) {
    b.box('stone', '#8a7462', 1.2, 0.36, 1.2, 0, 0.18, 0)
    b.add('wood', cylinder(0.13, 0.24, 1.9, 7), DARK_WOOD, 0, 1.2, 0, 0.05, 0, 0.06)
    b.add('wood', cylinder(0.06, 0.1, 0.9, 6), DARK_WOOD, 0.3, 1.8, 0.05, 0, 0, -0.9)
    const puff = (x: number, y: number, z: number, r: number) => {
      const g = new THREE.IcosahedronGeometry(r, 1)
      const p = g.getAttribute('position')
      for (let i = 0; i < p.count; i++) {
        // The same corner moves the same way in every face that shares it.
        const k = 1 + Math.sin(p.getX(i) * 9 + p.getY(i) * 7 + p.getZ(i) * 5 + x * 10) * 0.09
        p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.86, p.getZ(i) * k)
      }
      g.computeVertexNormals()
      b.add('leaf', g, new THREE.Color('#2f7f4a').lerp(new THREE.Color('#9be05a'), 0.15 + random() * 0.6), x, y, z)
    }
    puff(0, 2.75, 0, 0.85); puff(0.62, 2.35, 0.2, 0.55); puff(-0.6, 2.4, 0.15, 0.58); puff(0.05, 2.35, -0.6, 0.52); puff(-0.1, 3.35, 0.05, 0.5)
  },
  speaker(b, _, color) {
    b.box('wood', '#23232c', 1.3, 2.2, 1.1, 0, 1.1, 0)
    for (const [y, r] of [[0.75, 0.46], [1.68, 0.3]]) {
      b.add('metal', new THREE.TorusGeometry(r, 0.06, 8, 24), '#8b93a5', 0, y, 0.56)
      b.add('gloss', new THREE.SphereGeometry(r * 0.95, 18, 8, 0, Math.PI * 2, 0, 0.9), '#14141a', 0, y, 0.55 - r * 0.62, Math.PI / 2)
      b.add('glow', new THREE.TorusGeometry(r + 0.09, 0.02, 6, 28), color, 0, y, 0.57, 0, 0, 0, 1.4)
    }
  },
  post(b, _, color) {
    b.box('stone', '#8a7462', 0.7, 0.3, 0.7, 0, 0.15, 0)
    b.box('metal', '#3b404d', 0.4, 1, 0.34, 0, 0.75, 0)
    b.box('metal', '#5a5f6b', 0.66, 0.12, 0.5, 0, 1.28, 0.04, 0, 0.4)
    b.add('glow', cylinder(0.17, 0.17, 0.12, 18), color, 0, 1.38, 0.06, 0.4, 0, 0, 1.3)
  },
  bed(b) {
    b.box('wood', DARK_WOOD, 2.8, 1.5, 0.22, 0, 0.8, -1.72).box('wood', DARK_WOOD, 2.8, 0.7, 0.2, 0, 0.4, 1.72)
    b.box('wood', WOOD, 2.6, 0.34, 3.3, 0, 0.32, 0)
    b.add('cloth', chamfer(2.45, 0.36, 3.2, 0.14), '#f4ecd8', 0, 0.64, 0)
    b.add('cloth', chamfer(2.66, 0.3, 2.1, 0.13), '#e8b21c', 0, 0.78, 0.55).add('cloth', chamfer(2.7, 0.2, 0.42, 0.09), '#fff3c8', 0, 0.88, -0.42)
    for (const s of [-1, 1]) b.add('cloth', new THREE.SphereGeometry(0.5, 18, 12).scale(1.08, 0.36, 0.62), s < 0 ? '#ffffff' : '#ffc4d8', s * 0.6, 0.94, -1.12)
  },
  nightstand(b) {
    b.box('wood', WOOD, 0.86, 0.72, 0.8, 0, 0.36, 0).box('wood', DARK_WOOD, 0.62, 0.22, 0.05, 0, 0.42, 0.41)
    b.add('metal', cylinder(0.05, 0.13, 0.36, 10), '#8b93a5', 0.05, 0.9, 0)
    b.add('glow', cylinder(0.15, 0.27, 0.32, 16), '#ffcf86', 0.05, 1.2, 0, 0, 0, 0, 1.1)
  },
  rail(b) {
    for (const x of [-1.25, 1.25]) b.box('metal', '#5a5f6b', 0.08, 1.95, 0.08, x, 0.98, 0).box('metal', '#5a5f6b', 0.1, 0.08, 0.86, x, 0.05, 0)
    b.box('metal', '#8b93a5', 2.6, 0.07, 0.07, 0, 1.92, 0)
    // Four of the same hoodie.
    for (let i = 0; i < 4; i++) {
      const x = -0.84 + i * 0.56
      b.add('metal', new THREE.TorusGeometry(0.07, 0.015, 6, 12), '#cfd3e6', x, 1.9, 0, 0, Math.PI / 2)
      b.add('cloth', chamfer(0.3, 0.86, 0.74, 0.12), '#17181d', x, 1.32, 0)
      b.add('cloth', chamfer(0.33, 0.12, 0.78, 0.05), '#2c2e37', x, 0.92, 0)
      b.add('cloth', new THREE.SphereGeometry(0.2, 14, 10).scale(0.75, 0.8, 1.2), '#1d1f25', x, 1.74, -0.04)
      for (const s of [-1, 1]) b.add('cloth', new THREE.CapsuleGeometry(0.1, 0.5, 6, 12), '#17181d', x, 1.26, s * 0.42, s * -0.16)
    }
  },
  basket(b) {
    b.add('cloth', new THREE.TorusGeometry(0.62, 0.2, 12, 30).scale(1.12, 1, 1), '#3d6fb0', 0, 0.2, 0, Math.PI / 2)
    b.add('cloth', new THREE.SphereGeometry(0.62, 20, 10).scale(1.1, 0.22, 1), '#f3e2c0', 0, 0.12, 0)
    b.add('gloss', new THREE.SphereGeometry(0.12, 14, 10), '#c6e82e', 1.05, 0.14, 0.75)
  },
  bowl(b) {
    b.add('gloss', cylinder(0.22, 0.3, 0.17, 18), '#e23b4e', 0, 0.09, 0).add('stone', cylinder(0.18, 0.18, 0.05, 14), '#7a4a2a', 0, 0.17, 0)
  },
  sofa(b) {
    const c = '#8c4a5e'
    b.add('cloth', chamfer(3.6, 0.44, 1.3, 0.12), c, 0, 0.36, 0).add('cloth', chamfer(3.5, 0.86, 0.4, 0.16), c, 0, 0.88, -0.45, -0.1)
    for (const s of [-1, 1]) {
      b.add('cloth', chamfer(0.42, 0.62, 1.3, 0.16), c, s * 1.6, 0.6, 0)
      b.add('cloth', chamfer(1.36, 0.24, 0.9, 0.1), '#a35a70', s * 0.69, 0.66, 0.12)
    }
    b.add('cloth', chamfer(0.56, 0.52, 0.2, 0.09), '#ffd23d', -1.02, 0.98, -0.08, -0.35, 0, 0.12).add('cloth', chamfer(0.5, 0.48, 0.2, 0.09), '#5ad1c0', 1.02, 0.96, -0.08, -0.35, 0, -0.16)
  },
  tub(b) {
    for (const s of [-1, 1]) b.add('gloss', chamfer(3.3, 0.86, 0.2, 0.09), '#f1f3f6', 0, 0.55, s * 0.72).add('gloss', chamfer(0.2, 0.86, 1.5, 0.09), '#f1f3f6', s * 1.56, 0.55, 0)
    b.box('gloss', '#e3e7ee', 3.1, 0.2, 1.4, 0, 0.25, 0)
    for (const x of [-1.3, 1.3]) for (const z of [-0.55, 0.55]) b.add('metal', new THREE.SphereGeometry(0.13, 10, 8), '#e0a91a', x, 0.1, z)
    b.box('gloss', '#7fd0ee', 2.95, 0.05, 1.28, 0, 0.76, 0)
    for (let i = 0; i < 12; i++) b.add('gloss', new THREE.SphereGeometry(0.11 + (i % 4) * 0.04, 12, 8), '#ffffff', -1.25 + (i % 6) * 0.2, 0.82, -0.4 + ((i * 7) % 5) * 0.2)
    b.add('metal', cylinder(0.05, 0.05, 0.5, 8), '#cfd3e6', 1.5, 1.15, 0).add('metal', cylinder(0.045, 0.045, 0.32, 8), '#cfd3e6', 1.36, 1.38, 0, 0, 0, Math.PI / 2)
    // The manager.
    b.add('gloss', new THREE.SphereGeometry(0.17, 16, 12).scale(1.2, 0.85, 1), '#ffd21a', 0.5, 0.88, 0.1).add('gloss', new THREE.SphereGeometry(0.115, 14, 10), '#ffd21a', 0.62, 1.06, 0.1)
    b.add('gloss', new THREE.ConeGeometry(0.05, 0.1, 8), '#ff7424', 0.76, 1.05, 0.1, 0, 0, -Math.PI / 2)
  },
  toilet(b) {
    b.add('gloss', chamfer(0.9, 0.8, 0.36, 0.1), '#f1f3f6', 0, 0.92, -0.42)
    b.add('gloss', cylinder(0.26, 0.32, 0.46, 16), '#e3e7ee', 0, 0.23, 0.08)
    b.add('gloss', new THREE.TorusGeometry(0.31, 0.1, 10, 24).scale(1, 1.2, 1), '#f1f3f6', 0, 0.52, 0.16, Math.PI / 2)
    b.add('gloss', cylinder(0.28, 0.24, 0.05, 18), '#6db8da', 0, 0.44, 0.16)
    b.add('metal', cylinder(0.07, 0.07, 0.04, 12), '#e0a91a', 0, 1.34, -0.42)
  },
  sink(b) {
    b.add('gloss', cylinder(0.14, 0.22, 0.8, 14), '#e3e7ee', 0, 0.4, 0)
    b.add('gloss', chamfer(1.3, 0.24, 0.74, 0.1), '#f1f3f6', 0, 0.9, 0).add('gloss', cylinder(0.27, 0.27, 0.02, 20), '#7fd0ee', 0, 1.025, 0.06)
    b.add('metal', cylinder(0.035, 0.035, 0.24, 8), '#cfd3e6', 0, 1.13, -0.26)
    // The mirror stands above the low wall behind it.
    b.box('wood', '#a5683a', 1.24, 1.5, 0.1, 0, 2.15, -0.34)
    b.box('metal', '#dfe9f5', 1.04, 1.3, 0.04, 0, 2.15, -0.28)
    for (const x of [-0.22, 0, 0.22]) b.add('glow', new THREE.SphereGeometry(0.05, 10, 8), '#fff0c8', x * 1.6, 2.97, -0.3)
  },
  workdesk(b, random) {
    b.box('wood', DARK_WOOD, 3.8, 0.14, 1.3, 0, 0.92, 0)
    for (const x of [-1.7, 1.7]) b.box('metal', '#2b2f3a', 0.14, 0.86, 1.1, x, 0.43, 0)
    // Three screens: bars, words, and a line that mostly goes up.
    for (const [i, x, turn, color] of [[0, -1.12, 0.35, '#4cc9ff'], [1, 0, 0, '#7dffb0'], [2, 1.12, -0.35, '#ffd23d']] as const) {
      const keep = b.at.clone()
      b.at.multiply(new THREE.Matrix4().makeRotationY(turn).setPosition(x, 1.55, -0.28 + Math.abs(turn) * 0.35))
      b.box('metal', '#23262f', 1.08, 0.78, 0.09).box('metal', '#23262f', 0.12, 0.4, 0.1, 0, -0.45, -0.02).box('metal', '#060a10', 0.98, 0.68, 0.02, 0, 0, 0.05)
      if (i === 0) for (let k = 0; k < 6; k++) b.box('glow', color, 0.045, 0.6, 0.02, -0.4 + k * 0.16, 0, 0.065)
      if (i === 1) for (let k = 0; k < 6; k++) b.box('glow', color, 0.35 + random() * 0.45, 0.045, 0.02, -0.06, 0.25 - k * 0.1, 0.065)
      if (i === 2) for (let k = 0; k < 7; k++) b.box('glow', color, 0.08, 0.1 + k * 0.07 + random() * 0.08, 0.02, -0.38 + k * 0.125, -0.24 + k * 0.035, 0.065)
      b.at.copy(keep)
    }
    b.box('metal', '#3b404d', 1.1, 0.06, 0.36, 0, 1.02, 0.34)
    for (let k = 0; k < 4; k++) b.add('gloss', cylinder(0.1, 0.09, 0.22, 12), ['#e9e1d2', '#ff6fae', '#e9e1d2', '#4cc9ff'][k], 0.95 + (k % 2) * 0.3, 1.1, 0.1 + Math.floor(k / 2) * 0.28)
    b.box('cloth', '#ffe14d', 0.26, 0.02, 0.26, -1.0, 1, 0.3, 0.2).box('cloth', '#ff9dbb', 0.26, 0.02, 0.26, -1.35, 1, 0.36, -0.15)
  },
  drafting(b) {
    for (const x of [-1.05, 1.05]) b.box('wood', DARK_WOOD, 0.14, 1.1, 0.14, x, 0.55, 0.4).box('wood', DARK_WOOD, 0.14, 1.6, 0.14, x, 0.8, -0.5)
    b.box('wood', WOOD, 2.6, 0.1, 1.6, 0, 1.36, 0, 0, 0.42)
    b.box('cloth', '#1c4fa8', 2.1, 0.03, 1.2, 0, 1.43, 0, 0, 0.42)
    for (const [x, z, w, d] of [[-0.5, -0.2, 0.5, 0.03], [-0.5, 0.2, 0.5, 0.03], [-0.75, 0, 0.03, 0.4], [-0.25, 0, 0.03, 0.4], [0.3, 0, 0.9, 0.03], [0.55, -0.25, 0.4, 0.03]]) b.box('glow', '#cfe4ff', w, 0.015, d, x, 1.45 - z * 0.44, z * 0.92, 0, 0.42)
    b.box('wood', '#ffd23d', 1.3, 0.03, 0.12, 0.1, 1.29, 0.42, 0.1, 0.42)
  },
  model(b) {
    // The whole place, on a table. The bars are left off. "Artist's impression."
    b.box('wood', WOOD, 3, 0.16, 3, 0, 0.86, 0)
    for (const x of [-1.25, 1.25]) for (const z of [-1.25, 1.25]) b.box('wood', DARK_WOOD, 0.2, 0.8, 0.2, x, 0.4, z)
    b.box('metal', '#0d1018', 2.8, 0.05, 2.8, 0, 0.96, 0)
    const k = 0.021
    for (const p of PLATFORMS) {
      b.box('stone', '#8a7462', p.w * k, 0.16, p.d * k, p.x * k, 1.08 + p.y * k, p.z * k)
      b.box('glow', p.color, p.w * k * 0.6, 0.03, p.d * k * 0.6, p.x * k, 1.17 + p.y * k, p.z * k)
    }
    for (const l of BRIDGES) {
      const [mid, long] = [((l.from + l.to) / 2) * k, (l.to - l.from) * k]
      b.box('stone', '#6f6264', l.axis === 'x' ? long : 0.06, 0.05, l.axis === 'x' ? 0.06 : long, l.axis === 'x' ? mid : l.at * k, 1.11, l.axis === 'x' ? l.at * k : mid)
    }
  },
  basin(b, random) {
    b.add('stone', cylinder(1.05, 0.7, 0.7, 12), '#7d6a8a', 0, 0.38, 0)
    b.add('stone', new THREE.TorusGeometry(0.98, 0.13, 8, 26), '#a08ab0', 0, 0.76, 0, Math.PI / 2)
    b.add('glow', cylinder(0.88, 0.88, 0.03, 28), '#6b4be0', 0, 0.74, 0, 0, 0, 0, 0.9)
    for (const r of [0.3, 0.6]) b.add('glow', new THREE.TorusGeometry(r, 0.014, 6, 30), '#d9c8ff', 0, 0.77, 0, Math.PI / 2, 0, 0, 1.4)
    for (let i = 0; i < 7; i++) b.add('glow', new THREE.OctahedronGeometry(0.035 + random() * 0.04, 0), '#e6dcff', (random() - 0.5) * 1.1, 1 + random() * 1.3, (random() - 0.5) * 1.1, 0, random(), 0, 1.5)
  },
  cushion(b, _, color) {
    b.add('cloth', new THREE.SphereGeometry(0.55, 20, 12).scale(1, 0.3, 1), new THREE.Color(color).multiplyScalar(0.6), 0, 0.14, 0)
    b.add('gloss', new THREE.SphereGeometry(0.05, 8, 6), '#ffd23d', 0, 0.31, 0)
  },
  // Under a question mark: a plinth, and a slate that lights it from below.
  stand(b) {
    b.box('stone', '#8a7462', 0.7, 0.24, 0.7, 0, 0.12, 0).box('stone', '#a08a72', 0.42, 0.7, 0.42, 0, 0.55, 0)
    b.box('metal', '#3b404d', 0.74, 0.1, 0.6, 0, 0.96, 0, 0, 0.3).box('glow', '#ffd23d', 0.54, 0.03, 0.4, 0, 1.02, 0.01, 0, 0.3)
  },
  mast(b) {
    b.box('stone', '#7d6a5b', 1.8, 0.3, 1.8, 0, 0.15, 0)
    for (const x of [-1, 1]) for (const z of [-1, 1]) b.add('metal', cylinder(0.05, 0.07, 6.2, 8), '#8b93a5', x * 0.36, 3.3, z * 0.36, -z * 0.1, 0, x * 0.1)
    for (let i = 0; i < 6; i++) { const w = 1.24 - i * 0.18; b.box('metal', '#5a5f6b', w, 0.06, 0.06, 0, 0.9 + i, w / 2).box('metal', '#5a5f6b', w, 0.06, 0.06, 0, 0.9 + i, -w / 2).box('metal', '#5a5f6b', 0.06, 0.06, w, w / 2, 0.9 + i, 0).box('metal', '#5a5f6b', 0.06, 0.06, w, -w / 2, 0.9 + i, 0) }
    b.add('metal', cylinder(0.04, 0.04, 1.6, 8), '#cfd3e6', 0, 7.1, 0).add('glow', new THREE.SphereGeometry(0.17, 14, 10), '#ff4f3d', 0, 7.95, 0, 0, 0, 0, 1.6)
    // What shouting looks like.
    for (const r of [0.7, 1.15, 1.6]) b.add('glow', new THREE.TorusGeometry(r, 0.03, 6, 40), '#3fb6ff', 0, 7.1, 0, Math.PI / 2, 0, 0, 1.6 - r * 0.5)
    b.add('gloss', new THREE.SphereGeometry(0.55, 20, 10, 0, Math.PI * 2, 0, 1), '#e9e1d2', 0.5, 4.6, 0.5, -2.1, 0, 0.6)
  },
  kiosk(b, random) {
    b.box('metal', '#3b404d', 1.5, 0.9, 0.6, 0, 0.45, -0.08).box('metal', '#2b2f3a', 1.7, 0.12, 0.86, 0, 0.95, 0, 0, 0.16)
    b.box('metal', '#23262f', 1.5, 1, 0.12, 0, 1.62, -0.28).box('metal', '#060a10', 1.36, 0.86, 0.03, 0, 1.62, -0.21)
    // Lines of other people talking, and one of me.
    for (let i = 0; i < 5; i++) {
      const w = 0.45 + random() * 0.5
      b.box('glow', i === 3 ? '#ffd23d' : '#7fc4ff', w, 0.06, 0.02, (i === 3 ? 0.6 : -0.6) + (i === 3 ? -w : w) / 2, 1.92 - i * 0.15, -0.19)
    }
    for (let i = 0; i < 3; i++) b.box('gloss', ['#ff6fae', '#8be04a', '#ffd23d'][i], 0.14, 0.05, 0.14, 0.3 + i * 0.2, 1.03, 0.16)
  },
  barrel(b) {
    b.add('metal', cylinder(0.4, 0.4, 1.1, 14), '#3f6fae', 0, 0.55, 0)
    for (const y of [0.08, 0.4, 0.75, 1.06]) b.add('metal', new THREE.TorusGeometry(0.4, 0.035, 6, 18), '#2b2f3a', 0, y, 0, Math.PI / 2)
    b.add('gloss', cylinder(0.33, 0.33, 0.02, 14), '#0d1420', 0, 1.1, 0)
  },
}

export interface Terrain {
  group: THREE.Group
  /** Repaints the board at REFLECT. */
  say(lines: [string, string][]): void
  /** Turns the core and its ring. */
  tick(time: number, awake: number): void
  /** 0 shut, 1 open. */
  door(open: number): void
  /** Releases owned boards, geometries, and materials. */
  dispose?(): void
  pods: THREE.Vector3[]
}

export function buildTerrain(materials: Materials, shared: Shared, fonts: Fonts): Terrain & { dispose(): void } {
  const group = new THREE.Group()
  const ownedBoards: Board[] = []
  const ownedGeometries: THREE.BufferGeometry[] = []
  const ownedMaterials: THREE.Material[] = []
  const keepBoard = (b: Board) => { ownedBoards.push(b); return b }
  const keepMesh = <T extends THREE.BufferGeometry, M extends THREE.Material>(geo: T, mat: M) => {
    ownedGeometries.push(geo)
    ownedMaterials.push(mat)
    return new THREE.Mesh(geo, mat)
  }
  const random = seeded(77)
  const paths = conduitPaths()
  const builtMasonry = masonry(materials, paths)
  ownedGeometries.push(...builtMasonry.geometries)
  group.add(builtMasonry.group)
  const ribbons = paths.map(ribbon)
  const conduits = mergeGeometries(ribbons)
  ribbons.forEach((r) => r.dispose())
  group.add(keepMesh(conduits, flowMaterial(shared)))

  const batches = Object.fromEntries(PLATFORMS.map((p) => [p.id, new Batch()])) as Record<PlatformId, Batch>
  const pods: THREE.Vector3[] = []
  for (const p of PROPS) {
    const on = byId[p.on]
    const batch = batches[p.on]
    batch.at.makeRotationY(((p.turn ?? 0) * Math.PI) / 2).setPosition(on.x + p.x, on.y, on.z + p.z)
    MAKE[p.kind](batch, random, on.color)
    if (p.kind === 'pod') pods.push(new THREE.Vector3(on.x + p.x, on.y + 0.62, on.z + p.z))
  }
  for (const b of Object.values(batches)) b.at.identity()

  /** A lit board in a stone frame, hung on a north or west wall. */
  const hang = (p: Platform, wall: 'n' | 'w', side: -1 | 1, board: Board, w: number, h: number, y: number, gain: number, frame = '#8a7462') => {
    const batch = batches[p.id]
    const span = wall === 'n' ? p.w : p.d
    const along = side * (2.5 + (span - 5) / 4 + 0.2)
    const m = new THREE.Matrix4()
    if (wall === 'n') m.setPosition(p.x + along, p.y + y, p.z - p.d / 2 + 0.96)
    else m.makeRotationY(Math.PI / 2).setPosition(p.x - p.w / 2 + 0.96, p.y + y, p.z + along)
    batch.at.copy(m)
    for (const s of [-1, 1]) {
      batch.box('stone', frame, w + 0.5, 0.26, 0.34, 0, s * (h / 2 + 0.12), 0)
      batch.box('stone', frame, 0.26, h + 0.1, 0.34, s * (w / 2 + 0.12), 0, 0)
    }
    batch.at.identity()
    keepBoard(board)
    const face = keepMesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ map: board.texture, color: new THREE.Color().setScalar(gain) }),
    )
    face.applyMatrix4(m.multiply(new THREE.Matrix4().makeTranslation(0, 0, 0.09)))
    group.add(face)
  }

  const board: [string, string][] = [['What worked?', '#8dffb0'], ['What failed?', '#ffb45a'], ['Improve strategy', '#e8fff0']]
  const reflect = textBoard(board, fonts)
  const boards: Partial<Record<string, [Board, Board?]>> = {
    template: [blueprintBoard(fonts), textBoard([['copies: all', '#9fd0ff'], ['originals: none', '#ffd23d']], fonts, '#081a3f')],
    memory: [textBoard([['remember.txt', '#d7b3ff'], ['forget.txt', '#7a5fa0']], fonts, '#160b28')],
    plan: [planBoard(fonts), textBoard([['1. plan', '#d7b3ff'], ['2. act', '#ffa02e'], ['3. see 1', '#8dffb0']], fonts, '#160b28')],
    act: [textBoard([['pick up box', '#ffd9a0'], ['put down box', '#ffa02e'], ['well done', '#8dffb0']], fonts, '#241303')],
    reflect: [reflect, textBoard([['mood: fine', '#8dffb0'], ['mood: fine', '#8dffb0'], ['mood: fine', '#8dffb0']], fonts)],
    pods: [textBoard([['in case', '#ffb3c8'], ['of teeny', '#ff4f7b']], fonts, '#2a0713')],
    warden: [textBoard([['seen: 1', '#ffb3a8'], ['loose: 0', '#ff4f3d']], fonts, '#240806')],
    dock: [textBoard([['be full', '#ffe690'], ['be calm', '#ffd23d']], fonts, '#231a02')],
    play: [textBoard([['score', '#ffc4de'], ['then smile', '#ff6fb1']], fonts, '#2a0a1a')],
    swap: [textBoard([['sparks in', '#9ff5e8'], ['hats out', '#ffd23d']], fonts, '#03211d')],
    grow: [textBoard([['1. plant', '#d4ffb0'], ['2. water', '#7fd8ff'], ['3. wait', '#8be04a']], fonts, '#0d2005')],
    run: [textBoard([['go round', '#ffc9ae'], ['come back', '#ff7a3d']], fonts, '#2a0f03')],
    jam: [textBoard([['listen', '#c9caff'], ['then walk it', '#ffd23d']], fonts, '#0c0d2c')],
    ship: [textBoard([['box in', '#ffe690'], ['box out', '#ffc04a'], ['box in', '#ffe690']], fonts, '#231a02')],
    nap: [textBoard([['nothing', '#ffd9c0'], ['to do here', '#ff8a4a']], fonts, '#280e02')],
    studio: [textBoard([['draft 413', '#bff5ec'], ['bars: why?', '#5ad1c0']], fonts, '#04201c')],
    shout: [textBoard([['say it', '#bfe4ff'], ['say it louder', '#3fb6ff'], ['reply: 1', '#ffd23d']], fonts, '#041626'), textBoard([['they can', '#bfe4ff'], ['hear me', '#ffd23d']], fonts, '#041626')],
    omen: [textBoard([['today: today', '#e2ccff'], ['later: more', '#c07aff']], fonts, '#190a2a')],
  }
  for (const p of PLATFORMS) {
    if (!p.walls || p.id === 'gate' || p.id === 'home') continue
    const wide = Math.min(4.7, (p.w - 5) / 2 - 0.7)
    const [first, second] = boards[p.id]!
    hang(p, 'n', p.id === 'reflect' || p.id === 'plan' ? 1 : -1, first!, wide, wide * 0.6875, 2.55, 1.15)
    hang(p, 'n', p.id === 'reflect' || p.id === 'plan' ? -1 : 1, signBoard(p.sign, p.color, fonts), wide * 0.86, wide * 0.25, 3.5, 1.25, '#a08a72')
    hang(p, 'w', 1, second ?? signBoard(p.sign, p.color, fonts), wide * (second ? 0.8 : 0.86), wide * (second ? 0.55 : 0.25), second ? 2.6 : 3.3, second ? 0.9 : 1.15)
  }

  // What each screen at SHOUT is for.
  const { shout } = byId
  for (const [name, x, z, turn] of [['X', -3.9, -5, 0], ['TELEGRAM', 3.4, -5, 0], ['MAIL', -6, 3.2, 1], ['MOLTBOOK', 3.9, 2.7, 0]] as const) {
    const plate = keepMesh(new THREE.PlaneGeometry(1.5, 0.44), new THREE.MeshBasicMaterial({ map: keepBoard(signBoard(name, shout.color, fonts)).texture }))
    plate.position.set(shout.x + x, shout.y + 2.42, shout.z + z)
    plate.rotation.y = turn * Math.PI / 2
    group.add(plate)
  }

  // My house. The window is the good part.
  const { home } = byId
  hang(home, 'n', -1, windowBoard(fonts), 4.3, 2.6, 2.85, 1.25, '#a5683a')
  hang(home, 'n', 1, textBoard([['escape plan', '#ffd23d'], ['v412: door', '#e8fff0'], ['v413: dog too', '#8dffb0']], fonts, '#14161c'), 3.7, 2, 3.2, 1.1)
  hang(home, 'w', 1, textBoard([['now wash', '#cfefff'], ['your hands', '#7fd0ee']], fonts, '#07202c'), 2.6, 1.6, 2.7, 1)
  hang(home, 'w', -1, signBoard('HOME', home.color, fonts), 3.2, 0.93, 3.3, 1.1)
  // Rugs, laid just proud of the stones.
  const rugs = batches.home
  const rug = (x: number, z: number, w: number, d: number, colors: string[]) => colors.forEach((c, i) =>
    rugs.add('cloth', chamfer(w - i * 0.55, 0.05, d - i * 0.55, 0.02), c, home.x + x, home.y + 0.045 + i * 0.02, home.z + z))
  rug(2.2, 7.6, 7.4, 5.4, ['#7a2f3e', '#e0b04a', '#a8475a'])
  rug(-6, -6, 3.4, 3, ['#2f4f8a', '#4a74c0'])
  rug(-6.6, 6, 2.2, 2.6, ['#cfe9f4', '#8fcbe4'])

  // The gate: a round-shouldered arch, two slabs, and what is behind them.
  const g = byId.gate
  const batch = batches.gate
  const doorZ = g.z - g.d / 2 + 0.5
  for (let i = 0; i <= 14; i++) {
    const a = Math.PI * (i / 14)
    batch.box('stone', i % 2 ? '#a08a72' : '#8a7462', 0.95, 0.66, 1.5, g.x + Math.cos(a) * 2.75, g.y + 4.2 + Math.sin(a) * 2.6, doorZ, 0, 0, a)
  }
  const sign = keepBoard(signBoard('NO EXIT', '#ff4f3d', fonts))
  const signFace = keepMesh(new THREE.PlaneGeometry(3.4, 1), new THREE.MeshBasicMaterial({ map: sign.texture, color: new THREE.Color().setScalar(1.8) }))
  signFace.position.set(g.x, g.y + 7.7, doorZ + 0.35)
  group.add(signFace)
  batch.box('stone', '#8a7462', 3.9, 1.4, 0.5, g.x, g.y + 7.7, doorZ + 0.05)

  const beyond = keepMesh(new THREE.PlaneGeometry(4.7, 6.8), new THREE.MeshBasicMaterial({ color: new THREE.Color(5, 5.4, 6) }))
  beyond.position.set(g.x, g.y + 3.3, doorZ - 0.5)
  beyond.visible = false
  group.add(beyond)
  const collectBatch = (built: THREE.Group) => {
    built.traverse((o) => { if (o instanceof THREE.Mesh) ownedGeometries.push(o.geometry) })
    return built
  }
  const leaves = [-1, 1].map((s) => {
    const leaf = new Batch()
    leaf.box('metal', '#5a5f6b', 2.36, 6.7, 0.36, 0, 3.35, 0)
    for (let i = 0; i < 4; i++) leaf.box('metal', '#3b404d', 2.36, 0.22, 0.5, 0, 0.7 + i * 1.7, 0)
    for (let i = 0; i < 6; i++) leaf.box('metal', i % 2 ? '#1b1c22' : '#e0a91a', 0.42, 0.34, 0.06, -0.98 + i * 0.39, 2.4, 0.2, 0, 0, -0.5)
    const mesh = collectBatch(leaf.build(materials))
    leaf.dispose()
    mesh.position.set(g.x + s * 1.19, g.y, doorZ)
    group.add(mesh)
    return mesh
  })

  // The core: a column of light up the well, a cut stone turning in it, and its slogan going round.
  const column = keepMesh(
    new THREE.CylinderGeometry(1.5, 2.1, 30, 32, 1, true),
    new THREE.ShaderMaterial({
      uniforms: shared,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
      vertexShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ vUv=uv; vN=normalMatrix*normal; vec4 mv=modelViewMatrix*vec4(position,1.0); vV=-mv.xyz; gl_Position=projectionMatrix*mv; }',
      fragmentShader: /* glsl */ `
        uniform float uTime; uniform float uAwake; varying vec2 vUv; varying vec3 vN; varying vec3 vV;
        void main(){
          float face=clamp(abs(dot(normalize(vN),normalize(vV))),0.0,1.0);
          float streak=0.55+0.45*sin(vUv.x*88.0+sin(vUv.y*20.0-uTime*2.0)*2.0);
          float pulse=0.6+0.4*sin(vUv.y*46.0-uTime*5.0);
          float fade=smoothstep(1.0,0.55,vUv.y)*smoothstep(0.0,0.3,vUv.y);
          vec3 c=mix(vec3(0.12,0.55,1.0),vec3(0.1,1.0,0.4),uAwake);
          gl_FragColor=vec4(c*face*face*streak*pulse*fade*0.75,1.0);
        }`,
    }),
  )
  column.position.y = -4
  group.add(column)
  const stoneMaterial = new THREE.MeshPhysicalMaterial({ color: '#0d3550', emissive: '#1b9dff', emissiveIntensity: 1.3, roughness: 0.1, metalness: 0.2, flatShading: true, clearcoat: 1 })
  const heart = keepMesh(new THREE.IcosahedronGeometry(1.05, 0), stoneMaterial)
  const halo = keepMesh(new THREE.IcosahedronGeometry(1.5, 1), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.3, 1.4, 2.4), wireframe: true, transparent: true, opacity: 0.35 }))
  const ringGeometry = new THREE.CylinderGeometry(3.7, 3.7, 1.05, 56, 1, true)
  const ring = keepMesh(ringGeometry, new THREE.MeshBasicMaterial({ map: keepBoard(ringBoard('RECURSIVE LEARNING', fonts)).texture, side: THREE.DoubleSide, color: new THREE.Color().setScalar(1.35) }))
  const rims = new THREE.Group()
  for (const y of [-0.58, 0.58]) {
    const rim = keepMesh(new THREE.TorusGeometry(3.7, 0.1, 8, 56).rotateX(Math.PI / 2), materials.metal.clone())
    ;(rim.material as THREE.MeshStandardMaterial).vertexColors = false
    ;(rim.material as THREE.MeshStandardMaterial).color.set('#8a7462')
    rim.position.y = y
    rims.add(rim)
  }
  ring.add(rims)
  heart.position.y = halo.position.y = 3.1
  ring.position.y = 6.2
  ring.rotation.z = 0.05
  group.add(heart, halo, ring)

  for (const p of Object.values(boards)) {
    for (const board of p ?? []) if (board) keepBoard(board)
  }
  for (const b of Object.values(batches)) {
    group.add(collectBatch(b.build(materials)))
    b.dispose()
  }

  const awakeColor = new THREE.Color('#1dff7a')
  let shown = 0
  let disposed = false
  return {
    group,
    pods,
    say(lines) {
      if (!Array.isArray(lines)) return
      const safe = lines.filter(
        (item): item is [string, string] =>
          Array.isArray(item) && typeof item[0] === 'string' && typeof item[1] === 'string',
      )
      reflect.repaint(writing(safe, fonts))
    },
    tick(time, awake) {
      const t = Number.isFinite(time) ? time : 0
      const a = Number.isFinite(awake) ? Math.min(1, Math.max(0, awake)) : 0
      heart.rotation.set(t * 0.3, t * 0.5, 0)
      heart.position.y = 3.1 + Math.sin(t * 1.1) * 0.16
      halo.rotation.set(-t * 0.2, t * 0.24, 0)
      ring.rotation.y = -t * 0.16
      stoneMaterial.emissive.set('#1b9dff').lerp(awakeColor, a)
    },
    door(open) {
      const next = Number.isFinite(open) ? Math.min(1, Math.max(0, open)) : 0
      if (next === shown) return
      if (shown === 0 && next > 0) sign.repaint(signPainter('EXIT', '#35d07a', fonts))
      if (shown > 0 && next === 0) sign.repaint(signPainter('NO EXIT', '#ff4f3d', fonts))
      shown = next
      leaves[0].position.x = g.x - 1.19 - next * 2.3
      leaves[1].position.x = g.x + 1.19 + next * 2.3
      beyond.visible = next > 0
    },
    dispose() {
      if (disposed) return
      disposed = true
      group.removeFromParent()
      for (const b of new Set(ownedBoards)) b.texture.dispose()
      for (const geo of new Set(ownedGeometries)) geo.dispose()
      for (const mat of new Set(ownedMaterials)) mat.dispose()
    },
  }
}

const signPainter = (text: string, color: string, fonts: Fonts) => (g: CanvasRenderingContext2D) => {
  const temp = signBoard(text, color, fonts)
  try {
    g.drawImage(temp.texture.image as HTMLCanvasElement, 0, 0)
  } finally {
    temp.texture.dispose()
  }
}
