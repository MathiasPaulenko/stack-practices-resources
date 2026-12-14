export type AssetMetadata = {
  kind: 'asset-metadata';
  path: string;
  bytes: number;
};

export function createAssetMetadata(
  path: string,
  bytes: number,
): AssetMetadata {
  return {
    kind: 'asset-metadata',
    path,
    bytes,
  };
}

export function normalizeAssetPath(path: string): string {
  return path.replace(/\\/g, '/').replace(/^.*\/fixtures\//, '<project>/fixtures/');
}
