package sse

import (
	"strconv"
	"sync"
)

// RingBuffer retains the most recent events so reconnecting clients can
// replay what they missed via Last-Event-ID. IDs are monotonic integers
// assigned by Append; timestamps make lousy IDs because two events in the
// same second collide.
type RingBuffer struct {
	mu     sync.Mutex
	events []Event // ordered by numeric ID, oldest first
	cap    int
	nextID int64
}

func NewRingBuffer(capacity int) *RingBuffer {
	if capacity < 1 {
		capacity = 1
	}
	return &RingBuffer{cap: capacity}
}

// Append assigns the next monotonic ID to the event and stores it, evicting
// the oldest event when full. Returns the assigned ID.
func (r *RingBuffer) Append(ev Event) string {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.nextID++
	ev.ID = strconv.FormatInt(r.nextID, 10)
	r.events = append(r.events, ev)
	if len(r.events) > r.cap {
		r.events = append([]Event(nil), r.events[len(r.events)-r.cap:]...)
	}
	return ev.ID
}

// Since returns the retained events with IDs numerically greater than
// lastID. The second return value is true when lastID has already fallen
// out of the buffer: some events are gone for good and the client must
// reset its state instead of trusting a partial replay.
func (r *RingBuffer) Since(lastID string) (events []Event, fellOut bool) {
	n, err := strconv.ParseInt(lastID, 10, 64)
	if err != nil {
		// A corrupt or empty Last-Event-ID means we cannot know what the
		// client saw; treat it as a full replay of what's retained.
		r.mu.Lock()
		defer r.mu.Unlock()
		return append([]Event(nil), r.events...), true
	}

	r.mu.Lock()
	defer r.mu.Unlock()
	if len(r.events) == 0 {
		return nil, false
	}
	oldest, _ := strconv.ParseInt(r.events[0].ID, 10, 64)
	if n+1 < oldest {
		fellOut = true
	}
	for _, ev := range r.events {
		id, _ := strconv.ParseInt(ev.ID, 10, 64)
		if id > n {
			events = append(events, ev)
		}
	}
	return events, fellOut
}
