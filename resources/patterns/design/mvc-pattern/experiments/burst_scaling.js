const { FloodModel, NaiveView, BatchedView } = require("./notification_flood.js");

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

async function runBurst(mode, updates, bursts) {
  const model = new FloodModel();
  const view = mode === "naive" ? new NaiveView() : new BatchedView();
  model.subscribe(() => view.update());

  const base = Math.floor(updates / bursts);
  const extra = updates % bursts;
  let index = 0;
  for (let burst = 0; burst < bursts; burst += 1) {
    const count = base + (burst < extra ? 1 : 0);
    for (let inner = 0; inner < count; inner += 1) {
      model.setValue(index);
      index += 1;
    }
    // Yield to the event loop so queued microtasks flush between bursts.
    await new Promise((resolve) => setTimeout(resolve, 0));
  }

  return {
    mode,
    bursts,
    updates,
    notifications: model.notifications,
    renderCount: view.renderCount,
  };
}

async function main() {
  const updates = Number.parseInt(readArg("updates", "1000"), 10);
  const requestedBursts = readArg("bursts", "");
  const requestedMode = readArg("mode", "");
  if (!Number.isInteger(updates) || updates < 1) {
    throw new Error("--updates must be a positive integer");
  }

  let burstList;
  if (requestedBursts) {
    const single = Number.parseInt(requestedBursts, 10);
    if (!Number.isInteger(single) || single < 1 || single > updates) {
      throw new Error("--bursts must be a positive integer no larger than --updates");
    }
    burstList = [single];
  } else {
    burstList = [1, 10, 100, 1000].filter((bursts) => bursts <= updates);
  }
  if (requestedMode && !["naive", "batched"].includes(requestedMode)) {
    throw new Error("--mode must be naive or batched");
  }

  const modes = requestedMode ? [requestedMode] : ["naive", "batched"];
  const rows = [];
  for (const bursts of burstList) {
    for (const mode of modes) {
      rows.push(await runBurst(mode, updates, bursts));
    }
  }

  console.log("mode,bursts,updates,notifications,render_count");
  rows.forEach((row) => {
    console.log(`${row.mode},${row.bursts},${row.updates},${row.notifications},${row.renderCount}`);
  });
}

module.exports = { runBurst };

if (require.main === module) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
