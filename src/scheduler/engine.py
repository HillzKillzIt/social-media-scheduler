"""
Scheduling engine — parses schedule.yaml and triggers posts at the right time.
Uses APScheduler for reliable cron/interval/one-shot job management.
"""
import itertools
from datetime import datetime, date
from typing import List, Optional

import pytz
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from src.scheduler.poster import PostingOrchestrator
from src.utils.config import load_schedule_config, load_platform_config
from src.utils.content_loader import scan_content_folder, ContentItem
from src.utils.logger import setup_logger

logger = setup_logger(__name__)

DAY_MAP = {
    "mon": "mon", "tue": "tue", "wed": "wed", "thu": "thu",
    "fri": "fri", "sat": "sat", "sun": "sun",
}


class ContentIterator:
    """Manages sequential or random content selection with cycle tracking."""

    def __init__(self, items: List[ContentItem], strategy: str = "sequential"):
        self.items = items
        self.strategy = strategy
        self._cycle = itertools.cycle(items)
        self._index = 0

    def next(self) -> Optional[ContentItem]:
        if not self.items:
            return None
        if self.strategy == "random":
            import random
            return random.choice(self.items)
        item = next(self._cycle)
        return item


class SchedulerEngine:
    """Parses schedule config and registers APScheduler jobs."""

    def __init__(self, config_dir: str = "./config"):
        self.config_dir = config_dir
        self.schedule_cfg = load_schedule_config(config_dir)
        self.platform_cfg = load_platform_config(config_dir)
        self.global_cfg = self.schedule_cfg.get("global", {})
        self.timezone = pytz.timezone(self.global_cfg.get("timezone", "UTC"))
        self.content_folder = self.global_cfg.get("content_folder", "./content")
        self.scheduler = BlockingScheduler(timezone=self.timezone)

        # Build orchestrator (handles actual posting to each platform)
        self.orchestrator = PostingOrchestrator(
            platform_cfg=self.platform_cfg,
            max_retries=self.global_cfg.get("max_retries", 3),
            retry_delay=self.global_cfg.get("retry_delay_seconds", 30),
        )

        # Load content once
        self.content_items = scan_content_folder(self.content_folder)
        if not self.content_items:
            logger.warning(f"No content found in {self.content_folder}")

    def _make_iterator(self, strategy: str) -> ContentIterator:
        return ContentIterator(self.content_items, strategy)

    def register_jobs(self) -> None:
        """Parse schedules from config and register APScheduler jobs."""
        schedules = self.schedule_cfg.get("schedules", [])
        registered = 0

        for sched in schedules:
            if not sched.get("enabled", True):
                logger.info(f"Schedule '{sched['name']}' is disabled — skipping")
                continue

            platforms = sched.get("platforms", [])
            strategy = sched.get("content_strategy", "sequential")
            caption_override = sched.get("caption_override")
            iterator = self._make_iterator(strategy)
            time_str = sched.get("time", "09:00")
            hour, minute = map(int, time_str.split(":"))
            repeat = sched.get("repeat", "daily")

            def make_job_func(it, plats, cap_override):
                def job():
                    item = it.next()
                    if item is None:
                        logger.warning("No content available for this posting slot.")
                        return
                    if cap_override:
                        item.caption = cap_override
                    self.orchestrator.post_to_platforms(item, plats)
                return job

            job_func = make_job_func(iterator, platforms, caption_override)

            if repeat == "daily":
                trigger = CronTrigger(hour=hour, minute=minute, timezone=self.timezone)
                self.scheduler.add_job(job_func, trigger, name=sched["name"])
                logger.info(f"Registered daily job '{sched['name']}' at {time_str} → {platforms}")

            elif repeat == "weekly":
                days = sched.get("days_of_week", [])
                day_str = ",".join(DAY_MAP.get(d.lower(), d) for d in days)
                trigger = CronTrigger(
                    day_of_week=day_str, hour=hour, minute=minute, timezone=self.timezone
                )
                self.scheduler.add_job(job_func, trigger, name=sched["name"])
                logger.info(f"Registered weekly job '{sched['name']}' on {day_str} at {time_str}")

            elif repeat == "once":
                date_str = sched.get("date")
                if not date_str:
                    logger.warning(f"Schedule '{sched['name']}' has repeat=once but no date.")
                    continue
                run_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
                run_dt = self.timezone.localize(run_dt)
                trigger = DateTrigger(run_date=run_dt, timezone=self.timezone)
                self.scheduler.add_job(job_func, trigger, name=sched["name"])
                logger.info(f"Registered one-time job '{sched['name']}' at {run_dt}")

            registered += 1

        logger.info(f"Registered {registered} schedule(s). Starting scheduler...")

    def run(self) -> None:
        """Register all jobs and start the blocking scheduler."""
        self.register_jobs()
        try:
            self.scheduler.start()
        except KeyboardInterrupt:
            logger.info("Scheduler stopped by user.")
