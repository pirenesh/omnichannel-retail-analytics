from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import logging

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = BackgroundScheduler()

def dummy_task():
    logger.info("Running dummy scheduled task...")
    print("Running dummy scheduled task...")

def start_scheduler():
    # Schedule to run every day at midnight (for example)
    scheduler.add_job(dummy_task, CronTrigger(hour=0, minute=0), id='daily_dummy_task', replace_existing=True)
    scheduler.start()
    logger.info("Scheduler started.")

def shutdown_scheduler():
    scheduler.shutdown()
    logger.info("Scheduler shutdown.")
