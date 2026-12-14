// src/PriceTag.tsx
type PriceTagProps = {
  name: string;
  price: number;
  sale?: boolean;
};

export function PriceTag({ name, price, sale = false }: PriceTagProps) {
  const formattedPrice = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
  }).format(price);

  return (
    <button
      type="button"
      className={sale ? 'price-tag price-tag--sale' : 'price-tag'}
    >
      <span className="price-tag__name">{name}</span>
      <strong className="price-tag__price">{formattedPrice}</strong>
      {sale ? <span className="price-tag__badge">Sale</span> : null}
    </button>
  );
}
