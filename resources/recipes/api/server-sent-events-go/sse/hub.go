package sse

import (
	"sync"
	"sync/atomic"
)

// Client is one subscribed connection. Events are delivered on C; the hub
// closes C when the client is unsubscribed, evicted for falling behind, or
// the hub shuts down.
type Client struct {
	C chan Event
}

// Hub fans events out to subscribed clients. Every client gets its own
// bounded channel; a client that can't keep up is disconnected rather than
// allowed to block or silently lose events, because silent gaps make the
// replay log useless.
type Hub struct {
	mu      sync.RWMutex
	clients map[*Client]struct{}
	missed  map[*Client]int // consecutive full-buffer drops per client
	queue   int             // per-client channel capacity, in events
	maxDrops int             // consecutive drops tolerated before eviction
	closed  bool

	drops       atomic.Int64 // events not delivered because a buffer was full
	evictions   atomic.Int64 // clients disconnected for falling behind
	broadcasts  atomic.Int64
	subscribes  atomic.Int64
	unsubscribes atomic.Int64
}

// NewHub creates a hub. queue is the per-client buffer in events; maxDrops
// is how many consecutive drops a client survives before eviction.
func NewHub(queue, maxDrops int) *Hub {
	if queue < 1 {
		queue = 1
	}
	if maxDrops < 1 {
		maxDrops = 1
	}
	return &Hub{
		clients: make(map[*Client]struct{}),
		missed:  make(map[*Client]int),
		queue:   queue,
		maxDrops: maxDrops,
	}
}

func (h *Hub) Subscribe() *Client {
	c := &Client{C: make(chan Event, h.queue)}
	h.mu.Lock()
	if h.closed {
		close(c.C)
	} else {
		h.clients[c] = struct{}{}
		h.subscribes.Add(1)
	}
	h.mu.Unlock()
	return c
}

func (h *Hub) Unsubscribe(c *Client) {
	h.mu.Lock()
	if _, ok := h.clients[c]; ok {
		delete(h.clients, c)
		delete(h.missed, c)
		close(c.C)
		h.unsubscribes.Add(1)
	}
	h.mu.Unlock()
}

// Broadcast delivers the event to every subscribed client. Delivery is
// non-blocking: a client whose buffer is full drops the event, and a client
// that drops maxDrop events in a row is evicted — it must reconnect and
// replay from the ring buffer instead of consuming a stream with holes.
func (h *Hub) Broadcast(ev Event) {
	h.broadcasts.Add(1)
	h.mu.Lock()
	defer h.mu.Unlock()
	for c := range h.clients {
		select {
		case c.C <- ev:
			h.missed[c] = 0
		default:
			h.drops.Add(1)
			h.missed[c]++
			if h.missed[c] >= h.maxDrops {
				delete(h.clients, c)
				delete(h.missed, c)
				close(c.C)
				h.evictions.Add(1)
			}
		}
	}
}

func (h *Hub) Stats() map[string]int64 {
	h.mu.RLock()
	n := len(h.clients)
	h.mu.RUnlock()
	return map[string]int64{
		"clients":      int64(n),
		"broadcasts":   h.broadcasts.Load(),
		"drops":        h.drops.Load(),
		"evictions":    h.evictions.Load(),
		"subscribes":   h.subscribes.Load(),
		"unsubscribes": h.unsubscribes.Load(),
	}
}

// Shutdown closes every client channel. Handlers see the close, return, and
// server shutdown can complete instead of hanging on long-lived streams.
func (h *Hub) Shutdown() {
	h.mu.Lock()
	for c := range h.clients {
		delete(h.clients, c)
		delete(h.missed, c)
		close(c.C)
	}
	h.closed = true
	h.mu.Unlock()
}
