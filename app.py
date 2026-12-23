import os
import re
from functools import wraps
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, jsonify
)
from werkzeug.security import check_password_hash, generate_password_hash
from database import get_db, close_db, init_db
from seed_data import seed_database

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'bitego-food-delivery-secret-2026')

app.teardown_appcontext(close_db)

# Initialize and seed database on first startup
with app.app_context():
    init_db()
    seed_database(reset=False)

# Promo codes dictionary
PROMO_CODES = {
    'BITE20': {'discount': 0.20, 'label': '-20% на все меню'},
    'GLOVO10': {'discount': 0.10, 'label': '-10% перше замовлення'},
    'FREESHIP': {'discount': 0.0, 'free_delivery': True, 'label': 'Безкоштовна доставка'},
}

STATUS_LABELS = {
    'pending': {'label': 'Нове', 'step': 1, 'badge': 'warning'},
    'confirmed': {'label': 'Прийнято', 'step': 1, 'badge': 'info'},
    'preparing': {'label': 'Готується', 'step': 2, 'badge': 'purple'},
    'delivering': {'label': 'Кур’єр у дорозі', 'step': 3, 'badge': 'primary'},
    'delivered': {'label': 'Доставлено', 'step': 4, 'badge': 'success'},
    'cancelled': {'label': 'Скасовано', 'step': 0, 'badge': 'danger'},
}

PAYMENT_LABELS = {
    'card': 'Картка онлайн',
    'apple_pay': 'Apple Pay / Google Pay',
    'cash': 'Готівкою кур’єру',
}

COURIERS = ['Андрій К.', 'Сергій М.', 'Ігор П.', 'Максим В.', 'Тарас Л.']

DNIPRO_ADDRESSES = [
    'м. Дніпро, просп. Дмитра Яворницького, 19',
    'м. Дніпро, просп. Дмитра Яворницького, 22',
    'м. Дніпро, просп. Дмитра Яворницького, 34',
    'м. Дніпро, просп. Дмитра Яворницького, 50',
    'м. Дніпро, просп. Дмитра Яворницького, 54',
    'м. Дніпро, просп. Дмитра Яворницького, 60',
    'м. Дніпро, просп. Дмитра Яворницького, 72',
    'м. Дніпро, просп. Дмитра Яворницького, 88',
    'м. Дніпро, просп. Дмитра Яворницького, 100',
    'м. Дніпро, просп. Дмитра Яворницького, 105',
    'м. Дніпро, вул. Короленка, 3',
    'м. Дніпро, вул. Короленка, 12',
    'м. Дніпро, вул. Січових Стрільців, 18',
    'м. Дніпро, вул. Січових Стрільців, 35',
    'м. Дніпро, вул. Старокозацька, 27',
    'м. Дніпро, вул. Старокозацька, 48',
    'м. Дніпро, Набережна Перемоги, 32',
    'м. Дніпро, Набережна Перемоги, 42',
    'м. Дніпро, Набережна Перемоги, 86',
    'м. Дніпро, Набережна Перемоги, 118',
    'м. Дніпро, вул. Барикадна, 9',
    'м. Дніпро, вул. Харківська, 7',
    'м. Дніпро, вул. Глінки, 2',
    'м. Дніпро, вул. Воскресенська, 14',
    'м. Дніпро, вул. Володимира Мономаха, 5',
    'м. Дніпро, вул. Князя Володимира Великого, 10',
    'м. Дніпро, просп. Науки (Гагаріна), 31',
    'м. Дніпро, просп. Науки (Гагаріна), 72',
    'м. Дніпро, просп. Науки (Гагаріна), 115',
    'м. Дніпро, просп. Олександра Поля, 16',
    'м. Дніпро, просп. Олександра Поля, 50',
    'м. Дніпро, просп. Слобожанський, 29',
    'м. Дніпро, просп. Слобожанський, 65',
    'м. Дніпро, вул. Титова, 18',
    'м. Дніпро, вул. Титова, 36',
    'м. Дніпро, вул. Робоча, 19',
    'м. Дніпро, вул. Робоча, 67',
    'м. Дніпро, вул. Михайла Грушевського, 12',
    'м. Дніпро, вул. Святослава Хороброго, 25',
    'м. Дніпро, вул. Шевченка, 37',
    'м. Дніпро, вул. Космічна, 17',
    'м. Дніпро, вул. Калинова, 49',
    'м. Дніпро, ж/м Тополя-1, буд. 15',
    'м. Дніпро, ж/м Тополя-2, буд. 28',
    'м. Дніпро, ж/м Перемога-4, просп. Героїв, 12',
    'м. Дніпро, ж/м Парус-2, вул. Метробудівська, 4',
    'м. Дніпро, ж/м Червоний Камінь, буд. 9',
]


def slugify(text):
    text = text.lower().strip()
    text = re.sub(r'[^a-zа-яіїєґ0-9\s-]', '', text)
    text = re.sub(r'[\s_-]+', '-', text)
    return text.strip('-') or 'restaurant'


def get_cart():
    return session.get('cart', {})


def save_cart(cart):
    session['cart'] = cart
    session.modified = True


def compute_cart_summary(db):
    cart = get_cart()
    items = []
    subtotal = 0.0
    restaurant = None
    restaurant_id = None

    if cart:
        ids = [int(k) for k in cart.keys()]
        placeholders = ','.join(['?'] * len(ids))
        rows = db.execute(
            f"""SELECT m.*, r.name AS restaurant_name, r.delivery_fee AS rest_delivery_fee,
                       r.delivery_time, r.min_order, r.slug AS restaurant_slug
                FROM menu_items m
                JOIN restaurants r ON m.restaurant_id = r.id
                WHERE m.id IN ({placeholders})""",
            ids
        ).fetchall()

        for row in rows:
            qty = int(cart.get(str(row['id']), 0))
            if qty <= 0:
                continue
            line_total = round(row['price'] * qty, 2)
            subtotal += line_total
            items.append({
                'id': row['id'],
                'name': row['name'],
                'price': row['price'],
                'weight': row['weight'],
                'image_url': row['image_url'],
                'quantity': qty,
                'line_total': line_total,
                'restaurant_id': row['restaurant_id'],
                'restaurant_name': row['restaurant_name'],
            })
            if restaurant_id is None:
                restaurant_id = row['restaurant_id']
                restaurant = {
                    'id': row['restaurant_id'],
                    'name': row['restaurant_name'],
                    'delivery_fee': row['rest_delivery_fee'],
                    'delivery_time': row['delivery_time'],
                    'min_order': row['min_order'],
                    'slug': row['restaurant_slug'],
                }

    subtotal = round(subtotal, 2)
    promo_code = session.get('promo_code', '').upper()
    promo_info = PROMO_CODES.get(promo_code) if promo_code else None

    delivery_fee = restaurant['delivery_fee'] if restaurant else 0.0
    discount_amount = 0.0

    if promo_info and items:
        if promo_info.get('free_delivery'):
            delivery_fee = 0.0
        if promo_info.get('discount', 0) > 0:
            discount_amount = round(subtotal * promo_info['discount'], 2)

    total = round(max(0.0, subtotal - discount_amount + delivery_fee), 2)
    total_count = sum(i['quantity'] for i in items)

    return {
        'items': items,
        'count': total_count,
        'restaurant': restaurant,
        'subtotal': subtotal,
        'delivery_fee': delivery_fee,
        'discount_amount': discount_amount,
        'promo_code': promo_code if promo_info else '',
        'promo_label': promo_info['label'] if promo_info else '',
        'total': total,
    }


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Будь ласка, увійдіть або зареєструйтесь, щоб продовжити.', 'warning')
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated


def staff_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Будь ласка, авторизуйтесь у системі.', 'warning')
            return redirect(url_for('login', next=request.path))
        if session.get('role') not in ('admin', 'manager'):
            flash('Цей розділ доступний лише адміністраторам.', 'warning')
            return redirect(url_for('reviews'))
        return f(*args, **kwargs)
    return decorated


@app.context_processor
def inject_globals():
    cart = get_cart()
    cart_count = sum(int(v) for v in cart.values()) if cart else 0
    return {
        'cart_count': cart_count,
        'delivery_address': session.get('delivery_address', ''),
        'current_user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'full_name': session.get('full_name'),
            'role': session.get('role'),
        } if 'user_id' in session else None,
        'status_labels': STATUS_LABELS,
        'payment_labels': PAYMENT_LABELS,
        'now_year': datetime.now().year,
    }


# ==================== PUBLIC ROUTES ====================

@app.route('/')
def index():
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY id").fetchall()
    top_restaurants = db.execute(
        """SELECT r.*, c.name AS category_name, c.icon AS category_icon
           FROM restaurants r
           JOIN categories c ON r.category_id = c.id
           WHERE r.is_open = 1
           ORDER BY r.rating DESC, r.reviews_count DESC
           LIMIT 6"""
    ).fetchall()
    popular_dishes = db.execute(
        """SELECT m.*, r.name AS restaurant_name, r.delivery_time
           FROM menu_items m
           JOIN restaurants r ON m.restaurant_id = r.id
           WHERE m.is_popular = 1 AND m.is_available = 1 AND r.is_open = 1
           ORDER BY m.id
           LIMIT 8"""
    ).fetchall()
    stats = {
        'restaurants': db.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0],
        'dishes': db.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0],
        'orders': db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        'avg_time': '24 хв',
    }
    return render_template(
        'index.html',
        categories=categories,
        top_restaurants=top_restaurants,
        popular_dishes=popular_dishes,
        stats=stats
    )


@app.route('/set-address', methods=['POST'])
def set_address():
    addr = request.form.get('address', '').strip()
    if addr:
        session['delivery_address'] = addr
        flash(f'Адресу доставки оновлено: {addr}', 'success')
    next_url = request.form.get('next') or url_for('restaurants')
    return redirect(next_url)


@app.route('/restaurants')
def restaurants():
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY id").fetchall()

    selected_cat = request.args.get('category', '').strip()
    query = request.args.get('q', '').strip()
    free_only = request.args.get('free', '') == '1'
    sort_by = request.args.get('sort', 'rating')

    sql = """
        SELECT r.*, c.name AS category_name, c.slug AS category_slug, c.icon AS category_icon
        FROM restaurants r
        JOIN categories c ON r.category_id = c.id
        WHERE 1=1
    """
    params = []

    if selected_cat:
        sql += " AND c.slug = ?"
        params.append(selected_cat)
    if query:
        sql += " AND (r.name LIKE ? OR r.description LIKE ? OR c.name LIKE ?)"
        like = f"%{query}%"
        params.extend([like, like, like])
    if free_only:
        sql += " AND r.delivery_fee = 0"

    if sort_by == 'fee':
        sql += " ORDER BY r.delivery_fee ASC, r.rating DESC"
    elif sort_by == 'reviews':
        sql += " ORDER BY r.reviews_count DESC"
    elif sort_by == 'min_order':
        sql += " ORDER BY r.min_order ASC"
    else:
        sql += " ORDER BY r.is_open DESC, r.rating DESC, r.reviews_count DESC"

    items = db.execute(sql, params).fetchall()
    return render_template(
        'restaurants.html',
        restaurants=items,
        categories=categories,
        selected_cat=selected_cat,
        query=query,
        free_only=free_only,
        sort_by=sort_by
    )


@app.route('/restaurant/<int:restaurant_id>')
def restaurant_detail(restaurant_id):
    db = get_db()
    restaurant = db.execute(
        """SELECT r.*, c.name AS category_name, c.icon AS category_icon, c.slug AS category_slug
           FROM restaurants r
           JOIN categories c ON r.category_id = c.id
           WHERE r.id = ?""",
        (restaurant_id,)
    ).fetchone()
    if not restaurant:
        return render_template('404.html'), 404

    menu = db.execute(
        """SELECT * FROM menu_items
           WHERE restaurant_id = ?
           ORDER BY is_popular DESC, category_tag ASC, id ASC""",
        (restaurant_id,)
    ).fetchall()

    # Group by category_tag
    grouped = {}
    for item in menu:
        grouped.setdefault(item['category_tag'], []).append(item)

    cart = get_cart()
    return render_template(
        'restaurant_detail.html',
        restaurant=restaurant,
        menu=menu,
        grouped=grouped,
        cart=cart
    )


# ==================== CART & CHECKOUT ====================

@app.route('/cart/add', methods=['POST'])
def cart_add():
    db = get_db()
    item_id = request.form.get('item_id', type=int)
    qty = request.form.get('qty', 1, type=int)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    item = db.execute(
        "SELECT m.*, r.name AS rest_name FROM menu_items m JOIN restaurants r ON m.restaurant_id = r.id WHERE m.id = ?",
        (item_id,)
    ).fetchone()

    if not item or not item['is_available']:
        if is_ajax:
            return jsonify({'ok': False, 'message': 'Страва тимчасово недоступна.'}), 404
        flash('Страва тимчасово недоступна.', 'danger')
        return redirect(request.referrer or url_for('restaurants'))

    cart = get_cart()
    # Ensure cart only has items from a single restaurant (just like Glovo)
    if cart:
        existing_ids = [int(k) for k in cart.keys()]
        first_row = db.execute(
            "SELECT restaurant_id FROM menu_items WHERE id = ?", (existing_ids[0],)
        ).fetchone()
        if first_row and first_row['restaurant_id'] != item['restaurant_id']:
            cart = {}
            if not is_ajax:
                flash(f'Кошик оновлено для нового закладу «{item["rest_name"]}».', 'info')

    key = str(item_id)
    cart[key] = max(1, int(cart.get(key, 0)) + max(1, qty))
    save_cart(cart)

    summary = compute_cart_summary(db)
    if is_ajax:
        return jsonify({
            'ok': True,
            'message': f'«{item["name"]}» додано до кошика',
            'cart_count': summary['count'],
            'total': summary['total'],
            'item_qty': cart[key]
        })

    flash(f'«{item["name"]}» додано до кошика!', 'success')
    return redirect(request.referrer or url_for('restaurant_detail', restaurant_id=item['restaurant_id']))


@app.route('/cart/update', methods=['POST'])
def cart_update():
    item_id = request.form.get('item_id', type=int)
    action = request.form.get('action', 'inc')
    cart = get_cart()
    key = str(item_id)

    if key in cart:
        if action == 'inc':
            cart[key] = int(cart[key]) + 1
        elif action == 'dec':
            cart[key] = int(cart[key]) - 1
            if cart[key] <= 0:
                del cart[key]
        elif action == 'remove':
            del cart[key]
        save_cart(cart)

    return redirect(url_for('cart_view'))


@app.route('/cart/clear', methods=['POST'])
def cart_clear():
    session.pop('cart', None)
    session.pop('promo_code', None)
    flash('Кошик очищено.', 'info')
    return redirect(url_for('cart_view'))


@app.route('/cart/promo', methods=['POST'])
def cart_promo():
    code = request.form.get('promo_code', '').strip().upper()
    if not code:
        session.pop('promo_code', None)
        flash('Промокод видалено.', 'info')
    elif code in PROMO_CODES:
        session['promo_code'] = code
        flash(f'Промокод {code} застосовано: {PROMO_CODES[code]["label"]}!', 'success')
    else:
        flash('Промокод не знайдено. Спробуйте BITE20, GLOVO10 або FREESHIP.', 'warning')
    return redirect(url_for('cart_view'))


@app.route('/cart', methods=['GET', 'POST'])
def cart_view():
    db = get_db()
    summary = compute_cart_summary(db)

    if request.method == 'POST':
        if not summary['items']:
            flash('Ваш кошик порожній. Додайте страви перед оформленням.', 'warning')
            return redirect(url_for('restaurants'))

        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('delivery_address', '').strip()
        payment_method = request.form.get('payment_method', 'card')
        tip_amount = request.form.get('tip_amount', 0.0, type=float)
        tip_amount = max(0.0, min(tip_amount, 500.0))
        notes = request.form.get('notes', '').strip()

        if not full_name or not phone or not address:
            flash('Заповніть ім’я, номер телефону та адресу доставки.', 'danger')
            return render_template('cart.html', summary=summary, promo_codes=PROMO_CODES)

        # Find or create client
        client = db.execute("SELECT id FROM clients WHERE phone = ?", (phone,)).fetchone()
        if client:
            client_id = client['id']
            db.execute(
                "UPDATE clients SET full_name = ?, address = ?, email = COALESCE(NULLIF(?, ''), email) WHERE id = ?",
                (full_name, address, email, client_id)
            )
        else:
            cur = db.execute(
                "INSERT INTO clients (full_name, phone, email, address) VALUES (?, ?, ?, ?)",
                (full_name, phone, email, address)
            )
            client_id = cur.lastrowid

        # Generate unique order number
        last_id = db.execute("SELECT COALESCE(MAX(id), 0) FROM orders").fetchone()[0] + 1
        order_number = f"BG-{datetime.now().year}-{last_id:03d}"
        grand_total = round(summary['total'] + tip_amount, 2)

        cur = db.execute(
            """INSERT INTO orders (
                order_number, restaurant_id, client_id, delivery_address, payment_method,
                subtotal, delivery_fee, discount_amount, tip_amount, total_price,
                promo_code, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
            (
                order_number, summary['restaurant']['id'], client_id, address, payment_method,
                summary['subtotal'], summary['delivery_fee'], summary['discount_amount'],
                tip_amount, grand_total, summary['promo_code'] or None, notes
            )
        )
        order_id = cur.lastrowid

        for it in summary['items']:
            db.execute(
                """INSERT INTO order_items (order_id, menu_item_id, item_name, unit_price, quantity, line_total)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (order_id, it['id'], it['name'], it['price'], it['quantity'], it['line_total'])
            )

        db.commit()
        session['delivery_address'] = address
        my_orders = session.get('my_orders', [])
        if order_number not in my_orders:
            my_orders.insert(0, order_number)
        session['my_orders'] = my_orders[:20]
        session.pop('cart', None)
        session.pop('promo_code', None)
        flash(f'Замовлення {order_number} успішно оформлено! Кур’єр вже скоро вирушить.', 'success')
        return redirect(url_for('track_order', order_number=order_number))

    return render_template('cart.html', summary=summary, promo_codes=PROMO_CODES)


@app.route('/api/addresses')
def api_addresses():
    q = request.args.get('q', '').strip().lower()
    db = get_db()
    pool = list(DNIPRO_ADDRESSES)
    for row in db.execute("SELECT DISTINCT address FROM restaurants").fetchall():
        if row['address'] and row['address'] not in pool:
            pool.append(row['address'])
    for row in db.execute("SELECT DISTINCT address FROM clients").fetchall():
        if row['address'] and row['address'] not in pool:
            pool.append(row['address'])

    if q:
        matches = [a for a in pool if q in a.lower()]
    else:
        matches = pool
    return jsonify(matches[:15])


@app.route('/track')
def track_order():
    db = get_db()
    order_number = request.args.get('order_number', '').strip().upper()
    order = None
    items = []

    if order_number:
        order = db.execute(
            """SELECT o.*, r.name AS restaurant_name, r.delivery_time, r.image_url AS rest_image,
                      c.full_name AS client_name, c.phone AS client_phone
               FROM orders o
               JOIN restaurants r ON o.restaurant_id = r.id
               JOIN clients c ON o.client_id = c.id
               WHERE UPPER(o.order_number) = ?""",
            (order_number,)
        ).fetchone()
        if order:
            items = db.execute(
                "SELECT * FROM order_items WHERE order_id = ?", (order['id'],)
            ).fetchall()
        else:
            flash(f'Замовлення з номером «{order_number}» не знайдено.', 'warning')

    my_order_numbers = session.get('my_orders', [])
    my_orders = []
    if my_order_numbers:
        placeholders = ','.join(['?'] * len(my_order_numbers))
        rows = db.execute(
            f"""SELECT o.order_number, o.status, o.total_price, o.delivery_address,
                       o.created_at, r.name AS restaurant_name
                FROM orders o
                JOIN restaurants r ON o.restaurant_id = r.id
                WHERE o.order_number IN ({placeholders})
                ORDER BY o.id DESC""",
            my_order_numbers
        ).fetchall()
        my_orders = rows

    return render_template(
        'track.html',
        order=order,
        items=items,
        order_number=order_number,
        my_orders=my_orders
    )


@app.route('/reviews', methods=['GET', 'POST'])
def reviews():
    db = get_db()
    if request.method == 'POST':
        if 'user_id' not in session:
            flash('Щоб залишити відгук, потрібно увійти або зареєструватися.', 'warning')
            return redirect(url_for('login', next=url_for('reviews')))

        rating = request.form.get('rating', 5, type=int)
        rating = max(1, min(rating, 5))
        restaurant_id = request.form.get('restaurant_id', type=int) or None
        comment = request.form.get('comment', '').strip()

        if len(comment) < 5:
            flash('Напишіть трохи детальніший відгук (мінімум 5 символів).', 'danger')
        else:
            db.execute(
                "INSERT INTO reviews (user_id, restaurant_id, rating, comment) VALUES (?, ?, ?, ?)",
                (session['user_id'], restaurant_id, rating, comment)
            )
            db.commit()
            flash('Дякуємо! Ваш відгук опубліковано.', 'success')
            return redirect(url_for('reviews'))

    all_reviews = db.execute(
        """SELECT rv.*, u.full_name AS author_name, r.name AS restaurant_name
           FROM reviews rv
           JOIN users u ON rv.user_id = u.id
           LEFT JOIN restaurants r ON rv.restaurant_id = r.id
           ORDER BY rv.id DESC"""
    ).fetchall()
    avg_rating = db.execute("SELECT COALESCE(AVG(rating), 0) FROM reviews").fetchone()[0]
    restaurants_list = db.execute("SELECT id, name FROM restaurants ORDER BY name").fetchall()
    return render_template(
        'reviews.html',
        reviews=all_reviews,
        avg_rating=avg_rating,
        restaurants_list=restaurants_list
    )


# ==================== AUTH ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            flash(f'Вітаємо, {user["full_name"]}!', 'success')
            next_url = request.args.get('next')
            if next_url:
                return redirect(next_url)
            if user['role'] in ('admin', 'manager'):
                return redirect(url_for('orders_list'))
            return redirect(url_for('reviews'))
        flash('Невірний логін або пароль.', 'danger')
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        full_name = request.form.get('full_name', '').strip()
        password = request.form.get('password', '')

        if not username or not full_name or len(password) < 4:
            flash('Заповніть усі поля (пароль мінімум 4 символи).', 'danger')
            return render_template('register.html')

        db = get_db()
        exists = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if exists:
            flash('Користувач із таким логіном вже існує.', 'warning')
            return render_template('register.html')

        db.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, 'user')",
            (username, generate_password_hash(password), full_name)
        )
        db.commit()
        flash('Акаунт успішно створено! Увійдіть, щоб залишати відгуки.', 'success')
        return redirect(url_for('login', next=request.args.get('next') or url_for('reviews')))
    return render_template('register.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('full_name', None)
    session.pop('role', None)
    flash('Ви вийшли з панелі керування.', 'info')
    return redirect(url_for('index'))


# ==================== STAFF DASHBOARD ====================

@app.route('/orders')
@staff_required
def orders_list():
    db = get_db()
    status_filter = request.args.get('status', '').strip()
    search = request.args.get('q', '').strip()

    sql = """
        SELECT o.*, r.name AS restaurant_name, c.full_name AS client_name, c.phone AS client_phone,
               (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS items_count
        FROM orders o
        JOIN restaurants r ON o.restaurant_id = r.id
        JOIN clients c ON o.client_id = c.id
        WHERE 1=1
    """
    params = []
    if status_filter:
        sql += " AND o.status = ?"
        params.append(status_filter)
    if search:
        sql += " AND (o.order_number LIKE ? OR c.full_name LIKE ? OR r.name LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])
    sql += " ORDER BY o.id DESC"

    orders = db.execute(sql, params).fetchall()

    kpi = {
        'total': db.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        'pending': db.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'").fetchone()[0],
        'active': db.execute("SELECT COUNT(*) FROM orders WHERE status IN ('confirmed', 'preparing', 'delivering')").fetchone()[0],
        'revenue': db.execute("SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status != 'cancelled'").fetchone()[0],
    }
    return render_template(
        'orders_list.html',
        orders=orders,
        kpi=kpi,
        status_filter=status_filter,
        search=search,
        couriers=COURIERS
    )


@app.route('/orders/<int:order_id>/status', methods=['POST'])
@staff_required
def order_update_status(order_id):
    db = get_db()
    new_status = request.form.get('status', '').strip()
    courier_name = request.form.get('courier_name', '').strip()

    if new_status not in STATUS_LABELS:
        flash('Некоректний статус замовлення.', 'danger')
        return redirect(url_for('orders_list'))

    if courier_name:
        db.execute(
            "UPDATE orders SET status = ?, courier_name = ?, user_id = ? WHERE id = ?",
            (new_status, courier_name, session['user_id'], order_id)
        )
    else:
        db.execute(
            "UPDATE orders SET status = ?, user_id = ? WHERE id = ?",
            (new_status, session['user_id'], order_id)
        )
    db.commit()
    flash(f'Статус замовлення оновлено: «{STATUS_LABELS[new_status]["label"]}».', 'success')
    return redirect(url_for('orders_list'))


@app.route('/manage/restaurants')
@staff_required
def manage_restaurants():
    db = get_db()
    rows = db.execute(
        """SELECT r.*, c.name AS category_name, c.icon AS category_icon,
                  (SELECT COUNT(*) FROM menu_items m WHERE m.restaurant_id = r.id) AS dishes_count
           FROM restaurants r
           JOIN categories c ON r.category_id = c.id
           ORDER BY r.id DESC"""
    ).fetchall()
    return render_template('manage_restaurants.html', restaurants=rows)


@app.route('/manage/restaurants/new', methods=['GET', 'POST'])
@app.route('/manage/restaurants/<int:restaurant_id>/edit', methods=['GET', 'POST'])
@staff_required
def restaurant_form(restaurant_id=None):
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY id").fetchall()
    restaurant = None
    if restaurant_id:
        restaurant = db.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
        if not restaurant:
            return render_template('404.html'), 404

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        category_id = request.form.get('category_id', type=int)
        rating = request.form.get('rating', 4.7, type=float)
        delivery_time = request.form.get('delivery_time', '25-35 хв').strip()
        delivery_fee = request.form.get('delivery_fee', 39.0, type=float)
        min_order = request.form.get('min_order', 150.0, type=float)
        address = request.form.get('address', '').strip()
        phone = request.form.get('phone', '').strip()
        badge = request.form.get('badge', '').strip()
        image_url = request.form.get('image_url', '').strip()
        is_open = 1 if request.form.get('is_open') == '1' else 0
        description = request.form.get('description', '').strip()

        if not name or not address or not category_id:
            flash('Заповніть назву, категорію та адресу закладу.', 'danger')
            return render_template('restaurant_form.html', restaurant=restaurant, categories=categories)

        if restaurant:
            db.execute(
                """UPDATE restaurants SET
                   category_id=?, name=?, rating=?, delivery_time=?, delivery_fee=?,
                   min_order=?, address=?, phone=?, badge=?, image_url=?, is_open=?, description=?
                   WHERE id=?""",
                (category_id, name, rating, delivery_time, delivery_fee, min_order,
                 address, phone, badge or None, image_url or None, is_open, description, restaurant_id)
            )
            flash(f'Заклад «{name}» успішно оновлено.', 'success')
        else:
            base_slug = slugify(name)
            slug = base_slug
            counter = 1
            while db.execute("SELECT id FROM restaurants WHERE slug = ?", (slug,)).fetchone():
                counter += 1
                slug = f"{base_slug}-{counter}"
            db.execute(
                """INSERT INTO restaurants (
                   category_id, name, slug, rating, delivery_time, delivery_fee,
                   min_order, address, phone, badge, image_url, is_open, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (category_id, name, slug, rating, delivery_time, delivery_fee,
                 min_order, address, phone, badge or None, image_url or None, is_open, description)
            )
            flash(f'Заклад «{name}» успішно додано!', 'success')

        db.commit()
        return redirect(url_for('manage_restaurants'))

    return render_template('restaurant_form.html', restaurant=restaurant, categories=categories)


@app.route('/manage/restaurants/<int:restaurant_id>/delete', methods=['POST'])
@staff_required
def restaurant_delete(restaurant_id):
    db = get_db()
    has_orders = db.execute("SELECT COUNT(*) FROM orders WHERE restaurant_id = ?", (restaurant_id,)).fetchone()[0]
    if has_orders > 0:
        db.execute("UPDATE restaurants SET is_open = 0 WHERE id = ?", (restaurant_id,))
        flash('Заклад має історію замовлень, тому його переведено в статус «Закрито».', 'warning')
    else:
        db.execute("DELETE FROM restaurants WHERE id = ?", (restaurant_id,))
        flash('Заклад видалено з каталогу.', 'success')
    db.commit()
    return redirect(url_for('manage_restaurants'))


@app.route('/manage/restaurants/<int:restaurant_id>/menu', methods=['GET', 'POST'])
@staff_required
def manage_menu(restaurant_id):
    db = get_db()
    restaurant = db.execute("SELECT * FROM restaurants WHERE id = ?", (restaurant_id,)).fetchone()
    if not restaurant:
        return render_template('404.html'), 404

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        category_tag = request.form.get('category_tag', 'Основне').strip()
        price = request.form.get('price', 0.0, type=float)
        weight = request.form.get('weight', '').strip()
        calories = request.form.get('calories', type=int)
        image_url = request.form.get('image_url', '').strip()
        is_popular = 1 if request.form.get('is_popular') == '1' else 0
        description = request.form.get('description', '').strip()

        if not name or price <= 0:
            flash('Вкажіть назву страви та коректну ціну.', 'danger')
        else:
            db.execute(
                """INSERT INTO menu_items (
                    restaurant_id, name, category_tag, price, weight, calories,
                    image_url, is_popular, is_available, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                (restaurant_id, name, category_tag, price, weight or None, calories,
                 image_url or None, is_popular, description)
            )
            db.commit()
            flash(f'Страву «{name}» додано до меню.', 'success')
        return redirect(url_for('manage_menu', restaurant_id=restaurant_id))

    items = db.execute(
        "SELECT * FROM menu_items WHERE restaurant_id = ? ORDER BY id DESC", (restaurant_id,)
    ).fetchall()
    return render_template('manage_menu.html', restaurant=restaurant, items=items)


@app.route('/manage/menu/<int:item_id>/delete', methods=['POST'])
@staff_required
def menu_item_delete(item_id):
    db = get_db()
    item = db.execute("SELECT restaurant_id, name FROM menu_items WHERE id = ?", (item_id,)).fetchone()
    if item:
        db.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))
        db.commit()
        flash(f'Страву «{item["name"]}» видалено.', 'info')
        return redirect(url_for('manage_menu', restaurant_id=item['restaurant_id']))
    return redirect(url_for('manage_restaurants'))


@app.route('/clients')
@staff_required
def clients_list():
    db = get_db()
    search = request.args.get('q', '').strip()
    sql = """
        SELECT c.*, COUNT(o.id) AS orders_count, COALESCE(SUM(o.total_price), 0) AS total_spent
        FROM clients c
        LEFT JOIN orders o ON o.client_id = c.id AND o.status != 'cancelled'
        WHERE 1=1
    """
    params = []
    if search:
        sql += " AND (c.full_name LIKE ? OR c.phone LIKE ? OR c.address LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])
    sql += " GROUP BY c.id ORDER BY c.id DESC"
    clients = db.execute(sql, params).fetchall()
    return render_template('clients_list.html', clients=clients, search=search)


@app.route('/clients/<int:client_id>/edit', methods=['GET', 'POST'])
@staff_required
def client_edit(client_id):
    db = get_db()
    client = db.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
    if not client:
        return render_template('404.html'), 404

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()

        if not full_name or not phone or not address:
            flash('Заповніть обов’язкові поля.', 'danger')
        else:
            db.execute(
                "UPDATE clients SET full_name=?, phone=?, email=?, address=? WHERE id=?",
                (full_name, phone, email, address, client_id)
            )
            db.commit()
            flash('Дані клієнта оновлено.', 'success')
            return redirect(url_for('clients_list'))

    return render_template('client_form.html', client=client)


# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(e):
    return render_template('500.html'), 500


if __name__ == '__main__':
    app.run(debug=True, port=5001)
