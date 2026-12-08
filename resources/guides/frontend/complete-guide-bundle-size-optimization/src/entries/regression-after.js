import { format } from 'date-fns/format';
import { formatDistance } from 'date-fns/formatDistance';
import { mount } from '../lib/shell.js';
import { orders } from '../lib/data.js';

const date = new Date(orders[0].createdAt);
mount(`${format(date, 'yyyy-MM-dd')} ${formatDistance(date, new Date(Date.UTC(2026, 1, 1)))}`);
