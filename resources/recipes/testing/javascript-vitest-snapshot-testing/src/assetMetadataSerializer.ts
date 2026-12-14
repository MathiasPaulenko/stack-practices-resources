// src/assetMetadataSerializer.ts
import type { AssetMetadata } from './assetMetadata';
import { normalizeAssetPath } from './assetMetadata';

function isAssetMetadata(value: unknown): value is AssetMetadata {
  return (
    typeof value === 'object' &&
    value !== null &&
    (value as AssetMetadata).kind === 'asset-metadata'
  );
}

export const assetMetadataSerializer = {
  test: isAssetMetadata,
  serialize(value: unknown): string {
    const metadata = value as AssetMetadata;
    return `AssetMetadata(path=${normalizeAssetPath(metadata.path)}, bytes=${metadata.bytes})`;
  },
};
