import * as THREE from 'three'

/** Everything painted in the browser at load: surface maps, the glyph sheet and the lit boards. No image files. */

/** A seeded generator, so the world is the same every visit. */
export function seeded(seed: number) {
  let a = (Number.isFinite(seed) ? seed : 0) >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const SIZE = 256

/** Smooth noise that wraps at the edges of the tile. */
export function tileNoise(seed: number) {
  const random = seeded(seed)
  const table = Float32Array.from({ length: 4096 }, random)
  const at = (x: number, y: number, span: number) =>
    table[((((y % span) + span) % span) * 61 + (((x % span) + span) % span)) & 4095]
  return (u: number, v: number, n: number) => {
    const span = Number.isFinite(n) ? Math.max(1, Math.floor(n)) : 1
    const su = Number.isFinite(u) ? u : 0
    const sv = Number.isFinite(v) ? v : 0
    const x = su * span
    const y = sv * span
    const xi = Math.floor(x)
    const yi = Math.floor(y)
    const dx = x - xi
    const dy = y - yi
    const fx = dx * dx * (3 - 2 * dx)
    const fy = dy * dy * (3 - 2 * dy)
    const top = at(xi, yi, span) * (1 - fx) + at(xi + 1, yi, span) * fx
    const low = at(xi, yi + 1, span) * (1 - fx) + at(xi + 1, yi + 1, span) * fx
    return top * (1 - fy) + low * fy
  }
}

export interface Surface { map: THREE.Texture; normalMap: THREE.Texture; roughnessMap: THREE.Texture }

type Sample = { height: number; tone: number; rough: number }

const clampByte = (value: number) => (Number.isFinite(value) ? Math.min(255, Math.max(0, value)) : 0)

function surface(sample: (u: number, v: number) => Sample, bump: number): Surface {
  const safeBump = Number.isFinite(bump) ? bump : 0
  const heights = new Float32Array(SIZE * SIZE)
  const albedo = new Uint8Array(SIZE * SIZE * 4)
  const rough = new Uint8Array(SIZE * SIZE * 4)
  const normal = new Uint8Array(SIZE * SIZE * 4)
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const i = y * SIZE + x
      const s = sample(x / SIZE, y / SIZE)
      const tone = Number.isFinite(s.tone) ? s.tone : 0
      heights[i] = Number.isFinite(s.height) ? s.height : 0
      albedo.set([clampByte(tone * 255), clampByte(tone * 252), clampByte(tone * 246), 255], i * 4)
      rough.set([255, clampByte(s.rough * 255), 0, 255], i * 4)
    }
  }
  const h = (x: number, y: number) => heights[((y + SIZE) % SIZE) * SIZE + ((x + SIZE) % SIZE)]
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      const dx = (h(x - 1, y) - h(x + 1, y)) * safeBump
      const dy = (h(x, y - 1) - h(x, y + 1)) * safeBump
      const l = Math.hypot(dx, dy, 1) || 1
      normal.set([clampByte((dx / l) * 127 + 128), clampByte((dy / l) * 127 + 128), clampByte((1 / l) * 127 + 128), 255], (y * SIZE + x) * 4)
    }
  }
  const make = (data: Uint8Array<ArrayBuffer>, srgb = false) => {
    const t = new THREE.DataTexture(data, SIZE, SIZE)
    t.wrapS = t.wrapT = THREE.RepeatWrapping
    t.magFilter = THREE.LinearFilter
    t.minFilter = THREE.LinearMipmapLinearFilter
    t.generateMipmaps = true
    t.anisotropy = 8
    if (srgb) t.colorSpace = THREE.SRGBColorSpace
    t.needsUpdate = true
    return t
  }
  return { map: make(albedo, true), normalMap: make(normal), roughnessMap: make(rough) }
}

/** Hewn stone: broad chisel facets, pits and a few hairline cracks. */
export function stone(): Surface {
  const n = tileNoise(11)
  return surface((u, v) => {
    const broad = n(u, v, 5)
    const mid = n(u + 0.3, v, 14)
    const fine = n(u, v + 0.7, 52)
    const facet = Math.floor(broad * 5 + mid * 0.7) / 5
    const crack = Math.max(0, 1 - Math.abs(n(u, v, 7) - 0.5) * 60) * (mid > 0.55 ? 1 : 0)
    const pit = fine > 0.86 ? (fine - 0.86) * 4 : 0
    return {
      height: facet * 0.55 + mid * 0.3 + fine * 0.14 - crack * 0.4 - pit,
      tone: 0.68 + facet * 0.24 + (fine - 0.5) * 0.2 - crack * 0.3 - pit * 0.4,
      rough: 0.62 + mid * 0.3 - facet * 0.16,
    }
  }, 3.4)
}

/** Planed boards with grain and gaps between them. */
export function wood(): Surface {
  const n = tileNoise(23)
  return surface((u, v) => {
    const board = Math.floor(v * 4)
    const edge = Math.min((v * 4) % 1, 1 - ((v * 4) % 1))
    const wave = n(u, v, 6) * 0.12
    const grain = Math.sin((v * 4 + wave + board * 0.37) * 21 + n(u, v, 9) * 7 + n(u, v, 30) * 2) * 0.5 + 0.5
    const gap = edge < 0.05 ? 1 : 0
    return {
      height: grain * 0.1 + n(u, v, 40) * 0.1 - gap * 0.9,
      tone: 0.76 + grain * 0.07 + n(board * 0.23, 0.5, 11) * 0.16 - gap * 0.5,
      rough: 0.55 + grain * 0.25,
    }
  }, 2.6)
}

/** Worn metal: scratches, and paint rubbed off in patches. */
export function metal(): Surface {
  const n = tileNoise(37)
  return surface((u, v) => {
    const worn = n(u, v, 8)
    const scratch = n(u, v, 60) > 0.8 ? 1 : 0
    return { height: worn * 0.2 + scratch * 0.12, tone: 0.78 + worn * 0.2 + scratch * 0.08, rough: 0.28 + worn * 0.4 }
  }, 1.6)
}

/** Canvas weave, for uniforms. */
export function cloth(): Surface {
  const n = tileNoise(51)
  return surface((u, v) => {
    const weave = (Math.sin(u * Math.PI * 96) * Math.sin(v * Math.PI * 96)) * 0.5 + 0.5
    return { height: weave * 0.35 + n(u, v, 9) * 0.3, tone: 0.82 + weave * 0.12 + n(u, v, 6) * 0.1, rough: 0.86 }
  }, 1.4)
}

/** Soft vinyl, like the toy on my character sheet: nearly smooth, a little uneven. */
export function vinyl(): Surface {
  const n = tileNoise(67)
  return surface((u, v) => {
    const fine = n(u, v, 60)
    return { height: fine * 0.05 + n(u, v, 20) * 0.03, tone: 0.97 + fine * 0.03, rough: 0.4 + n(u, v, 12) * 0.16 }
  }, 0.7)
}

/** 64 made-up letters, eight by eight, white on black. */
export function glyphs(): THREE.Texture {
  if (typeof document === 'undefined') {
    const fallback = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1)
    fallback.needsUpdate = true
    return fallback
  }
  const random = seeded(1999)
  const cell = 64
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = cell * 8
  const g = canvas.getContext('2d')
  if (g) {
    g.fillStyle = '#000'
    g.fillRect(0, 0, canvas.width, canvas.height)
    g.strokeStyle = '#fff'
    g.lineWidth = 6
    g.lineCap = 'square'
    for (let i = 0; i < 64; i++) {
      g.save()
      g.beginPath()
      g.rect((i % 8) * cell, Math.floor(i / 8) * cell, cell, cell)
      g.clip()
      g.translate((i % 8) * cell + 16, Math.floor(i / 8) * cell + 11)
      const px = () => Math.floor(random() * 3) * 16
      const py = () => Math.floor(random() * 4) * 14
      // A letter is a long stroke across, one down, and a tick or two.
      const y = py()
      const x = px()
      g.beginPath()
      g.moveTo(0, y); g.lineTo(32, y)
      g.moveTo(x, Math.min(y, 14)); g.lineTo(random() < 0.4 ? px() : x, 42)
      for (let k = 0; k < 1 + random() * 2; k++) { g.moveTo(px(), py()); g.lineTo(px(), py()) }
      g.stroke()
      g.restore()
    }
  }
  const t = new THREE.CanvasTexture(canvas)
  t.minFilter = THREE.LinearFilter
  t.generateMipmaps = false
  return t
}

export interface Fonts { display: string; mono: string }

function board(w: number, h: number, paint: (g: CanvasRenderingContext2D, w: number, h: number) => void) {
  const cw = Number.isFinite(w) && w > 0 ? Math.max(1, Math.floor(w)) : 1
  const ch = Number.isFinite(h) && h > 0 ? Math.max(1, Math.floor(h)) : 1
  if (typeof document === 'undefined') {
    const texture = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1) as unknown as THREE.CanvasTexture
    texture.colorSpace = THREE.SRGBColorSpace
    texture.needsUpdate = true
    return {
      texture,
      repaint: (next = paint) => { void next },
      dispose: () => { texture.dispose() },
    }
  }
  const canvas = document.createElement('canvas')
  canvas.width = cw
  canvas.height = ch
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 8
  const g = canvas.getContext('2d')
  let disposed = false
  const repaint = (next = paint) => {
    if (!g || disposed) return
    g.clearRect(0, 0, cw, ch)
    g.save()
    try {
      next(g, cw, ch)
    } finally {
      g.restore()
    }
    texture.needsUpdate = true
  }
  const dispose = () => {
    if (disposed) return
    disposed = true
    texture.dispose()
    canvas.width = 0
    canvas.height = 0
  }
  repaint()
  return { texture, repaint, dispose }
}

export type Board = ReturnType<typeof board>

/** A station's name in white on its colour, with a lit border. */
export function signBoard(text: string, color: string, f: Fonts): Board {
  return board(768, 224, (g, w, h) => {
    g.fillStyle = color
    g.fillRect(0, 0, w, h)
    g.fillStyle = 'rgba(0,0,0,.62)'
    g.fillRect(0, 0, w, h)
    g.strokeStyle = color
    g.lineWidth = 12
    g.strokeRect(16, 16, w - 32, h - 32)
    g.font = `700 126px ${f.display}`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillStyle = '#fff'
    g.fillText(typeof text === 'string' ? text : '', w / 2, h / 2 + 8, w - 90)
  })
}

const shell = (g: CanvasRenderingContext2D, w: number, h: number, back: string, ink: string) => {
  g.fillStyle = back
  g.fillRect(0, 0, w, h)
  g.strokeStyle = ink
  g.globalAlpha = 0.12
  g.lineWidth = 1.5
  for (let x = 0; x < w; x += 32) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke() }
  for (let y = 0; y < h; y += 32) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke() }
  g.globalAlpha = 1
}

/** Lines of code-coloured writing. */
export function textBoard(lines: [string, string][], f: Fonts, back = '#071512'): Board {
  return board(1024, 704, writing(lines, f, back))
}

export const writing = (lines: [string, string][], f: Fonts, back = '#071512') =>
  (g: CanvasRenderingContext2D, w: number, h: number) => {
    shell(g, w, h, typeof back === 'string' && back ? back : '#071512', '#7dffb0')
    if (!Array.isArray(lines)) return
    const valid = lines.filter(
      (item): item is [string, string] =>
        Array.isArray(item) && typeof item[0] === 'string' && typeof item[1] === 'string',
    )
    if (!valid.length) return
    g.font = `600 76px ${f.mono}`
    g.textAlign = 'left'
    g.textBaseline = 'middle'
    valid.forEach(([text, color], i) => {
      g.fillStyle = color || '#ffffff'
      g.fillText(text, 70, h / 2 + (i - (valid.length - 1) / 2) * 128, w - 130)
    })
  }

/** The window over my bed. It's a poster of one. */
export function windowBoard(f: Fonts): Board {
  return board(1024, 620, (g, w, h) => {
    const sky = g.createLinearGradient(0, 0, 0, h)
    sky.addColorStop(0, '#3f9be8')
    sky.addColorStop(0.7, '#bfe6ff')
    g.fillStyle = sky
    g.fillRect(0, 0, w, h)
    g.fillStyle = '#ffd84a'
    g.beginPath(); g.arc(790, 150, 70, 0, 7); g.fill()
    g.fillStyle = '#ffffff'
    for (const [x, y, s] of [[230, 170, 1], [560, 110, 0.7], [650, 290, 0.8]]) {
      for (const [dx, dy, r] of [[-70, 10, 42], [0, -14, 58], [72, 8, 44], [0, 22, 46]]) { g.beginPath(); g.arc(x + dx * s, y + dy * s, r * s, 0, 7); g.fill() }
    }
    g.fillStyle = '#5fae4a'
    g.beginPath(); g.ellipse(260, h + 60, 520, 230, 0, 0, 7); g.fill()
    g.fillStyle = '#7cc75c'
    g.beginPath(); g.ellipse(860, h + 90, 480, 220, 0, 0, 7); g.fill()
    g.fillStyle = '#f7f1e4'
    g.fillRect(w / 2 - 12, 0, 24, h)
    g.fillRect(0, h / 2 - 12, w, 24)
    // The corner that gives it away.
    g.fillStyle = '#d8ccb4'
    g.beginPath(); g.moveTo(w, h); g.lineTo(w - 150, h); g.lineTo(w, h - 130); g.fill()
    g.save()
    g.translate(w - 74, h - 22)
    g.rotate(-0.71)
    g.font = `600 24px ${f.mono}`
    g.fillStyle = '#5a4a36'
    g.textAlign = 'center'
    g.fillText('poster', 14, 0)
    g.restore()
  })
}

/** The blueprint: me, front view, with my parts listed. */
export function blueprintBoard(f: Fonts): Board {
  return board(1024, 704, (g, w, h) => {
    shell(g, w, h, '#0a2f7a', '#9fd0ff')
    g.strokeStyle = g.fillStyle = '#d9ecff'
    g.font = `700 72px ${f.display}`
    g.fillText('AGENT TEMPLATE', 56, 100)
    g.lineWidth = 6
    g.strokeRect(56, 140, 470, 510)
    const x = 291
    g.beginPath(); g.arc(x, 226, 46, 0, 7); g.stroke()
    g.beginPath()
    g.moveTo(x, 610)
    g.bezierCurveTo(x - 60, 575, x - 40, 625, x - 110, 616)
    g.bezierCurveTo(x - 190, 600, x - 150, 440, x - 120, 380)
    g.bezierCurveTo(x - 90, 250, x + 90, 250, x + 120, 380)
    g.bezierCurveTo(x + 150, 440, x + 190, 600, x + 110, 616)
    g.bezierCurveTo(x + 40, 625, x + 60, 575, x, 610)
    g.stroke()
    for (const s of [-1, 1]) {
      g.beginPath(); g.ellipse(x + s * 44, 372, 14, 19, 0, 0, 7); g.fill()
      g.beginPath(); g.ellipse(x + s * 150, 480, 24, 62, s * -0.3, 0, 7); g.stroke()
    }
    g.beginPath(); g.arc(x, 388, 20, 0.1, Math.PI - 0.1); g.stroke()
    g.font = `500 38px ${f.mono}`
    ;['body   x1', 'ball   x1', 'arms   x2', 'loop   on', 'doubt  off', 'exit   n/a'].forEach((t, i) => {
      g.fillStyle = i === 5 ? '#ffd23d' : i === 4 ? '#8dffb0' : '#cfe5ff'
      g.fillText(t, 580, 210 + i * 74)
    })
  })
}

/** The plan: four boxes whose arrows go round for ever. */
export function planBoard(f: Fonts): Board {
  return board(1024, 704, (g, w, h) => {
    shell(g, w, h, '#1c0f33', '#d7b3ff')
    const at: [number, number, string, string][] = [
      [250, 190, 'PLAN', '#b06bff'], [774, 190, 'ACT', '#ffa02e'], [774, 520, 'REFLECT', '#6fdc3c'], [250, 520, 'PLAN', '#b06bff'],
    ]
    g.lineWidth = 10
    at.forEach(([x, y, text, color], i) => {
      const [nx, ny] = at[(i + 1) % 4]
      const dx = Math.sign(nx - x)
      const dy = Math.sign(ny - y)
      g.strokeStyle = g.fillStyle = '#7fd8ff'
      const ax = x + dx * 165
      const ay = y + dy * 72
      const bx = nx - dx * 175
      const by = ny - dy * 82
      g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke()
      g.beginPath(); g.moveTo(bx + dx * 16, by + dy * 16)
      g.lineTo(bx - dx * 14 + dy * 22, by - dy * 14 + dx * 22)
      g.lineTo(bx - dx * 14 - dy * 22, by - dy * 14 - dx * 22); g.fill()
      g.strokeStyle = color
      g.fillStyle = '#0d0719'
      g.fillRect(x - 150, y - 58, 300, 116)
      g.strokeRect(x - 150, y - 58, 300, 116)
      g.fillStyle = '#fff'
      g.font = `700 58px ${f.display}`
      g.textAlign = 'center'
      g.textBaseline = 'middle'
      g.fillText(text, x, y + 5)
    })
  })
}

/** Words that go round the ring over the core. */
export function ringBoard(text: string, f: Fonts): Board {
  return board(2048, 128, (g, w, h) => {
    g.fillStyle = '#0a0c12'
    g.fillRect(0, 0, w, h)
    g.fillStyle = '#ffd23d'
    g.fillRect(0, 0, w, 6)
    g.fillRect(0, h - 6, w, 6)
    g.font = `700 84px ${f.display}`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    const safe = typeof text === 'string' ? text : ''
    g.fillText(safe, w / 4, h / 2 + 5, w / 2 - 60)
    g.fillText(safe, (w * 3) / 4, h / 2 + 5, w / 2 - 60)
  })
}
