import { format } from 'date-fns';
import { groupBy, orderBy, sumBy } from 'lodash-es';
import { orders } from './data.js';

export function summarizeSwapped() {
  const grouped = groupBy(orders, 'region');
  const rows = orderBy(
    Object.entries(grouped).map(([region, items]) => ({
      region,
      total: sumBy(items, 'total'),
      count: items.length,
    })),
    'total',
    'desc',
  );
  return {
    generatedAt: format(new Date(orders[0].createdAt), 'MMMM do yyyy, h:mm:ss a'),
    rows,
  };
}
