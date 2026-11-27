const SESSION_KEY = 'savdo-session';

export function getSession() {
  try { return JSON.parse(localStorage.getItem(SESSION_KEY)) || null; }
  catch { return null; }
}

export function saveSession(session) {
  if (session) localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  else localStorage.removeItem(SESSION_KEY);
  window.dispatchEvent(new Event('savdo-session'));
}

export function tokenUserId(access) {
  try {
    const part = access.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(atob(part)).user_id;
  } catch { return null; }
}

const translations = {
  'No active account found with the given credentials': 'Неверный логин или пароль.',
  'This field is required.': 'Заполните обязательное поле.',
  'This field may not be blank.': 'Поле не должно быть пустым.',
  'Enter a valid email address.': 'Проверьте адрес электронной почты.',
  'Authentication credentials were not provided.': 'Войдите в аккаунт.',
  'You do not have permission to perform this action.': 'Это действие недоступно для вашего аккаунта.',
  'Not found.': 'Запись больше недоступна. Обновите страницу.',
  'A user with that username already exists.': 'Этот логин уже занят.',
};

export function errorMessage(value) {
  if (typeof value === 'string') return translations[value] || value;
  if (Array.isArray(value)) return value.map(errorMessage).join(' ');
  if (value && typeof value === 'object') return Object.values(value).map(errorMessage).join(' ');
  return 'Не удалось выполнить действие. Попробуйте ещё раз.';
}

export class ApiError extends Error {
  constructor(status, details) {
    super(errorMessage(details));
    this.status = status;
    this.details = details;
  }
}

export async function api(path, options = {}) {
  const { method = 'GET', data, anonymous = false, probe = false, signal } = options;
  const headers = new Headers();
  const session = getSession();
  if (!anonymous && session?.access) headers.set('Authorization', `Bearer ${session.access}`);
  const isForm = data instanceof FormData;
  if (data !== undefined && !isForm) headers.set('Content-Type', 'application/json');
  let response;
  try {
    response = await fetch(`/backend${path}`, {
      method, headers, signal,
      body: data === undefined ? undefined : isForm ? data : JSON.stringify(data),
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Не удалось связаться с магазином. Проверьте подключение и повторите попытку.');
  }
  if (response.status === 401 && !anonymous && session) {
    if (getSession()?.access === session.access) {
      saveSession(null);
      window.dispatchEvent(new Event('savdo-session-expired'));
    }
    throw new ApiError(401, 'Сессия завершилась. Войдите в аккаунт ещё раз.');
  }
  if (probe && response.status === 403) return null;
  if (response.status === 204) return {};
  let body;
  try { body = await response.json(); }
  catch { body = { detail: 'Сервис временно недоступен. Попробуйте немного позже.' }; }
  if (!response.ok) throw new ApiError(response.status, body);
  return body;
}

export async function list(path) {
  let next = path;
  const rows = [];
  let pages = 0;
  while (next && pages++ < 100) {
    const result = await api(next);
    if (Array.isArray(result)) return result;
    rows.push(...(result.results || []));
    if (result.next) {
      const url = new URL(result.next, window.location.origin);
      next = url.pathname + url.search;
    } else next = null;
  }
  return rows;
}
