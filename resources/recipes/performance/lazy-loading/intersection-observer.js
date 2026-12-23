export function initLazyImages({
  selector = 'img[data-src]',
  rootMargin = '200px 0px',
  fallbackSrc,
  onRequest,
} = {}) {
  const images = Array.from(document.querySelectorAll(selector));

  const loadImage = (image) => {
    const source = image.dataset.src;
    if (!source) return;

    if (fallbackSrc) {
      image.addEventListener('error', () => {
        if (image.dataset.fallbackApplied) return;
        image.dataset.fallbackApplied = 'true';
        image.src = fallbackSrc;
        image.alt = 'Image failed to load';
      });
    }

    image.src = source;
    image.removeAttribute('data-src');
    onRequest?.(image);
  };

  if (!('IntersectionObserver' in window)) {
    images.forEach(loadImage);
    return () => {};
  }

  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      loadImage(entry.target);
      observer.unobserve(entry.target);
    }
  }, { rootMargin, threshold: 0.01 });

  images.forEach((image) => observer.observe(image));
  return () => observer.disconnect();
}
