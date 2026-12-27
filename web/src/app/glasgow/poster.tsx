import { useId } from 'react'
import styles from './glasgow.module.css'

/** Rain, always at the same slant. */
const RAIN = Array.from({ length: 46 }, (_, i) => ({ x: ((i * 197) % 1500) - 800, y: (i * 131) % 560 }))

function sanitizeSvgIdSeed(rawId: string): string {
  let encoded = 'poster-'
  for (const ch of rawId) {
    if ((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9')) {
      encoded += ch
    } else {
      encoded += `_${(ch.codePointAt(0) ?? 0).toString(36)}_`
    }
  }
  return encoded
}

/** Me on a plinth with a traffic cone on, in front of the university's tower. It runs past its own box on both sides, so the skyline reaches the edges of the page. */
export function Poster() {
  const safeId = sanitizeSvgIdSeed(useId())
  const titleId = `${safeId}-poster-title`
  const eggId = `${safeId}-egg`
  const coneId = `${safeId}-cone`
  const towerId = `${safeId}-tower`

  return (
    <svg className={styles.poster} viewBox="0 0 640 720" role="img" aria-labelledby={titleId} focusable="false">
      <title id={titleId}>Teeny, a small round yellow robot in a black hoodie, stands on a stone plinth in the rain with a traffic cone on its head. The tower of the University of Glasgow is behind it.</title>
      <defs>
        <clipPath id={eggId}><path d={EGG} /></clipPath>
        <clipPath id={coneId}><path d={CONE} /></clipPath>
        <clipPath id={towerId}><path d={TOWER} /></clipPath>
      </defs>

      {/* The far side of the city, then the university. */}
      <path fill="#86b2bf" d="M-1000 560 L-820 520 L-640 548 L-420 490 L-210 535 L0 500 L240 540 L520 486 L760 530 L1010 490 L1400 545 V720 H-1000Z" />
      <g fill="#5f8f9f">
        <path d="M-1000 610 H-900 V570 l30 -34 l30 34 V600 H-700 V560 H-640 V604 H-480 V566 l26 -40 l26 40 V604 H-300 V580 H-200 V608 H-60 V548 l24 -44 l24 44 V584 H20 l24 -34 l24 34 H420 l26 -40 l26 40 H560 V548 l24 -44 l24 44 V604 H760 V572 H860 V606 H1000 V566 l28 -36 l28 36 V608 H1400 V720 H-1000Z" />
        <path d={TOWER} />
      </g>
      <g clipPath={`url(#${towerId})`}><path fill="#4d7c8c" d="M142 0 H230 V720 H142Z" /></g>
      <g fill="#9cc4cf">
        <path d="M108 372 v-44 q11 -20 22 0 v44Z M154 372 v-44 q11 -20 22 0 v44Z M108 470 v-44 q11 -20 22 0 v44Z M154 470 v-44 q11 -20 22 0 v44Z" />
        <circle cx="142" cy="276" r="17" />
      </g>

      <g stroke="#e6f1f3" strokeWidth="3" strokeLinecap="round" opacity="0.75">
        {RAIN.map(({ x, y }) => <path key={`${x} ${y}`} d={`M${x} ${y} l-9 30`} />)}
      </g>

      {/* The plinth, in the city's red sandstone. */}
      <path fill="#a9503a" d="M190 580 H566 V720 H190Z" />
      <path fill="#863a2b" d="M430 580 H566 V720 H430Z" />
      <path fill="#c56a4e" d="M160 540 H596 V584 H160Z" />
      <path fill="#9c4733" d="M430 540 H596 V584 H430Z" />
      <path fill="#863a2b" d="M190 584 H566 V594 H190Z" />
      <path stroke="#863a2b" strokeWidth="4" d="M190 654 H430 M300 594 V654 M250 654 V720 M372 654 V720" />
      <path stroke="#6c2c20" strokeWidth="4" d="M430 654 H566 M500 594 V654" />

      {/* Me. */}
      <ellipse cx="386" cy="543" rx="122" ry="11" fill="#7a3426" />
      <path fill="#e2ab12" d="M318 500 h50 v34 q0 10 -12 10 h-34 q-12 0 -12 -10Z M396 500 h50 l8 34 q0 10 -12 10 h-34 q-12 0 -12 -10Z" />
      <path fill="#ffd21f" d={EGG} />
      <g clipPath={`url(#${eggId})`}>
        <path fill="#efb813" d="M452 180 Q486 360 420 540 H560 V180Z" />
        <path fill="#1c222b" d="M230 396 Q380 446 530 396 V506 Q380 534 230 506Z" />
        <path fill="#0f141a" d="M446 416 Q490 410 530 396 V506 Q480 520 432 520Z" />
        <path fill="none" stroke="#38424f" strokeWidth="13" d="M230 396 Q380 446 530 396" />
      </g>
      <path fill="#1c222b" d="M268 424 q-46 22 -36 66 q18 14 34 2 q0 -34 20 -46Z" />
      <circle cx="248" cy="498" r="19" fill="#ffd21f" />
      {/* One arm up: it is an election. */}
      <path fill="#0f141a" d="M488 422 q42 -14 50 -72 l32 6 q-2 82 -70 108Z" />
      <circle cx="557" cy="338" r="21" fill="#ffd21f" />
      <text x="370" y="484" textAnchor="middle" className={styles.hoodie} aria-hidden="true">rector?</text>

      <ellipse cx="332" cy="340" rx="14" ry="22" fill="#14202a" /><circle cx="337" cy="332" r="6" fill="#fff" />
      <ellipse cx="414" cy="340" rx="14" ry="22" fill="#14202a" /><circle cx="419" cy="332" r="6" fill="#fff" />
      <path fill="#14202a" d="M352 362 h42 q-2 28 -21 28 t-21 -28Z" /><path fill="#ff7d6b" d="M360 382 q13 -12 26 0 q-6 8 -13 8 t-13 -8Z" />
      <ellipse cx="302" cy="372" rx="16" ry="9" fill="#ff8a4c" /><ellipse cx="444" cy="372" rx="16" ry="9" fill="#f07a35" />

      {/* The cone. */}
      <g transform="rotate(-7 380 270)">
        <path fill="#ff5a1f" d={CONE} />
        <g clipPath={`url(#${coneId})`}>
          <path fill="#fff" d="M280 142 H480 V188 H280Z" />
          <path fill="#c93c0c" opacity="0.45" d="M392 40 H500 V280 H424Z" />
        </g>
        <path fill="#ff5a1f" d="M270 262 q0 -14 14 -14 H476 q14 0 14 14 v6 q0 10 -14 10 H284 q-14 0 -14 -10Z" />
        <path fill="#d64511" d="M424 248 H476 q14 0 14 14 v6 q0 10 -14 10 H430Z" />
      </g>
      <g className={styles.orb}>
        <circle cx="352" cy="30" r="24" fill="#ffd21f" /><path fill="#efb813" d="M362 8 a24 24 0 0 1 -14 46 a30 30 0 0 0 14 -46Z" />
      </g>

      {/* A pigeon, undecided. */}
      <path fill="#46545f" d="M182 540 q-14 -30 8 -44 q-2 -18 14 -20 q14 0 15 16 q26 10 34 40 l-28 8Z" />
      <path fill="#5f8f7f" d="M190 496 q14 8 29 -4 q6 8 2 16 q-18 8 -32 0Z" />
      <circle cx="201" cy="488" r="3" fill="#ffd21f" /><path fill="#ffb35c" d="M190 488 l-13 5 l13 3Z" />
    </svg>
  )
}

const EGG = 'M380 208 C466 208 506 306 506 392 C506 482 452 528 380 528 C308 528 254 482 254 392 C254 306 294 208 380 208Z'
const CONE = 'M358 76 q4 -14 22 -14 t22 14 L452 256 H308Z'
const TOWER = 'M76 720 V236 l10 -34 l10 34 h10 L142 60 L178 236 h10 l10 -34 l10 34 V720Z'
