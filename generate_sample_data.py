import os
import sys
import random
from datetime import datetime, timedelta
from faker import Faker
from tqdm import tqdm
import math

# Setup path for backend imports
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from backend.database.database import SessionLocal, engine, Base
from backend.models.customer import Customer
from backend.models.product import Product
from backend.models.transaction import Transaction, TransactionItem
from backend.models.user import User, RoleEnum
from passlib.context import CryptContext

fake = Faker()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Constants
NUM_CUSTOMERS = 1000
NUM_PRODUCTS = 500
NUM_TRANSACTIONS = 10000
NUM_ITEMS = 25000
NUM_CATEGORIES = 25
NUM_SUPPLIERS = 15
NUM_STORES = 5
YEARS_OF_DATA = 2

STORES = [f"Store {fake.city()}" for _ in range(NUM_STORES)]
SUPPLIERS = [fake.company() for _ in range(NUM_SUPPLIERS)]
CATEGORIES = [fake.word().capitalize() for _ in range(NUM_CATEGORIES)]
BRANDS = [fake.company() for _ in range(50)]

def get_password_hash(password):
    return pwd_context.hash(password)

def is_festival_season(date):
    # E.g. November and December for Black Friday / Christmas
    return date.month in [11, 12]

def get_seasonal_multiplier(date):
    # Summer vs Winter trends
    month = date.month
    if month in [6, 7, 8]:
        return 1.2 # Summer spike
    elif is_festival_season(date):
        return 2.0 # Huge festival spike
    return 1.0

def generate_customers(db):
    print("Generating Customers...")
    customers = []
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365*YEARS_OF_DATA)
    
    for _ in tqdm(range(NUM_CUSTOMERS)):
        c = Customer(
            first_name=fake.first_name(),
            last_name=fake.last_name(),
            email=fake.unique.email(),
            phone=fake.phone_number()[:50],
            address=fake.street_address(),
            city=fake.city(),
            state=fake.state(),
            country=fake.country(),
            zip_code=fake.zipcode(),
            gender=random.choice(["Male", "Female", "Other"]),
            age=random.randint(18, 75),
            join_date=fake.date_time_between(start_date=start_date, end_date=end_date)
        )
        customers.append(c)
    
    db.bulk_save_objects(customers)
    db.commit()
    print("Customers generated.\n")

def generate_products(db):
    print("Generating Products...")
    products = []
    
    for _ in tqdm(range(NUM_PRODUCTS)):
        cost = round(random.uniform(5.0, 500.0), 2)
        price = round(cost * random.uniform(1.2, 3.0), 2)
        
        p = Product(
            sku=f"SKU-{fake.unique.random_number(digits=8)}",
            name=f"{fake.word().capitalize()} {fake.word().capitalize()}",
            description=fake.text(max_nb_chars=200),
            category=random.choice(CATEGORIES),
            sub_category=fake.word(),
            brand=random.choice(BRANDS),
            supplier=random.choice(SUPPLIERS),
            price=price,
            cost=cost,
            stock_quantity=random.randint(10, 1000),
            safety_stock=random.randint(5, 50),
            reorder_point=random.randint(20, 100)
        )
        products.append(p)
        
    db.bulk_save_objects(products)
    db.commit()
    print("Products generated.\n")

def generate_transactions(db):
    print("Generating Transactions & Items...")
    
    customer_ids = [c[0] for c in db.query(Customer.id).all()]
    products = db.query(Product).all()
    
    if not customer_ids or not products:
        print("Please generate customers and products first.")
        return

    end_date = datetime.now()
    start_date = end_date - timedelta(days=365*YEARS_OF_DATA)
    total_days = (end_date - start_date).days
    
    transactions_batch = []
    items_batch = []
    
    # Generate dates with seasonality and weekend spikes
    dates = []
    for _ in range(NUM_TRANSACTIONS):
        # Base random date
        base_date = start_date + timedelta(days=random.randint(0, total_days))
        
        # Apply logic: higher chance to land on weekends or festivals
        multiplier = get_seasonal_multiplier(base_date)
        is_weekend = base_date.weekday() >= 5
        
        # Simple rejection sampling to cluster dates around spikes
        prob = (multiplier * (1.5 if is_weekend else 1.0)) / 3.0 # max possible multiplier is 2.0 * 1.5 = 3.0
        
        if random.random() < prob:
            dates.append(base_date)
            
    # If we don't have enough, fill the rest randomly
    while len(dates) < NUM_TRANSACTIONS:
        dates.append(start_date + timedelta(days=random.randint(0, total_days)))
        
    # Sort dates for realism
    dates.sort()
    
    # We want exactly NUM_ITEMS. So average items per transaction:
    avg_items = max(1, math.floor(NUM_ITEMS / NUM_TRANSACTIONS))
    items_created = 0
    
    for i, t_date in enumerate(tqdm(dates)):
        # Calculate items for this transaction to reach exactly NUM_ITEMS over time
        remaining_tx = NUM_TRANSACTIONS - i
        remaining_items = NUM_ITEMS - items_created
        
        if remaining_tx == 1:
            num_items = remaining_items
        else:
            # Poisson-like distribution around the average needed
            current_avg = remaining_items / remaining_tx
            num_items = max(1, int(random.gauss(current_avg, 1)))
            num_items = min(num_items, remaining_items - (remaining_tx - 1)) # ensure enough left for 1 per tx
        
        # Refunds/Returns logic (5% chance)
        status = "completed"
        if random.random() < 0.05:
            status = random.choice(["refunded", "returned", "cancelled"])
            
        selected_products = random.sample(products, num_items)
        
        t = Transaction(
            transaction_id=fake.unique.uuid4(),
            customer_id=random.choice(customer_ids),
            transaction_date=t_date,
            total_amount=0, 
            total_discount=0,
            tax=0,
            payment_method=random.choice(['Credit Card', 'PayPal', 'Debit Card', 'Cash']),
            store=random.choice(STORES),
            status=status
        )
        
        db.add(t)
        db.flush() # flush to get transaction ID
        
        t_amount = 0
        t_discount = 0
        t_tax_rate = 0.08 # 8% tax
        
        for p in selected_products:
            qty = random.randint(1, 4)
            
            # Random discount up to 20%, more likely in festival season
            discount = 0.0
            if random.random() < (0.4 if is_festival_season(t_date) else 0.1):
                discount = round(p.price * random.uniform(0.05, 0.20), 2)
                
            line_total = (p.price - discount) * qty
            t_amount += line_total
            t_discount += discount * qty
            
            item = TransactionItem(
                transaction_id=t.id,
                product_id=p.id,
                quantity=qty,
                unit_price=p.price,
                discount=discount
            )
            items_batch.append(item)
            items_created += 1
            
        t.tax = round(t_amount * t_tax_rate, 2)
        t.total_amount = round(t_amount + t.tax, 2)
        t.total_discount = round(t_discount, 2)
        
        # Commit in batches to prevent memory bloat
        if i % 1000 == 0:
            db.bulk_save_objects(items_batch)
            db.commit()
            items_batch = []
            
    # Final commit
    if items_batch:
        db.bulk_save_objects(items_batch)
    db.commit()
    print("Transactions & Items generated.\n")

def main():
    print("Starting Advanced Data Generation...\n")
    
    # Initialize DB schema
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Check if DB is already seeded, if so, ask user or clear it
        if db.query(Customer).count() > 0:
            print("Database already contains data.")
            print("Clearing old data for fresh generation...")
            db.query(TransactionItem).delete()
            db.query(Transaction).delete()
            db.query(Product).delete()
            db.query(Customer).delete()
            db.commit()
            
        generate_customers(db)
        generate_products(db)
        generate_transactions(db)
        
        print(f"Data generation complete! Successfully generated:")
        print(f"- {NUM_CUSTOMERS} Customers")
        print(f"- {NUM_PRODUCTS} Products")
        print(f"- {NUM_TRANSACTIONS} Transactions")
        print(f"- {NUM_ITEMS} Transaction Items")
        
    except Exception as e:
        print(f"An error occurred: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
