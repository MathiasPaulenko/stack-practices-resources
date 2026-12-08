import { format } from 'date-fns/format';
import { mount } from '../lib/shell.js';
import { orders } from '../lib/data.js';

mount(format(new Date(orders[0].createdAt), 'yyyy-MM-dd'));
