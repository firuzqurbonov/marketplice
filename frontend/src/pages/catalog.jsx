import { useState } from 'react';
import { ArrowDownUp, ArrowRight, BadgeCheck, ChevronRight, Headphones, LayoutGrid, Search, ShieldCheck, SlidersHorizontal, Sparkles, Store, Truck, Wallet } from 'lucide-react';
import { useApiResource, useStore } from '../context';
import { navigate } from '../lib/helpers';
import { Button, Empty, ErrorNote, Skeletons, TextLink } from '../components/ui';
import { ProductArt, ProductCard } from '../components/product';

export default function Catalog({ search, setSearch }) {
  const { data, session, identity, setAuthDialog } = useStore();
  const [category, setCategory] = useState('all');
  const [shop, setShop] = useState('all');
  const [sort, setSort] = useState('new');
  const [inStock, setInStock] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [paging, setPaging] = useState(null);
  const categories = data.categories.filter(row =>
    row.shop?.is_active && (shop === 'all' || String(row.shop.id) === shop)
  );
  const params = new URLSearchParams({
    catalog: 'true',
    ordering: { new: '-id', cheap: 'effective_price,id', expensive: '-effective_price,id' }[sort],
  });
  if (search.trim()) params.set('search', search.trim());
  if (category !== 'all') params.set('category', category);
  if (shop !== 'all') params.set('shop', shop);
  if (inStock) params.set('in_stock', 'true');
  const filterKey = params.toString();
  const page = paging?.filterKey === filterKey ? paging.page : 1;
  if (page > 1) params.set('page', page);
  const { value, loading, error, retry } = useApiResource(
    session ? `/api/products/?${params}` : null, { delay: search.trim() ? 200 : 0 },
  );
  const shown = value?.results || [];
  const filtered = Boolean(search.trim() || category !== 'all' || shop !== 'all' || inStock);
  const changeCategory = value => { setCategory(value); setPaging(null); };
  const changeShop = e => { setShop(e.target.value); changeCategory('all'); };
  const goToPage = page => {
    setPaging({ filterKey, page });
    document.getElementById('catalogue')?.scrollIntoView({ behavior: 'smooth' });
  };
  const reset = () => {
    changeCategory('all');
    setShop('all');
    setSearch('');
    setInStock(false);
    setSort('new');
  };
  return <>
    {!search && <section className="hero"><div className="hero-copy"><span className="hero-pill"><Sparkles size={13} />Маленькие находки. Большая радость.</span><h1>Всё, что нравится.<br /><span>В одном месте.</span></h1><p>Любимые товары, местные магазины<br className="desktop-only" /> и покупки, которые радуют.</p><Button icon={ArrowRight} onClick={() => session ? document.getElementById('catalogue')?.scrollIntoView({ behavior: 'smooth' }) : setAuthDialog('login')}>Открыть каталог</Button><div className="hero-social"><span className="tiny-stars">✦ ✦ ✦</span><span>Находите своё каждый день</span></div></div>
      <div className="hero-art" aria-hidden="true"><span className="hero-orbit orbit-one" /><span className="hero-orbit orbit-two" /><div className="hero-tile headphones"><ProductArt kind="наушники" /><span>Звук вашего дня</span></div><div className="hero-tile phone"><ProductArt kind="телефон" /></div><span className="hero-sticker"><BadgeCheck size={20} />Хороший выбор</span><span className="floating-star">✦</span><span className="floating-circle" /></div>
    </section>}
    <div className="benefit-strip"><span><ShieldCheck size={18} /><strong>Всё под контролем</strong><small>Покупки в личном кабинете</small></span><span><Store size={18} /><strong>Магазины рядом</strong><small>Выбирайте своих продавцов</small></span><span><Truck size={18} /><strong>Понятная доставка</strong><small>От заказа до получения</small></span></div>
    <section id="catalogue" className="catalog-section"><div className="section-title catalogue-title"><div><span className="eyebrow">ВАШИ НОВЫЕ НАХОДКИ</span><h2>{search ? `Поиск: «${search}»` : 'Выбирайте с удовольствием'}<span>{session && value ? value.count : ''}</span></h2></div><button className="filter-mobile button secondary" onClick={() => setFiltersOpen(!filtersOpen)}><SlidersHorizontal size={17} />Фильтры</button></div>
      <div className="catalog-layout"><aside className={`catalog-filters ${filtersOpen ? 'open' : ''}`}><div className="filter-heading"><SlidersHorizontal size={15} />Фильтры<button onClick={reset}>Сбросить</button></div>
        <h4>Категории</h4><button className={`filter-category ${category === 'all' ? 'active' : ''}`} onClick={() => changeCategory('all')}><LayoutGrid size={16} />Все товары</button>
        {categories.map(row => <button key={row.id} className={`filter-category ${category === String(row.id) ? 'active' : ''}`} onClick={() => changeCategory(String(row.id))}><span className="category-dot" />{row.name}</button>)}
        <h4>Магазин</h4><select aria-label="Фильтр по магазину" value={shop} onChange={changeShop}><option value="all">Все магазины</option>{data.shops.filter(s => s.is_active).map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select>
        <label className="checkbox-line"><input type="checkbox" checked={inStock} onChange={e => { setInStock(e.target.checked); setPaging(null); }} /><span>Только в наличии</span></label>
        <div className="sidebar-promo"><Wallet size={24} /><h4>Покупать проще</h4><p>Пополните кошелёк и оплачивайте покупки в пару кликов.</p><TextLink onClick={() => session ? navigate('/wallet') : setAuthDialog('register')}>Мой кошелёк</TextLink></div>
      </aside><div className="catalog-content"><div className="catalog-toolbar"><div className="category-chips"><button className={category === 'all' ? 'active' : ''} onClick={() => changeCategory('all')}>Все находки</button>{categories.slice(0, 4).map(row => <button key={row.id} className={category === String(row.id) ? 'active' : ''} onClick={() => changeCategory(String(row.id))}>{row.name}</button>)}</div><label className="sort-select"><ArrowDownUp size={15} /><select aria-label="Сортировка товаров" value={sort} onChange={e => { setSort(e.target.value); setPaging(null); }}><option value="new">Сначала новые</option><option value="cheap">Сначала дешевле</option><option value="expensive">Сначала дороже</option></select></label></div>
        {!session ? <div className="catalog-guest"><div className="guest-art"><ShoppingIllustration /></div><span className="eyebrow">ВАШ SAVDO НАЧИНАЕТСЯ ЗДЕСЬ</span><h3>Хорошие находки уже рядом</h3><p>Войдите, чтобы посмотреть товары, сохранить любимое<br className="desktop-only" /> и оформить свою первую покупку.</p><div className="button-row"><Button onClick={() => setAuthDialog('login')}>Войти в аккаунт<ArrowRight size={17} /></Button><Button variant="secondary" onClick={() => setAuthDialog('register')}>Создать аккаунт</Button></div></div>
          : loading ? <Skeletons />
          : error ? <div className="form-stack"><ErrorNote>{error.message}</ErrorNote><div><Button variant="secondary" onClick={error.status === 404 && page > 1 ? () => goToPage(1) : retry}>{error.status === 404 && page > 1 ? 'К первой странице' : 'Повторить'}</Button></div></div>
          : shown.length ? <>
            <div className="product-grid">{shown.map(product => <ProductCard key={product.id} product={product} />)}</div>
            {(value.previous || value.next) && <nav className="catalog-pagination button-row" aria-label="Страницы каталога">
              <Button variant="secondary" disabled={!value.previous} onClick={() => goToPage(page - 1)}>Назад</Button>
              <span>Страница {page}</span>
              <Button variant="secondary" disabled={!value.next} onClick={() => goToPage(page + 1)}>Далее</Button>
            </nav>}
          </> : <Empty icon={Search} title={filtered ? 'Пока без совпадений' : 'Здесь появятся новые находки'} text={filtered ? 'Попробуйте другую категорию или измените запрос.' : 'Магазины ещё готовят свои товары. Загляните чуть позже.'} action={filtered ? <Button variant="secondary" onClick={reset}>Сбросить фильтры</Button> : null} />}
      </div></div>
    </section>
    {identity?.role !== 'courier' && <section className="bottom-banner"><div><span className="eyebrow">ЕСТЬ ЧТО ПРЕДЛОЖИТЬ?</span><h3>Ваш магазин. Ваша история.</h3><p>Откройте своё пространство для любимых товаров.</p></div><Button variant="dark" onClick={() => session ? navigate('/shop') : setAuthDialog('register')}>Открыть магазин<ArrowRight size={17} /></Button><span className="banner-flower" aria-hidden="true">✳</span></section>}
  </>;
}
function ShoppingIllustration() { return <svg viewBox="0 0 160 110" fill="none" aria-hidden="true"><ellipse cx="80" cy="96" rx="51" ry="7" fill="#c3c9b8" opacity=".3"/><path d="m46 40 68 5-8 49H40z" fill="#d7ed99"/><path d="M61 48V30c0-24 37-24 37 1v19" stroke="#657d40" strokeWidth="5" strokeLinecap="round"/><path d="m70 66 10 10 20-21" stroke="#647d42" strokeWidth="4" strokeLinecap="round"/><circle cx="127" cy="27" r="15" fill="#e4ddf4"/><path d="M127 20v14m-7-7h14" stroke="#9582bb" strokeWidth="2"/><path d="m30 19 3 7 8 2-8 3-3 8-2-8-7-3 7-2z" fill="#e4bc83"/></svg>; }
