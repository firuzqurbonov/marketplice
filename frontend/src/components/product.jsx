import { useState } from 'react';
import { ArrowLeft, Heart, Minus, Plus, ShoppingBag, Store, Truck } from 'lucide-react';
import { api } from '../lib/api';
import { date, discounted, mediaUrl, money, navigate } from '../lib/helpers';
import { useApiResource, useStore, useTask } from '../context';
import { Button, Empty, IconButton, Stars, Status } from './ui';

export function ProductArt({ product, kind, large = false }) {
  const name = `${kind || ''} ${product?.name || ''} ${product?.category?.name || ''}`.toLowerCase();
  const image = mediaUrl(product?.image || product?.category?.image);
  const [failed, setFailed] = useState(false);
  if (image && !failed) return <img className="product-photo" src={image} alt={product.name} onError={() => setFailed(true)} />;
  const headphones = /науш|headphone|аудио|airpod/.test(name);
  const laptop = /ноут|laptop|компьют|macbook/.test(name);
  const fashion = /одеж|кроссов|обув|футбол|shirt|сумк/.test(name);
  return <svg className={`product-art ${large ? 'large' : ''}`} viewBox="0 0 300 240" fill="none" aria-hidden="true">
    <ellipse cx="150" cy="207" rx="72" ry="10" fill="currentColor" opacity=".08" />
    {headphones ? <g transform="translate(57 25) rotate(-12 95 95)">
      <path d="M34 109V87C34 10 155 10 155 87v22" stroke="#373a41" strokeWidth="25" />
      <path d="M39 83C42 19 147 19 150 83" stroke="#686b72" strokeWidth="8" />
      <rect x="16" y="88" width="45" height="84" rx="22" fill="#2e3037" /><rect x="128" y="88" width="45" height="84" rx="22" fill="#2e3037" />
      <rect x="19" y="96" width="23" height="67" rx="11" fill="#555861" /><rect x="131" y="96" width="23" height="67" rx="11" fill="#555861" />
    </g> : laptop ? <g transform="translate(38 38) rotate(-8 110 90)">
      <rect x="18" y="12" width="190" height="125" rx="10" fill="#3a4149" /><rect x="25" y="20" width="176" height="109" rx="4" fill="#c7d8d2" />
      <path d="M25 104c55-70 109-62 176-8v33H25z" fill="#87aca0" /><circle cx="157" cy="48" r="16" fill="#eef2d9" />
      <path d="M18 137h190l25 22c3 4-1 9-6 9H1c-5 0-9-5-6-9z" fill="#9da5ab" /><path d="M84 138h58l7 11H77z" fill="#707b81" />
    </g> : fashion ? <g transform="translate(65 38) rotate(-8 85 85)">
      <path d="m48 20-35 17-20 44 31 16 16-25v116h98V72l16 25 31-16-20-44-35-17c-20 20-62 20-82 0" fill="#576c54" />
      <path d="M48 20c15 29 68 29 82 0" stroke="#354a36" strokeWidth="8" /><path d="M72 93h52" stroke="#a9bea1" strokeWidth="5" strokeLinecap="round" />
    </g> : <g transform="translate(91 14) rotate(13 60 105)">
      <rect x="-5" y="-2" width="124" height="212" rx="26" fill="#3f4548" /><rect width="114" height="204" rx="23" fill="#aebabc" />
      <rect x="5" y="5" width="104" height="194" rx="19" fill="#d6e4dc" />
      <path d="M5 117C20 27 100 55 109 90v90c-45 22-93-11-104-63" fill="#849d8f" />
      <path d="M5 181C20 86 82 96 109 134v45c0 12-6 20-19 20H24c-12 0-19-7-19-18" fill="#acc3a9" />
      <rect x="38" y="12" width="38" height="10" rx="5" fill="#343e3d" />
      <circle cx="32" cy="55" r="13" fill="#34413d" /><circle cx="32" cy="55" r="8" fill="#50655d" /><circle cx="64" cy="55" r="13" fill="#34413d" /><circle cx="64" cy="55" r="8" fill="#50655d" />
      <circle cx="32" cy="87" r="13" fill="#34413d" /><circle cx="32" cy="87" r="8" fill="#50655d" /><circle cx="64" cy="87" r="4" fill="#edf1dd" />
    </g>}
  </svg>;
}

export function ProductCard({ product }) {
  const { data, requireAuth } = useStore();
  const { run, busy } = useTask();
  const favorite = data.favorites.find(row => row.product.id === product.id);
  const cartItem = data.cart.items?.find(row => row.product.id === product.id);
  const reviews = product.reviews || [];
  const rating = reviews.length ? reviews.reduce((sum, r) => sum + r.rating, 0) / reviews.length : 0;
  const add = () => {
    if (!requireAuth()) return;
    run(() => cartItem
      ? api(`/customers/cart/items/${cartItem.id}/`, { method: 'PATCH', data: { quantity: cartItem.quantity + 1 } })
      : api('/customers/cart/items/', { method: 'POST', data: { product_id: product.id, quantity: 1 } }), 'Товар добавлен в корзину');
  };
  const toggleFavorite = () => {
    if (!requireAuth()) return;
    run(() => favorite
      ? api(`/customers/favorites/${favorite.id}/`, { method: 'DELETE' })
      : api('/customers/favorites/', { method: 'POST', data: { product_id: product.id } }), favorite ? 'Убрано из избранного' : 'Добавлено в избранное');
  };
  const palette = ['sage', 'lavender', 'peach', 'sky'][product.id % 4];
  return <article className="product-card">
    <div className={`product-visual ${palette}`}>
      <button className="product-open" onClick={() => navigate(`/product/${product.id}`)} aria-label={`Открыть ${product.name}`}><ProductArt product={product} /></button>
      {product.discount > 0 && <span className="discount-tag">−{product.discount}%</span>}
      <IconButton icon={Heart} label={favorite ? 'Убрать из избранного' : 'В избранное'} className={`favorite-button ${favorite ? 'selected' : ''}`} disabled={busy} onClick={toggleFavorite} />
      {!product.stock && <span className="out-of-stock">Нет в наличии</span>}
    </div>
    <div className="product-body"><span className="product-category">{product.category?.name}</span>
      <button className="product-title" onClick={() => navigate(`/product/${product.id}`)}>{product.name}</button>
      <div className="product-shop"><Store size={12} />{product.shop?.name}</div>
      <div className="product-rating">{reviews.length ? <><StarLabel value={rating} /><span>{reviews.length} {reviews.length === 1 ? 'отзыв' : 'отзывов'}</span></> : <span>Пока без отзывов</span>}</div>
      <div className="product-bottom"><div className="price"><strong>{money(discounted(product))}</strong>{product.discount > 0 && <del>{money(product.price)}</del>}</div>
        <button className={`add-to-cart ${cartItem ? 'added' : ''}`} onClick={add} disabled={busy || product.stock < (cartItem?.quantity || 0) + 1} aria-label={`Добавить ${product.name} в корзину`}>
          {cartItem ? <span>{cartItem.quantity}</span> : <ShoppingBag size={18} />}
        </button>
      </div>
    </div>
  </article>;
}
function StarLabel({ value }) { return <span className="star-label">★ {value.toFixed(1)}</span>; }

export function ProductDetail({ id, onReview }) {
  const { data, requireAuth, identity } = useStore();
  const { run, busy } = useTask();
  const [quantity, setQuantity] = useState(1);
  const { value: product, loading, error, retry } = useApiResource(
    /^\d+$/.test(id) ? `/api/products/${id}/` : null,
  );
  if (loading) return <Empty title="Загружаем товар…" />;
  if (error && error.status !== 404) return <Empty title="Не удалось загрузить товар" text={error.message} action={<Button onClick={retry}>Повторить</Button>} />;
  if (!product) return <Empty title="Товар недоступен" text="Вернитесь в каталог и выберите другую находку." action={<Button onClick={() => navigate('/catalog')}>В каталог</Button>} />;
  const existing = data.cart.items?.find(item => item.product.id === product.id);
  const purchased = data.orders.some(order => order.items?.some(item => item.product.id === product.id));
  const ownReview = product.reviews?.find(review => review.user === identity?.username);
  return <div className="product-detail"><button className="back-link" onClick={() => navigate('/catalog')}><ArrowLeft size={16} />Назад в каталог</button>
    <div className="detail-grid"><div className="detail-art sage"><ProductArt product={product} large />{product.discount > 0 && <span className="discount-tag">−{product.discount}%</span>}</div>
      <div className="detail-info"><span className="eyebrow">{product.category?.name}</span><h1>{product.name}</h1><p className="detail-store"><Store size={16} />{product.shop?.name}</p>
        {product.brand && <span className="soft-tag">{product.brand.name}</span>}
        <p className="detail-description">{product.description}</p><div className="detail-price">{money(discounted(product))}{product.discount > 0 && <del>{money(product.price)}</del>}</div>
        <span className={`stock-note ${!product.stock ? 'muted' : ''}`}>{product.stock ? `В наличии: ${product.stock} шт.` : 'Нет в наличии'}</span>
        <div className="detail-buy"><div className="quantity"><button aria-label="Уменьшить количество" onClick={() => setQuantity(n => Math.max(1, n - 1))}><Minus size={16} /></button><span>{quantity}</span><button aria-label="Увеличить количество" onClick={() => setQuantity(n => Math.min(product.stock, n + 1))}><Plus size={16} /></button></div>
          <Button icon={ShoppingBag} busy={busy} disabled={!product.stock || quantity + (existing?.quantity || 0) > product.stock} onClick={() => { if (requireAuth()) run(() => existing ? api(`/customers/cart/items/${existing.id}/`, { method: 'PATCH', data: { quantity: quantity + existing.quantity } }) : api('/customers/cart/items/', { method: 'POST', data: { product_id: product.id, quantity } }), 'Товар добавлен в корзину'); }}>В корзину</Button>
        </div><div className="delivery-note"><Truck size={20} /><div><strong>Доставка с заботой</strong><p>Отслеживайте заказ в личном кабинете</p></div></div>
      </div></div>
    <section className="panel reviews-panel"><div className="section-title"><h2>Отзывы покупателей <span>{product.reviews?.length || 0}</span></h2>{purchased && <Button variant="secondary" onClick={() => onReview(product, ownReview)}>{ownReview ? 'Изменить отзыв' : 'Оставить отзыв'}</Button>}</div>
      {product.reviews?.length ? product.reviews.map(review => <div className="review" key={review.id}><div className="review-top"><strong>{review.user}</strong><Stars value={review.rating} /></div><p>{review.comment || 'Покупатель оставил оценку'}</p><small>{date(review.created_at)}</small></div>) : <Empty compact title="Будьте первым, кто поделится впечатлениями" text="Отзыв можно оставить после покупки товара." />}
    </section>
  </div>;
}
