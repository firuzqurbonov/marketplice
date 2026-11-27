from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from marketplace.models import Category, Delivery, Order, Payment, Product, Shop

from .models import CourierProfile, CourierReview


User = get_user_model()


class CourierTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user(
            username='buyer', email='buyer@example.com',
        )
        cls.other_customer = User.objects.create_user(
            username='other', email='other@example.com',
        )
        cls.courier = User.objects.create_user(
            username='courier', email='courier@example.com', role='courier',
        )
        cls.other_courier = User.objects.create_user(
            username='second', email='second@example.com', role='courier',
        )
        cls.profile = CourierProfile.objects.create(user=cls.courier)
        CourierProfile.objects.create(user=cls.other_courier)
        cls.admin = User.objects.create_user(
            username='admin', email='admin@example.com', role='admin', is_staff=True,
        )
        cls.shop = Shop.objects.create(owner=cls.admin, name='Shop')
        cls.category = Category.objects.create(shop=cls.shop, name='Phones')
        cls.product = Product.objects.create(
            shop=cls.shop, category=cls.category, name='Phone',
            description='Phone', price='20.00', stock=1,
        )
        cls.order = Order.objects.create(
            user=cls.customer, status='paid', total_price='20.00',
            address='Dushanbe', phone='+992900000000',
        )
        Payment.objects.create(order=cls.order, amount='20.00', method='wallet', status='paid')
        cls.delivery = Delivery.objects.create(order=cls.order)

    def setUp(self):
        self.client.force_authenticate(self.courier)

    def accept(self):
        return self.client.post(f'/couriers/deliveries/{self.delivery.pk}/accept/')

    def deliver(self):
        return self.client.post(f'/couriers/deliveries/{self.delivery.pk}/deliver/')

    def receive(self):
        self.client.force_authenticate(self.customer)
        return self.client.post(f'/customers/orders/{self.order.pk}/receive/')

    def test_courier_can_set_availability_and_customer_can_see_it(self):
        response = self.client.patch('/couriers/profile/', {
            'is_available': False,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['is_available'])
        self.client.force_authenticate(self.customer)
        response = self.client.get('/couriers/?is_available=false')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['user']['username'], 'courier')
        self.assertEqual(self.client.patch('/couriers/profile/', {
            'is_available': True,
        }, format='json').status_code, 403)

    def test_accept_assigns_delivery_and_marks_courier_busy(self):
        pending = self.client.get('/couriers/deliveries/').data['results'][0]
        self.assertEqual(pending['allowed_actions'], ['accept'])
        response = self.accept()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['courier'], 'courier')
        self.assertEqual(response.data['status'], 'in_transit')
        self.assertEqual(response.data['allowed_actions'], ['deliver'])
        self.profile.refresh_from_db()
        self.order.refresh_from_db()
        self.assertFalse(self.profile.is_available)
        self.assertEqual(self.order.status, 'shipping')
        self.assertEqual(self.client.patch('/couriers/profile/', {
            'is_available': True,
        }, format='json').status_code, 400)

    def test_busy_courier_cannot_take_delivery(self):
        self.profile.is_available = False
        self.profile.save()
        self.assertEqual(self.accept().status_code, 400)
        self.delivery.refresh_from_db()
        self.order.refresh_from_db()
        self.assertIsNone(self.delivery.courier)
        self.assertEqual(self.order.status, 'paid')

    def test_delivery_cannot_be_taken_twice_or_by_two_couriers(self):
        self.assertEqual(self.accept().status_code, 200)
        self.assertEqual(self.accept().status_code, 404)
        self.client.force_authenticate(self.other_courier)
        self.assertEqual(self.accept().status_code, 404)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.courier, self.courier)
        profile = CourierProfile.objects.get(user=self.other_courier)
        self.assertTrue(profile.is_available)

    def test_courier_cannot_take_second_active_delivery(self):
        self.assertEqual(self.accept().status_code, 200)
        order = Order.objects.create(
            user=self.other_customer, status='paid', total_price='20.00',
            address='Address', phone='123',
        )
        second_delivery = Delivery.objects.create(order=order)
        response = self.client.post(f'/couriers/deliveries/{second_delivery.pk}/accept/')
        self.assertEqual(response.status_code, 400)
        second_delivery.refresh_from_db()
        self.assertIsNone(second_delivery.courier)

    def test_only_assigned_courier_can_mark_delivered(self):
        self.assertEqual(self.deliver().status_code, 404)
        self.assertEqual(self.accept().status_code, 200)
        self.client.force_authenticate(self.other_courier)
        self.assertEqual(self.deliver().status_code, 404)
        self.client.force_authenticate(self.courier)
        response = self.deliver()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'delivered')
        self.assertIsNotNone(response.data['delivered_at'])
        self.profile.refresh_from_db()
        self.order.refresh_from_db()
        self.assertTrue(self.profile.is_available)
        self.assertEqual(self.order.status, 'delivered')
        self.assertEqual(self.deliver().status_code, 404)

    def test_customer_confirms_receipt_only_after_courier_delivery(self):
        response = self.receive()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['code'], 'order_not_delivered')
        self.client.force_authenticate(self.courier)
        self.assertEqual(self.accept().status_code, 200)
        self.assertEqual(self.deliver().status_code, 200)
        self.client.force_authenticate(self.other_customer)
        self.assertEqual(self.client.post(
            f'/customers/orders/{self.order.pk}/receive/',
        ).status_code, 404)
        response = self.receive()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'received')
        self.assertEqual(response.data['allowed_actions'], ['review_courier'])
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'received')

    def test_review_of_courier_requires_received_order(self):
        payload = {'delivery_id': self.delivery.pk, 'rating': 5, 'comment': 'On time'}
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.post(
            '/customers/courier-reviews/', payload, format='json',
        ).status_code, 400)
        self.client.force_authenticate(self.courier)
        self.accept()
        self.deliver()
        self.assertEqual(self.receive().status_code, 200)
        response = self.client.post('/customers/courier-reviews/', payload, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['courier'], 'courier')
        self.assertEqual(response.data['delivery_id'], self.delivery.pk)
        own_reviews = self.client.get('/customers/courier-reviews/').data['results']
        self.assertEqual(own_reviews[0]['delivery_id'], self.delivery.pk)
        review_id = response.data['id']
        self.assertEqual(self.client.post(
            '/customers/courier-reviews/', payload, format='json',
        ).status_code, 400)
        self.assertEqual(CourierReview.objects.count(), 1)
        self.client.force_authenticate(self.courier)
        reviews = self.client.get(f'/couriers/reviews/?courier={self.courier.pk}')
        self.assertEqual(reviews.data['count'], 1)
        self.assertEqual(reviews.data['results'][0]['comment'], 'On time')
        profile = self.client.get('/couriers/profile/')
        self.assertEqual(profile.data['average_rating'], 5)
        self.assertEqual(self.client.patch(f'/customers/courier-reviews/{review_id}/', {
            'rating': 1,
        }, format='json').status_code, 404)

    def test_other_customer_cannot_review_someone_elses_delivery(self):
        self.accept()
        self.deliver()
        self.receive()
        self.client.force_authenticate(self.other_customer)
        response = self.client.post('/customers/courier-reviews/', {
            'delivery_id': self.delivery.pk, 'rating': 5,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CourierReview.objects.exists())

    def test_only_courier_role_can_accept_and_deliver(self):
        for user in (self.customer, self.admin):
            self.client.force_authenticate(user)
            self.assertEqual(self.accept().status_code, 403)
            self.assertEqual(self.deliver().status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.accept().status_code, 401)

    def test_courier_role_cannot_be_removed_during_delivery(self):
        self.assertEqual(self.accept().status_code, 200)
        self.client.force_authenticate(self.admin)
        response = self.client.patch(f'/account/users/{self.courier.pk}/', {
            'role': 'customer',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.courier.refresh_from_db()
        self.assertEqual(self.courier.role, 'courier')

    def test_admin_role_assignment_creates_courier_profile(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(f'/account/users/{self.other_customer.pk}/', {
            'role': 'courier',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(CourierProfile.objects.filter(
            user=self.other_customer, is_available=True,
        ).exists())

    def test_customer_can_join_using_existing_token_and_get_courier_access(self):
        self.client.force_authenticate(None)
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {AccessToken.for_user(self.customer)}',
        )
        self.assertEqual(self.client.get('/couriers/profile/').status_code, 403)
        response = self.client.post('/couriers/join/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['is_available'])
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.COURIER)
        self.assertFalse(self.customer.is_staff)
        self.assertFalse(self.customer.is_superuser)
        self.assertEqual(self.client.get('/couriers/profile/').status_code, 200)
        self.assertEqual(self.client.get('/couriers/deliveries/').status_code, 200)
        self.assertEqual(self.client.post('/api/shops/', {
            'name': 'Forbidden shop',
        }, format='json').status_code, 400)

    def test_shop_owner_cannot_join_even_with_inactive_shop(self):
        self.client.force_authenticate(self.customer)
        for is_active in (True, False):
            with self.subTest(is_active=is_active):
                shop = Shop.objects.create(
                    owner=self.customer, name='Owned shop', is_active=is_active,
                )
                self.assertEqual(self.client.post('/couriers/join/').status_code, 400)
                self.customer.refresh_from_db()
                self.assertEqual(self.customer.role, User.Role.CUSTOMER)
                self.assertFalse(CourierProfile.objects.filter(user=self.customer).exists())
                shop.delete()

    def test_join_can_only_change_current_user_to_courier(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/couriers/join/', {
            'user_id': self.other_customer.pk, 'role': 'admin', 'is_staff': True,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.customer.refresh_from_db()
        self.other_customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.COURIER)
        self.assertFalse(self.customer.is_staff)
        self.assertEqual(self.other_customer.role, User.Role.CUSTOMER)

    def test_join_is_idempotent_and_does_not_reset_busy_status(self):
        self.profile.is_available = False
        self.profile.save()
        for _ in range(2):
            response = self.client.post('/couriers/join/')
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.data['is_available'])
        self.assertEqual(CourierProfile.objects.filter(user=self.courier).count(), 1)

    def test_administrator_cannot_accidentally_demote_self_by_joining(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post('/couriers/join/').status_code, 400)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.ADMIN)
        self.assertTrue(self.admin.is_staff)

    def test_join_requires_authentication(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post('/couriers/join/').status_code, 401)
