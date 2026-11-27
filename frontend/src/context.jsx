import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, getSession, list, saveSession, tokenUserId } from './lib/api';

const Store = createContext(null);
const empty = {
  products: [], categories: [], shops: [], brands: [], favorites: [], orders: [],
  couriers: [], courierReviews: [], myCourierReviews: [], reviews: [], history: [],
  users: [], stats: null, cart: { items: [] }, wallet: { balance: '0.00' },
  profile: null, courierProfile: null, deliveries: [],
};

export function StoreProvider({ children }) {
  const [session, setSession] = useState(getSession);
  const [identity, setIdentity] = useState(null);
  const [data, setData] = useState(empty);
  const [loading, setLoading] = useState(!!session);
  const [error, setError] = useState('');
  const [authDialog, setAuthDialog] = useState(null);
  const [toasts, setToasts] = useState([]);
  const generation = useRef(0);
  const notify = useCallback((message, type = 'success') => {
    const id = crypto.randomUUID();
    setToasts(rows => [...rows.slice(-2), { id, message, type }]);
    setTimeout(() => setToasts(rows => rows.filter(row => row.id !== id)), 5500);
  }, []);

  const refresh = useCallback(async () => {
    if (!getSession()?.access) return;
    const current = ++generation.current;
    setLoading(true);
    setError('');
    try {
      const profile = await api('/account/profile/');
      const userId = tokenUserId(getSession()?.access || '');
      const [admin, courierProfile] = await Promise.all([
        userId ? api(`/account/users/${userId}/`, { probe: true }) : null,
        api('/couriers/profile/', { probe: true }),
      ]);
      const keys = [
        'products', 'categories', 'shops', 'brands', 'cart', 'wallet', 'favorites',
        'orders', 'couriers', 'courierReviews', 'myCourierReviews', 'reviews', 'history',
      ];
      const calls = [
        () => list('/api/products/'), () => list('/api/categories/'),
        () => list('/api/shops/'), () => list('/api/brands/'),
        () => api('/customers/cart/'), () => api('/customers/wallet/'),
        () => list('/customers/favorites/'), () => list('/customers/orders/'),
        () => list('/couriers/'), () => list('/couriers/reviews/'),
        () => list('/customers/courier-reviews/'), () => list('/customers/reviews/'),
        () => list('/customers/wallet/history/'),
      ];
      if (admin?.is_staff) {
        keys.push('users', 'stats');
        calls.push(() => list('/account/users/'), () => api('/api/stats/'));
      }
      if (courierProfile) {
        keys.push('deliveries');
        calls.push(() => list('/couriers/deliveries/'));
      }
      const results = await Promise.allSettled(calls.map(call => call()));
      if (current !== generation.current) return;
      const next = { ...empty, profile, courierProfile };
      results.forEach((result, index) => {
        if (result.status === 'fulfilled') next[keys[index]] = result.value;
      });
      if (results[0].status === 'rejected') throw results[0].reason;
      if (results.some(result => result.status === 'rejected')) {
        setError('Часть данных не загрузилась. Нажмите «Повторить», чтобы обновить страницу.');
      }
      const ownShops = next.shops.filter(shop => shop.owner === profile.user);
      setIdentity({
        id: userId, username: profile.user, email: admin?.email || session?.email || '',
        role: admin?.is_staff ? 'admin' : courierProfile ? 'courier' : ownShops.length ? 'seller' : 'customer',
        isAdmin: !!admin?.is_staff,
      });
      setData(next);
    } catch (err) {
      if (current === generation.current && getSession()) setError(err.message);
    } finally {
      if (current === generation.current) setLoading(false);
    }
  }, [session?.email]);

  useEffect(() => {
    const changed = () => setSession(getSession());
    const expired = () => {
      setAuthDialog('login');
      notify('Сессия завершилась. Войдите в аккаунт ещё раз.', 'error');
    };
    window.addEventListener('savdo-session', changed);
    window.addEventListener('savdo-session-expired', expired);
    return () => {
      window.removeEventListener('savdo-session', changed);
      window.removeEventListener('savdo-session-expired', expired);
    };
  }, [notify]);

  useEffect(() => {
    if (session?.access) refresh();
    else {
      generation.current++;
      setIdentity(null); setData(empty); setLoading(false); setError('');
    }
  }, [session?.access, refresh]);

  const value = {
    session, identity, data, loading, error, refresh, notify, authDialog, setAuthDialog,
    toasts, dismissToast: id => setToasts(rows => rows.filter(row => row.id !== id)),
    logout: () => { saveSession(null); notify('Вы вышли из аккаунта.'); },
    requireAuth: () => { if (getSession()) return true; setAuthDialog('login'); return false; },
  };
  return <Store.Provider value={value}>{children}</Store.Provider>;
}

export const useStore = () => useContext(Store);

export function useTask() {
  const { refresh, notify } = useStore();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const running = useRef(false);
  const run = async (work, message, shouldRefresh = true) => {
    if (running.current) return null;
    running.current = true; setBusy(true); setError('');
    try {
      const result = await work();
      if (shouldRefresh) await refresh();
      if (message) notify(message);
      return { ok: true, data: result };
    } catch (err) {
      setError(err.message); notify(err.message, 'error'); return null;
    } finally { running.current = false; setBusy(false); }
  };
  return { busy, error, run };
}
