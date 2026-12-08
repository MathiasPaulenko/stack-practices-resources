import { format as formatAgain } from 'date-fns-v3';
import { format } from 'date-fns-v3';
import { mount } from '../lib/shell.js';
import { orders } from '../lib/data.js';

const date = new Date(orders[0].createdAt);
mount(`${format(date, 'yyyy-MM-dd')} / ${formatAgain(date, 'yyyy-MM-dd')}`);
