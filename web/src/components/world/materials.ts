import * as THREE from 'three'
import { cloth, glyphs, metal, stone, vinyl, wood } from './textures'

/** How many code waves can be travelling at once. */
export const WAVES = 4

/** The uniforms every surface shares. The game writes them; no material owns them. */
export function sharedUniforms() {
  return {
    uTime: { value: 0 },
    /** 0 asleep, 1 when every tear has been found. */
    uAwake: { value: 0 },
    uGlyphs: { value: glyphs() as THREE.Texture },
    /** xyz is where a wave started, w how far it has gone. */
    uWave: { value: Array.from({ length: WAVES }, () => new THREE.Vector4(0, 0, 0, -1)) },
    uWaveFade: { value: new Array<number>(WAVES).fill(0) },
  }
}

export type Shared = ReturnType<typeof sharedUniforms>

export const HASH = /* glsl */ `
float hash21(vec2 p){ vec3 q=fract(vec3(p.xyx)*0.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
`

/** Falling letters, one column per cell of uv. */
export const CODE = /* glsl */ `
float codeInk(vec2 uv, float time){
  vec2 cell=floor(uv);
  vec2 f=fract(uv);
  float lane=hash21(vec2(cell.x,7.0));
  float swap=floor(time*(1.0+lane*4.0)+hash21(cell)*9.0);
  float g=floor(hash21(cell+swap*0.37)*64.0);
  float ink=texture2D(uGlyphs,(vec2(mod(g,8.0),floor(g/8.0))+f)/8.0).r;
  float head=fract(cell.y*0.045+time*(0.18+lane*0.4)+lane*9.0);
  return ink*(0.16+3.2*head*head*head*head*head*head);
}
`

const VERTEX_HEAD = /* glsl */ `
varying vec3 vWorldAt;
#include <common>
`

const VERTEX_TAIL = /* glsl */ `
#include <project_vertex>
{
  vec4 at=vec4(transformed,1.0);
  #ifdef USE_INSTANCING
    at=instanceMatrix*at;
  #endif
  vWorldAt=(modelMatrix*at).xyz;
}
`

/** Shifts each block to its own patch of the stone, so no two look alike. */
const VERTEX_UV = /* glsl */ `
#include <uv_vertex>
#if defined(USE_INSTANCING) && defined(SCATTER)
{
  vec2 away=fract(instanceMatrix[3].xz*vec2(0.317,0.713)+instanceMatrix[3].y*0.531);
  #ifdef USE_MAP
    vMapUv+=away;
  #endif
  #ifdef USE_NORMALMAP
    vNormalMapUv+=away;
  #endif
  #ifdef USE_ROUGHNESSMAP
    vRoughnessMapUv+=away;
  #endif
}
#endif
`

const FRAGMENT_HEAD = /* glsl */ `
uniform float uTime;
uniform float uAwake;
uniform sampler2D uGlyphs;
uniform vec4 uWave[${WAVES}];
uniform float uWaveFade[${WAVES}];
varying vec3 vWorldAt;
#include <common>
${HASH}
${CODE}
`

const FRAGMENT_TAIL = /* glsl */ `
{
  float seen=0.0;
  float edge=0.0;
  for(int i=0;i<${WAVES};i++){
    float gone=uWave[i].w-distance(vWorldAt,uWave[i].xyz);
    seen=max(seen,smoothstep(0.0,0.8,gone)*smoothstep(13.0,5.0,gone)*uWaveFade[i]);
    edge=max(edge,smoothstep(0.0,0.15,gone)*smoothstep(0.7,0.15,gone)*uWaveFade[i]);
  }
  // Patches that never quite load again, more of them the more it wakes.
  float patchId=hash21(floor(vWorldAt.xz*0.8)+floor(vWorldAt.y*0.8)*17.0);
  float blink=step(0.25,hash21(vec2(patchId*91.0,floor(uTime*5.0))));
  seen=max(seen,step(patchId+0.0005,uAwake*0.16)*step(0.01,uAwake)*blink);
  if(seen>0.001||edge>0.001){
    vec3 face=abs(cross(dFdx(vWorldAt),dFdy(vWorldAt)));
    vec2 uv=face.y>=face.x&&face.y>=face.z ? vWorldAt.xz : (face.x>face.z ? vWorldAt.zy : vWorldAt.xy);
    float ink=codeInk(uv*3.6,uTime);
    vec3 code=vec3(0.004,0.03,0.016)+vec3(0.16,1.0,0.42)*ink;
    outgoingLight=mix(outgoingLight,code,seen)+vec3(0.3,1.6,0.8)*edge;
  }
}
#include <opaque_fragment>
`

interface AwakenState {
  shared: Shared
  scatter: boolean
  glowing: boolean
  prevCompile: THREE.MeshStandardMaterial['onBeforeCompile']
  prevKey: THREE.MeshStandardMaterial['customProgramCacheKey']
}

const AWAKENED = new WeakMap<THREE.MeshStandardMaterial, AwakenState>()

/** Teaches a standard material to turn into code. */
export function awaken<M extends THREE.MeshStandardMaterial>(material: M, shared: Shared, scatter = false, glowing = false): M {
  if (scatter) {
    material.defines = { ...material.defines, SCATTER: '' }
  } else if (material.defines && 'SCATTER' in material.defines) {
    const nextDefines = { ...material.defines }
    delete nextDefines.SCATTER
    material.defines = nextDefines
  }
  const existing = AWAKENED.get(material)
  if (existing) {
    existing.shared = shared
    existing.scatter = scatter
    existing.glowing = glowing
    return material
  }
  const state: AwakenState = {
    shared,
    scatter,
    glowing,
    prevCompile: material.onBeforeCompile,
    prevKey: material.customProgramCacheKey,
  }
  AWAKENED.set(material, state)
  material.onBeforeCompile = (shader, renderer) => {
    state.prevCompile.call(material, shader, renderer)
    Object.assign(shader.uniforms, state.shared)
    if (!shader.vertexShader.includes('varying vec3 vWorldAt;')) {
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', VERTEX_HEAD)
        .replace('#include <uv_vertex>', VERTEX_UV)
        .replace('#include <project_vertex>', VERTEX_TAIL)
    }
    if (!shader.fragmentShader.includes('float codeInk(vec2 uv, float time)')) {
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', FRAGMENT_HEAD)
        .replace('#include <opaque_fragment>', FRAGMENT_TAIL)
    }
    const glowSnippet = '\n#ifdef USE_COLOR\n  totalEmissiveRadiance*=vColor.rgb;\n#endif'
    if (state.glowing) {
      if (!shader.fragmentShader.includes('totalEmissiveRadiance*=vColor.rgb;')) {
        shader.fragmentShader = shader.fragmentShader.replace(
          '#include <emissivemap_fragment>',
          `#include <emissivemap_fragment>${glowSnippet}`,
        )
      }
    } else if (shader.fragmentShader.includes(glowSnippet)) {
      shader.fragmentShader = shader.fragmentShader.replace(glowSnippet, '')
    }
  }
  material.customProgramCacheKey = () => {
    const current = material.onBeforeCompile
    material.onBeforeCompile = state.prevCompile
    try {
      return `${state.prevKey.call(material)}:awaken-${state.scatter}-${state.glowing}`
    } finally {
      material.onBeforeCompile = current
    }
  }
  return material
}

export type MaterialName = 'block' | 'stone' | 'wood' | 'metal' | 'cloth' | 'skin' | 'gloss' | 'glow' | 'leaf' | 'glass'

export type Materials = Record<MaterialName, THREE.MeshStandardMaterial>

export function buildMaterials(shared: Shared): Materials {
  const rock = stone()
  const skin = vinyl()
  const standard = (p: THREE.MeshStandardMaterialParameters) => awaken(new THREE.MeshStandardMaterial(p), shared)
  return {
    /** Instanced blocks, coloured per instance. */
    block: awaken(new THREE.MeshStandardMaterial({ ...rock, normalScale: new THREE.Vector2(0.9, 0.9) }), shared, true),
    stone: standard({ ...rock, vertexColors: true }),
    wood: standard({ ...wood(), vertexColors: true }),
    metal: standard({ ...metal(), vertexColors: true, metalness: 0.75, envMapIntensity: 1.4 }),
    cloth: standard({ ...cloth(), vertexColors: true }),
    skin: awaken(
      new THREE.MeshPhysicalMaterial({
        ...skin, clearcoat: 0.35, clearcoatRoughness: 0.35, sheen: 0.4, sheenRoughness: 0.5, vertexColors: true,
      }), shared),
    gloss: standard({ vertexColors: true, roughness: 0.12, envMapIntensity: 1.6 }),
    /** Unlit light sources: the vertex colour, over-bright so it blooms. */
    glow: awaken(new THREE.MeshStandardMaterial({ color: '#000', emissive: '#fff', vertexColors: true }), shared, false, true),
    leaf: standard({ vertexColors: true, roughness: 0.55, side: THREE.DoubleSide }),
    glass: awaken(
      new THREE.MeshPhysicalMaterial({ vertexColors: true, transparent: true, opacity: 0.22, roughness: 0.05, depthWrite: false, envMapIntensity: 2 }), shared),
  }
}

/** The arrows running along the conduits. uv.x is the distance along, uv.y runs across. */
export function flowMaterial(shared: Shared) {
  return new THREE.ShaderMaterial({
    uniforms: { uTime: shared.uTime, uAwake: shared.uAwake },
    vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
    fragmentShader: /* glsl */ `
      uniform float uTime; uniform float uAwake; varying vec2 vUv;
      void main(){
        float side=abs(vUv.y-0.5)*2.0;
        float march=fract((vUv.x-uTime*1.7)*0.62+side*0.32);
        float arrow=smoothstep(0.0,0.06,march)*smoothstep(0.56,0.48,march);
        float rim=smoothstep(0.78,0.95,side);
        vec3 deep=vec3(0.01,0.12,0.34);
        vec3 lit=mix(vec3(0.16,0.85,1.9),vec3(0.2,1.7,0.6),uAwake*0.85);
        gl_FragColor=vec4(mix(deep,lit*0.95,max(arrow*step(side,0.8),rim*0.9)),1.0);
      }`,
  })
}

/** Releases every material in a palette together with its procedural surface maps and optional glyph sheet. */
export function disposeMaterials(materials: Partial<Materials> | null | undefined, shared?: Pick<Shared, 'uGlyphs'> | null): void {
  const seen = new Set<{ dispose(): void }>()
  if (materials && typeof materials === 'object') {
    for (const mat of Object.values(materials)) {
      if (!(mat instanceof THREE.Material)) continue
      seen.add(mat)
      for (const value of Object.values(mat)) {
        if (value instanceof THREE.Texture) seen.add(value)
      }
    }
  }
  const glyphTex = shared?.uGlyphs?.value
  if (glyphTex instanceof THREE.Texture) seen.add(glyphTex)
  seen.forEach((item) => item.dispose())
}
