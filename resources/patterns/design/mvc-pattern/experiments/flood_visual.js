// Paced live demo of the notification-flood experiment, meant for terminal
// watching and for the recording published on the MVC pattern page. One update
// stream feeds a naive view and a batched view at the same time, using the exact
// implementations from notification_flood.js.
//
// Timing disclosure: updates inside a burst fire back to back in one synchronous
// turn of the event loop — that is what makes the batching real. The busy-wait
// spacing inside a burst only stretches those microseconds so a human can read
// the counters; control never returns to the event loop inside a burst. Bursts
// are separated by real event-loop yields, so the batched view flushes once per
// burst, exactly like in production.
const { FloodModel, NaiveView, BatchedView } = require("./notification_flood.js");

const STRINGS = {
  en: {
    title: (updates, bursts) =>
      `${updates} updates in ${bursts} synchronous bursts — one stream, two view policies`,
    notifications: "notifications",
    naive: "naive renders",
    batched: "batched renders",
    done: (n, rn, rb, bursts) =>
      `done: ${n} notifications -> naive ${rn} renders, batched ${rb} (one per burst)`,
    scaleIntro: "the same experiment as one burst of 1,000 updates:",
    naiveRow: "  naive     1,000 notifications -> 1,000 renders",
    batchedRow: "  batched   1,000 notifications ->     1 render",
  },
  es: {
    title: (updates, bursts) =>
      `${updates} actualizaciones en ${bursts} ráfagas síncronas — un stream, dos políticas de vista`,
    notifications: "notificaciones",
    naive: "renders naive",
    batched: "renders batched",
    done: (n, rn, rb, bursts) =>
      `fin: ${n} notificaciones -> naive ${rn} renders, batched ${rb} (uno por ráfaga)`,
    scaleIntro: "el mismo experimento como una ráfaga de 1.000 actualizaciones:",
    naiveRow: "  naive     1.000 notificaciones -> 1.000 renders",
    batchedRow: "  batched   1.000 notificaciones ->     1 render",
  },
};

function readArg(name, fallback) {
  const prefix = `--${name}=`;
  const inline = process.argv.find((arg) => arg.startsWith(prefix));
  if (inline) {
    return inline.slice(prefix.length);
  }
  const index = process.argv.indexOf(`--${name}`);
  if (index !== -1 && process.argv[index + 1]) {
    return process.argv[index + 1];
  }
  return fallback;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function busyWait(ms) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    // presentational pause inside a synchronous burst; see the header comment
  }
}

async function main() {
  const updates = Number.parseInt(readArg("updates", "24"), 10);
  const bursts = Number.parseInt(readArg("bursts", "4"), 10);
  const innerPace = Number.parseInt(readArg("inner-pace", "90"), 10);
  const burstPause = Number.parseInt(readArg("burst-pause", "1100"), 10);
  const lang = readArg("lang", "en");
  if (!Number.isInteger(updates) || updates < 1) {
    throw new Error("--updates must be a positive integer");
  }
  if (!Number.isInteger(bursts) || bursts < 1 || bursts > updates) {
    throw new Error("--bursts must be a positive integer no larger than --updates");
  }
  if (!Object.prototype.hasOwnProperty.call(STRINGS, lang)) {
    throw new Error("--lang must be en or es");
  }
  const label = STRINGS[lang];

  const model = new FloodModel();
  const naive = new NaiveView();
  const batched = new BatchedView();
  model.subscribe(() => naive.update());
  model.subscribe(() => batched.update());

  const draw = (fired) => {
    process.stdout.write(
      `\r\x1b[K  ${label.notifications}: ${fired}/${updates}   ${label.naive}: ${naive.renderCount}   ${label.batched}: ${batched.renderCount}`
    );
  };

  console.log(label.title(updates, bursts));
  console.log("");

  const base = Math.floor(updates / bursts);
  const extra = updates % bursts;
  let fired = 0;
  for (let burst = 0; burst < bursts; burst += 1) {
    const count = base + (burst < extra ? 1 : 0);
    for (let inner = 0; inner < count; inner += 1) {
      model.setValue(fired);
      fired += 1;
      draw(fired);
      if (innerPace > 0) {
        busyWait(innerPace);
      }
    }
    // the burst ends here: control returns to the event loop and the batched
    // view flushes exactly one render for the whole burst
    await sleep(0);
    draw(fired);
    if (burstPause > 0 && burst < bursts - 1) {
      await sleep(burstPause);
    }
  }

  process.stdout.write("\n\n");
  console.log(`  ${label.done(updates, naive.renderCount, batched.renderCount, bursts)}`);
  console.log("");
  console.log(label.scaleIntro);
  console.log(label.naiveRow);
  console.log(label.batchedRow);
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
