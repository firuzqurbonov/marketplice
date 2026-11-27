import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Bike, CheckCircle2, ChevronDown, CircleHelp, Eye, EyeOff, Heart, LayoutGrid, LoaderCircle, LogOut, Menu, Moon, Package, Palette, Search, ShieldCheck, ShoppingBag, Store, Sun, Truck, UserRound, Wallet, X } from 'lucide-react';
import { api, saveSession } from './lib/api';
import { initials, mediaUrl, money, navigate } from './lib/helpers';
import { useStore } from './context';
import { Button, Empty, ErrorNote, Field, IconButton, Modal } from './components/ui';
import { ProductArt, ProductDetail } from './components/product';
import Catalog from './pages/catalog';
import { CartPage, FavoritesPage, OrdersPage, ProfilePage, ReviewModal, WalletPage } from './pages/account';
import { AdminPage, CourierPage, CouriersPage, ShopPage } from './pages/business';

function useRoute() {
  const [route, setRoute] = useState(window.location.hash.slice(1) || '/catalog');
  useEffect(() => {
    const changed = () => { setRoute(window.location.hash.slice(1) || '/catalog'); window.scrollTo({ top: 0, behavior: 'instant' }); };
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, []);
  return route;
}

export default function App() {
  const { data, session, identity, loading, error, refresh, authDialog, setAuthDialog, logout, requireAuth, toasts, dismissToast } = useStore();
  const route = useRoute();
  const [search, setSearch] = useState('');
  const [mobileMenu, setMobileMenu] = useState(false);
  const [help, setHelp] = useState(false);
  const [review, setReview] = useState(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [accent, setAccent] = useState(() => localStorage.getItem('savdo-accent') || 'lime');
  const [mode, setMode] = useState(() => localStorage.getItem('savdo-mode') || 'light');
  const searchInput = useRef();
  useEffect(() => { document.documentElement.dataset.accent = accent; localStorage.setItem('savdo-accent', accent); }, [accent]);
  useEffect(() => { document.documentElement.dataset.mode = mode; localStorage.setItem('savdo-mode', mode); }, [mode]);
  useEffect(() => {
    const keyboard = e => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); searchInput.current?.focus(); } };
    window.addEventListener('keydown', keyboard);
    return () => window.removeEventListener('keydown', keyboard);
  }, []);
  useEffect(() => setMobileMenu(false), [route]);
  useEffect(() => { if (!session) setReview(null); }, [session]);
  const nav = [
    ['/catalog', LayoutGrid, 'Каталог'], ['/favorites', Heart, 'Избранное'],
    ['/orders', Package, 'Мои заказы'], ['/wallet', Wallet, 'Кошелёк'],
    ['/couriers', Truck, 'Курьеры'],
    ...(session && !identity ? [] : identity?.role === 'courier' ? [['/courier', Bike, 'Мои доставки']] : [['/shop', Store, identity?.role === 'seller' || identity?.isAdmin ? 'Мой магазин' : 'Открыть магазин']]),
    ...(identity?.isAdmin ? [['/admin', ShieldCheck, 'Управление']] : []),
  ];
  const go = path => { if (path === '/catalog' || requireAuth()) navigate(path); };
  const openReview = (product, existing) => setReview({ product, existing });
  const content = session && loading && !identity ? <div className="initial-loading" role="status"><LoaderCircle className="spin" size={28} /><h2>Готовим ваш Savdo</h2><p>Загружаем покупки, профиль и каталог</p></div>
    : !session && route !== '/catalog' && route !== '/' ? <Empty icon={ShoppingBag} title="Ваше пространство для покупок" text="Войдите, чтобы сохранять находки, оформлять заказы и следить за доставкой." action={<Button onClick={() => setAuthDialog('login')}>Войти в аккаунт</Button>} />
    : route === '/catalog' || route === '/' ? <Catalog search={search} setSearch={setSearch} />
    : route.startsWith('/product/') ? <ProductDetail key={route} id={route.split('/')[2]} onReview={openReview} />
    : route === '/cart' ? <CartPage /> : route === '/favorites' ? <FavoritesPage />
    : route === '/orders' ? <OrdersPage onReview={openReview} /> : route === '/wallet' ? <WalletPage />
    : route === '/profile' ? <ProfilePage /> : route === '/shop' ? <ShopPage />
    : route === '/courier' ? <CourierPage /> : route === '/couriers' ? <CouriersPage />
    : route === '/admin' ? <AdminPage /> : <Empty title="Такой страницы пока нет" action={<Button onClick={() => navigate('/catalog')}>Вернуться в каталог</Button>} />;
  const count = data.cart.items?.reduce((sum, row) => sum + row.quantity, 0) || 0;
  return <div className="app-shell">
    <div className="announcement"><span>Хорошие находки начинаются здесь</span><span><ShieldCheck size={12} />Покупайте у своих</span></div>
    <header className="header"><div className="header-main container"><a className="brand" href="#/catalog" aria-label="Savdo — на главную"><span className="brand-icon"><ShoppingBag size={22} strokeWidth={2.3} /></span>savdo<span className="brand-dot">.</span></a>
      <form className="header-search" role="search" onSubmit={e => { e.preventDefault(); navigate('/catalog'); }}><Search size={19} /><input ref={searchInput} aria-label="Поиск товаров и магазинов" value={search} onChange={e => { setSearch(e.target.value); if (route !== '/catalog') navigate('/catalog'); }} placeholder="Найдите то, что вам нравится" /><kbd>⌘ K</kbd>{search && <button type="button" aria-label="Очистить поиск" onClick={() => setSearch('')}><X size={16} /></button>}</form>
      <div className="header-actions"><div className="theme-control"><IconButton icon={Palette} label="Цвет оформления" aria-expanded={paletteOpen} onClick={() => setPaletteOpen(!paletteOpen)} />{paletteOpen && <div className="theme-popover"><strong>Ваше настроение</strong><p>Выберите любимый цвет</p><div className="color-options">{[['lime', 'Лайм'], ['violet', 'Лаванда'], ['mint', 'Мята'], ['coral', 'Персик']].map(([value, label]) => <button className={`swatch ${value} ${accent === value ? 'selected' : ''}`} key={value} aria-label={`Тема ${label}`} aria-pressed={accent === value} onClick={() => { setAccent(value); setPaletteOpen(false); }} />)}</div></div>}</div><IconButton icon={mode === 'dark' ? Sun : Moon} label={mode === 'dark' ? 'Светлая тема' : 'Тёмная тема'} onClick={() => setMode(mode === 'dark' ? 'light' : 'dark')} />
        <button className={`header-cart ${route === '/cart' ? 'active' : ''}`} onClick={() => go('/cart')} aria-label={`Корзина, товаров: ${count}`}><ShoppingBag size={21} />{count > 0 && <span>{count}</span>}</button>
        {session ? <><button className="account-button" onClick={() => go('/profile')} aria-label="Мой профиль"><span className="avatar header-avatar">{mediaUrl(data.profile?.avatar) ? <img src={mediaUrl(data.profile.avatar)} alt="" /> : initials(data.profile?.first_name || identity?.username || session.username)}</span><span>{data.profile?.first_name || identity?.username || session.username || 'Мой профиль'}</span></button><IconButton icon={LogOut} label="Выйти из аккаунта" className="logout-button" onClick={() => { logout(); navigate('/catalog'); }} /></> : <Button variant="dark" onClick={() => setAuthDialog('login')}>Войти<ArrowRight size={15} /></Button>}
        <IconButton icon={mobileMenu ? X : Menu} label="Открыть меню" className="menu-toggle" onClick={() => setMobileMenu(!mobileMenu)} />
      </div></div>
      <div className={`nav-wrap ${mobileMenu ? 'mobile-open' : ''}`}><nav className="primary-nav container" aria-label="Главная навигация">{nav.map(([path, Icon, label]) => <button key={path} className={`${route === path || (path === '/catalog' && route.startsWith('/product/')) ? 'active' : ''} ${path === '/admin' ? 'admin-nav' : ''}`} onClick={() => go(path)}><Icon size={16} />{label}{path === '/favorites' && data.favorites.length > 0 && <b>{data.favorites.length}</b>}</button>)}<button className="help-link" onClick={() => setHelp(true)}><CircleHelp size={16} />Как это работает</button>{session && <button className="mobile-logout" onClick={() => { logout(); setMobileMenu(false); navigate('/catalog'); }}><LogOut size={16} />Выйти из аккаунта</button>}</nav></div>
      {loading && <div className="loading-line" aria-label="Загрузка данных" />}
    </header>
    <main className="container main-content">{error && <div className="connection-error"><ErrorNote>{error}</ErrorNote><Button variant="secondary" onClick={refresh}>Повторить</Button></div>}{content}</main>
    <footer className="footer"><div className="container footer-content"><div><a className="brand" href="#/catalog">savdo<span className="brand-dot">.</span></a><p>Больше хороших находок. Меньше лишних шагов.</p></div><div className="footer-links"><button onClick={() => navigate('/catalog')}>Каталог</button><button onClick={() => go('/orders')}>Мои заказы</button><button onClick={() => setHelp(true)}>Помощь</button></div><span>© {new Date().getFullYear()} Savdo</span></div></footer>
    <nav className="mobile-bottom-nav" aria-label="Быстрая навигация">{[['/catalog', LayoutGrid, 'Каталог'], ['/favorites', Heart, 'Любимое'], ['/cart', ShoppingBag, 'Корзина'], ['/orders', Package, 'Заказы'], ['/profile', UserRound, 'Профиль']].map(([path, Icon, label]) => <button key={path} className={route === path ? 'active' : ''} onClick={() => go(path)}><Icon size={20} /><span>{label}</span></button>)}</nav>
    <div className="toast-stack" aria-live="polite">{toasts.map(toast => <div className={`toast ${toast.type}`} key={toast.id}><CheckCircle2 size={19} /><span>{toast.message}</span><button aria-label="Закрыть уведомление" onClick={() => dismissToast(toast.id)}><X size={16} /></button></div>)}</div>
    {authDialog && <AuthModal mode={authDialog} onClose={() => setAuthDialog(null)} onMode={setAuthDialog} />}
    {review && <ReviewModal {...review} onClose={() => setReview(null)} />}
    {help && <Modal title="Покупать просто" subtitle="Ваш короткий путь от находки до покупки." onClose={() => setHelp(false)}><div className="help-steps">{[['01', 'Найдите своё', 'Войдите в аккаунт, выберите категорию и добавьте понравившийся товар в корзину.'], ['02', 'Подготовьте кошелёк', 'Пополните баланс. В этом учебном проекте реальные деньги не списываются.'], ['03', 'Оформите покупку', 'Укажите адрес и телефон. Сумма заказа и остаток товара проверяются при оплате.'], ['04', 'Встречайте доставку', 'Следите за статусом в «Моих заказах». После доставки нажмите «Получил заказ» и поделитесь отзывом.']].map(([step, title, text]) => <div key={step}><span>{step}</span><div><h3>{title}</h3><p>{text}</p></div></div>)}</div><Button className="full" onClick={() => setHelp(false)}>Всё понятно</Button></Modal>}
  </div>;
}

function AuthModal({ mode, onMode, onClose }) {
  const { notify } = useStore();
  const [form, setForm] = useState({ username: '', email: '', password: '', confirm: '' });
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState('');
  const registration = mode === 'register';
  const change = key => e => setForm(old => ({ ...old, [key]: e.target.value }));
  return <Modal wide title={registration ? 'Рады знакомству!' : 'С возвращением!'} subtitle={registration ? 'Создайте аккаунт для хороших находок.' : 'Ваши любимые находки уже ждут.'} onClose={onClose}><div className="auth-layout"><form className="form-stack" onSubmit={async e => {
    e.preventDefault(); if (busy) return;
    if (registration && form.password !== form.confirm) { setError('Пароли не совпадают.'); return; }
    setBusy(true); setError('');
    try {
      if (registration) await api('/account/register/', { method: 'POST', anonymous: true, data: { username: form.username, email: form.email, password: form.password } });
      const tokens = await api('/account/login/', { method: 'POST', anonymous: true, data: { username: form.username, password: form.password } });
      saveSession({ access: tokens.access, username: form.username, email: registration ? form.email : '' });
      onClose(); notify(registration ? 'Аккаунт создан. Добро пожаловать в Savdo!' : `Рады видеть вас, ${form.username}!`);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }}><Field label="Логин" autoComplete="username" maxLength={100} required value={form.username} onChange={change('username')} placeholder="Ваш логин" />{registration && <Field label="Электронная почта" autoComplete="email" type="email" required maxLength={255} value={form.email} onChange={change('email')} placeholder="name@example.com" />}<Field label="Пароль">{id => <div className="password-field"><input id={id} autoComplete={registration ? 'new-password' : 'current-password'} type={visible ? 'text' : 'password'} minLength={registration ? 8 : undefined} maxLength={255} required value={form.password} onChange={change('password')} placeholder={registration ? 'Не менее 8 символов' : 'Ваш пароль'} /><button type="button" aria-label={visible ? 'Скрыть пароль' : 'Показать пароль'} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button></div>}</Field>{registration && <Field label="Повторите пароль" autoComplete="new-password" type={visible ? 'text' : 'password'} required value={form.confirm} onChange={change('confirm')} placeholder="Ещё раз, чтобы не ошибиться" />}<ErrorNote>{error}</ErrorNote><Button type="submit" busy={busy} className="full">{registration ? 'Создать аккаунт' : 'Войти'}<ArrowRight size={16} /></Button><p className="auth-switch">{registration ? 'Уже с нами?' : 'Ещё нет аккаунта?'} <button type="button" onClick={() => { setError(''); onMode(registration ? 'login' : 'register'); }}>{registration ? 'Войти' : 'Зарегистрироваться'}</button></p></form><div className="auth-art"><span className="auth-art-star">✦</span><ProductArt kind="наушники" /><h3>Своё место<br />для хороших находок.</h3><p>Покупайте, сохраняйте любимое<br />и открывайте новые магазины.</p></div></div></Modal>;
}
