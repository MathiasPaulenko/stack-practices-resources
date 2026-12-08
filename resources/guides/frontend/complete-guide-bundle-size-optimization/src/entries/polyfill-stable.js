import 'core-js/stable/index.js';
import { mount } from '../lib/shell.js';

const values = [1, 2, 3].map((value) => value * 2).at(-1);
mount(String(values ?? 0));
