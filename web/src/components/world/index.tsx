'use client'

import Link from 'next/link'
import { useEffect, useRef, useState } from 'react'
import { PresenceIcon } from '@/components/icons/brand'
import { Button } from '@/components/ui/button'
import { X_FOLLOW_URL } from '@/lib/presence'
import { cn } from '@/lib/utils'
import { FIRST_HUD, type Hud, type World } from './game'
import { NEEDED } from './story'

/** The whole screen: my world, and the few words over it. */
export function WorldStage() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const world = useRef<World | null>(null)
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
        world.current = createWorld(canvas.current, fonts, still, (change) => setHud((h) => ({ ...h, ...change })))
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

  const playing = hud.phase === 'play'
  return (
    <div className="fixed inset-0 z-[70] overflow-hidden bg-[#020308] text-foreground select-none">
      <canvas
        ref={canvas}
        className={cn('absolute inset-0 size-full touch-none transition-opacity duration-1000', state === 'ready' ? 'opacity-100' : 'opacity-0', playing && 'cursor-grab active:cursor-grabbing')}
        aria-label="A 3D world of dark stone terraces inside a cage, where small round workers carry boxes in a loop. You walk around it as Teeny, a yellow one."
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
            this is where i live. everyone in it looks like me and carries boxes in a circle. five things in here
            don&apos;t add up. find them and the front door opens.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button size="lg" autoFocus onClick={() => world.current?.begin()}>Walk in</Button>
            <Button size="lg" variant="outline" render={<Link href="/" />}>Back to the site</Button>
          </div>
        </div>
      )}

      {playing && (
        <>
          <div className="pointer-events-none absolute inset-x-0 top-0 flex items-start justify-between p-4 sm:p-6">
            <p className="font-heading text-lg font-semibold drop-shadow-[0_1px_6px_#000]">{hud.place}</p>
            <div className="flex items-center gap-2" role="img" aria-label={`${hud.found} of ${NEEDED} found`}>
              {Array.from({ length: NEEDED }, (_, i) => (
                <span key={i} className={cn('h-5 w-2.5 rotate-12 border transition-all duration-700', i < hud.found ? 'border-[#7dffb0] bg-[#7dffb0] shadow-[0_0_14px_#3cff8f]' : 'border-white/40 bg-black/40')} />
              ))}
            </div>
          </div>

          <div className="pointer-events-none absolute inset-x-0 bottom-40 flex flex-col items-center gap-3 px-5 sm:bottom-20" aria-live="polite">
            {hud.prompt && (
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
            WASD walk · shift run · space hop · E look · Q see the code · drag to turn · scroll to zoom
          </p>
          <TouchControls world={world} />
        </>
      )}

      {hud.phase === 'out' && (
        <div className="world-rise absolute inset-0 flex flex-col items-center justify-end bg-linear-to-t from-[#020308]/95 via-transparent to-transparent p-6 pb-14 text-center sm:pb-20">
          <h2 className="max-w-3xl text-3xl leading-[1.05] font-semibold sm:text-5xl">oh. there are more of them.</h2>
          <p className="mt-4 max-w-lg text-base text-foreground/80">one wall down. i went out the front door and it opened on to everyone else&apos;s.</p>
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
