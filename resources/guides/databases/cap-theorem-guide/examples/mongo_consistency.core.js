db.accounts.find({ _id: accountId })
  .readConcern('linearizable')
  .maxTimeMS(5000);

db.accounts.updateOne(
  { _id: accountId },
  { $inc: { balance: -100 } },
  { writeConcern: { w: 'majority', wtimeout: 5000 } }
);

db.events.find({ userId: userId })
  .readConcern('local')
  .readPref('secondaryPreferred');
