import * as THREE from 'three'
import { CODE, HASH, type Shared } from './materials'
import { seeded } from './textures'

/** The cage: a sphere of bars round everything, code falling behind it, and all the other cages past that. */

export const CAGE_RADIUS = 92
export const CAGE_CENTRE = Object.freeze(new THREE.Vector3(0, -2, 2))

function struts(radius: number, detail: number, thick: number, material: THREE.Material) {
  const source = new THREE.IcosahedronGeometry(radius, detail)
  const p = source.getAttribute('position')
  const edges = new Map<string, [THREE.Vector3, THREE.Vector3]>()
  const name = (v: THREE.Vector3) => `${v.x.toFixed(1)},${v.y.toFixed(1)},${v.z.toFixed(1)}`
  const joints = new Map<string, THREE.Vector3>()
  for (let i = 0; i < p.count; i += 3) {
    const tri = [0, 1, 2].map((k) => new THREE.Vector3().fromBufferAttribute(p, i + k))
    tri.forEach((a, k) => {
      const b = tri[(k + 1) % 3]
      joints.set(name(a), a)
      edges.set([name(a), name(b)].sort().join('|'), [a, b])
    })
  }
  source.dispose()
  const barGeo = new THREE.CylinderGeometry(thick, thick, 1, 6)
  const bars = new THREE.InstancedMesh(barGeo, material, edges.size)
  const m = new THREE.Matrix4()
  const q = new THREE.Quaternion()
  const up = new THREE.Vector3(0, 1, 0)
  ;[...edges.values()].forEach(([a, b], i) => {
    const along = b.clone().sub(a)
    const len = along.length()
    if (len > 1e-6) q.setFromUnitVectors(up, along.clone().divideScalar(len))
    else q.identity()
    m.compose(a.clone().add(b).multiplyScalar(0.5), q, new THREE.Vector3(1, len, 1))
    bars.setMatrixAt(i, m)
  })
  bars.instanceMatrix.needsUpdate = true
  const knotGeo = new THREE.IcosahedronGeometry(thick * 2.3, 0)
  const knots = new THREE.InstancedMesh(knotGeo, material, joints.size)
  ;[...joints.values()].forEach((v, i) => knots.setMatrixAt(i, m.makeTranslation(v.x, v.y, v.z)))
  knots.instanceMatrix.needsUpdate = true
  const group = new THREE.Group()
  group.add(bars, knots)
  return { group, geometries: [barGeo, knotGeo], instanced: [bars, knots] }
}

export interface Cage {
  group: THREE.Group
  /** Shows the other cages, for the way out. */
  outside(on: boolean): void
  /** Releases GPU geometries and materials owned by the cage. */
  dispose(): void
}

export function buildCage(shared: Shared): Cage {
  const group = new THREE.Group()
  const iron = new THREE.MeshStandardMaterial({ color: '#5b6478', metalness: 0.8, roughness: 0.42, emissive: '#1a3a58', emissiveIntensity: 0.9, fog: false })
  const builtStruts = struts(CAGE_RADIUS, 3, 0.38, iron)
  builtStruts.group.position.copy(CAGE_CENTRE)
  group.add(builtStruts.group)

  // The sky: triangular panes of falling code. Seen from inside only.
  const shell = new THREE.IcosahedronGeometry(CAGE_RADIUS + 1.5, 3)
  const count = shell.getAttribute('position').count
  const pane = new Float32Array(count)
  const random = seeded(8)
  for (let i = 0; i < count; i += 3) pane.fill(random(), i, i + 3)
  shell.setAttribute('aPane', new THREE.BufferAttribute(pane, 1))
  const skyMat = new THREE.ShaderMaterial({
    uniforms: shared,
    side: THREE.BackSide,
    vertexShader: 'attribute float aPane; varying float vPane; varying vec3 vAt; void main(){ vPane=aPane; vAt=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
    fragmentShader: /* glsl */ `
      uniform float uTime; uniform float uAwake; uniform sampler2D uGlyphs;
      varying float vPane; varying vec3 vAt;
      ${HASH}
      ${CODE}
      void main(){
        vec3 d=normalize(vAt);
        float up=d.y*0.5+0.5;
        vec3 night=mix(vec3(0.004,0.007,0.016),vec3(0.012,0.03,0.066),smoothstep(0.25,0.62,up));
        night=mix(night,vec3(0.006,0.01,0.028),smoothstep(0.62,1.0,up));
        night*=0.82+0.36*vPane;
        float around=atan(d.z,d.x)*0.15915494*200.0;
        float ink=codeInk(vec2(around,d.y*44.0),uTime*0.8);
        float lit=mix(0.05,1.1,step(vPane,0.12+uAwake*0.7));
        float band=smoothstep(0.93,0.6,abs(d.y));
        float flick=0.75+0.25*step(0.1,hash21(vec2(vPane*50.0,floor(uTime*7.0))));
        vec3 code=mix(vec3(0.03,0.26,0.36),vec3(0.04,0.55,0.2),uAwake);
        gl_FragColor=vec4(night+code*ink*lit*band*flick*0.75,1.0);
      }`,
  })
  const sky = new THREE.Mesh(shell, skyMat)
  sky.position.copy(CAGE_CENTRE)
  group.add(sky)

  // Everyone else's. Each one glows a little, because each one has somebody in it.
  const far = new THREE.Group()
  const lineGeo = new THREE.IcosahedronGeometry(CAGE_RADIUS, 2)
  const lineMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(0.04, 0.15, 0.26), wireframe: true, transparent: true, opacity: 0.5 })
  const lines = new THREE.InstancedMesh(lineGeo, lineMat, 160)
  const glowGeo = new THREE.OctahedronGeometry(9, 0)
  const glowMat = new THREE.MeshBasicMaterial()
  const glows = new THREE.InstancedMesh(glowGeo, glowMat, 160)
  const m = new THREE.Matrix4()
  const tint = ['#ffd23d', '#4cc9ff', '#6fdc3c', '#b06bff', '#ffa02e'].map((c) => new THREE.Color(c).multiplyScalar(1.6))
  let n = 0
  for (let x = -6; x <= 6 && n < 160; x++) {
    for (let z = -6; z <= 5 && n < 160; z++) {
      if (x === 0 && z === 0) continue
      const stagger = ((z % 2) + 2) % 2
      m.makeTranslation((x + stagger * 0.5) * 235, CAGE_CENTRE.y + (random() - 0.5) * 70, CAGE_CENTRE.z + z * 208)
      lines.setMatrixAt(n, m)
      glows.setMatrixAt(n, m)
      glows.setColorAt(n, tint[Math.floor(random() * tint.length)])
      n++
    }
  }
  lines.count = glows.count = n
  lines.instanceMatrix.needsUpdate = glows.instanceMatrix.needsUpdate = true
  if (glows.instanceColor) glows.instanceColor.needsUpdate = true
  lines.frustumCulled = glows.frustumCulled = false
  far.add(lines, glows)
  far.visible = false
  group.add(far)

  let disposed = false
  const ownedInstanced: THREE.InstancedMesh[] = [...builtStruts.instanced, lines, glows]
  const ownedGeometries: THREE.BufferGeometry[] = [...builtStruts.geometries, shell, lineGeo, glowGeo]
  const ownedMaterials: THREE.Material[] = [iron, skyMat, lineMat, glowMat]
  return {
    group,
    outside: (on) => {
      if (!disposed) far.visible = Boolean(on)
    },
    dispose: () => {
      if (disposed) return
      disposed = true
      far.visible = false
      for (const mesh of ownedInstanced) mesh.dispose()
      for (const geo of ownedGeometries) geo.dispose()
      for (const mat of ownedMaterials) mat.dispose()
      group.clear()
      group.removeFromParent()
    },
  }
}
