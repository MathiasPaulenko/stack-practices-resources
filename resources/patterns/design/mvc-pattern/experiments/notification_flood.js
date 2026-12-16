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

class FloodModel {
  constructor() {
    this.listeners = [];
    this.notifications = 0;
  }

  subscribe(callback) {
    this.listeners.push(callback);
  }

  setValue(value) {
    this.value = value;
    this.notifications += 1;
    this.listeners.forEach((callback) => callback(value));
  }
}

class NaiveView {
  constructor() {
    this.renderCount = 0;
  }

  update() {
    this.renderCount += 1;
  }
}

class BatchedView {
  constructor() {
    this.renderCount = 0;
    this.scheduled = false;
  }

  update() {
    if (this.scheduled) {
      return;
    }
    this.scheduled = true;
    queueMicrotask(() => {
      this.scheduled = false;
      this.renderCount += 1;
    });
  }
}

async function run(mode, updates) {
  const model = new FloodModel();
  const view = mode === "naive" ? new NaiveView() : new BatchedView();
  model.subscribe(() => view.update());

  for (let index = 0; index < updates; index += 1) {
    model.setValue(index);
  }

  await new Promise((resolve) => setTimeout(resolve, 0));
  return {
    mode,
    updates,
    notifications: model.notifications,
    renderCount: view.renderCount,
  };
}

async function main() {
  const updates = Number.parseInt(readArg("updates", "1000"), 10);
  const requestedMode = readArg("mode", "");
  if (!Number.isInteger(updates) || updates < 1) {
    throw new Error("--updates must be a positive integer");
  }
  if (requestedMode && !["naive", "batched"].includes(requestedMode)) {
    throw new Error("--mode must be naive or batched");
  }

  const modes = requestedMode ? [requestedMode] : ["naive", "batched"];
  const rows = [];
  for (const mode of modes) {
    rows.push(await run(mode, updates));
  }

  console.log("mode,updates,notifications,render_count");
  rows.forEach((row) => {
    console.log(`${row.mode},${row.updates},${row.notifications},${row.renderCount}`);
  });
}

module.exports = { FloodModel, NaiveView, BatchedView, run };

if (require.main === module) {
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
