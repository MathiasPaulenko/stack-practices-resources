import { renderSlice01 } from './slice-01.js';
import { renderSlice02 } from './slice-02.js';
import { renderSlice03 } from './slice-03.js';
import { renderSlice04 } from './slice-04.js';
import { renderSlice05 } from './slice-05.js';

export function renderGroup1() {
  return `<ul>${renderSlice01() + renderSlice02() + renderSlice03() + renderSlice04() + renderSlice05()}</ul>`;
}
