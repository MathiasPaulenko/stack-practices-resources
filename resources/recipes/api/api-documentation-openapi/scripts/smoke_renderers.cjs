const fs = require('fs');
const http = require('http');
const path = require('path');
const puppeteer = require('puppeteer');

const root = path.resolve(__dirname, '..');
const resultsDir = path.join(root, 'results');
const types = {
  '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css',
  '.yaml': 'application/yaml', '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml'
};

function serve() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const url = new URL(req.url, 'http://localhost');
      const file = path.normalize(path.join(root, decodeURIComponent(url.pathname)));
      if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
        res.writeHead(404); res.end('not found'); return;
      }
      res.writeHead(200, {'content-type': types[path.extname(file)] || 'application/octet-stream'});
      fs.createReadStream(file).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

async function main() {
  fs.mkdirSync(resultsDir, {recursive: true});
  const server = await serve();
  const port = server.address().port;
  const browser = await puppeteer.launch({headless: true, executablePath: process.env.PUPPETEER_EXECUTABLE_PATH || undefined});
  const rows = [];
  for (const renderer of ['swagger-ui', 'redoc', 'scalar']) {
    for (const spec of ['openapi-3.0.yaml', 'openapi-3.1.yaml', 'openapi-3.2.yaml']) {
      const page = await browser.newPage();
      await page.setViewport({width: 1440, height: 1000});
      const errors = [];
      page.on('pageerror', err => errors.push(String(err.message || err)));
      page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
      const url = `http://127.0.0.1:${port}/renderers/${renderer}.html?spec=/fixtures/${spec}`;
      try {
        await page.goto(url, {waitUntil: 'networkidle2', timeout: 45000});
        await new Promise(resolve => setTimeout(resolve, 3500));
        if (renderer === 'redoc' && spec.includes('3.2')) {
          await page.mouse.click(858, 663);
          await new Promise(resolve => setTimeout(resolve, 1200));
        }
        const text = await page.evaluate(() => {
          const deepText = (root) => {
            let text = root.innerText || root.textContent || '';
            for (const el of root.querySelectorAll('*')) {
              if (el.shadowRoot) text += '\\n' + deepText(el.shadowRoot);
            }
            return text;
          };
          return deepText(document.body);
        });
        const baseVisible = text.includes('List books') || text.includes('listBooks') || text.includes('/books');
        const queryVisible = text.includes('Query books') || text.includes('queryBooks') || text.includes('/search');
        const streamVisible = text.includes('Stream inventory') || text.includes('streamInventoryEvents') || text.includes('/inventory-events');
        const status = !baseVisible ? 'fail' : (spec.includes('3.2') && (!queryVisible || !streamVisible) ? 'partial' : 'pass');
        rows.push({tool: renderer, spec, status, baseVisible, queryVisible, streamVisible, errors: errors.slice(0, 5)});
        await page.screenshot({path: path.join(resultsDir, `${renderer}-${spec.replace('.yaml','')}.png`), fullPage: false});
      } catch (error) {
        rows.push({tool: renderer, spec, status: 'fail', baseVisible: false, queryVisible: false, streamVisible: false, errors: [String(error.message || error)]});
      }
      await page.close();
    }
  }
  await browser.close();
  server.close();
  fs.writeFileSync(path.join(resultsDir, 'renderer-smoke.json'), JSON.stringify({generatedAt: new Date().toISOString(), rows}, null, 2));
  for (const row of rows) console.log(`${row.tool} ${row.spec}: ${row.status} base=${row.baseVisible} query=${row.queryVisible} stream=${row.streamVisible}`);
}

main().catch(error => { console.error(error); process.exit(1); });
