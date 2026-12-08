import moment from 'moment';
import _ from 'lodash';
import { orders } from './data.js';

export function summarizeHeavy() {
  const grouped = _.groupBy(orders, 'region');
  const rows = _.orderBy(
    Object.entries(grouped).map(([region, items]) => ({
      region,
      total: _.sumBy(items, 'total'),
      count: items.length,
    })),
    'total',
    'desc',
  );
  return {
    generatedAt: moment(orders[0].createdAt).format('MMMM Do YYYY, h:mm:ss a'),
    rows,
  };
}
