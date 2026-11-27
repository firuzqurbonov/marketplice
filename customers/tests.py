from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from marketplace.models import (
    Cart, CartItem, Category, Delivery, Favorite, Order,
    OrderItem, Payment, Product, Review, Shop,
)

from .models import Wallet, WalletTransaction


User = get_user_model()


class CustomerTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user(
            username='seller', email='seller@example.com', role='seller',
        )
        cls.customer = User.objects.create_user(
            username='buyer', email='buyer@example.com',
        )
        cls.other = User.objects.create_user(
            username='other', email='other@example.com',
        )
        cls.wallet = Wallet.objects.create(user=cls.customer, balance='1000.00')
        cls.other_wallet = Wallet.objects.create(user=cls.other, balance='500.00')
        cls.shop = Shop.objects.create(owner=cls.seller, name='Shop')
        cls.category = Category.objects.create(shop=cls.shop, name='Phones')
        cls.product = Product.objects.create(
            shop=cls.shop, category=cls.category, name='Phone',
            description='Phone', price='100.01', discount=10, stock=10,
        )
        cls.second_product = Product.objects.create(
            shop=cls.shop, category=cls.category, name='Case',
            description='Case', price='50.00', stock=2,
        )
        cls.cart = Cart.objects.create(user=cls.customer)
        cls.item = CartItem.objects.create(cart=cls.cart, product=cls.product, quantity=2)

    def setUp(self):
        self.client.force_authenticate(self.customer)

    def checkout(self, **extra):
        return self.client.post('/customers/checkout/', {
            'address': 'Dushanbe', 'phone': '+992900000000', **extra,
        }, format='json')

    def test_top_up_and_history_are_private(self):
        response = self.client.post('/customers/wallet/top-up/', {
            'amount': '50.25', 'user': self.other.pk,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['balance'], '1050.25')
        self.other_wallet.refresh_from_db()
        self.assertEqual(self.other_wallet.balance, Decimal('500.00'))
        history = self.client.get('/customers/wallet/history/')
        self.assertEqual(history.data['count'], 1)
        self.assertEqual(history.data['results'][0]['type'], 'top_up')
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/customers/wallet/history/').data['count'], 0)

    def test_invalid_top_ups_and_balance_overflow_are_rejected(self):
        for amount in ('0', '-1.00', '1.001', '9999999999.99'):
            with self.subTest(amount=amount):
                response = self.client.post('/customers/wallet/top-up/', {
                    'amount': amount,
                }, format='json')
                self.assertEqual(response.status_code, 400)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))
        self.assertEqual(WalletTransaction.objects.count(), 0)

    def test_wallet_balance_cannot_be_edited_directly(self):
        response = self.client.patch('/customers/wallet/', {
            'balance': '9999.00',
        }, format='json')
        self.assertEqual(response.status_code, 405)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))

    def test_cart_items_use_nested_product_data_and_own_cart(self):
        response = self.client.get('/customers/cart/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['items'][0]['product']['name'], 'Phone')
        response = self.client.post('/customers/cart/items/', {
            'product_id': self.second_product.pk, 'quantity': 1,
            'cart': 999, 'user': self.other.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(CartItem.objects.get(pk=response.data['id']).cart, self.cart)
        self.client.force_authenticate(self.other)
        self.assertEqual(
            self.client.patch(f'/customers/cart/items/{self.item.pk}/', {
                'quantity': 1,
            }, format='json').status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f'/customers/cart/items/{self.item.pk}/').status_code,
            404,
        )

    def test_cart_rejects_invalid_quantities_and_duplicates(self):
        for quantity in (0, -1, 11):
            with self.subTest(quantity=quantity):
                self.assertEqual(self.client.patch(
                    f'/customers/cart/items/{self.item.pk}/',
                    {'quantity': quantity}, format='json',
                ).status_code, 400)
        self.assertEqual(self.client.post('/customers/cart/items/', {
            'product_id': self.product.pk, 'quantity': 1,
        }, format='json').status_code, 400)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 1)

    def test_favorites_belong_to_current_user_and_can_be_removed(self):
        response = self.client.post('/customers/favorites/', {
            'product_id': self.product.pk, 'user': self.other.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        favorite_id = response.data['id']
        self.assertEqual(response.data['product']['name'], 'Phone')
        self.assertEqual(Favorite.objects.get(pk=favorite_id).user, self.customer)
        self.assertEqual(self.client.post('/customers/favorites/', {
            'product_id': self.product.pk,
        }, format='json').status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/customers/favorites/').data['count'], 0)
        self.assertEqual(
            self.client.delete(f'/customers/favorites/{favorite_id}/').status_code,
            404,
        )
        self.client.force_authenticate(self.customer)
        self.assertEqual(
            self.client.delete(f'/customers/favorites/{favorite_id}/').status_code,
            204,
        )

    def test_checkout_charges_discounted_price_and_creates_order(self):
        response = self.checkout(total_price='0.01', user=self.other.pk, status='received')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['total_price'], '180.02')
        self.assertEqual(response.data['status'], 'paid')
        self.assertEqual(response.data['items'][0]['price'], '90.01')
        self.assertEqual(response.data['payment']['status'], 'paid')
        self.assertEqual(response.data['delivery']['status'], 'pending')
        order = Order.objects.get(pk=response.data['id'])
        self.assertEqual(order.user, self.customer)
        self.wallet.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('819.98'))
        self.assertEqual(self.product.stock, 8)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 0)
        self.assertEqual(Payment.objects.get(order=order).amount, Decimal('180.02'))
        operation = WalletTransaction.objects.get(order=order)
        self.assertEqual(operation.type, 'purchase')
        self.assertEqual(operation.amount, Decimal('180.02'))
        self.assertEqual(Delivery.objects.filter(order=order).count(), 1)

    def test_checkout_cannot_charge_same_cart_twice(self):
        self.assertEqual(self.checkout().status_code, 201)
        self.assertEqual(self.checkout().status_code, 400)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('819.98'))
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(WalletTransaction.objects.filter(type='purchase').count(), 1)

    def test_checkout_with_insufficient_balance_preserves_cart_and_stock(self):
        self.wallet.balance = Decimal('1.00')
        self.wallet.save()
        response = self.checkout()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['code'], 'insufficient_balance')
        self.wallet.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1.00'))
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 1)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(Payment.objects.exists())

    def test_checkout_with_insufficient_stock_does_not_charge_wallet(self):
        self.product.stock = 1
        self.product.save()
        response = self.checkout()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['code'], 'out_of_stock')
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))
        self.assertFalse(Order.objects.exists())

    def test_checkout_rejects_inactive_product(self):
        self.product.is_active = False
        self.product.save()
        self.assertEqual(self.checkout().status_code, 400)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))

    def test_checkout_rolls_back_debit_when_stock_changes(self):
        with patch('customers.views.Product.objects.filter') as products:
            products.return_value.update.return_value = 0
            response = self.checkout()
        self.assertEqual(response.status_code, 400)
        self.wallet.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.wallet.balance, Decimal('1000.00'))
        self.assertEqual(self.product.stock, 10)
        self.assertEqual(self.cart.cartitem_set.count(), 1)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(WalletTransaction.objects.exists())

    def test_orders_are_private_and_cannot_be_edited(self):
        response = self.checkout()
        order_id = response.data['id']
        self.assertEqual(self.client.patch(f'/customers/orders/{order_id}/', {
            'total_price': '0.01', 'status': 'received',
        }, format='json').status_code, 405)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get('/customers/orders/').data['count'], 0)
        self.assertEqual(self.client.get(f'/customers/orders/{order_id}/').status_code, 404)
        self.assertEqual(
            self.client.post(f'/customers/orders/{order_id}/receive/').status_code,
            404,
        )

    def test_product_reviews_require_purchase_and_are_visible_under_product(self):
        payload = {'product_id': self.product.pk, 'rating': 5, 'comment': 'Good phone'}
        self.assertEqual(self.client.post(
            '/customers/reviews/', payload, format='json',
        ).status_code, 400)
        self.assertEqual(self.checkout().status_code, 201)
        response = self.client.post('/customers/reviews/', {
            **payload, 'user': self.other.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        review_id = response.data['id']
        self.assertEqual(Review.objects.get(pk=review_id).user, self.customer)
        response = self.client.get(f'/api/products/{self.product.pk}/')
        self.assertEqual(response.data['reviews'][0]['comment'], 'Good phone')
        self.assertEqual(response.data['reviews'][0]['user'], 'buyer')
        self.assertEqual(self.client.post(
            '/customers/reviews/', payload, format='json',
        ).status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(f'/customers/reviews/{review_id}/', {
            'comment': 'Changed',
        }, format='json').status_code, 404)

    def test_review_rating_must_be_from_one_to_five(self):
        self.checkout()
        for rating in (0, 6):
            self.assertEqual(self.client.post('/customers/reviews/', {
                'product_id': self.product.pk, 'rating': rating,
            }, format='json').status_code, 400)

    def test_customer_routes_require_authentication(self):
        self.client.force_authenticate(None)
        for url in (
            '/customers/wallet/', '/customers/wallet/history/', '/customers/cart/',
            '/customers/orders/', '/customers/favorites/', '/customers/reviews/',
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)

    def test_anonymous_swagger_has_separate_customer_and_courier_actions(self):
        self.client.force_authenticate(None)
        response = self.client.get('/swagger/?format=openapi')
        self.assertEqual(response.status_code, 200)
        paths = response.data['paths']
        for path in (
            '/customers/wallet/top-up/', '/customers/checkout/',
            '/customers/orders/{id}/receive/',
            '/couriers/deliveries/{id}/deliver/',
        ):
            self.assertIn(path, paths)
        self.assertEqual(
            paths['/customers/wallet/top-up/']['post']['parameters'][0]['in'],
            'body',
        )
        order = response.data['definitions']['Order']['properties']
        self.assertEqual(order['items']['type'], 'array')
        self.assertIn('received', order['status']['enum'])
        for name in ('payment', 'delivery'):
            with self.subTest(name=name):
                self.assertEqual(order[name]['type'], 'object')
                self.assertTrue(order[name]['x-nullable'])
        self.assertIn('400', paths['/customers/checkout/']['post']['responses'])
