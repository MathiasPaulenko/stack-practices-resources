import { LRUCache } from 'lru-cache'
import { fileURLToPath } from 'node:url'

const UNDEFINED_VALUE = Symbol('undefined')

function stableSerialize(value) {
  if (value === undefined) return 'undefined'
  if (value === null) return 'null'
  if (Array.isArray(value)) {
    return `array:[${value.map(stableSerialize).join(',')}]`
  }
  if (typeof value === 'object') {
    return `object:{${Object.keys(value)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${stableSerialize(value[key])}`)
      .join(',')}}`
  }
  return `${typeof value}:${JSON.stringify(value)}`
}

function copyValue(value) {
  return value === undefined ? undefined : structuredClone(value)
}

export function memoizeAsync(fn, { max = 128, ttl = 300_000 } = {}) {
  const cache = new LRUCache({ max, ttl })
  const inflight = new Map()

  return async function memoized(...args) {
    const key = stableSerialize(args)
    const hit = cache.get(key)
    if (hit !== undefined) {
      return copyValue(hit === UNDEFINED_VALUE ? undefined : hit)
    }

    if (inflight.has(key)) {
      return copyValue(await inflight.get(key))
    }

    const promise = (async () => {
      try {
        const value = await fn(...args)
        cache.set(key, value === undefined ? UNDEFINED_VALUE : copyValue(value))
        return value
      } finally {
        inflight.delete(key)
      }
    })()

    inflight.set(key, promise)
    return copyValue(await promise)
  }
}

async function loadQuote(sku, options) {
  return { sku, region: options.region, priceCents: 1999 }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const quote = memoizeAsync(loadQuote)
  const first = await quote('sku-42', { region: 'eu' })
  first.priceCents = 0
  const second = await quote('sku-42', { region: 'eu' })
  if (second.priceCents !== 1999) throw new Error('memoized value was mutated')
  console.log('memoized value isolated:', second)
}
