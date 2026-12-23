import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import LazyComponents from '../LazyComponents.jsx';

function App() {
  const [open, setOpen] = useState(false);

  return (
    <main>
      <h1>Component lazy loading fixture</h1>
      <button id="load-component" type="button" onClick={() => setOpen(true)}>
        Load analytics panel
      </button>
      {open && <LazyComponents />}
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
