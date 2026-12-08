export const orders = Array.from({ length: 96 }, (_, index) => {
  const id = index + 1;
  return {
    id,
    customer: `Customer ${String(id).padStart(2, '0')}`,
    region: ['north', 'south', 'east', 'west'][index % 4],
    status: ['paid', 'pending', 'refunded'][index % 3],
    total: 42 + ((index * 37) % 420) + index / 10,
    createdAt: new Date(Date.UTC(2026, 0, (index % 27) + 1, 9 + (index % 8))).toISOString(),
  };
});

export const reportNotes = Array.from({ length: 40 }, (_, index) => (
  `Slice ${index + 1}: revenue, refunds, and activation for cohort ${String.fromCharCode(65 + (index % 26))}`
));
