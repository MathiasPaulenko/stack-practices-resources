import { mount, currentRoute } from '../lib/shell.js';

mount('<p>Dashboard shell</p>');

if (currentRoute() === 'reports') {
  const [group1, group2, group3, group4, group5, group6, group7, group8] = await Promise.all([
    import('../report/report-group-1.js'),
    import('../report/report-group-2.js'),
    import('../report/report-group-3.js'),
    import('../report/report-group-4.js'),
    import('../report/report-group-5.js'),
    import('../report/report-group-6.js'),
    import('../report/report-group-7.js'),
    import('../report/report-group-8.js'),
  ]);
  mount([group1.renderGroup1(), group2.renderGroup2(), group3.renderGroup3(), group4.renderGroup4(), group5.renderGroup5(), group6.renderGroup6(), group7.renderGroup7(), group8.renderGroup8()].join(''));
}
