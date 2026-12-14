// src/assetMetadata.test.ts
import { join } from 'node:path';
import { expect, test } from 'vitest';

import { createAssetMetadata } from './assetMetadata';
import { assetMetadataSerializer } from './assetMetadataSerializer';

expect.addSnapshotSerializer(assetMetadataSerializer);

test('normalizes machine-specific asset paths before approval', () => {
  const metadata = createAssetMetadata(
    join(process.cwd(), 'fixtures', 'thumbnail.png'),
    1842,
  );

  expect(metadata).toMatchInlineSnapshot(`AssetMetadata(path=<project>/fixtures/thumbnail.png, bytes=1842)`);
});
