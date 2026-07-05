import random
from faker import Faker
from datetime import datetime, timedelta
import os
import sys

# Add parent directory to path to allow importing from backend
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.database.database import SessionLocal, engine, Base
from backend.models.customer import Customer
from backend.models.product import Product
from backend.models.transaction import Transaction, TransactionItem
from backend.models.user import User, RoleEnum
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
fake = Faker()

def get_password_hash(password):
    return pwd_context.hash(password)

def seed_users(db):
    print("Seeding users...")
    users = [
        User(email="admin@retail.com", hashed_password=get_password_hash("admin123"), full_name="Admin User", role=RoleEnum.admin),
        User(email="manager@retail.com", hashed_password=get_password_hash("manager123"), full_name="Manager User", role=RoleEnum.manager),
        User(email="analyst@retail.com", hashed_password=get_password_hash("analyst123"), full_name="Analyst User", role=RoleEnum.analyst)
    ]
    db.add_all(users)
    db.commit()

def seed_customers(db, num_customers=1000):
    print(f"Seeding {num_customers} customers...")
    customers = []
    for _ in range(num_customers):
        c = Customer(
            first_name=fake.first_name(),
            last_name=fake.last_name(),
            email=fake.unique.email(),
            phone=fake.phone_number()[:50],
            address=fake.street_address(),
            city=fake.city(),
            state=fake.state(),
            country="USA",
            zip_code=fake.zipcode()
        )
        customers.append(c)
    
    # Bulk insert for speed
    db.bulk_save_objects(customers)
    db.commit()

def seed_products(db, num_products=200):
    print(f"Seeding {num_products} products...")
    categories = ['Electronics', 'Clothing', 'Home & Garden', 'Sports', 'Toys']
    products = []
    for i in range(num_products):
        category = random.choice(categories)
        cost = round(random.uniform(10.0, 500.0), 2)
        price = round(cost * random.uniform(1.2, 2.5), 2) # Profit margin 20% to 150%
        
        p = Product(
            sku=f"SKU-{fake.unique.random_number(digits=6)}",
            name=f"{fake.company()} {fake.word().capitalize()}",
            description=fake.text(max_nb_chars=200),
            category=category,
            sub_category=fake.word(),
            brand=fake.company(),
            price=price,
            cost=cost,
            stock_quantity=random.randint(50, 500),
            safety_stock=random.randint(10, 30),
            reorder_point=random.randint(30, 80)
        )
        products.append(p)
    db.bulk_save_objects(products)
    db.commit()

def seed_transactions(db, num_transactions=5000):
    print(f"Seeding {num_transactions} transactions...")
    customers = db.query(Customer.id).all()
    customer_ids = [c[0] for c in customers]
    
    products = db.query(Product).all()
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365*2) # 2 years of data
    
    transactions_to_add = []
    items_to_add = []
    
    for _ in range(num_transactions):
        t_date = fake.date_time_between(start_date=start_date, end_date=end_date)
        
        # Pick 1 to 5 random products for this transaction
        num_items = random.randint(1, 5)
        selected_products = random.sample(products, num_items)
        
        total_amount = 0
        total_discount = 0
        
        t = Transaction(
            transaction_id=fake.unique.uuid4(),
            customer_id=random.choice(customer_ids),
            transaction_date=t_date,
            total_amount=0, # Will update later
            total_discount=0,
            payment_method=random.choice(['Credit Card', 'PayPal', 'Debit Card', 'Cash']),
            status='completed'
        )
        db.add(t)
        db.flush() # To get the transaction ID
        
        for p in selected_products:
            qty = random.randint(1, 3)
            discount = 0.0
            if random.random() < 0.2: # 20% chance of discount
                discount = round(p.price * 0.1, 2)
                
            total_amount += (p.price - discount) * qty
            total_discount += discount * qty
            
            item = TransactionItem(
                transaction_id=t.id,
                product_id=p.id,
                quantity=qty,
                unit_price=p.price,
                discount=discount
            )
            items_to_add.append(item)
            
        t.total_amount = total_amount
        t.total_discount = total_discount
    
    db.bulk_save_objects(items_to_add)
    db.commit()

def main():
    print("Starting data generation...")
    # Make sure tables exist
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Check if DB is already seeded
        if db.query(User).first():
            print("Database already contains data. Skipping seeding.")
            return

        seed_users(db)
        seed_customers(db, num_customers=500)
        seed_products(db, num_products=100)
        seed_transactions(db, num_transactions=2000)
        print("Data generation complete!")
    except Exception as e:
        print(f"An error occurred: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
