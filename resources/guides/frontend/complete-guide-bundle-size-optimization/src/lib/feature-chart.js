export function renderChart() {
  const rows = Array.from({ length: 24 }, (_, index) => `${title} row ${index + 1}`);
  return `<section data-feature="$chart"><h2>Chart</h2><ul>${rows.map((row) => `<li>${row}</li>`).join('')}</ul></section>`;
}
