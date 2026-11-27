from django.contrib.auth import get_user_model
from rest_framework.test import APIClient, APITestCase

from marketplace.models import Shop

from .models import Profile


User = get_user_model()


class RegistrationTests(APITestCase):
    def test_customer_registers_and_logs_in_without_a_shop(self):
        response = self.client.post('/account/register/', {
            'username': 'customer',
            'email': 'customer@example.com',
            'password': 'CustomerPassword123!',
            'role': 'admin',
            'is_active': False,
        }, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertNotIn('password', response.data)
        user = User.objects.get(username='customer')
        self.assertTrue(user.check_password('CustomerPassword123!'))
        self.assertEqual(user.role, 'customer')
        self.assertTrue(user.is_active)
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertFalse(Shop.objects.filter(owner=user).exists())

        response = self.client.post('/account/login/', {
            'username': 'customer',
            'password': 'CustomerPassword123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}",
        )

        self.assertEqual(self.client.get('/api/products/').status_code, 200)
        current_user = self.client.get('/account/me/')
        self.assertEqual(current_user.status_code, 200)
        self.assertEqual(current_user.data['id'], user.pk)
        self.assertEqual(current_user.data['role'], 'customer')
        self.assertFalse(current_user.data['has_shop'])
        self.assertTrue(current_user.data['can_join_couriers'])
        profile = self.client.get('/account/profile/')
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data['user'], 'customer')
        self.assertFalse(Shop.objects.filter(owner=user).exists())

    def test_current_user_reports_actual_role_independently_of_shop_ownership(self):
        self.assertEqual(self.client.get('/account/me/').status_code, 401)
        seller = User.objects.create_user(
            username='seller', email='seller@example.com', role=User.Role.SELLER,
        )
        self.client.force_authenticate(seller)
        response = self.client.get('/account/me/')
        self.assertEqual(response.data['role'], 'seller')
        self.assertFalse(response.data['has_shop'])
        Shop.objects.create(owner=seller, name='Closed shop', is_active=False)
        response = self.client.get('/account/me/')
        self.assertTrue(response.data['has_shop'])
        self.assertFalse(response.data['can_join_couriers'])


class AdminUserTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username='admin', email='admin@example.com',
            password='AdminPassword123!', role=User.Role.ADMIN,
            is_staff=True,
        )
        cls.customer = User.objects.create_user(
            username='customer', email='customer@example.com',
            password='CustomerPassword123!',
        )

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def test_only_admin_can_list_users_and_assign_roles(self):
        response = self.client.get('/account/users/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 2)
        self.assertNotIn('password', response.data['results'][0])

        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get('/account/users/').status_code, 403)
        response = self.client.patch(
            f'/account/users/{self.customer.pk}/',
            {'role': 'admin'}, format='json',
        )
        self.assertEqual(response.status_code, 403)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, 'customer')
        self.assertFalse(self.customer.is_staff)

    def test_admin_can_assign_all_four_roles(self):
        for role in ('seller', 'courier', 'admin', 'customer'):
            with self.subTest(role=role):
                response = self.client.patch(
                    f'/account/users/{self.customer.pk}/',
                    {'role': role}, format='json',
                )
                self.assertEqual(response.status_code, 200)
                self.customer.refresh_from_db()
                self.assertEqual(self.customer.role, role)
                self.assertEqual(self.customer.is_staff, role == 'admin')

    def test_unknown_roles_are_rejected(self):
        response = self.client.patch(
            f'/account/users/{self.customer.pk}/',
            {'role': 'owner'}, format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, 'customer')

    def test_shop_owner_cannot_be_assigned_courier_role(self):
        for is_active in (True, False):
            with self.subTest(is_active=is_active):
                shop = Shop.objects.create(
                    owner=self.customer, name='Owned shop', is_active=is_active,
                )
                response = self.client.patch(
                    f'/account/users/{self.customer.pk}/',
                    {'role': 'courier'}, format='json',
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn('role', response.data)
                self.customer.refresh_from_db()
                self.assertEqual(self.customer.role, 'customer')
                self.assertFalse(self.customer.is_staff)
                shop.delete()

    def test_role_changes_take_effect_for_existing_access_token(self):
        customer_client = APIClient()
        response = customer_client.post('/account/login/', {
            'username': 'customer', 'password': 'CustomerPassword123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        customer_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.data['access']}",
        )
        self.assertEqual(customer_client.get('/api/stats/').status_code, 403)

        self.client.patch(
            f'/account/users/{self.customer.pk}/',
            {'role': 'admin'}, format='json',
        )
        self.assertEqual(customer_client.get('/api/stats/').status_code, 200)

        self.client.patch(
            f'/account/users/{self.customer.pk}/',
            {'role': 'customer'}, format='json',
        )
        self.assertEqual(customer_client.get('/api/stats/').status_code, 403)

    def test_admin_can_deactivate_account_with_existing_token(self):
        customer_client = APIClient()
        login = customer_client.post('/account/login/', {
            'username': 'customer', 'password': 'CustomerPassword123!',
        }, format='json')
        customer_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['access']}",
        )
        response = self.client.patch(
            f'/account/users/{self.customer.pk}/',
            {'is_active': False}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(customer_client.get('/account/profile/').status_code, 401)
