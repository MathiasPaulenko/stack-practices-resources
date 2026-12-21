const express = require('express');

const app = express();

app.get('/', (req, res) => {
  res.type('text/plain').send('ok\n');
});

app.listen(3000, () => {
  console.log('listening on :3000');
});
