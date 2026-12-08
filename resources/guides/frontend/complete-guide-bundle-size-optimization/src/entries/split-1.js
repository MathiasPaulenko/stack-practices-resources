import { mount, currentRoute } from '../lib/shell.js';

mount('<p>Dashboard shell</p>');

if (currentRoute() === 'reports') {
  const report = await import('../report/report-all.js');
  mount(report.renderReport());
}
