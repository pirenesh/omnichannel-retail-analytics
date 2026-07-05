from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import pandas as pd
import os
from datetime import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from backend.database.database import get_db
from backend.models.transaction import Transaction
from backend.utils.auth import get_current_active_user

router = APIRouter(
    prefix="/api/reports",
    tags=["Reports"]
)

REPORTS_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "reports_output")
os.makedirs(REPORTS_DIR, exist_ok=True)

@router.get("/sales")
def generate_sales_report(format: str = 'csv', db: Session = Depends(get_db), current_user = Depends(get_current_active_user)):
    transactions = pd.read_sql(db.query(Transaction).statement, db.bind)
    if transactions.empty:
        raise HTTPException(status_code=404, detail="No transaction data available for reports.")
        
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if format == 'csv':
        filepath = os.path.join(REPORTS_DIR, f"sales_report_{timestamp}.csv")
        transactions.to_csv(filepath, index=False)
        return FileResponse(filepath, media_type="text/csv", filename=f"sales_report_{timestamp}.csv")
        
    elif format == 'excel':
        filepath = os.path.join(REPORTS_DIR, f"sales_report_{timestamp}.xlsx")
        transactions.to_excel(filepath, index=False)
        return FileResponse(filepath, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", filename=f"sales_report_{timestamp}.xlsx")
        
    elif format == 'pdf':
        filepath = os.path.join(REPORTS_DIR, f"sales_report_{timestamp}.pdf")
        c = canvas.Canvas(filepath, pagesize=letter)
        c.drawString(100, 750, f"Retail Sales Report - {datetime.now().strftime('%Y-%m-%d')}")
        c.drawString(100, 730, f"Total Transactions: {len(transactions)}")
        c.drawString(100, 710, f"Total Revenue: ${transactions['total_amount'].sum():,.2f}")
        c.save()
        return FileResponse(filepath, media_type="application/pdf", filename=f"sales_report_{timestamp}.pdf")
        
    else:
        raise HTTPException(status_code=400, detail="Invalid format. Supported formats: csv, excel, pdf.")
