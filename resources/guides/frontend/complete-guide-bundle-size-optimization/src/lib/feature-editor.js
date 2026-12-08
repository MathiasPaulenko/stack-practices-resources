export function renderEditor() {
  const rows = Array.from({ length: 24 }, (_, index) => `${title} row ${index + 1}`);
  return `<section data-feature="$editor"><h2>Editor</h2><ul>${rows.map((row) => `<li>${row}</li>`).join('')}</ul></section>`;
}
