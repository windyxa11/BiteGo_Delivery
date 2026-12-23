import unittest
from app import app
from database import get_direct_db
from seed_data import seed_database


class BiteGoTestCase(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()
        seed_database(reset=True)

    def test_01_index_page(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Bite'.encode('utf-8'), res.data)
        self.assertIn('Доставка їжі'.encode('utf-8'), res.data)

    def test_02_restaurants_and_filtering(self):
        res = self.client.get('/restaurants?category=pizza')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Napoli Pizza'.encode('utf-8'), res.data)

        res_free = self.client.get('/restaurants?free=1')
        self.assertEqual(res_free.status_code, 200)
        self.assertIn('BiteMarket Express'.encode('utf-8'), res_free.data)

    def test_03_restaurant_detail(self):
        res = self.client.get('/restaurant/1')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Burger Club'.encode('utf-8'), res.data)
        self.assertIn('Дабл Чізбургер Prime'.encode('utf-8'), res.data)

    def test_04_cart_promo_and_checkout(self):
        # Add item via AJAX
        add_res = self.client.post(
            '/cart/add',
            data={'item_id': 1, 'qty': 2},
            headers={'X-Requested-With': 'XMLHttpRequest'}
        )
        self.assertEqual(add_res.status_code, 200)
        self.assertTrue(add_res.get_json()['ok'])
        self.assertEqual(add_res.get_json()['cart_count'], 2)

        # Apply promo code BITE20
        promo_res = self.client.post('/cart/promo', data={'promo_code': 'BITE20'}, follow_redirects=True)
        self.assertEqual(promo_res.status_code, 200)
        self.assertIn('BITE20'.encode('utf-8'), promo_res.data)

        # Checkout
        checkout_res = self.client.post('/cart', data={
            'full_name': 'Тестовий Клієнт',
            'phone': '+38 (067) 999-00-11',
            'email': 'test@bitego.ua',
            'delivery_address': 'м. Дніпро, вул. Тестова, 10',
            'payment_method': 'card',
            'tip_amount': '20',
            'notes': 'Тестове замовлення'
        }, follow_redirects=True)
        self.assertEqual(checkout_res.status_code, 200)
        self.assertIn('успішно оформлено'.encode('utf-8'), checkout_res.data)

        conn = get_direct_db()
        order = conn.execute(
            "SELECT status, promo_code, tip_amount FROM orders WHERE notes = 'Тестове замовлення'"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(order)
        self.assertEqual(order['status'], 'pending')
        self.assertEqual(order['promo_code'], 'BITE20')
        self.assertEqual(order['tip_amount'], 20.0)

    def test_05_auth_and_staff_orders(self):
        # Verify orders start empty
        conn = get_direct_db()
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        conn.close()
        self.assertEqual(count, 0)

        # Protected route redirects to login
        res = self.client.get('/orders', follow_redirects=True)
        self.assertIn('авторизуйтесь у системі'.encode('utf-8'), res.data)

        # Login as admin
        login_res = self.client.post('/login', data={
            'username': 'admin',
            'password': 'admin123'
        }, follow_redirects=True)
        self.assertEqual(login_res.status_code, 200)
        self.assertIn('Журнал замовлень доставки'.encode('utf-8'), login_res.data)

    def test_06_reviews_require_auth(self):
        # Guest cannot post a review
        guest_post = self.client.post('/reviews', data={
            'rating': 5,
            'comment': 'Гість пробує залишити відгук'
        }, follow_redirects=True)
        self.assertIn('потрібно увійти або зареєструватися'.encode('utf-8'), guest_post.data)

        # Register regular user
        reg = self.client.post('/register', data={
            'username': 'reviewer1',
            'full_name': 'Олена Тестова',
            'password': 'password123'
        }, follow_redirects=True)
        self.assertEqual(reg.status_code, 200)

        # Login as regular user
        self.client.post('/login', data={
            'username': 'reviewer1',
            'password': 'password123'
        })

        # Regular user cannot access staff dashboard
        staff_res = self.client.get('/orders', follow_redirects=True)
        self.assertIn('лише адміністраторам'.encode('utf-8'), staff_res.data)

        # Regular user can post review
        rev = self.client.post('/reviews', data={
            'restaurant_id': 1,
            'rating': 5,
            'comment': 'Все супер смачно і швидко!'
        }, follow_redirects=True)
        self.assertEqual(rev.status_code, 200)
        self.assertIn('Все супер смачно і швидко!'.encode('utf-8'), rev.data)


if __name__ == '__main__':
    unittest.main(verbosity=2)
