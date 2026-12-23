import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createRoot } from 'react-dom/client';
import UseInfiniteList from '../use-infinite-list.jsx';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: false,
      staleTime: Number.POSITIVE_INFINITY,
    },
  },
});

createRoot(document.getElementById('root')).render(
  <QueryClientProvider client={queryClient}>
    <main>
      <h1>Data lazy loading fixture</h1>
      <UseInfiniteList />
    </main>
  </QueryClientProvider>
);
