from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import Brand, Category, Product, Shop


User = get_user_model()


class MarketplaceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user(
            username='seller', email='seller@example.com',
            password='SellerPassword123!',
        )
        cls.customer = User.objects.create_user(
            username='customer', email='customer@example.com',
            password='CustomerPassword123!',
        )
        cls.shop = Shop.objects.create(owner=cls.seller, name='Phone shop')
        cls.category = Category.objects.create(shop=cls.shop, name='Phones')
        cls.brand = Brand.objects.create(name='Samsung')
        cls.product = Product.objects.create(
            shop=cls.shop, category=cls.category, brand=cls.brand,
            name='Phone', description='128 GB', price='3300.00', stock=10,
        )
        cls.hidden_product = Product.objects.create(
            shop=cls.shop, category=cls.category, name='Hidden phone',
            description='Draft', price='100.00', is_active=False,
        )
        cls.hidden_shop = Shop.objects.create(
            owner=cls.seller, name='Closed shop', is_active=False,
        )
        cls.hidden_category = Category.objects.create(
            shop=cls.hidden_shop, name='Hidden category',
        )
        cls.closed_shop_product = Product.objects.create(
            shop=cls.hidden_shop, category=cls.hidden_category,
            name='Closed shop phone', description='Phone', price='50.00',
        )

    def setUp(self):
        self.client.force_authenticate(self.customer)

    def test_customer_without_a_shop_sees_catalogue_and_nested_names(self):
        response = self.client.get('/api/products/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        product = response.data['results'][0]
        self.assertEqual(product['shop']['name'], 'Phone shop')
        self.assertEqual(product['shop']['owner'], 'seller')
        self.assertEqual(product['category']['name'], 'Phones')
        self.assertEqual(product['category']['shop']['name'], 'Phone shop')
        self.assertEqual(product['brand']['name'], 'Samsung')
        self.assertNotIn('shop_id', product)
        self.assertNotIn('category_id', product)
        self.assertNotIn('brand_id', product)
        self.assertNotIn('email', product['shop'])
        self.assertFalse(Shop.objects.filter(owner=self.customer).exists())

        shops = self.client.get('/api/shops/')
        self.assertEqual(shops.data['count'], 1)
        categories = self.client.get('/api/categories/')
        self.assertEqual(categories.data['count'], 1)
        self.assertEqual(
            self.client.get(f'/api/products/{self.product.pk}/').status_code,
            200,
        )
        for product in (self.hidden_product, self.closed_shop_product):
            self.assertEqual(
                self.client.get(f'/api/products/{product.pk}/').status_code,
                404,
            )

    def test_customer_can_optionally_open_shop_and_manage_product(self):
        response = self.client.post('/api/shops/', {
            'name': 'My shop', 'owner': self.seller.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        shop = Shop.objects.get(pk=response.data['id'])
        self.assertEqual(shop.owner, self.customer)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.SELLER)

        response = self.client.post('/api/categories/', {
            'shop_id': shop.pk, 'name': 'Accessories',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        category_id = response.data['id']

        response = self.client.post('/api/products/', {
            'shop_id': shop.pk, 'category_id': category_id,
            'name': 'Case', 'description': 'Phone case', 'price': '25.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['category']['name'], 'Accessories')
        self.assertIsNone(response.data['brand'])
        product_id = response.data['id']

        response = self.client.patch(f'/api/products/{product_id}/', {
            'price': '20.00',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['price'], '20.00')
        self.assertEqual(
            self.client.delete(f'/api/products/{product_id}/').status_code,
            204,
        )

    def test_customer_cannot_modify_another_sellers_records(self):
        for resource, instance in (
            ('shops', self.shop),
            ('categories', self.category),
            ('products', self.product),
        ):
            url = f'/api/{resource}/{instance.pk}/'
            with self.subTest(resource=resource):
                self.assertEqual(
                    self.client.patch(url, {'name': 'Changed'}, format='json').status_code,
                    404,
                )
                self.assertEqual(self.client.delete(url).status_code, 404)

    def test_customer_cannot_create_records_in_another_shop(self):
        response = self.client.post('/api/categories/', {
            'shop_id': self.shop.pk, 'name': 'Foreign category',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('shop_id', response.data)

        response = self.client.post('/api/products/', {
            'shop_id': self.shop.pk, 'category_id': self.category.pk,
            'name': 'Foreign product', 'description': 'Phone', 'price': '1.00',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('shop_id', response.data)

    def test_product_category_must_belong_to_its_shop(self):
        shop = Shop.objects.create(owner=self.customer, name='My shop')
        response = self.client.post('/api/products/', {
            'shop_id': shop.pk, 'category_id': self.category.pk,
            'name': 'Case', 'description': 'Phone case', 'price': '25.00',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('category_id', response.data)

    def test_seller_can_see_and_edit_own_inactive_product(self):
        self.client.force_authenticate(self.seller)
        response = self.client.get(f'/api/products/{self.hidden_product.pk}/')
        self.assertEqual(response.status_code, 200)
        response = self.client.patch(
            f'/api/products/{self.hidden_product.pk}/',
            {'is_active': True}, format='json',
        )
        self.assertEqual(response.status_code, 200)

    def test_deleting_shop_with_products_returns_validation_error(self):
        self.client.force_authenticate(self.seller)
        response = self.client.delete(f'/api/shops/{self.shop.pk}/')
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Shop.objects.filter(pk=self.shop.pk).exists())

    def test_catalog_server_filters_and_sorts_discounted_prices(self):
        self.client.force_authenticate(self.seller)
        half_cent = Product.objects.create(
            shop=self.shop, category=self.category,
            name='Товар уценённый', description='One', price='0.29',
            discount=50, stock=1,
        )
        cheaper = Product.objects.create(
            shop=self.shop, category=self.category,
            name='Товар дешёвый', description='Two', price='0.14', stock=1,
        )
        Product.objects.create(
            shop=self.shop, category=self.category,
            name='Товар без остатка', description='Three', price='0.10', stock=0,
        )
        response = self.client.get('/api/products/', {
            'catalog': 'true', 'category': self.category.pk, 'shop': self.shop.pk,
            'in_stock': 'true', 'search': 'ТОВАР', 'ordering': 'effective_price,id',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item['id'] for item in response.data['results']],
            [cheaper.pk, half_cent.pk],
        )
        catalog = self.client.get('/api/products/?catalog=true')
        self.assertNotIn(self.hidden_product.pk, [item['id'] for item in catalog.data['results']])

    def test_swagger_schema_supports_the_nested_serializers(self):
        response = self.client.get('/swagger/?format=openapi')
        self.assertEqual(response.status_code, 200)
        self.assertIn('/api/products/', response.data['paths'])
        filters = response.data['paths']['/api/products/']['get']['parameters']
        self.assertTrue({'shop', 'category', 'catalog', 'in_stock'} <= {entry['name'] for entry in filters})


class MarketplaceAdminTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username='admin', email='admin@example.com',
            password='AdminPassword123!', role=User.Role.ADMIN, is_staff=True,
        )
        cls.seller = User.objects.create_user(
            username='seller', email='seller@example.com',
            password='SellerPassword123!', role=User.Role.SELLER,
        )
        cls.customer = User.objects.create_user(
            username='customer', email='customer@example.com',
            password='CustomerPassword123!',
        )
        cls.shop = Shop.objects.create(owner=cls.seller, name='Seller shop')
        cls.category = Category.objects.create(shop=cls.shop, name='Phones')
        cls.product = Product.objects.create(
            shop=cls.shop, category=cls.category,
            name='Phone', description='Phone', price='100.00', stock=4,
        )
        cls.hidden_product = Product.objects.create(
            shop=cls.shop, category=cls.category,
            name='Hidden phone', description='Draft', price='50.00',
            stock=2, is_active=False,
        )
        cls.hidden_shop = Shop.objects.create(
            owner=cls.seller, name='Closed shop', is_active=False,
        )
        cls.hidden_category = Category.objects.create(
            shop=cls.hidden_shop, name='Closed shop category',
        )
        cls.closed_product = Product.objects.create(
            shop=cls.hidden_shop, category=cls.hidden_category,
            name='Closed shop phone', description='Phone',
            price='150.00', stock=3,
        )

    def setUp(self):
        self.client.force_authenticate(self.admin)

    def test_admin_can_see_all_products_shops_and_categories(self):
        for resource, count in (('products', 3), ('shops', 2), ('categories', 2)):
            with self.subTest(resource=resource):
                response = self.client.get(f'/api/{resource}/')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data['count'], count)

    def test_admin_can_edit_other_sellers_records(self):
        for resource, instance in (
            ('shops', self.shop),
            ('categories', self.category),
            ('products', self.hidden_product),
        ):
            with self.subTest(resource=resource):
                response = self.client.patch(
                    f'/api/{resource}/{instance.pk}/',
                    {'name': 'Admin changed'}, format='json',
                )
                self.assertEqual(response.status_code, 200)
                instance.refresh_from_db()
                self.assertEqual(instance.name, 'Admin changed')

    def test_admin_can_create_records_in_another_sellers_shop(self):
        response = self.client.post('/api/categories/', {
            'shop_id': self.shop.pk, 'name': 'Accessories',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        response = self.client.post('/api/products/', {
            'shop_id': self.shop.pk, 'category_id': response.data['id'],
            'name': 'Case', 'description': 'Phone case', 'price': '25.00',
        }, format='json')
        self.assertEqual(response.status_code, 201)

    def test_admin_still_cannot_mix_product_and_category_shops(self):
        response = self.client.post('/api/products/', {
            'shop_id': self.shop.pk, 'category_id': self.hidden_category.pk,
            'name': 'Phone', 'description': 'Phone', 'price': '25.00',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('category_id', response.data)

    def test_admin_can_delete_other_sellers_records_in_dependency_order(self):
        for product in (self.product, self.hidden_product):
            self.assertEqual(
                self.client.delete(f'/api/products/{product.pk}/').status_code,
                204,
            )
        self.assertEqual(
            self.client.delete(f'/api/categories/{self.category.pk}/').status_code,
            204,
        )
        self.assertEqual(
            self.client.delete(f'/api/shops/{self.shop.pk}/').status_code,
            204,
        )

    def test_admin_can_assign_shop_owner_and_customer_cannot(self):
        response = self.client.post('/api/shops/', {
            'name': 'Assigned shop', 'owner_id': self.customer.pk,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        shop = Shop.objects.get(pk=response.data['id'])
        self.assertEqual(shop.owner, self.customer)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.SELLER)

        self.client.force_authenticate(self.customer)
        response = self.client.patch(f'/api/shops/{shop.pk}/', {
            'owner_id': self.seller.pk,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        shop.refresh_from_db()
        self.assertEqual(shop.owner, self.customer)

    def test_admin_can_reassign_existing_shop(self):
        response = self.client.patch(f'/api/shops/{self.shop.pk}/', {
            'owner_id': self.customer.pk,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.owner, self.customer)

    def test_stats_counts_products_per_user_and_shop_without_duplicates(self):
        response = self.client.get('/api/stats/')
        self.assertEqual(response.status_code, 200)
        overall = response.data['overall']
        self.assertEqual(overall['users'], 3)
        self.assertEqual(overall['shops'], 2)
        self.assertEqual(overall['products'], 3)
        self.assertEqual(overall['active_products'], 1)
        self.assertEqual(overall['total_stock'], 9)
        self.assertEqual(overall['average_price'], 100)
        seller = next(
            row for row in response.data['per_user']
            if row['id'] == self.seller.pk
        )
        self.assertEqual(seller['shops_count'], 2)
        self.assertEqual(seller['products_count'], 3)
        shop = next(
            row for row in response.data['per_shop']
            if row['id'] == self.shop.pk
        )
        self.assertEqual(shop['products_count'], 2)
        self.assertEqual(shop['active_products_count'], 1)
        self.assertEqual(shop['total_stock'], 6)

    def test_customer_seller_and_courier_cannot_access_stats(self):
        for role in (User.Role.CUSTOMER, User.Role.SELLER, User.Role.COURIER):
            self.customer.role = role
            self.customer.save(update_fields=['role'])
            self.client.force_authenticate(self.customer)
            with self.subTest(role=role):
                self.assertEqual(self.client.get('/api/stats/').status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/stats/').status_code, 401)

    def test_only_admin_can_manage_brands(self):
        response = self.client.post('/api/brands/', {
            'name': 'Samsung',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        brand_id = response.data['id']

        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get('/api/brands/').status_code, 200)
        self.assertEqual(self.client.post('/api/brands/', {
            'name': 'Other',
        }, format='json').status_code, 403)
        self.assertEqual(
            self.client.delete(f'/api/brands/{brand_id}/').status_code,
            403,
        )

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.patch(f'/api/brands/{brand_id}/', {
            'name': 'Updated brand',
        }, format='json').status_code, 200)
        self.assertEqual(
            self.client.delete(f'/api/brands/{brand_id}/').status_code,
            204,
        )


class CourierShopRestrictionTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username='admin', email='admin@example.com',
            role=User.Role.ADMIN, is_staff=True,
        )
        cls.courier = User.objects.create_user(
            username='courier', email='courier@example.com', role=User.Role.COURIER,
        )
        cls.customer = User.objects.create_user(
            username='buyer', email='buyer@example.com',
        )
        cls.shop = Shop.objects.create(owner=cls.admin, name='Admin shop')

    def test_courier_cannot_create_shop_but_can_browse_catalogue(self):
        self.client.force_authenticate(self.courier)
        response = self.client.post('/api/shops/', {
            'name': 'Courier shop',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Shop.objects.filter(owner=self.courier).exists())
        self.courier.refresh_from_db()
        self.assertEqual(self.courier.role, User.Role.COURIER)
        self.assertEqual(self.client.get('/api/products/').status_code, 200)

    def test_admin_cannot_create_shop_for_courier(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/shops/', {
            'name': 'Assigned shop', 'owner_id': self.courier.pk,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('owner_id', response.data)
        self.assertFalse(Shop.objects.filter(owner=self.courier).exists())

    def test_admin_cannot_transfer_shop_to_courier(self):
        self.client.force_authenticate(self.admin)
        response = self.client.patch(f'/api/shops/{self.shop.pk}/', {
            'owner_id': self.courier.pk,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('owner_id', response.data)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.owner, self.admin)

    def test_customer_can_open_shop_and_then_cannot_become_courier(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/shops/', {
            'name': 'Buyer shop',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.SELLER)

        self.client.force_authenticate(self.admin)
        response = self.client.patch(f'/account/users/{self.customer.pk}/', {
            'role': 'courier',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.SELLER)
