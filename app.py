import os
import json
import uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'zrbo_super_secret_key_2024'

# Configuration
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
ALLOWED_IMAGES = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
ALLOWED_VIDEOS = {'mp4', 'mov', 'webm'}

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'products'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_FOLDER, 'categories'), exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024

def allowed_file(filename, type='image'):
    ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
    if type == 'image':
        return ext in ALLOWED_IMAGES
    return ext in ALLOWED_VIDEOS

def read_json(filename, default=None):
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return default or []

def write_json(filename, data):
    path = os.path.join(DATA_DIR, filename)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# Initialize data files
if not os.path.exists(os.path.join(DATA_DIR, 'products.json')):
    write_json('products.json', [])
if not os.path.exists(os.path.join(DATA_DIR, 'categories.json')):
    write_json('categories.json', [])
if not os.path.exists(os.path.join(DATA_DIR, 'orders.json')):
    write_json('orders.json', [])
if not os.path.exists(os.path.join(DATA_DIR, 'settings.json')):
    write_json('settings.json', {
        'brand_logo': '',
        'footer_text': 'Zrbo - Your Trusted Store',
        'address': '123 Business Street, City Center',
        'phone': '+92 300 1234567',
        'email': 'support@zrbo.com',
        'privacy_policy': 'We value your privacy. Your data is safe with us.',
        'terms_conditions': 'Standard terms and conditions apply.',
        'return_policy': '7 days return policy on all products.',
        'whatsapp_number': '923001234567'
    })

ADMIN_PASSWORD_HASH = generate_password_hash('admin123')

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated

# ============ FRONTEND ROUTES ============

@app.route('/')
def index():
    categories = read_json('categories.json')
    settings = read_json('settings.json')
    return render_template('index.html', categories=categories, settings=settings)

@app.route('/search')
def search():
    query = request.args.get('q', '').lower()
    products = read_json('products.json')
    if query:
        products = [p for p in products if query in p['name'].lower() or query in p.get('description', '').lower()]
    categories = read_json('categories.json')
    settings = read_json('settings.json')
    return render_template('search_results.html', products=products, query=query, categories=categories, settings=settings)

@app.route('/privacy-policy')
def privacy_policy():
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('policy.html', title='Privacy Policy', content=settings.get('privacy_policy', 'Coming soon...'), settings=settings, categories=categories)

@app.route('/terms-conditions')
def terms_conditions():
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('policy.html', title='Terms & Conditions', content=settings.get('terms_conditions', 'Coming soon...'), settings=settings, categories=categories)

@app.route('/return-policy')
def return_policy():
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('policy.html', title='Return Policy', content=settings.get('return_policy', 'Coming soon...'), settings=settings, categories=categories)

@app.route('/category/<category_id>')
def category_products(category_id):
    products = read_json('products.json')
    categories = read_json('categories.json')
    settings = read_json('settings.json')
    category = next((c for c in categories if c['id'] == category_id), None)
    category_products = [p for p in products if p['category_id'] == category_id]
    return render_template('category.html', products=category_products, category=category, categories=categories, settings=settings)

@app.route('/product/<product_id>')
def product_detail(product_id):
    products = read_json('products.json')
    product = next((p for p in products if p['id'] == product_id), None)
    if not product:
        return "Product not found", 404
    
    related = [p for p in products if p['category_id'] == product['category_id'] and p['id'] != product_id][:4]
    if len(related) < 4:
        other_products = [p for p in products if p['id'] != product_id and p not in related][:4-len(related)]
        related.extend(other_products)
    
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    reviews = [
        {'name': 'Ahmed K.', 'rating': 5, 'comment': 'Excellent product! Great quality.', 'date': '2024-01-15'},
        {'name': 'Sara M.', 'rating': 4, 'comment': 'Good product, fast delivery', 'date': '2024-01-20'}
    ]
    return render_template('product.html', product=product, related=related, reviews=reviews, settings=settings, categories=categories)

@app.route('/add-to-cart', methods=['POST'])
def add_to_cart():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    cart = session.get('cart', [])
    existing = next((item for item in cart if item['product_id'] == product_id), None)
    if existing:
        existing['quantity'] += quantity
    else:
        cart.append({'product_id': product_id, 'quantity': quantity})
    session['cart'] = cart
    session.modified = True
    flash('Product added to cart!', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route('/buy-now', methods=['POST'])
def buy_now():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    session['cart'] = [{'product_id': product_id, 'quantity': quantity}]
    session.modified = True
    return redirect(url_for('checkout'))

@app.route('/update-cart', methods=['POST'])
def update_cart():
    product_id = request.form.get('product_id')
    quantity = int(request.form.get('quantity', 1))
    cart = session.get('cart', [])
    for item in cart:
        if item['product_id'] == product_id:
            if quantity <= 0:
                cart.remove(item)
            else:
                item['quantity'] = quantity
            break
    session['cart'] = cart
    session.modified = True
    return redirect(url_for('cart'))

@app.route('/remove-from-cart/<product_id>')
def remove_from_cart(product_id):
    cart = session.get('cart', [])
    cart = [item for item in cart if item['product_id'] != product_id]
    session['cart'] = cart
    session.modified = True
    return redirect(url_for('cart'))

@app.route('/cart')
def cart():
    cart_items = session.get('cart', [])
    products = read_json('products.json')
    cart_details = []
    total = 0
    for item in cart_items:
        product = next((p for p in products if p['id'] == item['product_id']), None)
        if product:
            price = product.get('sale_price') or product['price']
            item_total = price * item['quantity']
            total += item_total
            cart_details.append({
                'product': product,
                'quantity': item['quantity'],
                'item_total': item_total,
                'price': price
            })
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('cart.html', cart_items=cart_details, total=total, settings=settings, categories=categories)

@app.route('/checkout')
def checkout():
    cart_items = session.get('cart', [])
    if not cart_items:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('index'))
    products = read_json('products.json')
    cart_details = []
    total = 0
    for item in cart_items:
        product = next((p for p in products if p['id'] == item['product_id']), None)
        if product:
            price = product.get('sale_price') or product['price']
            item_total = price * item['quantity']
            total += item_total
            cart_details.append({
                'product': product,
                'quantity': item['quantity'],
                'item_total': item_total,
                'price': price
            })
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('checkout_details.html', cart_items=cart_details, total=total, settings=settings, categories=categories)

@app.route('/process-checkout', methods=['POST'])
def process_checkout():
    customer = {
        'name': request.form.get('name'),
        'city': request.form.get('city'),
        'province': request.form.get('province'),
        'address': request.form.get('address'),
        'phone': request.form.get('phone'),
        'email': request.form.get('email', '')
    }
    session['checkout_customer'] = customer
    
    cart_items = session.get('cart', [])
    products = read_json('products.json')
    order_items = []
    subtotal = 0
    for item in cart_items:
        product = next((p for p in products if p['id'] == item['product_id']), None)
        if product:
            price = product.get('sale_price') or product['price']
            item_total = price * item['quantity']
            subtotal += item_total
            order_items.append({
                'product_id': product['id'],
                'product_name': product['name'],
                'price': price,
                'quantity': item['quantity'],
                'total': item_total,
                'image': product.get('photos', [''])[0] if product.get('photos') else ''
            })
    
    shipping = 200 if subtotal < 5000 else 0
    total = subtotal + shipping
    
    session['checkout_order'] = {
        'items': order_items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': total
    }
    
    return redirect(url_for('checkout_shipping'))

@app.route('/checkout-shipping')
def checkout_shipping():
    customer = session.get('checkout_customer', {})
    order = session.get('checkout_order', {})
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    
    if not customer or not order:
        flash('Please complete your details first', 'warning')
        return redirect(url_for('checkout'))
    
    return render_template('checkout_shipping.html', customer=customer, order=order, settings=settings, categories=categories)

@app.route('/update-shipping', methods=['POST'])
def update_shipping():
    cart = session.get('cart', [])
    for key in request.form:
        if key.startswith('qty_'):
            product_id = key.replace('qty_', '')
            new_qty = int(request.form.get(key, 1))
            for item in cart:
                if item['product_id'] == product_id:
                    if new_qty <= 0:
                        cart.remove(item)
                    else:
                        item['quantity'] = new_qty
                    break
    session['cart'] = cart
    session.modified = True
    
    products = read_json('products.json')
    order_items = []
    subtotal = 0
    for item in cart:
        product = next((p for p in products if p['id'] == item['product_id']), None)
        if product:
            price = product.get('sale_price') or product['price']
            item_total = price * item['quantity']
            subtotal += item_total
            order_items.append({
                'product_id': product['id'],
                'product_name': product['name'],
                'price': price,
                'quantity': item['quantity'],
                'total': item_total,
                'image': product.get('photos', [''])[0] if product.get('photos') else ''
            })
    shipping = 200 if subtotal < 5000 else 0
    total = subtotal + shipping
    session['checkout_order'] = {
        'items': order_items,
        'subtotal': subtotal,
        'shipping': shipping,
        'total': total
    }
    return redirect(url_for('checkout_shipping'))

@app.route('/checkout-payment')
def checkout_payment():
    customer = session.get('checkout_customer', {})
    order = session.get('checkout_order', {})
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    
    if not customer or not order:
        return redirect(url_for('cart'))
    
    return render_template('checkout_payment.html', customer=customer, order=order, settings=settings, categories=categories)

# FIXED: Use place_order (underscore) instead of place-order
@app.route('/place-order', methods=['POST'])
def place_order():
    payment_method = request.form.get('payment_method')
    order = session.get('checkout_order', {})
    customer = session.get('checkout_customer', {})
    settings = read_json('settings.json')
    
    orders = read_json('orders.json')
    new_order = {
        'id': str(uuid.uuid4())[:8].upper(),
        'customer': customer,
        'items': order['items'],
        'subtotal': order['subtotal'],
        'shipping': order['shipping'],
        'total': order['total'],
        'payment_method': 'COD',
        'payment_status': 'Unpaid',
        'order_status': 'Pending',
        'created_at': datetime.now().isoformat()
    }
    
    orders.insert(0, new_order)
    write_json('orders.json', orders)
    
    session.pop('cart', None)
    session.pop('checkout_customer', None)
    session.pop('checkout_order', None)
    
    flash('Order placed successfully! Pay on delivery.', 'success')
    return redirect(url_for('order_confirmation', order_id=new_order['id']))

@app.route('/order-confirmation/<order_id>')
def order_confirmation(order_id):
    orders = read_json('orders.json')
    order = next((o for o in orders if o['id'] == order_id), None)
    settings = read_json('settings.json')
    categories = read_json('categories.json')
    return render_template('confirmation.html', order=order, settings=settings, categories=categories)

# ============ ADMIN ROUTES ============

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        password = request.form.get('password')
        if check_password_hash(ADMIN_PASSWORD_HASH, password):
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid password', 'danger')
    return render_template('admin/login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.route('/admin')
@admin_required
def admin_dashboard():
    orders = read_json('orders.json')
    total_revenue = sum(o['total'] for o in orders if o['payment_status'] == 'Paid')
    products = read_json('products.json')
    categories = read_json('categories.json')
    return render_template('admin/dashboard.html', orders=orders, total_revenue=total_revenue, products_count=len(products), categories_count=len(categories))

@app.route('/admin/order/<order_id>')
@admin_required
def admin_order_detail(order_id):
    orders = read_json('orders.json')
    order = next((o for o in orders if o['id'] == order_id), None)
    return render_template('admin/order_detail.html', order=order)

@app.route('/admin/update-payment-status', methods=['POST'])
@admin_required
def update_payment_status():
    order_id = request.form.get('order_id')
    status = request.form.get('status')
    orders = read_json('orders.json')
    for order in orders:
        if order['id'] == order_id:
            order['payment_status'] = status
            break
    write_json('orders.json', orders)
    flash('Payment status updated', 'success')
    return redirect(url_for('admin_order_detail', order_id=order_id))

@app.route('/admin/products')
@admin_required
def admin_products():
    products = read_json('products.json')
    categories = read_json('categories.json')
    cat_map = {c['id']: c['name'] for c in categories}
    return render_template('admin/products.html', products=products, categories=categories, cat_map=cat_map)

@app.route('/admin/add-product', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    if request.method == 'POST':
        photos = []
        video = ''
        
        files = request.files.getlist('product_photos')
        for file in files:
            if file and allowed_file(file.filename, 'image'):
                filename = secure_filename(f"{uuid.uuid4().hex}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'products', filename))
                photos.append(f'/static/uploads/products/{filename}')
        
        video_file = request.files.get('product_video')
        if video_file and allowed_file(video_file.filename, 'video'):
            vfilename = secure_filename(f"{uuid.uuid4().hex}_{video_file.filename}")
            video_file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'products', vfilename))
            video = f'/static/uploads/products/{vfilename}'
        
        spec_labels = request.form.getlist('spec_label[]')
        spec_values = request.form.getlist('spec_value[]')
        specifications = []
        for i in range(len(spec_labels)):
            if spec_labels[i] and spec_values[i]:
                specifications.append({'label': spec_labels[i], 'value': spec_values[i]})
        
        product = {
            'id': str(uuid.uuid4())[:8],
            'name': request.form.get('name'),
            'category_id': request.form.get('category_id'),
            'price': float(request.form.get('price')),
            'sale_price': float(request.form.get('sale_price')) if request.form.get('sale_price') else None,
            'shipping_rate': float(request.form.get('shipping_rate', 0)),
            'photos': photos,
            'video': video,
            'description': request.form.get('description'),
            'specifications': specifications,
            'stock_status': request.form.get('stock_status', 'In Stock'),
            'created_at': datetime.now().isoformat()
        }
        products = read_json('products.json')
        products.append(product)
        write_json('products.json', products)
        flash('Product added successfully!', 'success')
        return redirect(url_for('admin_products'))
    
    categories = read_json('categories.json')
    return render_template('admin/add_product.html', categories=categories)

@app.route('/admin/edit-product/<product_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(product_id):
    products = read_json('products.json')
    product = next((p for p in products if p['id'] == product_id), None)
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('admin_products'))
    
    if request.method == 'POST':
        product['name'] = request.form.get('name')
        product['category_id'] = request.form.get('category_id')
        product['price'] = float(request.form.get('price'))
        product['sale_price'] = float(request.form.get('sale_price')) if request.form.get('sale_price') else None
        product['shipping_rate'] = float(request.form.get('shipping_rate', 0))
        product['description'] = request.form.get('description')
        product['stock_status'] = request.form.get('stock_status')
        
        spec_labels = request.form.getlist('spec_label[]')
        spec_values = request.form.getlist('spec_value[]')
        specifications = []
        for i in range(len(spec_labels)):
            if spec_labels[i] and spec_values[i]:
                specifications.append({'label': spec_labels[i], 'value': spec_values[i]})
        product['specifications'] = specifications
        
        files = request.files.getlist('product_photos')
        for file in files:
            if file and allowed_file(file.filename, 'image'):
                filename = secure_filename(f"{uuid.uuid4().hex}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'products', filename))
                product['photos'].append(f'/static/uploads/products/{filename}')
        
        video_file = request.files.get('product_video')
        if video_file and allowed_file(video_file.filename, 'video'):
            vfilename = secure_filename(f"{uuid.uuid4().hex}_{video_file.filename}")
            video_file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'products', vfilename))
            product['video'] = f'/static/uploads/products/{vfilename}'
        
        write_json('products.json', products)
        flash('Product updated!', 'success')
        return redirect(url_for('admin_products'))
    
    categories = read_json('categories.json')
    return render_template('admin/edit_product.html', product=product, categories=categories)

@app.route('/admin/delete-product/<product_id>')
@admin_required
def admin_delete_product(product_id):
    products = read_json('products.json')
    products = [p for p in products if p['id'] != product_id]
    write_json('products.json', products)
    flash('Product deleted', 'success')
    return redirect(url_for('admin_products'))

@app.route('/admin/categories')
@admin_required
def admin_categories():
    categories = read_json('categories.json')
    return render_template('admin/categories.html', categories=categories)

@app.route('/admin/add-category', methods=['POST'])
@admin_required
def admin_add_category():
    banner_file = request.files.get('banner_image')
    banner_url = ''
    if banner_file and allowed_file(banner_file.filename, 'image'):
        filename = secure_filename(f"{uuid.uuid4().hex}_{banner_file.filename}")
        banner_file.save(os.path.join(app.config['UPLOAD_FOLDER'], 'categories', filename))
        banner_url = f'/static/uploads/categories/{filename}'
    
    category = {
        'id': str(uuid.uuid4())[:8],
        'name': request.form.get('name'),
        'banner_image': banner_url
    }
    categories = read_json('categories.json')
    categories.append(category)
    write_json('categories.json', categories)
    flash('Category added', 'success')
    return redirect(url_for('admin_categories'))

@app.route('/admin/delete-category/<category_id>')
@admin_required
def admin_delete_category(category_id):
    categories = read_json('categories.json')
    categories = [c for c in categories if c['id'] != category_id]
    write_json('categories.json', categories)
    flash('Category deleted', 'success')
    return redirect(url_for('admin_categories'))

@app.route('/admin/settings', methods=['GET', 'POST'])
@admin_required
def admin_settings():
    settings = read_json('settings.json')
    if request.method == 'POST':
        logo_file = request.files.get('brand_logo')
        if logo_file and allowed_file(logo_file.filename, 'image'):
            filename = secure_filename(f"logo_{uuid.uuid4().hex}.png")
            logo_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            settings['brand_logo'] = f'/static/uploads/{filename}'
        
        settings['footer_text'] = request.form.get('footer_text')
        settings['address'] = request.form.get('address')
        settings['phone'] = request.form.get('phone')
        settings['email'] = request.form.get('email')
        settings['privacy_policy'] = request.form.get('privacy_policy')
        settings['terms_conditions'] = request.form.get('terms_conditions')
        settings['return_policy'] = request.form.get('return_policy')
        settings['whatsapp_number'] = request.form.get('whatsapp_number')
        
        write_json('settings.json', settings)
        flash('Settings updated!', 'success')
        return redirect(url_for('admin_settings'))
    
    return render_template('admin/settings.html', settings=settings)

@app.route('/static/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000)