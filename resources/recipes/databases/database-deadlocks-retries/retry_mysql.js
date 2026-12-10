// Production-shaped MySQL/InnoDB retry wrapper. errno 1213 is the deadlock victim.
async function withMysqlDeadlockRetry(unitOfWork, maxAttempts = 4) {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    try {
      return await unitOfWork();
    } catch (error) {
      if (error.errno !== 1213 || attempt === maxAttempts - 1) throw error;
      const ceiling = Math.min(500, 25 * 2 ** attempt);
      await new Promise((resolve) => setTimeout(resolve, Math.random() * ceiling));
    }
  }
  throw new Error('unreachable');
}

async function transfer(connection, operationId, fromId, toId, amount) {
  const ids = [fromId, toId].sort((a, b) => a - b);
  await connection.beginTransaction();
  try {
    await connection.query(
      'SELECT id FROM accounts WHERE id IN (?, ?) ORDER BY id FOR UPDATE',
      ids,
    );
    const [insertResult] = await connection.query(
      'INSERT IGNORE INTO transfer_log (operation_id, from_id, to_id, amount) VALUES (?, ?, ?, ?)',
      [operationId, fromId, toId, amount],
    );
    if (insertResult.affectedRows === 0) {
      await connection.commit();
      return; // duplicate delivery: the first committed result stands
    }
    await connection.query('UPDATE accounts SET balance = balance - ? WHERE id = ?', [amount, fromId]);
    await connection.query('UPDATE accounts SET balance = balance + ? WHERE id = ?', [amount, toId]);
    await connection.commit();
  } catch (error) {
    await connection.rollback();
    throw error;
  }
}

module.exports = { withMysqlDeadlockRetry, transfer };
