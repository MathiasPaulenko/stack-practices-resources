// Standalone workflow version registry: runnable without any engine.
// `npm start` migrates a v1.0.0 order state to v1.1.0.

interface WorkflowVersion {
  version: string;
  definition: unknown;
  migrationFn?: (oldState: Record<string, unknown>) => Record<string, unknown>;
}

class WorkflowRegistry {
  private versions: Map<string, WorkflowVersion> = new Map();

  register(version: WorkflowVersion): void {
    this.versions.set(version.version, version);
  }

  getLatest(): WorkflowVersion {
    return Array.from(this.versions.values())
      .sort((a, b) => b.version.localeCompare(a.version))[0];
  }

  getVersion(version: string): WorkflowVersion | undefined {
    return this.versions.get(version);
  }

  migrate(state: Record<string, unknown>, fromVersion: string, toVersion: string) {
    let currentState = state;
    const versions = Array.from(this.versions.keys()).sort();
    const fromIdx = versions.indexOf(fromVersion);
    const toIdx = versions.indexOf(toVersion);

    for (let i = fromIdx; i < toIdx; i++) {
      const v = this.versions.get(versions[i + 1]);
      if (v?.migrationFn) currentState = v.migrationFn(currentState);
    }
    return currentState;
  }
}

const registry = new WorkflowRegistry();
registry.register({ version: '1.0.0', definition: {} });
registry.register({
  version: '1.1.0',
  definition: {},
  migrationFn: (oldState) => ({
    ...oldState,
    shippingAddress: oldState.address ?? null,
  }),
});

const oldState = { orderId: 'o-1', state: 'paid', address: 'Calle Mayor 1' };
console.log('v1.0.0 state:', oldState);
console.log('v1.1.0 state:', registry.migrate(oldState, '1.0.0', '1.1.0'));
