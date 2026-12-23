from werkzeug.security import generate_password_hash
from database import get_direct_db, init_db


def seed_database(reset=False):
    init_db()
    conn = get_direct_db()
    cur = conn.cursor()

    if reset:
        cur.execute("DELETE FROM reviews")
        cur.execute("DELETE FROM order_items")
        cur.execute("DELETE FROM orders")
        cur.execute("DELETE FROM menu_items")
        cur.execute("DELETE FROM restaurants")
        cur.execute("DELETE FROM categories")
        cur.execute("DELETE FROM clients")
        cur.execute("DELETE FROM users")
        cur.execute("DELETE FROM sqlite_sequence")
        conn.commit()

    # Check if already seeded
    existing_users = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if existing_users > 0 and not reset:
        conn.close()
        return

    # 1. Users (staff)
    users = [
        ('admin', generate_password_hash('admin123'), 'Нікіта Адміністратор', 'admin'),
        ('manager', generate_password_hash('manager123'), 'Олена Менеджер', 'manager'),
    ]
    cur.executemany(
        "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
        users
    )

    # 2. Categories (Glovo-style circular bubbles)
    categories = [
        ('Бургери', 'burgers', '🍔', '#FFE3A3', 'Соковиті бургери, картопля фрі та комбо-меню'),
        ('Піца', 'pizza', '🍕', '#FFD6C9', 'Неаполітанська та класична піца з печі'),
        ('Суші', 'sushi', '🍣', '#C8F2E7', 'Свіжі роли, нігірі, сети та поке-боули'),
        ('Азійська', 'asian', '🍜', '#FFE8C2', 'Рамен, вок-локшина, том-ям та дім-сами'),
        ('Десерти', 'desserts', '🍰', '#F8D7EE', 'Чізкейки, круасани, пончики та морозиво'),
        ('Кава', 'coffee', '☕', '#E5D5C5', 'Спешелті кава, матча, смузі та сніданки'),
        ('Маркет', 'market', '🛒', '#D3F4DE', 'Продукти, напої та товари першої необхідності'),
    ]
    cur.executemany(
        "INSERT INTO categories (name, slug, icon, color, description) VALUES (?, ?, ?, ?, ?)",
        categories
    )

    cat_map = {
        row['slug']: row['id']
        for row in cur.execute("SELECT id, slug FROM categories").fetchall()
    }

    # 3. Partner restaurants & stores
    restaurants = [
        (
            cat_map['burgers'], 'Burger Club', 'burger-club', 4.9, 642, '20-30 хв', 39.0, 180.0,
            'м. Дніпро, просп. Яворницького, 54', '+38 (067) 111-22-33', 'Топ-1 🔥',
            'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=900&q=80',
            1, 'Крафтові бургери на мармуровій яловичині, бріош-булочки власної випічки та хрустка фрі.'
        ),
        (
            cat_map['pizza'], 'Napoli Pizza', 'napoli-pizza', 4.8, 518, '25-40 хв', 0.0, 220.0,
            'м. Дніпро, вул. Короленка, 12', '+38 (050) 222-33-44', 'Безкоштовна доставка',
            'https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=900&q=80',
            1, 'Автентична неаполітанська піца на заквасці з дров’яної печі за 90 секунд.'
        ),
        (
            cat_map['sushi'], 'Sushi Wave', 'sushi-wave', 4.9, 890, '35-45 хв', 49.0, 300.0,
            'м. Дніпро, вул. Січових Стрільців, 18', '+38 (063) 333-44-55', '-20% на сети',
            'https://images.unsplash.com/photo-1579871494447-9811cf80d66c?auto=format&fit=crop&w=900&q=80',
            1, 'Авторські роли зі свіжого норвезького лосося, тунця та ніжного крем-сиру.'
        ),
        (
            cat_map['asian'], 'Wok & Ramen Lab', 'wok-ramen-lab', 4.7, 304, '25-35 хв', 35.0, 190.0,
            'м. Дніпро, вул. Барикадна, 9', '+38 (097) 444-55-66', 'Хіт тижня',
            'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=900&q=80',
            1, 'Насичений японський рамен, тайський том-ям та гаряча вок-локшина у фірмових боксах.'
        ),
        (
            cat_map['desserts'], 'Sugar Clouds', 'sugar-clouds', 4.9, 412, '15-25 хв', 29.0, 120.0,
            'м. Дніпро, вул. Харківська, 7', '+38 (066) 555-66-77', 'Солодкий бонус',
            'https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=900&q=80',
            1, 'Повітряні французькі круасани, чізкейк Сан-Себастьян, макарони та пончики.'
        ),
        (
            cat_map['coffee'], 'Roast & Bloom', 'roast-bloom', 4.8, 275, '15-20 хв', 25.0, 100.0,
            'м. Дніпро, просп. Науки, 31', '+38 (068) 666-77-88', 'Новинка',
            'https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=900&q=80',
            1, 'Свіжообсмажена спешелті кава, холодна матча, корисні боули та тости.'
        ),
        (
            cat_map['market'], 'BiteMarket Express', 'bitemarket-express', 4.7, 960, '15-25 хв', 0.0, 150.0,
            'м. Дніпро, вул. Глінки, 2', '+38 (093) 777-88-99', 'Експрес 15 хв',
            'https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&w=900&q=80',
            1, 'Даркстор зі свіжими овочами, фруктами, напоями, снеками та побутовими дрібницями.'
        ),
        (
            cat_map['burgers'], 'Crispy Chick', 'crispy-chick', 4.6, 215, '20-30 хв', 39.0, 160.0,
            'м. Дніпро, вул. Титова, 36', '+38 (099) 888-99-00', 'Комбо -15%',
            'https://images.unsplash.com/photo-1626082927389-6cd097cdc6ec?auto=format&fit=crop&w=900&q=80',
            1, 'Хрустка курка у секретній паніровці, крильця BBQ, стріпси та фірмові соуси.'
        ),
    ]
    cur.executemany(
        """INSERT INTO restaurants (
            category_id, name, slug, rating, reviews_count, delivery_time,
            delivery_fee, min_order, address, phone, badge, image_url, is_open, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        restaurants
    )

    rest_map = {
        row['slug']: row['id']
        for row in cur.execute("SELECT id, slug FROM restaurants").fetchall()
    }

    # 4. Menu items
    menu_items = [
        # Burger Club
        (rest_map['burger-club'], 'Дабл Чізбургер Prime', 'Бургери', 245.0, '380 г', 780,
         'https://images.unsplash.com/photo-1553979459-d2229ba7433b?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Дві соковиті котлети з яловичини, подвійний чеддер, карамелізована цибуля та фірмовий соус.'),
        (rest_map['burger-club'], 'Трюфельний Smash Бургер', 'Бургери', 279.0, '350 г', 720,
         'https://images.unsplash.com/photo-1572802419224-296b0aeee0d9?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Хрустка котлета smash, сир грюйєр, грибний дюксель та ароматний трюфельний айолі.'),
        (rest_map['burger-club'], 'Картопля фрі з пармезаном', 'Снеки', 105.0, '180 г', 410,
         'https://images.unsplash.com/photo-1573080496219-bb080dd4f877?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Золотиста картопля фрі з тертим пармезаном, зеленню та сирним діпом.'),
        (rest_map['burger-club'], 'Домашній лимонад Манго', 'Напої', 89.0, '400 мл', 140,
         'https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Освіжаючий напій з пюре стиглого манго, лайма та м’яти.'),

        # Napoli Pizza
        (rest_map['napoli-pizza'], 'Піца Маргарита DOP', 'Класичні', 229.0, '480 г', 920,
         'https://images.unsplash.com/photo-1574071318508-1cdbab80d002?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Томати Сан-Марцано, моцарела фьор ді латте, свіжий базилік та оливкова олія extra virgin.'),
        (rest_map['napoli-pizza'], 'Піца Діавола Гостра', 'Гострі', 269.0, '510 г', 1080,
         'https://images.unsplash.com/photo-1628840042765-356cda07504e?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Салямі спіаната, перець чилі, томатний соус, моцарела та орегано.'),
        (rest_map['napoli-pizza'], 'Піца 4 Сири & Груша', 'Фірмові', 289.0, '520 г', 1120,
         'https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Горгонзола, брі, пармезан, моцарела, соковита груша та волоські горіхи.'),
        (rest_map['napoli-pizza'], 'Фокача з розмарином', 'Закуски', 99.0, '240 г', 480,
         'https://images.unsplash.com/photo-1585478259715-876acc5be8eb?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Пухкий корж з печі з морською сіллю, оливковою олією та часником.'),

        # Sushi Wave
        (rest_map['sushi-wave'], 'Рол Філадельфія Classic', 'Роли', 315.0, '280 г', 540,
         'https://images.unsplash.com/photo-1579584425555-c3ce17fd4351?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Охолоджений лосось, вершковий сир, авокадо та огірок у ніжному рисі.'),
        (rest_map['sushi-wave'], 'Сет Хвиля на двох', 'Сети', 699.0, '760 г', 1480,
         'https://images.unsplash.com/photo-1617196034796-73dfa7b1fd56?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Філадельфія, Каліфорнія з креветкою, Дракон з вугром та 4 нігірі.'),
        (rest_map['sushi-wave'], 'Поке-боул з лососем', 'Боули', 285.0, '390 г', 610,
         'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Рис, слабосолений лосось, едамаме, манго, авокадо та соус понзу.'),
        (rest_map['sushi-wave'], 'Рол Червоний Дракон', 'Роли', 349.0, '300 г', 590,
         'https://images.unsplash.com/photo-1553621042-f6e147245754?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Креветка темпура, ікра тобіко, лосось зверху та соус унагі.'),

        # Wok & Ramen Lab
        (rest_map['wok-ramen-lab'], 'Рамен Тонкоцу', 'Рамен', 259.0, '490 г', 640,
         'https://images.unsplash.com/photo-1557872943-16a5ac26437e?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Наваристий бульйон 12 годин, свинина тясю, мариноване яйце аджітама, норі та зелена цибуля.'),
        (rest_map['wok-ramen-lab'], 'Вок Удон з куркою теріякі', 'Вок', 219.0, '370 г', 580,
         'https://images.unsplash.com/photo-1552611052-33e04de081de?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Локшина удон, хрустка курка, овочі гриль, кунжут та фірмовий соус теріякі.'),
        (rest_map['wok-ramen-lab'], 'Том-Ям з креветками', 'Супи', 295.0, '450 г', 420,
         'https://images.unsplash.com/photo-1548943487-a2e4e43b4853?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Пряний кокосовий суп із тигровими креветками, грибами шиїтаке та лаймом.'),

        # Sugar Clouds
        (rest_map['sugar-clouds'], 'Чізкейк Сан-Себастьян', 'Торти', 165.0, '180 г', 460,
         'https://images.unsplash.com/photo-1565958011703-44f9829ba187?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Карамелізований баскський чізкейк із ніжною кремовою серединкою.'),
        (rest_map['sugar-clouds'], 'Бокс пончиків (4 шт)', 'Пончики', 229.0, '340 г', 980,
         'https://images.unsplash.com/photo-1551024601-bec78aea704b?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Полунична глазур, солона карамель, бельгійський шоколад та фісташка.'),
        (rest_map['sugar-clouds'], 'Круасан фісташковий', 'Випічка', 119.0, '135 г', 430,
         'https://images.unsplash.com/photo-1555507036-ab1f4038808a?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Листковий французький круасан з натуральним фісташковим кремом.'),

        # Roast & Bloom
        (rest_map['roast-bloom'], 'Флет Вайт', 'Кава', 85.0, '240 мл', 110,
         'https://images.unsplash.com/photo-1534778101976-62847782c213?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Подвійний еспресо на зерні 100% арабіка та оксамитове молоко.'),
        (rest_map['roast-bloom'], 'Айс Матча Лате', 'Матча', 115.0, '350 мл', 130,
         'https://images.unsplash.com/photo-1515823064-d6e0c04616a7?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Японська церемоніальна матча, вівсяне молоко та лід.'),
        (rest_map['roast-bloom'], 'Тост з авокадо та пашотом', 'Сніданки', 189.0, '260 г', 440,
         'https://images.unsplash.com/photo-1525351484163-7529414344d8?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Хрусткий тартин, гуакамоле, яйце пашот та мікрогрін.'),

        # BiteMarket Express
        (rest_map['bitemarket-express'], 'Авокадо Хаас стиглий (2 шт)', 'Овочі та фрукти', 129.0, '360 г', 520,
         'https://images.unsplash.com/photo-1523049673857-eb18f1d7b578?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Відібрані стиглі плоди, ідеальні для тостів та салатів.'),
        (rest_map['bitemarket-express'], 'Набір свіжих ягід мікс', 'Овочі та фрукти', 149.0, '250 г', 110,
         'https://images.unsplash.com/photo-1464965911861-746a04b4bca6?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Лохина, малина та полуниця преміальної якості.'),
        (rest_map['bitemarket-express'], 'Мінеральна вода газована', 'Напої', 39.0, '1.5 л', 0,
         'https://images.unsplash.com/photo-1548839140-29a749e1cf4d?auto=format&fit=crop&w=600&q=80', 0, 1,
         'Освіжаюча природна артезіанська вода.'),

        # Crispy Chick
        (rest_map['crispy-chick'], 'Бакет стріпсів XXL', 'Комбо', 329.0, '550 г', 1180,
         'https://images.unsplash.com/photo-1562967914-608f82629710?auto=format&fit=crop&w=600&q=80', 1, 1,
         '10 соковитих курячих стріпсів у хрусткій паніровці з 2 соусами.'),
        (rest_map['crispy-chick'], 'Крильця BBQ медові', 'Закуски', 215.0, '400 г', 820,
         'https://images.unsplash.com/photo-1567620832903-9fc6debc209f?auto=format&fit=crop&w=600&q=80', 1, 1,
         'Запечені курячі крильця у димному медово-гірчичному соусі.'),
    ]
    cur.executemany(
        """INSERT INTO menu_items (
            restaurant_id, name, category_tag, price, weight, calories,
            image_url, is_popular, is_available, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        menu_items
    )

    # 5. Clients, orders and reviews start empty

    conn.commit()
    conn.close()
    print("Database food_delivery.db successfully seeded!")


if __name__ == '__main__':
    seed_database(reset=True)
