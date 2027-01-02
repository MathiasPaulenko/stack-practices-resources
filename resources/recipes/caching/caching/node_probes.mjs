import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { LRUCache } from 'lru-cache'
import { memoizeAsync } from './examples/js_memoize_bounded.mjs'

const root = path.dirname(fileURLToPath(import.meta.url))
const packagePath = path.join(root, 'node_modules', 'lru-cache', 'package.json')
const lruVersion = JSON.parse(fs.readFileSync(packagePath, 'utf8')).version
const probes = []

function record(id, probe, expected, observed, passed, details) {
  const item = { id, runtime: 'node', probe, expected, observed, pass: Boolean(passed), details }
  probes.push(item)
  console.log(`${id}: pass=${item.pass} expected=${expected} observed=${observed}`)
}

function probeObjectIdentityKey() {
  const cache = new LRUCache({ max: 10 })
  const key = { tenant: 'a', id: 1 }
  cache.set(key, 'value')
  const sameReferenceHit = cache.get(key) === 'value'
  const equalObjectMiss = cache.get({ tenant: 'a', id: 1 }) === undefined
  const observed = `sameReferenceHit=${sameReferenceHit}; equalObjectMiss=${equalObjectMiss}`
  record(
    'js-object-identity-key',
    'keys',
    'object keys use identity: an equal object is a miss',
    observed,
    sameReferenceHit && equalObjectMiss,
    { sameReferenceHit, equalObjectMiss },
  )
}

async function probeStableKeySerialization() {
  let loaderCalls = 0
  const load = async (options) => {
    loaderCalls += 1
    return { seen: options }
  }
  const memoized = memoizeAsync(load)
  await memoized({ tenant: 'a', id: 1 })
  await memoized({ id: 1, tenant: 'a' })
  const hitAcrossKeyOrder = loaderCalls === 1
  const observed = `loaderCalls=${loaderCalls}; hitAcrossKeyOrder=${hitAcrossKeyOrder}`
  record(
    'js-stable-key-serialization',
    'keys',
    'stable serialization reuses logically equal objects across key insertion order',
    observed,
    hitAcrossKeyOrder,
    { loaderCalls, hitAcrossKeyOrder },
  )
}

async function probeUndefinedValue() {
  const raw = new LRUCache({ max: 10 })
  raw.set('missing', undefined)
  const rawStoresUndefined = raw.has('missing')
  const rawSize = raw.size

  let loaderCalls = 0
  const memoized = memoizeAsync(async () => {
    loaderCalls += 1
    return undefined
  })
  const first = await memoized('key')
  const second = await memoized('key')
  const artifactMemoizesUndefined = first === undefined && second === undefined && loaderCalls === 1
  const observed = `rawStoresUndefined=${rawStoresUndefined}; rawSize=${rawSize}; artifactLoaderCalls=${loaderCalls}`
  record(
    'js-undefined-value',
    'keys',
    'lru-cache does not store undefined; the artifact uses a sentinel so undefined can be memoized',
    observed,
    !rawStoresUndefined && rawSize === 0 && artifactMemoizesUndefined,
    { rawStoresUndefined, rawSize, artifactLoaderCalls: loaderCalls, artifactMemoizesUndefined },
  )
}

async function probeMutableResult() {
  const raw = new LRUCache({ max: 10 })
  raw.set('key', { items: [] })
  raw.get('key').items.push('mutated by first caller')
  const poisoned = raw.get('key').items.includes('mutated by first caller')

  const sharedResult = { items: [] }
  const memoized = memoizeAsync(async () => sharedResult)
  const first = await memoized('key')
  first.items.push('mutated by first caller')
  const firstCallerIsolated = (await memoized('key')).items.length === 0

  const second = await memoized('key')
  second.items.push('mutated by second caller')
  const readIsolated = (await memoized('key')).items.length === 0

  sharedResult.items.push('mutated by loader owner')
  const writeIsolated = (await memoized('key')).items.length === 0

  const isolated = firstCallerIsolated && readIsolated && writeIsolated
  const observed = (
    `poisoned=${poisoned}; firstCallerIsolated=${firstCallerIsolated}; `
    + `readIsolated=${readIsolated}; writeIsolated=${writeIsolated}`
  )
  record(
    'js-mutable-result',
    'mutable-result',
    'a cached object is shared unless the memoizer copies on write and read',
    observed,
    poisoned && isolated,
    { poisoned, firstCallerIsolated, readIsolated, writeIsolated, isolatedCopyUnchanged: isolated },
  )
}

async function probeMemoryBound() {
  const cache = new LRUCache({ max: 3 })
  for (let value = 0; value < 5; value += 1) cache.set(`key-${value}`, value)
  const size = cache.size
  const retained = [...cache.keys()].join(',')

  let artifactLoaderCalls = 0
  const memoized = memoizeAsync(async (value) => {
    artifactLoaderCalls += 1
    return value
  }, { max: 3, ttl: 60_000 })
  for (let value = 0; value < 5; value += 1) await memoized(value)
  await memoized(0)
  await memoized(4)
  const artifactEvictsBeyondMax = artifactLoaderCalls === 6

  const observed = `sizeAfterFiveInserts=${size}; retained=${retained}; artifactLoaderCalls=${artifactLoaderCalls}`
  record(
    'js-memory-bound',
    'memory-bounds',
    'max=3 keeps three entries after five inserts in the library and evicts in the copyable artifact',
    observed,
    size === 3 && artifactEvictsBeyondMax,
    { sizeAfterFiveInserts: size, retained, artifactLoaderCalls, artifactEvictsBeyondMax },
  )
}

function probeTtlSemantics() {
  let now = 0
  const cache = new LRUCache({
    max: 3,
    ttl: 100,
    ttlResolution: 0,
    perf: { now: () => now },
  })
  cache.set('key', 'value')
  const beforeExpiry = cache.get('key')
  now = 150
  const sizeBeforeRead = cache.size
  const peekAfterExpiry = cache.peek('key')
  const readAfterExpiry = cache.get('key')
  const sizeAfterRead = cache.size
  const observed = (
    `beforeExpiry=${beforeExpiry}; sizeBeforeRead=${sizeBeforeRead}; `
    + `peekAfterExpiry=${String(peekAfterExpiry)}; readAfterExpiry=${String(readAfterExpiry)}; sizeAfterRead=${sizeAfterRead}`
  )
  record(
    'js-ttl-semantics',
    'ttl',
    'expired values are invisible; size still counts the entry until a read removes it',
    observed,
    beforeExpiry === 'value'
      && sizeBeforeRead === 1
      && peekAfterExpiry === undefined
      && readAfterExpiry === undefined
      && sizeAfterRead === 0,
    { beforeExpiry, sizeBeforeRead, peekAfterExpiry, readAfterExpiry, sizeAfterRead },
  )
}

async function probeAsyncCoalescing() {
  const callers = 5
  let naiveLoaderCalls = 0
  const naiveCache = new Map()
  const naiveMemoized = async () => {
    if (!naiveCache.has('key')) {
      naiveLoaderCalls += 1
      const value = await Promise.resolve(42)
      naiveCache.set('key', value)
    }
    return naiveCache.get('key')
  }
  await Promise.all(Array.from({ length: callers }, () => naiveMemoized()))

  let coalescedLoaderCalls = 0
  const memoized = memoizeAsync(async () => {
    coalescedLoaderCalls += 1
    await new Promise((resolve) => setTimeout(resolve, 5))
    return { value: 42 }
  })
  await Promise.all(Array.from({ length: callers }, () => memoized('key')))
  const observed = `naiveLoaderCalls=${naiveLoaderCalls}; promiseCacheLoaderCalls=${coalescedLoaderCalls}`
  record(
    'js-async-coalescing',
    'concurrency',
    'five racing async callers run five naive loads but one when the promise is cached immediately',
    observed,
    naiveLoaderCalls === callers && coalescedLoaderCalls === 1,
    { callers, naiveLoaderCalls, promiseCacheLoaderCalls: coalescedLoaderCalls },
  )
}

async function probeRejectionPoisoning() {
  let poisonedCalls = 0
  let poisonedPromise
  const poisoned = async () => {
    if (!poisonedPromise) {
      poisonedCalls += 1
      poisonedPromise = Promise.reject(new Error('backend failed'))
      poisonedPromise.catch(() => {})
    }
    return poisonedPromise
  }
  await poisoned().catch(() => {})
  await poisoned().catch(() => {})

  let correctCalls = 0
  let failFirst = true
  const correct = memoizeAsync(async () => {
    correctCalls += 1
    if (failFirst) {
      failFirst = false
      throw new Error('backend failed')
    }
    return 'recovered'
  })
  await correct('key').catch(() => {})
  const recovered = await correct('key')
  const observed = `poisonedLoaderCalls=${poisonedCalls}; correctLoaderCalls=${correctCalls}; recovered=${recovered}`
  record(
    'js-rejection-poisoning',
    'async',
    'a permanently cached rejection prevents retry; deleting inflight work allows recovery',
    observed,
    poisonedCalls === 1 && correctCalls === 2 && recovered === 'recovered',
    { poisonedLoaderCalls: poisonedCalls, correctLoaderCalls: correctCalls, recovered },
  )
}

async function main() {
  probeObjectIdentityKey()
  await probeStableKeySerialization()
  await probeUndefinedValue()
  await probeMutableResult()
  await probeMemoryBound()
  probeTtlSemantics()
  await probeAsyncCoalescing()
  await probeRejectionPoisoning()

  const payload = {
    runtime: 'node',
    version: process.version,
    libraries: { lruCache: lruVersion },
    probes,
  }
  const out = path.join(root, 'build', 'node-results.json')
  fs.mkdirSync(path.dirname(out), { recursive: true })
  fs.writeFileSync(out, `${JSON.stringify(payload, null, 2)}\n`)
  console.log(`wrote=${path.basename(out)}; probes=${probes.length}`)
}

await main()
