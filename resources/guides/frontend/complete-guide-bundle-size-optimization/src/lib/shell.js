export function mount(html) {
  const root = document.querySelector('#app') || document.body.appendChild(document.createElement('main'));
  root.id = 'app';
  root.innerHTML = html;
  return root;
}

export function currentRoute() {
  return window.location.pathname.replace(/^\//, '') || 'dashboard';
}
