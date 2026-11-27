import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, getSession, list, saveSession } from './lib/api';

const Store = createContext(null);
const empty = {
  categories: [], shops: [], brands: [], favorites: [], orders: [],
  couriers: [], courierReviews: [], myCourierReviews: [], history: [],
  users: [], stats: null, cart: { items: [] }, wallet: { balance: '0.00' },
  profile: null, courierProfile: null, deliveries: [],
};

export function StoreProvider({ children }) {
  const [session, setSession] = useState(getSession);
  const [identity, setIdentity] = useState(null);
  const [data, setData] = useState(empty);
  const [dataVersion, setDataVersion] = useState(0);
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
    const access = getSession()?.access;
    if (!access) return;
    const current = ++generation.current;
    setLoading(true);
    setError('');
    try {
      const [user, profile] = await Promise.all([
        api('/account/me/'), api('/account/profile/'),
      ]);
      if (current !== generation.current || getSession()?.access !== access) return;
      const keys = [
        'categories', 'shops', 'brands', 'cart', 'wallet', 'favorites',
        'orders', 'couriers', 'courierReviews', 'myCourierReviews', 'history',
      ];
      const calls = [
        () => list('/api/categories/'), () => list('/api/shops/'), () => list('/api/brands/'),
        () => api('/customers/cart/'), () => api('/customers/wallet/'),
        () => list('/customers/favorites/'), () => list('/customers/orders/'),
        () => list('/couriers/'), () => list('/couriers/reviews/'),
        () => list('/customers/courier-reviews/'),
        () => list('/customers/wallet/history/'),
      ];
      if (user.is_staff) {
        keys.push('users', 'stats');
        calls.push(() => list('/account/users/'), () => api('/api/stats/'));
      }
      if (user.role === 'courier') {
        keys.push('courierProfile', 'deliveries');
        calls.push(() => api('/couriers/profile/'), () => list('/couriers/deliveries/'));
      }
      const results = await Promise.allSettled(calls.map(call => call()));
      if (current !== generation.current || getSession()?.access !== access) return;
      const next = { ...empty, profile };
      results.forEach((result, index) => {
        if (result.status === 'fulfilled') next[keys[index]] = result.value;
      });
      if (results.some(result => result.status === 'rejected')) {
        setError('Часть данных не загрузилась. Нажмите «Повторить», чтобы обновить страницу.');
      }
      setIdentity({ ...user, isAdmin: user.is_staff });
      setData(next);
      setDataVersion(version => version + 1);
    } catch (err) {
      if (current === generation.current && getSession()) setError(err.message);
    } finally {
      if (current === generation.current) setLoading(false);
    }
  }, []);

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
    session, identity, data, dataVersion, loading, error, refresh, notify, authDialog, setAuthDialog,
    toasts, dismissToast: id => setToasts(rows => rows.filter(row => row.id !== id)),
    logout: () => { saveSession(null); notify('Вы вышли из аккаунта.'); },
    requireAuth: () => { if (getSession()) return true; setAuthDialog('login'); return false; },
  };
  return <Store.Provider value={value}>{children}</Store.Provider>;
}

export const useStore = () => useContext(Store);

export function useApiResource(path, { delay = 0, allPages = false } = {}) {
  const { dataVersion, session } = useStore();
  const access = session?.access;
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!path || !access) return;
    const controller = new AbortController();
    const load = async () => {
      try {
        const request = allPages ? list : api;
        const value = await request(path, { signal: controller.signal });
        if (!controller.signal.aborted) {
          setResult({ path, access, value, error: null });
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setResult({ path, access, value: null, error });
        }
      }
    };
    const timer = setTimeout(load, delay);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [path, access, dataVersion, attempt, delay, allPages]);

  const current = result?.path === path && result?.access === access ? result : null;
  return {
    value: current?.value,
    error: current?.error,
    loading: Boolean(path && access && !current),
    retry: () => { setResult(null); setAttempt(value => value + 1); },
  };
}

export function useTask() {
  const { refresh, notify } = useStore();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(null);
  const running = useRef(false);
  const run = async (work, message, shouldRefresh = true) => {
    if (running.current) return null;
    running.current = true; setBusy(true); setFailure(null);
    try {
      const result = await work();
      if (shouldRefresh) await refresh();
      if (message) notify(message);
      return { ok: true, data: result };
    } catch (err) {
      setFailure(err); notify(err.message, 'error'); return null;
    } finally { running.current = false; setBusy(false); }
  };
  return { busy, error: failure?.message, errorCode: failure?.code, run };
}
