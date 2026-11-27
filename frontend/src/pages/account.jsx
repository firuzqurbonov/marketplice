import { useEffect, useState } from 'react';
import { ArrowDownLeft, ArrowRight, ArrowUpRight, Camera, CheckCircle2, CreditCard, Heart, MapPin, Minus, PackageCheck, PackageOpen, Plus, ShoppingBag, Star, Trash2, Truck, UserRound, Wallet } from 'lucide-react';
import { api } from '../lib/api';
import { cartTotal, date, discounted, initials, lineTotal, mediaUrl, money, navigate, roleNames, time, toFormData } from '../lib/helpers';
import { useStore, useTask } from '../context';
import { ProductArt, ProductCard } from '../components/product';
import CourierJoinCard from '../components/courier-join';
import { Button, Empty, ErrorNote, Field, IconButton, Modal, PageHeading, Stars, Status } from '../components/ui';

export function FavoritesPage() {
  const { data } = useStore();
  return <><PageHeading eyebrow="ТОЛЬКО ЛЮБИМОЕ" title="Избранное" text="Сохраняйте находки, к которым хочется вернуться." />{data.favorites.length ? <div className="product-grid wide-grid">{data.favorites.map(row => <ProductCard product={row.product} key={row.id} />)}</div> : <Empty icon={Heart} title="Соберите свою коллекцию" text="Нажмите на сердечко рядом с понравившимся товаром." action={<Button onClick={() => navigate('/catalog')}>Выбрать товары</Button>} />}</>;
}

export function CartPage() {
  const { data } = useStore();
  const { run, busy } = useTask();
  const [checkout, setCheckout] = useState(false);
  const items = data.cart.items || [];
  const total = cartTotal(items);
  const quantity = items.reduce((sum, item) => sum + item.quantity, 0);
  return <><PageHeading eyebrow="ЕЩЁ ШАГ ДО ПОКУПКИ" title="Ваша корзина" text="Всё понравившееся — уже здесь." />
    {items.length ? <div className="two-column"><section className="panel cart-items">{items.map(item => <article className="cart-row" key={item.id}>
      <button className="cart-art sage" onClick={() => navigate(`/product/${item.product.id}`)} aria-label={`Открыть ${item.product.name}`}><ProductArt product={item.product} /></button>
      <div className="cart-item-info"><span className="muted small">{item.product.category?.name}</span><button className="product-title" onClick={() => navigate(`/product/${item.product.id}`)}>{item.product.name}</button><span className="small muted">{item.product.shop?.name}</span><span className="mobile-price">{money(lineTotal(item.product, item.quantity))}</span></div>
      <div className="quantity"><button aria-label={`Уменьшить количество ${item.product.name}`} disabled={busy || item.quantity <= 1} onClick={() => run(() => api(`/customers/cart/items/${item.id}/`, { method: 'PATCH', data: { quantity: item.quantity - 1 } }))}><Minus size={15} /></button><span>{item.quantity}</span><button aria-label={`Увеличить количество ${item.product.name}`} disabled={busy || item.quantity >= item.product.stock} onClick={() => run(() => api(`/customers/cart/items/${item.id}/`, { method: 'PATCH', data: { quantity: item.quantity + 1 } }))}><Plus size={15} /></button></div>
      <strong className="cart-line-price">{money(lineTotal(item.product, item.quantity))}</strong><IconButton icon={Trash2} label={`Убрать ${item.product.name}`} disabled={busy} onClick={() => run(() => api(`/customers/cart/items/${item.id}/`, { method: 'DELETE' }), 'Товар убран из корзины')} />
    </article>)}</section><aside className="panel checkout-summary"><h2>Ваш заказ</h2><div className="summary-row"><span>Товаров</span><strong>{quantity} шт.</strong></div><div className="summary-row"><span>Оплата</span><strong>Кошелёк Savdo</strong></div><div className="summary-total"><span>Итого</span><strong>{money(total)}</strong></div><Button className="full" icon={ArrowRight} onClick={() => setCheckout(true)}>Оформить заказ</Button><p className="summary-note"><Wallet size={15} />На кошельке: {money(data.wallet.balance)}</p>{total > Number(data.wallet.balance) && <button className="text-link" onClick={() => navigate('/wallet')}>Пополнить кошелёк<ArrowRight size={15} /></button>}<div className="secure-note"><CheckCircle2 size={16} />Сумма будет проверена при оформлении</div></aside></div>
      : <Empty icon={ShoppingBag} title="Корзина ждёт ваших находок" text="Добавьте что-нибудь приятное из каталога." action={<Button onClick={() => navigate('/catalog')}>Перейти в каталог</Button>} />}
    {checkout && <CheckoutModal total={total} onClose={() => setCheckout(false)} />}
  </>;
}

function CheckoutModal({ total, onClose }) {
  const { data, refresh } = useStore();
  const { run, busy, error, errorCode } = useTask();
  const needsWallet = errorCode === 'insufficient_balance' || total > Number(data.wallet.balance);
  const needsCart = ['out_of_stock', 'product_unavailable', 'cart_empty', 'cart_changed', 'invalid_quantity', 'invalid_price'].includes(errorCode);
  const [address, setAddress] = useState(data.profile?.address || '');
  const [phone, setPhone] = useState(data.profile?.phone || '');
  const submit = async event => {
    event.preventDefault();
    const result = await run(() => api('/customers/checkout/', { method: 'POST', data: { address, phone } }), 'Заказ оформлен! Можно следить за доставкой.');
    if (result) { onClose(); navigate('/orders'); }
  };
  return <Modal title="Куда доставить заказ?" subtitle="Проверьте контакты, чтобы курьер смог с вами связаться." onClose={onClose}><form onSubmit={submit} className="form-stack"><Field label="Адрес доставки" required value={address} onChange={e => setAddress(e.target.value)} placeholder="Город, улица, дом, квартира" /><Field label="Телефон" type="tel" required maxLength={20} value={phone} onChange={e => setPhone(e.target.value)} placeholder="+992 …" /><div className="payment-choice"><CreditCard size={23} /><div><strong>Кошелёк Savdo</strong><p>Доступно {money(data.wallet.balance)}</p></div><CheckCircle2 size={19} /></div><div className="summary-row"><span>К оплате</span><strong>{money(total)}</strong></div><ErrorNote>{error}</ErrorNote><Button type="submit" busy={busy} className="full" disabled={needsWallet || needsCart}>Оплатить и оформить</Button>{needsWallet && <Button variant="secondary" onClick={() => { onClose(); navigate('/wallet'); }}>Пополнить кошелёк</Button>}{needsCart && <Button variant="secondary" onClick={async () => { onClose(); await refresh(); }}>Обновить корзину</Button>}</form></Modal>;
}

export function WalletPage() {
  const { data, identity } = useStore();
  const { run, busy, error } = useTask();
  const [amount, setAmount] = useState('100');
  return <><PageHeading eyebrow="ПОКУПКИ БЕЗ ЛИШНИХ ШАГОВ" title="Мой кошелёк" text="Баланс и история всех ваших операций." />
    <div className="wallet-grid"><div className="wallet-card"><span className="wallet-logo">savdo<span>●</span></span><Wallet size={27} /><div><span>Доступный баланс</span><h2>{money(data.wallet.balance)}</h2></div><footer><span>{identity?.username}</span><span>Ваш личный кошелёк</span></footer><span className="wallet-orb" /></div>
      <section className="panel top-up"><h2>Пополнить баланс</h2><p>Выберите удобную сумму</p><form onSubmit={async e => { e.preventDefault(); await run(() => api('/customers/wallet/top-up/', { method: 'POST', data: { amount } }), 'Кошелёк пополнен'); }}><div className="amount-options">{[100, 250, 500, 1000].map(value => <button type="button" key={value} className={Number(amount) === value ? 'active' : ''} onClick={() => setAmount(String(value))}>{value} с.</button>)}</div><Field label="Сумма пополнения" required type="number" min="0.01" max="9999999999.99" step="0.01" value={amount} onChange={e => setAmount(e.target.value)} /><ErrorNote>{error}</ErrorNote><Button type="submit" busy={busy} icon={Plus} className="full">Пополнить кошелёк</Button></form><p className="simulation-note">Учебное пополнение: реальные деньги не списываются.</p></section></div>
    <section className="panel history-panel"><div className="section-title"><h2>История операций</h2><span className="muted small">Всегда под рукой</span></div>{data.history.length ? data.history.map(row => <div className="history-row" key={row.id}><span className={`history-icon ${row.type === 'top_up' ? 'income' : ''}`}>{row.type === 'top_up' ? <ArrowDownLeft size={20} /> : <ArrowUpRight size={20} />}</span><div><strong>{row.type === 'top_up' ? 'Пополнение кошелька' : 'Оплата покупки'}</strong><span>{time(row.created_at)}</span></div><strong className={row.type === 'top_up' ? 'income-text' : ''}>{row.type === 'top_up' ? '+' : '−'}{money(row.amount)}</strong></div>) : <Empty compact icon={Wallet} title="История начнётся с первого пополнения" />}</section>
  </>;
}

export function OrdersPage({ onReview }) {
  const { data } = useStore();
  const { run, busy } = useTask();
  const [courierReview, setCourierReview] = useState(null);
  return <><PageHeading eyebrow="ОТ ПОКУПКИ ДО ДОСТАВКИ" title="Мои заказы" text="Здесь вся история и статус каждой покупки." />
    {data.orders.length ? <div className="order-list">{data.orders.map(order => <article className="panel order-card" key={order.id}>
      <header><div><span className="eyebrow">ЗАКАЗ ОТ {date(order.created_at)}</span><h3>{money(order.total_price)}</h3></div><Status value={order.status} /></header>
      <div className="order-progress">{[['paid', 'Оплачен'], ['shipping', 'В пути'], ['delivered', 'Доставлен'], ['received', 'Получен']].map(([status, label], index) => <span key={status} className={['paid', 'shipping', 'delivered', 'received'].indexOf(order.status) >= index ? 'done' : ''}><i><CheckCircle2 size={15} /></i>{label}</span>)}</div>
      <div className="order-products">{order.items?.map(item => <div key={item.id} className="order-product"><div className="order-product-art sage"><ProductArt product={item.product} /></div><div><button className="product-title" onClick={() => navigate(`/product/${item.product.id}`)}>{item.product.name}</button><p>{item.quantity} шт. × {money(item.price)}</p></div><Button variant="ghost" icon={Star} onClick={() => onReview(item.product, item.product.reviews?.find(r => r.user === data.profile?.user))}>Отзыв</Button></div>)}</div>
      <footer><div><p><MapPin size={15} />{order.address}</p>{order.delivery?.courier && <p><Truck size={15} />Курьер: {order.delivery.courier}</p>}</div><div className="button-row">{order.allowed_actions?.includes('receive') && <Button icon={PackageCheck} busy={busy} onClick={() => run(() => api(`/customers/orders/${order.id}/receive/`, { method: 'POST' }), 'Получение подтверждено. Спасибо за покупку!')}>Получил заказ</Button>}{order.allowed_actions?.includes('review_courier') && order.delivery?.courier && <Button variant="secondary" icon={Star} onClick={() => setCourierReview(order)}>{data.myCourierReviews.some(review => review.delivery_id === order.delivery.id) ? 'Изменить отзыв о курьере' : 'Оценить курьера'}</Button>}</div></footer>
    </article>)}</div> : <Empty icon={PackageOpen} title="Первая покупка ещё впереди" text="После оформления заказа здесь появятся товары и статус доставки." action={<Button onClick={() => navigate('/catalog')}>Найти что-нибудь</Button>} />}
    {courierReview && <ReviewModal type="courier" order={courierReview} existing={data.myCourierReviews.find(review => review.delivery_id === courierReview.delivery.id)} onClose={() => setCourierReview(null)} />}
  </>;
}

export function ReviewModal({ product, order, existing, type = 'product', onClose }) {
  const { run, busy, error } = useTask();
  const [rating, setRating] = useState(existing?.rating || 5);
  const [comment, setComment] = useState(existing?.comment || '');
  const isCourier = type === 'courier';
  return <Modal title={isCourier ? 'Как прошла доставка?' : 'Как вам покупка?'} subtitle={isCourier ? `Курьер ${order.delivery.courier}` : product.name} onClose={onClose}><form className="form-stack" onSubmit={async e => {
    e.preventDefault();
    const path = isCourier ? '/customers/courier-reviews/' : '/customers/reviews/';
    const payload = isCourier ? { delivery_id: order.delivery.id, rating, comment } : { product_id: product.id, rating, comment };
    const result = await run(() => api(existing ? `${path}${existing.id}/` : path, { method: existing ? 'PATCH' : 'POST', data: payload }), 'Спасибо! Ваш отзыв сохранён.');
    if (result) onClose();
  }}><div className="review-stars"><Stars value={rating} interactive onChange={setRating} /><span>{['', 'Не понравилось', 'Могло быть лучше', 'Неплохо', 'Хорошо', 'Всё отлично'][rating]}</span></div><Field label="Ваши впечатления">{id => <textarea id={id} rows={4} value={comment} onChange={e => setComment(e.target.value)} placeholder="Что понравилось? Что можно улучшить?" />}</Field><ErrorNote>{error}</ErrorNote><Button type="submit" busy={busy} className="full">{existing ? 'Сохранить отзыв' : 'Опубликовать отзыв'}</Button></form></Modal>;
}

export function ProfilePage() {
  const { data, identity } = useStore();
  const { run, busy, error } = useTask();
  const [form, setForm] = useState({ first_name: '', last_name: '', phone: '', address: '' });
  const [avatar, setAvatar] = useState(null);
  const [preview, setPreview] = useState(null);
  useEffect(() => { if (data.profile) setForm({ first_name: data.profile.first_name || '', last_name: data.profile.last_name || '', phone: data.profile.phone || '', address: data.profile.address || '' }); }, [data.profile]);
  useEffect(() => { if (!avatar) { setPreview(null); return; } const url = URL.createObjectURL(avatar); setPreview(url); return () => URL.revokeObjectURL(url); }, [avatar]);
  const change = key => e => setForm(old => ({ ...old, [key]: e.target.value }));
  return <><PageHeading eyebrow="ВАШЕ ПРОСТРАНСТВО" title="Личный профиль" text="Пусть покупки и доставка будут ещё удобнее." />
    <div className="two-column profile-columns"><section className="panel profile-form"><div className="profile-avatar-row"><div className="avatar large">{preview || mediaUrl(data.profile?.avatar) ? <img src={preview || mediaUrl(data.profile.avatar)} alt="Ваш аватар" /> : initials(form.first_name || identity?.username)}</div><div><h2>{form.first_name || identity?.username}</h2><span className="soft-tag">{roleNames[identity?.role]}</span></div><label className="button secondary upload-avatar"><Camera size={16} />Изменить фото<input type="file" accept="image/*" onChange={e => setAvatar(e.target.files[0] || null)} /></label></div>
      <form className="form-stack" onSubmit={async e => { e.preventDefault(); const values = { ...form }; if (avatar) values.avatar = avatar; const result = await run(() => api('/account/profile/', { method: 'PATCH', data: toFormData(values) }), 'Профиль сохранён'); if (result) setAvatar(null); }}>
        <div className="form-grid"><Field label="Имя" required maxLength={100} autoComplete="given-name" value={form.first_name} onChange={change('first_name')} /><Field label="Фамилия" required maxLength={100} autoComplete="family-name" value={form.last_name} onChange={change('last_name')} /></div><div className="form-grid"><Field label="Телефон" type="tel" autoComplete="tel" maxLength={20} value={form.phone} onChange={change('phone')} placeholder="+992 …" /><Field label="Логин" value={identity?.username || ''} readOnly hint="Используется для входа в аккаунт" /></div><Field label="Адрес доставки" autoComplete="street-address" value={form.address} onChange={change('address')} placeholder="Город, улица, дом, квартира" /><ErrorNote>{error}</ErrorNote><div><Button type="submit" busy={busy}>Сохранить изменения</Button></div>
      </form></section><aside className="profile-side"><section className="panel"><span className="eyebrow">ВАШ SAVDO В ЦИФРАХ</span><div className="profile-number"><ShoppingBag size={21} /><span>Заказы</span><strong>{data.orders.length}</strong></div><div className="profile-number"><Heart size={21} /><span>Избранное</span><strong>{data.favorites.length}</strong></div><div className="profile-number"><Wallet size={21} /><span>Кошелёк</span><strong>{money(data.wallet.balance)}</strong></div></section><CourierJoinCard /><div className="profile-tip"><CheckCircle2 size={25} /><h3>Всё начинается с вас</h3><p>Укажите адрес и телефон один раз — мы подставим их при оформлении следующего заказа.</p></div></aside></div>
  </>;
}
