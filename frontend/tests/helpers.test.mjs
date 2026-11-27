import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cartTotal, discounted, lineTotal, mediaUrl } from '../src/lib/helpers.js';
import { api, errorMessage, getSession, saveSession } from '../src/lib/api.js';

const storage = new Map();
globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) };
globalThis.window = { location: { origin: 'http://localhost:5173' }, dispatchEvent() {} };

test('discounts match server decimal rounding, including half a cent', () => {
  assert.equal(discounted({ price: '0.29', discount: 50 }), 0.15);
  assert.equal(discounted({ price: '100.01', discount: 10 }), 90.01);
  assert.equal(discounted({ price: '999.99', discount: 100 }), 0);
  assert.equal(lineTotal({ price: '0.10', discount: 0 }, 3), 0.3);
  assert.equal(cartTotal([{ product: { price: '0.10' }, quantity: 3 }, { product: { price: '0.29', discount: 50 }, quantity: 2 }]), 0.6);
});
test('media uses the frontend proxy and disallows script URLs', () => {
  assert.equal(mediaUrl('http://127.0.0.1:8001/media/avatar.png'), '/backend/media/avatar.png');
  assert.equal(mediaUrl('javascript:alert(1)'), null);
});
test('checkout errors preserve the code separately from the displayed message', async () => {
  globalThis.fetch = async () => Response.json({
    code: 'insufficient_balance', detail: 'Недостаточно денег в кошельке.',
  }, { status: 400 });
  await assert.rejects(
    api('/customers/checkout/', { method: 'POST' }),
    error => error.code === 'insufficient_balance' && error.message === 'Недостаточно денег в кошельке.',
  );
});
test('expired session asks for login without retrying or refreshing a token', async () => {
  saveSession({ access: 'expired' });
  const calls = [];
  globalThis.fetch = async (path, options) => {
    calls.push([path, options.headers]);
    return new Response(JSON.stringify({ detail: 'Token expired' }), { status: 401 });
  };
  await assert.rejects(api('/customers/wallet/'), error => error.status === 401 && error.message.includes('Войдите'));
  assert.equal(getSession(), null);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], '/backend/customers/wallet/');
});
test('API errors use human-readable messages', () => {
  assert.equal(errorMessage({ detail: 'No active account found with the given credentials' }), 'Неверный логин или пароль.');
});
