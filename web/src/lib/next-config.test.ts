import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import nextConfig from '../../next.config'

const expectedWebRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')

describe('nextConfig static export and hardening guards', () => {
  it('enforces static export, trailing slashes, unoptimized images, reactStrictMode, and no X-Powered-By', () => {
    expect(nextConfig.output).toBe('export')
    expect(nextConfig.trailingSlash).toBe(true)
    expect(nextConfig.poweredByHeader).toBe(false)
    expect(nextConfig.reactStrictMode).toBe(true)
    expect(nextConfig.images?.unoptimized).toBe(true)
    expect(nextConfig.outputFileTracingRoot).toBe(expectedWebRoot)
  })

  it('deeply freezes nextConfig and nextConfig.images against runtime mutation', () => {
    expect(Object.isFrozen(nextConfig)).toBe(true)
    expect(Object.isFrozen(nextConfig.images)).toBe(true)
    expect(() => {
      ;(nextConfig as Record<string, unknown>).output = 'standalone'
    }).toThrow(TypeError)
  })
})
