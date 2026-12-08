import { mount } from '../lib/shell.js';
import { summarizeSwapped } from '../lib/swapped-format.js';
import { renderChart } from '../lib/feature-chart.js';
import { renderTable } from '../lib/feature-table.js';
import { renderEditor } from '../lib/feature-editor.js';
import { renderSettings } from '../lib/feature-settings.js';

const summary = summarizeSwapped();
mount([summary.generatedAt, renderChart(), renderTable(), renderEditor(), renderSettings()].join(''));
