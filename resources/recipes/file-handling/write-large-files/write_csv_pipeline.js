// Backpressure-aware CSV export: generator -> Transform -> WriteStream,
// then atomic rename. Run: node write_csv_pipeline.js
const fs = require('fs');
const { pipeline } = require('stream');
const { Transform } = require('stream');
const { promisify } = require('util');

async function writeLargeCsv(destPath, rowGenerator, headers) {
  const tmpPath = destPath + '.tmp';
  const writeStream = fs.createWriteStream(tmpPath, { highWaterMark: 64 * 1024 });

  const csvTransform = new Transform({
    objectMode: true,
    transform(row, encoding, callback) {
      callback(null, row.join(',') + '\n');
    },
  });

  writeStream.write(headers.join(',') + '\n');
  await promisify(pipeline)(rowGenerator, csvTransform, writeStream);
  await fs.promises.rename(tmpPath, destPath);
}

async function* generateRows(n) {
  for (let i = 0; i < n; i++) yield [i, `user${i}`];
}

writeLargeCsv('/tmp/users-js.csv', generateRows(100000), ['id', 'name'])
  .then(() => console.log('done'))
  .catch(console.error);
