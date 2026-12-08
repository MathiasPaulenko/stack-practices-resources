import { renderSlice16 } from './slice-16.js';
import { renderSlice17 } from './slice-17.js';
import { renderSlice18 } from './slice-18.js';
import { renderSlice19 } from './slice-19.js';
import { renderSlice20 } from './slice-20.js';

export function renderGroup4() {
  return `<ul>${renderSlice16() + renderSlice17() + renderSlice18() + renderSlice19() + renderSlice20()}</ul>`;
}
