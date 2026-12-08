import 'core-js/modules/es.array.at.js';
import { mount } from '../lib/shell.js';

const values = [1, 2, 3].map((value) => value * 2).at(-1);
mount(String(values ?? 0));
