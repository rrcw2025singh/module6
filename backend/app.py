from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from bson.objectid import ObjectId
import datetime
import os
import json
from urllib.request import urlopen

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY') or os.urandom(32)

# MongoDB configuration
app.config["MONGO_URI"] = os.environ.get(
    'MONGO_URI',
    'mongodb://mongo:27017/bank_app'
)

mongo = PyMongo(app)


# Home page
@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    return redirect(url_for('login'))


# User registration
@app.route('/api/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        email = request.form.get('email')
        password = request.form.get('password')

        if not first_name or not last_name or not email or not password:
            flash('Please fill all fields', 'error')
            return redirect(url_for('register'))

        existing_user = mongo.db.users.find_one({'email': email})

        if existing_user:
            flash('Email already exists', 'error')
            return redirect(url_for('register'))

        password_hash = generate_password_hash(password)

        user = {
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
            'password_hash': password_hash,
            'balance': 0,
            'transactions': []
        }

        mongo.db.users.insert_one(user)

        flash('Registration successful. Please log in.', 'success')

        return redirect(url_for('login'))

    return render_template('register.html')


# User login
@app.route('/api/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form.get('email')
        password = request.form.get('password')

        user = mongo.db.users.find_one({'email': email})

        if user and check_password_hash(user['password_hash'], password):

            session['user_id'] = str(user['_id'])

            return redirect(url_for('dashboard'))

        flash('Invalid email or password', 'error')

        return redirect(url_for('login'))

    return render_template('login.html')


# Banking dashboard
@app.route('/api/dashboard')
def dashboard():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = mongo.db.users.find_one({
        '_id': ObjectId(session['user_id'])
    })

    return render_template('dashboard.html', user=user)


# Deposit money
@app.route('/api/deposit', methods=['POST'])
def deposit():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    amount = request.form.get('amount')

    try:
        amount = float(amount)

    except (ValueError, TypeError):
        flash('Invalid amount', 'error')
        return redirect(url_for('dashboard'))

    if amount <= 0:
        flash('Amount must be positive', 'error')
        return redirect(url_for('dashboard'))

    if amount > 10000:
        flash(
            'Amount above 10,000 requires OTP verification (skipped)',
            'info'
        )

    user_id = session['user_id']

    user = mongo.db.users.find_one({
        '_id': ObjectId(user_id)
    })

    new_balance = user['balance'] + amount

    transaction = {
        'type': 'deposit',
        'amount': amount,
        'date': datetime.datetime.now(datetime.timezone.utc)
    }

    mongo.db.users.update_one(
        {'_id': ObjectId(user_id)},
        {
            '$set': {'balance': new_balance},
            '$push': {'transactions': transaction}
        }
    )

    flash('Deposit successful', 'success')

    return redirect(url_for('dashboard'))


# Withdraw money
@app.route('/api/withdraw', methods=['POST'])
def withdraw():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    amount = request.form.get('amount')

    try:
        amount = float(amount)

    except (ValueError, TypeError):
        flash('Invalid amount', 'error')
        return redirect(url_for('dashboard'))

    if amount <= 0:
        flash('Amount must be positive', 'error')
        return redirect(url_for('dashboard'))

    user_id = session['user_id']

    user = mongo.db.users.find_one({
        '_id': ObjectId(user_id)
    })

    if user['balance'] < amount:

        flash('Insufficient funds', 'error')

        return redirect(url_for('dashboard'))

    new_balance = user['balance'] - amount

    transaction = {
        'type': 'withdrawal',
        'amount': amount,
        'date': datetime.datetime.now(datetime.timezone.utc)
    }

    mongo.db.users.update_one(
        {'_id': ObjectId(user_id)},
        {
            '$set': {'balance': new_balance},
            '$push': {'transactions': transaction}
        }
    )

    flash('Withdrawal successful', 'success')

    return redirect(url_for('dashboard'))


# Monthly transactions using Node.js microservice
@app.route('/api/transactions', methods=['GET'], strict_slashes=False)
def get_transactions():

    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401

    user_id = session['user_id']

    try:

        # Connect to the JavaScript transactions service
        url = f'http://transactions:3000/api/transactions/{user_id}'

        with urlopen(url, timeout=10) as response:
            data = json.loads(response.read())

        result = []

        # Convert month and year into a readable format
        for group in data:

            month = group['_id']['month']
            year = group['_id']['year']

            month_name = datetime.datetime(
                year, month, 1
            ).strftime('%B %Y')

            result.append({
                'month': month_name,
                'transactions': group['transactions']
            })

        return jsonify(result)

    except Exception as err:

        app.logger.error(
            'Transactions service error: %s', err
        )

        return jsonify({
            'error': 'Failed to load transactions'
        }), 502


# User logout
@app.route('/api/logout')
def logout():

    session.pop('user_id', None)

    flash('Logged out', 'info')

    return redirect(url_for('login'))


# Start Flask application
if __name__ == '__main__':
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=True
    )