import { describe, expect, it } from "vitest"
import postcssConfig from "../../postcss.config.mjs"

describe("postcss.config.mjs immutability and Tailwind v4 plugin wiring", () => {
  it("declares @tailwindcss/postcss and deep-freezes config, plugins, and plugin options", () => {
    expect(postcssConfig).toBeDefined()
    expect(Object.isFrozen(postcssConfig)).toBe(true)
    expect(Object.isFrozen(postcssConfig.plugins)).toBe(true)
    expect(Object.keys(postcssConfig.plugins)).toEqual(["@tailwindcss/postcss"])
    expect(Object.isFrozen(postcssConfig.plugins["@tailwindcss/postcss"])).toBe(true)
  })
})
