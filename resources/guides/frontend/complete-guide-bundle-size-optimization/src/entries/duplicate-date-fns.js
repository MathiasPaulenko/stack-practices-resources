import { format as formatV2 } from 'date-fns-v2';
import { format as formatV3 } from 'date-fns-v3';
import { mount } from '../lib/shell.js';
import { orders } from '../lib/data.js';

const date = new Date(orders[0].createdAt);
mount(`${formatV2(date, 'yyyy-MM-dd')} / ${formatV3(date, 'yyyy-MM-dd')}`);
