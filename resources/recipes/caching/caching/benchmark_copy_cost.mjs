import os from 'node:os'
import { performance } from 'node:perf_hooks'
import { writeFileSync, mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root = path.dirname(fileURLToPath(import.meta.url))
const build = path.join(root, 'build')
const targets = [
  ['small', 1024],
  ['medium', 8192],
  ['large', 65536],
]
const minSampleNs = 30_000_000
const repetitions = 7
const maxIterations = 1_000_000

function makePayload(itemCount) {
  return {
    schema: 'memoization-copy-benchmark/v1',
    items: Array.from({ length: itemCount }, (_, index) => ({
      id: index,
      tenant: `tenant-${index % 8}`,
      sku: `sku-${String(index).padStart(4, '0')}`,
      active: index % 2 === 0,
      priceCents: 1000 + index,
      attributes: {
        color: 'blue',
        size: 'large',
        weightGrams: 100 + index,
      },
      tags: ['cache', 'memoization', 'benchmark', `tag-${index % 16}`],
    })),
  }
}

function encodedSize(payload) {
  return Buffer.byteLength(JSON.stringify(payload), 'utf8')
}

function payloadForTarget(targetBytes) {
  let low = 1
  let high = 4096
  while (low < high) {
    const middle = Math.floor((low + high) / 2)
    if (encodedSize(makePayload(middle)) < targetBytes) low = middle + 1
    else high = middle
  }
  return makePayload(low)
}

function measure(payload, copyMode) {
  const operation = () => {
    const value = copyMode ? structuredClone(payload) : payload
    return value.items.length + value.schema.length
  }

  let iterations = 1
  for (;;) {
    const started = performance.now()
    let checksum = 0
    for (let index = 0; index < iterations; index += 1) checksum += operation()
    const elapsedNs = (performance.now() - started) * 1_000_000
    if (checksum < 0) throw new Error('unreachable checksum guard')
    if (elapsedNs >= minSampleNs || iterations >= maxIterations) break
    iterations *= 2
  }

  const fixedSample = () => {
    const started = performance.now()
    let checksum = 0
    for (let index = 0; index < iterations; index += 1) checksum += operation()
    const elapsedNs = (performance.now() - started) * 1_000_000
    if (checksum < 0) throw new Error('unreachable checksum guard')
    return elapsedNs / iterations
  }

  fixedSample()
  const samples = Array.from({ length: repetitions }, () => fixedSample()).sort((a, b) => a - b)
  const middle = Math.floor(samples.length / 2)
  return {
    medianNsPerHit: samples[middle],
    minNsPerHit: samples[0],
    maxNsPerHit: samples[samples.length - 1],
    iterations,
    samplesNsPerHit: samples,
  }
}

const measurements = []
for (const [sizeClass, targetBytes] of targets) {
  const payload = payloadForTarget(targetBytes)
  const reference = measure(payload, false)
  const defensiveCopy = measure(payload, true)
  const measurement = {
    runtime: 'node',
    sizeClass,
    targetBytes,
    encodedBytes: encodedSize(payload),
    items: payload.items.length,
    reference,
    copy: defensiveCopy,
    copyOverheadRatio: defensiveCopy.medianNsPerHit / reference.medianNsPerHit,
  }
  measurements.push(measurement)
  console.log(
    `node ${sizeClass}: encodedBytes=${measurement.encodedBytes} ` +
      `referenceMedianNs=${reference.medianNsPerHit.toFixed(0)} ` +
      `copyMedianNs=${defensiveCopy.medianNsPerHit.toFixed(0)}`,
  )
}

const cpus = os.cpus()
const data = {
  environment: {
    runtime: process.version,
    implementation: 'Node.js',
    platform: `${os.type()} ${os.release()} ${os.arch()}`,
    machine: os.arch(),
    processor: cpus[0]?.model || os.arch(),
    cpuCount: cpus.length,
  },
  measurements,
}
mkdirSync(build, { recursive: true })
writeFileSync(path.join(build, 'node-copy-cost.json'), `${JSON.stringify(data, null, 2)}\n`, 'utf8')
