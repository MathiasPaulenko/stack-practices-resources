// MongoDB per-operation consistency knobs.
// writeConcern = how many nodes must confirm the write.
// readConcern  = what a query is allowed to see.
// readPreference = which node serves the read.

// CP-leaning: linearizable read of a majority-committed write.
// Linearizable reads run on the primary and the guarantee applies to a
// uniquely identified single document. During a partition the matching
// write can wait and eventually fail with wtimeout if no majority is reachable.
db.accounts.find({ _id: accountId })
  .readConcern('linearizable')
  .maxTimeMS(5000);

db.accounts.updateOne(
  { _id: accountId },
  { $inc: { balance: -100 } },
  { writeConcern: { w: 'majority', wtimeout: 5000 } }
);

// AP-leaning: read from a secondary, accept staleness.
// During a partition the secondary keeps answering, so the app
// stays up and may serve data a few seconds old.
db.events.find({ userId: userId })
  .readConcern('local')
  .readPref('secondaryPreferred');

// Session reads: cheap read-your-writes for the current session.
const session = db.getMongo().startSession({ causalConsistency: true });
session.getDatabase('app').profiles.find({ _id: userId });
