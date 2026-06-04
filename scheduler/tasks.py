import asyncio
import logging
from datetime import datetime
from typing import Optional, Callable
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)


class HealthMonitor:
    """Monitor system health and resource usage."""
    
    def __init__(self, manager):
        self.manager = manager
        self.last_stats = None
        self.warnings = []
    
    async def check_health(self) -> dict:
        """Check system health status."""
        try:
            stats = self.manager.get_system_stats()
            
            health = {
                'timestamp': datetime.utcnow().isoformat(),
                'healthy': True,
                'volumes': len(stats['volumes']),
                'targets': stats['target_count'],
                'sessions': stats['session_count'],
                'warnings': []
            }
            
            pool_stats = stats.get('pools', {}).get('main')
            if pool_stats:
                utilization = 100 * pool_stats['allocated_bytes'] / pool_stats['total_bytes']
                health['pool_utilization_percent'] = utilization
                
                if utilization > 90:
                    health['warnings'].append(f"Pool utilization high: {utilization:.1f}%")
                    health['healthy'] = False
                elif utilization > 75:
                    health['warnings'].append(f"Pool utilization warning: {utilization:.1f}%")
            
            self.last_stats = stats
            return health
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                'timestamp': datetime.utcnow().isoformat(),
                'healthy': False,
                'error': str(e)
            }


class SessionCleanup:
    """Clean up inactive sessions."""
    
    def __init__(self, manager, timeout_seconds: int = 300):
        self.manager = manager
        self.timeout_seconds = timeout_seconds
    
    async def cleanup(self):
        """Remove expired sessions."""
        try:
            self.manager.sessions.cleanup_expired_sessions(self.timeout_seconds)
            logger.info("Session cleanup complete")
        except Exception as e:
            logger.error(f"Session cleanup failed: {e}")


class StorageRebalance:
    """Monitor and rebalance storage allocation."""
    
    def __init__(self, manager):
        self.manager = manager
    
    async def rebalance(self):
        """Check storage distribution and optimize if needed."""
        try:
            stats = self.manager.get_system_stats()
            
            pool_stats = stats.get('pools', {}).get('main')
            if not pool_stats:
                return
            
            allocated = pool_stats['allocated_bytes']
            total = pool_stats['total_bytes']
            
            if allocated == 0:
                logger.debug("No volumes allocated")
                return
            
            utilization = allocated / total
            logger.info(f"Storage utilization: {utilization*100:.1f}%")
            
            if utilization > 0.95:
                logger.warning("Storage pool near capacity")
        except Exception as e:
            logger.error(f"Storage rebalance failed: {e}")


class StorageScheduler:
    """Background task scheduler for storage system."""
    
    def __init__(self, manager):
        self.manager = manager
        self.scheduler = AsyncIOScheduler()
        self.health_monitor = HealthMonitor(manager)
        self.session_cleanup = SessionCleanup(manager)
        self.storage_rebalance = StorageRebalance(manager)
    
    async def start(self):
        """Start background scheduler."""
        try:
            self.scheduler.add_job(
                self.health_monitor.check_health,
                IntervalTrigger(seconds=30),
                id='health_monitor',
                name='Health Monitor'
            )
            
            self.scheduler.add_job(
                self.session_cleanup.cleanup,
                IntervalTrigger(seconds=60),
                id='session_cleanup',
                name='Session Cleanup'
            )
            
            self.scheduler.add_job(
                self.storage_rebalance.rebalance,
                IntervalTrigger(seconds=120),
                id='storage_rebalance',
                name='Storage Rebalance'
            )
            
            self.scheduler.start()
            logger.info("Storage scheduler started")
        except Exception as e:
            logger.error(f"Scheduler startup failed: {e}")
    
    async def stop(self):
        """Stop scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Storage scheduler stopped")
    
    def get_jobs(self) -> list:
        """Get scheduled jobs."""
        return self.scheduler.get_jobs()
    
    def pause_job(self, job_id: str) -> bool:
        """Pause a job."""
        try:
            self.scheduler.pause_job(job_id)
            return True
        except:
            return False
    
    def resume_job(self, job_id: str) -> bool:
        """Resume a job."""
        try:
            self.scheduler.resume_job(job_id)
            return True
        except:
            return False


class MonitoringService:
    """Provides monitoring data for admin operations."""
    
    def __init__(self, scheduler: StorageScheduler):
        self.scheduler = scheduler
        self.health_history = []
    
    def get_current_health(self) -> Optional[dict]:
        """Get latest health status."""
        if self.scheduler.health_monitor.last_stats:
            return {
                'status': 'ok',
                'stats': self.scheduler.health_monitor.last_stats
            }
        return None
    
    def get_scheduled_jobs(self) -> list:
        """Get all scheduled background jobs."""
        jobs = self.scheduler.get_jobs()
        return [
            {
                'id': job.id,
                'name': job.name,
                'trigger': str(job.trigger),
                'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None
            } for job in jobs
        ]
    
    def get_metrics(self) -> dict:
        """Get system metrics."""
        stats = self.scheduler.health_monitor.last_stats
        if not stats:
            return {}
        
        metrics = {
            'timestamp': datetime.utcnow().isoformat(),
            'volume_count': stats.get('volume_count', 0),
            'snapshot_count': stats.get('snapshot_count', 0),
            'target_count': stats.get('target_count', 0),
            'session_count': stats.get('session_count', 0),
        }
        
        pools = stats.get('pools', {})
        if 'main' in pools:
            pool = pools['main']
            metrics['pool'] = {
                'total_bytes': pool.get('total_bytes', 0),
                'allocated_bytes': pool.get('allocated_bytes', 0),
                'free_bytes': pool.get('free_bytes', 0),
                'utilization_percent': 100 * pool.get('allocated_bytes', 0) / max(1, pool.get('total_bytes', 1))
            }
        
        return metrics
