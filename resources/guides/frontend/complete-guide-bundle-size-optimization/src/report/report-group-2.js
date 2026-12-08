import { renderSlice06 } from './slice-06.js';
import { renderSlice07 } from './slice-07.js';
import { renderSlice08 } from './slice-08.js';
import { renderSlice09 } from './slice-09.js';
import { renderSlice10 } from './slice-10.js';

export function renderGroup2() {
  return `<ul>${renderSlice06() + renderSlice07() + renderSlice08() + renderSlice09() + renderSlice10()}</ul>`;
}
