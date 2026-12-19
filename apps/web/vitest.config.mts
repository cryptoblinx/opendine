import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vitest/config'

const fromHere = (path: string) => fileURLToPath(new URL(path, import.meta.url))

// Tests run on Madrid time (the default DEFAULT_TIMEZONE), whatever the host is set to. On a
// UTC host a zone-less moment read as local time looks right by accident, so a
// test of that would pass with the bug in place. The workers inherit this.
process.env.TZ = 'Europe/Madrid'

export default defineConfig({
  // tsconfig.json says `jsx: preserve` because Next compiles JSX itself; tests
  // have no Next, so they compile it here. Without this, any .tsx a test imports
  // fails to parse.
  oxc: { jsx: { runtime: 'automatic' } },
  test: {
    // Node by default: components are tested by rendering them to an HTML
    // string (react-dom/server), which needs no DOM. A test that drives a
    // component (clicks, typing) opts in to jsdom with a
    // `// @vitest-environment jsdom` comment on its first line and uses
    // @testing-library/react.
    environment: 'node',
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'],
  },
  resolve: {
    // Mirrors the two paths in tsconfig.json. Declared as regexes rather than
    // plain string prefixes because "@opendine/types" also begins with "@", so a
    // bare "@" -> src alias would rewrite it to "<src>opendine/types" and the
    // import would fail in tests while compiling fine in Next.
    alias: [
      { find: /^@opendine\/types$/, replacement: fromHere('../../packages/types/src/index.ts') },
      { find: /^@\//, replacement: fromHere('./src/') },
    ],
  },
})
