import { Component, lazy, Suspense } from 'react';

// lazy() must stay outside render so React does not recreate the import on every render.
const HeavyPanel = lazy(() => import('./HeavyPanel.jsx'));

class ChunkErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return (
        <div role="alert">
          <p>This section could not be loaded.</p>
          <button type="button" onClick={() => window.location.reload()}>
            Reload page
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}

function PanelSkeleton() {
  return <div aria-hidden="true" style={{ minHeight: 180, background: '#e2e8f0' }} />;
}

export default function LazyComponents() {
  return (
    <ChunkErrorBoundary>
      <Suspense fallback={<PanelSkeleton />}>
        <HeavyPanel />
      </Suspense>
    </ChunkErrorBoundary>
  );
}
