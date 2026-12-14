import { useEffect, useState } from 'react';

type OrderStatusData = {
  state: 'packed' | 'shipped';
  eta: string;
};

type OrderStatusProps = {
  loadStatus: () => Promise<OrderStatusData>;
};

export function OrderStatus({ loadStatus }: OrderStatusProps) {
  const [status, setStatus] = useState<OrderStatusData | null>(null);

  useEffect(() => {
    let active = true;

    loadStatus().then((result) => {
      if (active) {
        setStatus(result);
      }
    });

    return () => {
      active = false;
    };
  }, [loadStatus]);

  if (!status) {
    return <p>Loading order status</p>;
  }

  return (
    <section aria-label="Order status">
      <h3>Order status</h3>
      <p>{status.state}</p>
      <time dateTime={status.eta}>{status.eta}</time>
    </section>
  );
}
