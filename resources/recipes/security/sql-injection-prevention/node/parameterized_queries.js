const ALLOWED_SORT_COLUMNS = {
  name: 'name',
  email: 'email',
  created_at: 'created_at',
};

async function findActiveUsers(client, email) {
  const result = await client.query(
    'SELECT id, name, email FROM users WHERE email = $1 AND active = $2',
    [email, true],
  );
  return result.rows;
}

async function getUsersSorted(client, sortBy = 'created_at', sortDir = 'desc', limit = 20, offset = 0) {
  const column = ALLOWED_SORT_COLUMNS[sortBy];
  if (!column) {
    throw new Error(`Invalid sort column: ${sortBy}`);
  }

  const normalizedDir = sortDir.toUpperCase();
  if (!['ASC', 'DESC'].includes(normalizedDir)) {
    throw new Error(`Invalid sort direction: ${sortDir}`);
  }
  const direction = normalizedDir;
  const result = await client.query(
    `SELECT id, name, email, created_at FROM users
     WHERE active = true
     ORDER BY ${column} ${direction}
     LIMIT $1 OFFSET $2`,
    [limit, offset],
  );
  return result.rows;
}

function escapeLikeTerm(term) {
  return term
    .replace(/\\/g, '\\\\')
    .replace(/%/g, '\\%')
    .replace(/_/g, '\\_');
}

async function searchUsersByName(client, searchTerm) {
  const escapedTerm = escapeLikeTerm(searchTerm);
  const result = await client.query(
    `SELECT id, name, email FROM users
     WHERE name LIKE $1 ESCAPE '\\'
     ORDER BY name
     LIMIT $2`,
    [`%${escapedTerm}%`, 20],
  );
  return result.rows;
}

module.exports = {
  findActiveUsers,
  getUsersSorted,
  escapeLikeTerm,
  searchUsersByName,
};
