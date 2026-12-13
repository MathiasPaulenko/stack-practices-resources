class TypeScriptSnapshot {
  private secret: string;

  constructor() {
    this.secret = "draft";
  }
}

const snapshot = new TypeScriptSnapshot();
const runtimeView = snapshot as unknown as Record<string, string>;

console.log("runtime property lookup:", runtimeView.secret);
console.log("bracket lookup:", runtimeView["secret"]);
