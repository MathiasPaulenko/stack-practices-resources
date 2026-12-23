import { useEffect, useRef } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';

export default function UseInfiniteList() {
  const sentinelRef = useRef(null);
  const {
    data,
    error,
    fetchNextPage,
    hasNextPage,
    isFetching,
    isFetchingNextPage,
    isFetchNextPageError,
    status,
  } = useInfiniteQuery({
    queryKey: ['products'],
    queryFn: async ({ pageParam }) => {
      const cursor = pageParam ? `?after=${encodeURIComponent(pageParam)}` : '';
      const response = await fetch(`/api/products${cursor}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    },
    initialPageParam: null,
    getNextPageParam: (lastPage) => lastPage.nextCursor ?? undefined,
  });

  useEffect(() => {
    const sentinel = sentinelRef.current;
    if (!sentinel || !hasNextPage) return undefined;

    const observer = new IntersectionObserver(
      (entries) => {
        if (
          entries[0].isIntersecting &&
          !isFetching &&
          !isFetchingNextPage &&
          !isFetchNextPageError
        ) {
          fetchNextPage();
        }
      },
      { rootMargin: '300px 0px' }
    );

    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [fetchNextPage, hasNextPage, isFetching, isFetchingNextPage, isFetchNextPageError]);

  if (status === 'pending') return <p>Loading products…</p>;
  if (status === 'error' && !data) return <p role="alert">Error: {error.message}</p>;

  return (
    <>
      {data.pages.flatMap((page) =>
        page.products.map((product) => (
          <article key={product.id} style={{ minHeight: 72, borderBottom: '1px solid #ddd' }}>
            <h3>{product.name}</h3>
            <p>{product.price}</p>
          </article>
        ))
      )}
      <div ref={sentinelRef} aria-hidden="true" />
      {isFetchingNextPage && <p>Loading more…</p>}
      {isFetchNextPageError && (
        <p role="alert">
          Could not load more products.{' '}
          <button type="button" onClick={() => fetchNextPage()}>
            Try again
          </button>
        </p>
      )}
      {!hasNextPage && <p>No more products.</p>}
    </>
  );
}
