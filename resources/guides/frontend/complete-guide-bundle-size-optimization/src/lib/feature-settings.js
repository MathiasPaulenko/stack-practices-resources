export function renderSettings() {
  const rows = Array.from({ length: 24 }, (_, index) => `${title} row ${index + 1}`);
  return `<section data-feature="$settings"><h2>Settings</h2><ul>${rows.map((row) => `<li>${row}</li>`).join('')}</ul></section>`;
}
