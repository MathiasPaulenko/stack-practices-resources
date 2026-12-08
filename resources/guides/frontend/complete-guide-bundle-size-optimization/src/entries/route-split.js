import { mount, currentRoute } from '../lib/shell.js';

mount('<p>Dashboard shell</p>');

if (currentRoute() === 'reports') {
  const [heavy, chart, table, editor, settings] = await Promise.all([
    import('../lib/heavy-format.js'),
    import('../lib/feature-chart.js'),
    import('../lib/feature-table.js'),
    import('../lib/feature-editor.js'),
    import('../lib/feature-settings.js'),
  ]);
  const summary = heavy.summarizeHeavy();
  mount([summary.generatedAt, chart.renderChart(), table.renderTable(), editor.renderEditor(), settings.renderSettings()].join(''));
}
