export const money = value => `${new Intl.NumberFormat('ru-RU', {
  maximumFractionDigits: 2,
}).format(Number(value || 0))} с.`;

function cents(value) {
  const [whole, fraction = ''] = String(value || '0').split('.');
  return BigInt(whole || '0') * 100n + BigInt(fraction.padEnd(2, '0').slice(0, 2));
}
function discountedCents(product) {
  return (cents(product.price) * BigInt(100 - Number(product.discount || 0)) + 50n) / 100n;
}
export const discounted = product => Number(discountedCents(product)) / 100;
export const lineTotal = (product, quantity) => Number(discountedCents(product) * BigInt(quantity)) / 100;
export const cartTotal = items => Number(items.reduce(
  (total, item) => total + discountedCents(item.product) * BigInt(item.quantity), 0n,
)) / 100;

export function courierReviewId(username, deliveryId) {
  try { return JSON.parse(localStorage.getItem(`savdo-courier-reviews:${username}`) || '{}')[deliveryId] || null; }
  catch { return null; }
}
export function rememberCourierReview(username, deliveryId, reviewId) {
  let mapping;
  try { mapping = JSON.parse(localStorage.getItem(`savdo-courier-reviews:${username}`) || '{}'); }
  catch { mapping = {}; }
  mapping[deliveryId] = reviewId;
  localStorage.setItem(`savdo-courier-reviews:${username}`, JSON.stringify(mapping));
}

export const date = value => value ? new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric', month: 'long', year: 'numeric',
}).format(new Date(value)) : '';

export const time = value => value ? new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
}).format(new Date(value)) : '';

export function mediaUrl(value) {
  if (!value) return null;
  try {
    const url = new URL(value, window.location.origin);
    if (url.pathname.startsWith('/media/')) return '/backend' + url.pathname;
    return ['http:', 'https:', 'blob:'].includes(url.protocol) ? url.href : null;
  } catch { return null; }
}

export const navigate = path => { window.location.hash = path.startsWith('/') ? path : '/' + path; };
export const roleNames = { customer: 'Покупатель', seller: 'Продавец', courier: 'Курьер', admin: 'Администратор' };
export const statusNames = {
  pending: 'Ожидает', paid: 'Оплачен', shipping: 'В пути', in_transit: 'В пути',
  delivered: 'Доставлен', received: 'Получен', cancelled: 'Отменён',
};

export function initials(value = '') {
  return value.split(/[\s_]+/).filter(Boolean).slice(0, 2).map(s => s[0]).join('').toUpperCase() || 'S';
}

export function toFormData(values) {
  const data = new FormData();
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== null) data.append(key, value);
  }
  return data;
}
