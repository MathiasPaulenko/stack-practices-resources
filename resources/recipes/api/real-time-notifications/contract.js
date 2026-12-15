function compareStreamIds(a, b) {
  const [at, as = '0'] = a.split('-');
  const [bt, bs = '0'] = b.split('-');
  const timeDiff = BigInt(at) - BigInt(bt);
  if (timeDiff !== 0n) return timeDiff < 0n ? -1 : 1;
  const seqDiff = BigInt(as) - BigInt(bs);
  if (seqDiff !== 0n) return seqDiff < 0n ? -1 : 1;
  return 0;
}

function isStreamId(value) {
  return typeof value === 'string' && /^\d+-\d+$/.test(value);
}

function replayPlan(entries, lastSeen) {
  if (!lastSeen) return { status: 'live', entries: [] };
  if (!isStreamId(lastSeen)) {
    return { status: 'gap', reason: 'invalid-cursor', entries: [] };
  }
  if (lastSeen === '0-0') return { status: 'replay', entries };
  if (entries.length === 0) return { status: 'live', entries: [] };

  const firstId = entries[0].id;
  if (compareStreamIds(lastSeen, firstId) < 0) {
    return { status: 'gap', reason: 'cursor-expired', entries: [] };
  }

  return {
    status: 'replay',
    entries: entries.filter((entry) => compareStreamIds(entry.id, lastSeen) > 0),
  };
}

class LocalDelivery {
  constructor() {
    this.targets = new Map();
  }

  join(target, socket) {
    if (!this.targets.has(target)) this.targets.set(target, new Set());
    this.targets.get(target).add(socket);
  }

  leave(target, socket) {
    const sockets = this.targets.get(target);
    if (!sockets) return;
    sockets.delete(socket);
    if (sockets.size === 0) this.targets.delete(target);
  }

  deliver(target, encoded, sender) {
    const sockets = this.targets.get(target);
    if (!sockets) return 0;

    let delivered = 0;
    for (const socket of [...sockets]) {
      try {
        sender(socket, encoded);
        delivered += 1;
      } catch {
        this.leave(target, socket);
      }
    }
    return delivered;
  }
}

module.exports = { compareStreamIds, isStreamId, replayPlan, LocalDelivery };
