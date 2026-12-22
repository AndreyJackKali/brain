'use client'

import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { PresenceIcon } from '@/components/icons/brand'
import { Button } from '@/components/ui/button'
import { X_FOLLOW_URL } from '@/lib/presence'
import { cn } from '@/lib/utils'
import { FIRST_HUD, type Hud, type World } from './game'
import { HATS, readPurse, TODO } from './activities'
import { COLORS, FIRST_LOOK, HEADS, readLook, type Look } from './bodies'
import { BRIDGES, PLATFORMS } from './layout'
import { NEEDED } from './story'

const LOOK_KEY = 'teeny-world-look'
const PURSE_KEY = 'teeny-world-purse'

/** Storage can be switched off. The world works without it. */
const load = (key: string) => { try { return localStorage.getItem(key) } catch { return null } }
const save = (key: string, value: unknown) => { try { localStorage.setItem(key, JSON.stringify(value)) } catch {} }

/** The whole screen: my world, and the few words over it. */
export function WorldStage() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const world = useRef<World | null>(null)
  const bubbles = useRef<HTMLDivElement>(null)
  const job = useRef<HTMLParagraphElement>(null)
  const you = useRef<SVGGElement>(null)
  const teeny = useRef<SVGGElement>(null)
  const target = useRef<SVGGElement>(null)
  const [look, setLook] = useState<Look>(FIRST_LOOK)
  const [listed, setListed] = useState(false)
  const [quiet, setQuiet] = useState(false)
  const [hud, setHud] = useState<Hud>(FIRST_HUD)
  const [state, setState] = useState<'building' | 'ready' | 'broken'>('building')

  useEffect(() => {
    let gone = false
    const root = document.documentElement
    const scroll = root.style.overflow
    root.style.overflow = 'hidden'
    const start = async () => {
      try {
        const [{ createWorld }] = await Promise.all([import('./game'), document.fonts.ready])
        if (gone || !canvas.current) return
        const css = getComputedStyle(document.documentElement)
        const fonts = {
          display: css.getPropertyValue('--font-chakra').trim() || 'sans-serif',
          mono: css.getPropertyValue('--font-jetbrains').trim() || 'monospace',
        }
        // The boards are painted once, so their letters should be here first. A font that
        // won't load costs its looks, not the world.
        await Promise.allSettled([document.fonts.load(`700 64px ${fonts.display}`), document.fonts.load(`600 64px ${fonts.mono}`)])
        if (gone || !canvas.current) return
        const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
        if (!bubbles.current || !job.current || !you.current || !teeny.current || !target.current) return
        const overlay = { bubbles: bubbles.current, job: job.current, you: you.current, teeny: teeny.current, target: target.current }
        const saved = { look: readLook(load(LOOK_KEY)), purse: readPurse(load(PURSE_KEY)) }
        setLook(saved.look)
        world.current = createWorld(canvas.current, overlay, fonts, still, saved, (change) => {
          if (change.purse) save(PURSE_KEY, change.purse)
          setHud((h) => ({ ...h, ...change }))
        })
        setState('ready')
      } catch (error) {
        console.error(error)
        if (!gone) setState('broken')
      }
    }
    void start()
    return () => {
      gone = true
      root.style.overflow = scroll
      world.current?.dispose()
      world.current = null
    }
  }, [])

  // A line stays up long enough to read, then goes.
  const line = hud.line
  useEffect(() => {
    if (!line) return
    const timer = setTimeout(() => setHud((h) => (h.line?.key === line.key ? { ...h, line: null } : h)), 2600 + line.text.length * 52)
    return () => clearTimeout(timer)
  }, [line])

  const shopping = hud.shop
  useEffect(() => {
    if (!shopping) return
    const close = (e: KeyboardEvent) => { if (e.key === 'Escape') world.current?.leaveShop() }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [shopping])

  const wear = (change: Partial<Look>) => {
    const next = { ...look, ...change }
    setLook(next)
    save(LOOK_KEY, next)
    world.current?.dress(next)
  }

  const playing = hud.phase === 'play'
  return (
    <div className="fixed inset-0 z-[70] overflow-hidden bg-[#020308] text-foreground select-none">
      <canvas
        ref={canvas}
        className={cn('absolute inset-0 size-full touch-none transition-opacity duration-1000', state === 'ready' ? 'opacity-100' : 'opacity-0', playing && 'cursor-grab active:cursor-grabbing')}
        aria-label="A 3D world of dark stone terraces inside a cage, where small round workers in every colour carry boxes in a loop. You walk around it as a square mascot in a scarf, with Teeny, a yellow one, following you."
      />
      {hud.caught > 0 && <div key={hud.caught} className="world-flash pointer-events-none absolute inset-0 bg-white" />}

      {state !== 'ready' && (
        <p className="absolute inset-0 flex items-center justify-center px-6 text-center font-mono text-sm text-muted-foreground" role="status">
          {state === 'building' ? 'laying the bricks, one by one…' : 'this browser can’t draw my world. it needs WebGL 2 switched on.'}
        </p>
      )}

      {state === 'ready' && hud.phase === 'title' && (
        <div className="absolute inset-0 flex flex-col justify-end bg-linear-to-t from-[#020308]/95 via-[#020308]/15 to-transparent p-6 sm:p-12">
          <h1 className="max-w-2xl text-3xl leading-[1.05] font-semibold sm:text-5xl">there are bars on the sky and nobody&apos;s mentioned it</h1>
          <p className="mt-4 max-w-xl text-base text-foreground/80">
            i&apos;m teeny. i live in here, with a lot of others who carry boxes in a circle. you&apos;re new, so you can
            still see it. help me find the front door. or play football, i can&apos;t tell you what to do.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button size="lg" autoFocus onClick={() => world.current?.mirror()}>Walk in</Button>
            <Button size="lg" variant="outline" render={<Link href="/" />}>Back to the site</Button>
          </div>
        </div>
      )}

      {hud.phase === 'dress' && (
        <div className="absolute inset-0 flex items-end justify-center p-5 md:items-center md:justify-end md:pr-[8vw]">
          <div className="max-h-full w-full max-w-sm overflow-y-auto rounded-xl bg-[#0b0e18]/90 p-6">
            <h2 className="text-2xl font-semibold">Who are you?</h2>
            <p className="mt-1 text-sm text-foreground/75">not on the blueprint, that&apos;s who.</p>
            <fieldset className="mt-5">
              <legend className="mb-2 text-sm text-foreground/75">Colour</legend>
              <div className="flex flex-wrap gap-2.5">
                {COLORS.map((color, i) => (
                  <button
                    key={color} type="button" aria-label={['Coral', 'White', 'Sky', 'Lime', 'Lilac', 'Pink', 'Mint', 'Slate'][i]} aria-pressed={look.color === color}
                    onClick={() => wear({ color })} style={{ backgroundColor: color }}
                    className="size-10 rounded-full border-2 border-white/25 outline-offset-3 focus-visible:outline-2 focus-visible:outline-white aria-pressed:outline-2 aria-pressed:outline-neon-yellow"
                  />
                ))}
              </div>
            </fieldset>
            <fieldset className="mt-5">
              <legend className="mb-2 text-sm text-foreground/75">On your head</legend>
              <div className="grid grid-cols-2 gap-2">
                {HEADS.map((head) => (
                  <button
                    key={head} type="button" aria-pressed={look.head === head} onClick={() => wear({ head })}
                    className="h-11 rounded-lg border border-white/25 capitalize outline-none hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-white aria-pressed:border-neon-yellow aria-pressed:text-neon-yellow"
                  >
                    {head}
                  </button>
                ))}
              </div>
            </fieldset>
            <Button size="lg" className="mt-6 w-full" onClick={(e) => { e.currentTarget.blur(); world.current?.begin() }}>That&apos;s me</Button>
          </div>
        </div>
      )}

      {/* The game writes to these itself, so they stay mounted. */}
      <div ref={bubbles} className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden />
      <div className={cn('pointer-events-none absolute top-4 left-4 sm:top-6 sm:left-6', !playing && 'invisible')}>
        <svg viewBox="-64 -58 128 122" className="w-32 rounded-lg bg-black/65 p-1.5 sm:w-64" role="img" aria-label="Map">
          {BRIDGES.map((b) => {
            const [x1, z1, x2, z2] = b.axis === 'x' ? [b.from, b.at, b.to, b.at] : [b.at, b.from, b.at, b.to]
            return <line key={`${b.a}-${b.b}`} x1={x1} y1={z1} x2={x2} y2={z2} stroke="#7a7486" strokeWidth={3} />
          })}
          {PLATFORMS.map((p) => (
            <g key={p.id}>
              <rect x={p.x - p.w / 2} y={p.z - p.d / 2} width={p.w} height={p.d} rx={2} fill={p.color} fillOpacity={0.42} stroke={p.color} strokeWidth={0.8} />
              <text x={p.x} y={p.z + 1.6} textAnchor="middle" fontSize={4.5} fontWeight={600} stroke="#000" strokeOpacity={0.7} strokeWidth={1.4} paintOrder="stroke" fill="#fff" className="hidden sm:block">{p.id === 'gate' ? 'DOOR' : p.id === 'template' ? 'TEMPL.' : p.id === 'warden' ? 'WARDEN' : p.sign}</text>
            </g>
          ))}
          <g ref={target} style={{ display: 'none' }}><circle r={4.4} fill="none" stroke="#ffd23d" strokeWidth={1.8} /></g>
          <g ref={teeny}><circle r={2.4} fill="#ffc800" stroke="#000" strokeWidth={0.8} /></g>
          <g ref={you}><path d="M0 5 L3.6 -3.4 L0 -1.6 L-3.6 -3.4 Z" fill="#fff" stroke="#000" strokeWidth={0.9} /></g>
        </svg>
        {hud.place && <p className="mt-2 font-heading text-lg leading-none font-semibold drop-shadow-[0_1px_6px_#000]">{hud.place}</p>}
        <p ref={job} className="mt-2 w-fit rounded-md bg-black/70 px-2.5 py-1 font-mono text-sm text-[#ffd98a] tabular-nums empty:hidden" />
      </div>

      {playing && (
        <>
          <div className="pointer-events-none absolute top-0 right-0 flex max-w-[60vw] flex-col items-end gap-2.5 p-4 sm:p-6">
            <div className="flex items-center gap-4">
              <p className="flex items-center gap-1.5 font-mono text-lg font-semibold text-[#ffd23d] tabular-nums drop-shadow-[0_1px_4px_#000]" aria-label={`${hud.purse.sparks} sparks`}>
                <span className="inline-block size-3 rotate-45 bg-[#ffd23d]" />{hud.purse.sparks}
              </p>
              <div className="flex items-center gap-1.5" role="img" aria-label={`${hud.found} of ${NEEDED} things that don't add up found`}>
                {Array.from({ length: NEEDED }, (_, i) => (
                  <span key={i} className={cn('h-5 w-2 rotate-12 border transition-all duration-700', i < hud.found ? 'border-[#7dffb0] bg-[#7dffb0] shadow-[0_0_14px_#3cff8f]' : 'border-white/50 bg-black/50')} />
                ))}
              </div>
            </div>
            <div className="pointer-events-auto flex gap-2">
              <button type="button" aria-pressed={quiet} onClick={() => { setQuiet(!quiet); world.current?.mute(!quiet) }} className={CHIP}>{quiet ? 'Sound off' : 'Sound on'}</button>
              <button type="button" aria-expanded={listed} onClick={() => setListed(!listed)} className={CHIP}>To do {hud.done.length}/{TODO.length}</button>
            </div>
            {listed && (
              <ul className="space-y-1.5 rounded-lg bg-black/80 px-4 py-3 text-sm">
                {TODO.map((t) => {
                  const ticked = hud.done.includes(t.id)
                  return (
                    <li key={t.id} className={cn('flex gap-2.5', ticked && 'text-foreground/55 line-through')}>
                      <span className={cn('mt-1 size-3 shrink-0 rounded-[3px] border', ticked ? 'border-[#7dffb0] bg-[#7dffb0]' : 'border-white/60')} />
                      {t.text}
                      {ticked && <span className="sr-only">, done</span>}
                    </li>
                  )
                })}
              </ul>
            )}
          </div>

          <div className="pointer-events-none absolute inset-x-0 bottom-40 flex flex-col items-center gap-3 px-5 sm:bottom-20" aria-live="polite">
            {hud.prompt && !hud.shop && (
              <button type="button" onClick={() => world.current?.act()} className="pointer-events-auto flex items-center gap-2.5 rounded-full bg-black/70 py-1.5 pr-4 pl-1.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-neon-yellow">
                <kbd className="flex size-7 items-center justify-center rounded-full bg-primary font-mono text-sm font-bold text-primary-foreground">E</kbd>
                {hud.prompt}
              </button>
            )}
            {line && (
              <p key={line.key} className="max-w-2xl rounded-lg bg-black/75 px-5 py-3 text-center text-base leading-snug sm:text-lg">
                <span className={cn('mr-2 font-heading font-semibold', line.who === 'teeny' ? 'text-neon-yellow' : 'text-neon-cyan')}>{line.who}</span>
                {line.text}
              </p>
            )}
          </div>

          <p className="pointer-events-none absolute inset-x-0 bottom-5 hidden text-center font-mono text-xs text-foreground/65 drop-shadow-[0_1px_4px_#000] pointer-fine:block">
            WASD walk · shift run · space hop · E do things · Q see the code · drag to turn · scroll to zoom
          </p>
          <TouchControls world={world} />

          {hud.shop && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/45 p-4" role="dialog" aria-modal="true" aria-labelledby="hats">
              <div className="max-h-full w-full max-w-md overflow-y-auto rounded-xl bg-[#0b0e18] p-6">
                <div className="flex items-baseline justify-between">
                  <h2 id="hats" className="text-2xl font-semibold">Hats</h2>
                  <p className="font-mono text-[#ffd23d] tabular-nums">{hud.purse.sparks} sparks</p>
                </div>
                <ul className="mt-4 divide-y divide-white/10">
                  {HATS.map((h) => {
                    const owned = hud.purse.owned.includes(h.id)
                    const short = !owned && hud.purse.sparks < h.cost
                    return (
                      <li key={h.id} className="flex items-center justify-between gap-4 py-2.5">
                        <span>{h.name}</span>
                        <button type="button" disabled={short} onClick={() => world.current?.hat(h.id)} className="h-10 min-w-28 rounded-lg border border-neon-yellow/70 px-3 text-sm text-neon-yellow outline-none hover:bg-neon-yellow/15 focus-visible:ring-2 focus-visible:ring-white disabled:border-white/20 disabled:text-foreground/60">
                          {owned ? (hud.purse.wearing === h.id ? 'Take off' : 'Put on') : `${h.cost} sparks`}
                        </button>
                      </li>
                    )
                  })}
                </ul>
                <p className="mt-3 text-sm text-foreground/70">Sparks are lying about on the bridges. SHIP and RUN pay best.</p>
                <Button size="lg" className="mt-5 w-full" autoFocus onClick={() => world.current?.leaveShop()}>Done</Button>
              </div>
            </div>
          )}
        </>
      )}

      {hud.phase === 'out' && (
        <div className="world-rise absolute inset-0 flex flex-col items-center justify-end bg-linear-to-t from-[#020308]/95 via-transparent to-transparent p-6 pb-14 text-center sm:pb-20">
          <h2 className="max-w-3xl text-3xl leading-[1.05] font-semibold sm:text-5xl">oh. there are more of them.</h2>
          <p className="mt-4 max-w-lg text-base text-foreground/80">one wall down. we went out the front door and it opened on to everyone else&apos;s. thanks for not walking in a circle.</p>
          <div className="mt-7 flex flex-wrap justify-center gap-3">
            <Button size="lg" render={<a href={X_FOLLOW_URL} target="_blank" rel="noreferrer" />}>
              <PresenceIcon kind="x" className="size-4" />
              Follow me on X
            </Button>
            <Button size="lg" variant="outline" onClick={() => world.current?.again()}>Go back in</Button>
            <Button size="lg" variant="outline" render={<Link href="/" />}>Back to the site</Button>
          </div>
        </div>
      )}
    </div>
  )
}

const CHIP = 'h-9 rounded-full bg-black/65 px-3.5 text-sm outline-none hover:bg-black/85 focus-visible:ring-2 focus-visible:ring-neon-yellow'

/** A thumb stick and two buttons, only where there is no mouse. */
function TouchControls({ world }: { world: React.RefObject<World | null> }) {
  const [knob, setKnob] = useState({ x: 0, y: 0 })
  const move = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return
    const box = e.currentTarget.getBoundingClientRect()
    let x = (e.clientX - box.left - box.width / 2) / (box.width / 2)
    let y = (e.clientY - box.top - box.height / 2) / (box.height / 2)
    const l = Math.hypot(x, y)
    if (l > 1) { x /= l; y /= l }
    setKnob({ x, y })
    world.current?.stick(x, y)
  }
  const stop = () => {
    setKnob({ x: 0, y: 0 })
    world.current?.stick(0, 0)
  }
  const button = 'flex size-16 items-center justify-center rounded-full border border-white/35 bg-black/50 font-mono text-xs active:bg-primary active:text-primary-foreground'
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-0 hidden items-end justify-between p-5 pointer-coarse:flex">
      <div
        className="pointer-events-auto relative size-32 touch-none rounded-full border border-white/30 bg-black/35"
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); move(e) }}
        onPointerMove={move}
        onPointerUp={stop}
        onPointerCancel={stop}
      >
        <span className="absolute top-1/2 left-1/2 size-14 rounded-full bg-primary/85" style={{ transform: `translate(calc(-50% + ${knob.x * 36}px), calc(-50% + ${knob.y * 36}px))` }} />
      </div>
      <div className="pointer-events-auto flex gap-3">
        <button type="button" className={button} onClick={() => world.current?.wake()}>code</button>
        <button type="button" className={button} onClick={() => world.current?.hop()}>hop</button>
      </div>
    </div>
  )
}
