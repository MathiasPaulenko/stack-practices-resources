import { renderSlice11 } from './slice-11.js';
import { renderSlice12 } from './slice-12.js';
import { renderSlice13 } from './slice-13.js';
import { renderSlice14 } from './slice-14.js';
import { renderSlice15 } from './slice-15.js';

export function renderGroup3() {
  return `<ul>${renderSlice11() + renderSlice12() + renderSlice13() + renderSlice14() + renderSlice15()}</ul>`;
}
