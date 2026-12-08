export function renderTable() {
  const rows = Array.from({ length: 24 }, (_, index) => `${title} row ${index + 1}`);
  return `<section data-feature="$table"><h2>Table</h2><ul>${rows.map((row) => `<li>${row}</li>`).join('')}</ul></section>`;
}
