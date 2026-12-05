TypeScript: Version 5.9.3

| Case | classic Visitor errors | discriminated union errors |
|---|---:|---:|
| baseline | 0 | 0 |
| add-node-unpatched | 12 | 3 |
| add-node-patched | 0 | 0 |

The unpatched case adds a Sub node without updating the three existing operations.
Both styles fail at compile time; the useful difference is where the errors land.
