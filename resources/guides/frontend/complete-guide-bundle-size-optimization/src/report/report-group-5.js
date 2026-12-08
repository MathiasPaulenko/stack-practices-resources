import { renderSlice21 } from './slice-21.js';
import { renderSlice22 } from './slice-22.js';
import { renderSlice23 } from './slice-23.js';
import { renderSlice24 } from './slice-24.js';
import { renderSlice25 } from './slice-25.js';

export function renderGroup5() {
  return `<ul>${renderSlice21() + renderSlice22() + renderSlice23() + renderSlice24() + renderSlice25()}</ul>`;
}
