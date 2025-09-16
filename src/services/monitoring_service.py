"""
Comprehensive monitoring service for system health and performance tracking.
"""
import sys
import os
import asyncio
import logging
import psutil
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from services.task_queue_service import task_queue_service
from managers.concurrent_connection_manager import concurrent_connection_manager
from managers.session_isolation_manager import session_isolation_manager
from services.concurrent_agent_service import concurrent_agent_service
from middleware.rate_limiting import rate_limiter

logger = logging.getLogger(__name__)


@dataclass
class SystemMetrics:
    """System performance metrics."""
    timestamp: str
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_available_mb: float
    disk_usage_percent: float
    disk_free_gb: float
    network_bytes_sent: int
    network_bytes_recv: int
    load_average: List[float]


@dataclass
class ApplicationMetrics:
    """Application-specific metrics."""
    timestamp: str
    active_connections: int
    active_sessions: int
    active_users: int
    queue_size: int
    processing_tasks: int
    completed_tasks: int
    failed_tasks: int
    avg_processing_time: float
    error_rate: float


@dataclass
class Alert:
    """System alert."""
    id: str
    timestamp: str
    level: str  # 'info', 'warning', 'error', 'critical'
    category: str  # 'system', 'application', 'queue', 'connection'
    message: str
    details: Dict[str, Any]
    resolved: bool = False


class MonitoringService:
    """Comprehensive monitoring service for system health and performance."""
    
    def __init__(self):
        self.metrics_history: List[SystemMetrics] = []
        self.app_metrics_history: List[ApplicationMetrics] = []
        self.alerts: List[Alert] = []
        
        # Monitoring configuration
        self.config = {
            'metrics_retention_hours': 24,
            'alert_thresholds': {
                'cpu_percent': 80.0,
                'memory_percent': 85.0,
                'disk_usage_percent': 90.0,
                'queue_size': 100,
                'error_rate': 0.05,  # 5%
                'avg_processing_time': 120.0,  # 2 minutes
                'active_connections': 1000
            },
            'collection_interval': 30,  # seconds
            'alert_cooldown': 300  # 5 minutes
        }
        
        # Network monitoring
        self.last_network_stats = None
        self.network_stats_start_time = time.time()
        
        # Alert cooldown tracking
        self.alert_cooldowns: Dict[str, datetime] = {}
        
        # Start monitoring tasks
        self._monitoring_task = None
        self._start_monitoring()
    
    async def get_system_metrics(self) -> SystemMetrics:
        """Get current system performance metrics."""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory metrics
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_mb = memory.used / (1024 * 1024)
            memory_available_mb = memory.available / (1024 * 1024)
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            disk_usage_percent = (disk.used / disk.total) * 100
            disk_free_gb = disk.free / (1024 * 1024 * 1024)
            
            # Network metrics
            network = psutil.net_io_counters()
            network_bytes_sent = network.bytes_sent
            network_bytes_recv = network.bytes_recv
            
            # Load average (Unix-like systems)
            try:
                load_average = list(psutil.getloadavg())
            except AttributeError:
                load_average = [0.0, 0.0, 0.0]  # Windows doesn't have load average
            
            return SystemMetrics(
                timestamp=datetime.utcnow().isoformat(),
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_used_mb=memory_used_mb,
                memory_available_mb=memory_available_mb,
                disk_usage_percent=disk_usage_percent,
                disk_free_gb=disk_free_gb,
                network_bytes_sent=network_bytes_sent,
                network_bytes_recv=network_bytes_recv,
                load_average=load_average
            )
            
        except Exception as e:
            logger.error(f"Error getting system metrics: {e}")
            raise
    
    async def get_application_metrics(self) -> ApplicationMetrics:
        """Get current application metrics."""
        try:
            # Get connection stats
            connection_stats = self.concurrent_connection_manager.get_connection_stats()
            
            # Get queue stats
            queue_stats = await self.task_queue_service.get_queue_status()
            
            # Get processing stats
            processing_stats = await self.concurrent_agent_service.get_processing_stats()
            
            # Calculate metrics
            active_connections = connection_stats.get('total_connections', 0)
            active_sessions = connection_stats.get('total_sessions', 0)
            active_users = connection_stats.get('total_users', 0)
            queue_size = queue_stats.get('total_queued', 0)
            
            # Processing metrics
            processing_data = processing_stats.get('processing_stats', {})
            processing_tasks = processing_data.get('processing_requests', 0)
            completed_tasks = processing_data.get('completed_requests', 0)
            failed_tasks = processing_data.get('failed_requests', 0)
            avg_processing_time = processing_data.get('avg_processing_time', 0.0)
            
            # Calculate error rate
            total_tasks = completed_tasks + failed_tasks
            error_rate = (failed_tasks / total_tasks) if total_tasks > 0 else 0.0
            
            return ApplicationMetrics(
                timestamp=datetime.utcnow().isoformat(),
                active_connections=active_connections,
                active_sessions=active_sessions,
                active_users=active_users,
                queue_size=queue_size,
                processing_tasks=processing_tasks,
                completed_tasks=completed_tasks,
                failed_tasks=failed_tasks,
                avg_processing_time=avg_processing_time,
                error_rate=error_rate
            )
            
        except Exception as e:
            logger.error(f"Error getting application metrics: {e}")
            raise
    
    async def collect_metrics(self):
        """Collect and store current metrics."""
        try:
            # Collect system metrics
            system_metrics = await self.get_system_metrics()
            self.metrics_history.append(system_metrics)
            
            # Collect application metrics
            app_metrics = await self.get_application_metrics()
            self.app_metrics_history.append(app_metrics)
            
            # Check for alerts
            await self._check_alerts(system_metrics, app_metrics)
            
            # Cleanup old metrics
            await self._cleanup_old_metrics()
            
            logger.debug(f"Collected metrics: CPU {system_metrics.cpu_percent}%, Memory {system_metrics.memory_percent}%, Queue {app_metrics.queue_size}")
            
        except Exception as e:
            logger.error(f"Error collecting metrics: {e}")
    
    async def _check_alerts(self, system_metrics: SystemMetrics, app_metrics: ApplicationMetrics):
        """Check for alert conditions."""
        try:
            now = datetime.utcnow()
            thresholds = self.config['alert_thresholds']
            
            # System alerts
            if system_metrics.cpu_percent > thresholds['cpu_percent']:
                await self._create_alert(
                    'system',
                    'warning',
                    f'High CPU usage: {system_metrics.cpu_percent:.1f}%',
                    {'cpu_percent': system_metrics.cpu_percent, 'threshold': thresholds['cpu_percent']}
                )
            
            if system_metrics.memory_percent > thresholds['memory_percent']:
                await self._create_alert(
                    'system',
                    'warning',
                    f'High memory usage: {system_metrics.memory_percent:.1f}%',
                    {'memory_percent': system_metrics.memory_percent, 'threshold': thresholds['memory_percent']}
                )
            
            if system_metrics.disk_usage_percent > thresholds['disk_usage_percent']:
                await self._create_alert(
                    'system',
                    'critical',
                    f'High disk usage: {system_metrics.disk_usage_percent:.1f}%',
                    {'disk_usage_percent': system_metrics.disk_usage_percent, 'threshold': thresholds['disk_usage_percent']}
                )
            
            # Application alerts
            if app_metrics.queue_size > thresholds['queue_size']:
                await self._create_alert(
                    'queue',
                    'warning',
                    f'High queue size: {app_metrics.queue_size}',
                    {'queue_size': app_metrics.queue_size, 'threshold': thresholds['queue_size']}
                )
            
            if app_metrics.error_rate > thresholds['error_rate']:
                await self._create_alert(
                    'application',
                    'error',
                    f'High error rate: {app_metrics.error_rate:.2%}',
                    {'error_rate': app_metrics.error_rate, 'threshold': thresholds['error_rate']}
                )
            
            if app_metrics.avg_processing_time > thresholds['avg_processing_time']:
                await self._create_alert(
                    'application',
                    'warning',
                    f'Slow processing: {app_metrics.avg_processing_time:.1f}s average',
                    {'avg_processing_time': app_metrics.avg_processing_time, 'threshold': thresholds['avg_processing_time']}
                )
            
            if app_metrics.active_connections > thresholds['active_connections']:
                await self._create_alert(
                    'connection',
                    'warning',
                    f'High connection count: {app_metrics.active_connections}',
                    {'active_connections': app_metrics.active_connections, 'threshold': thresholds['active_connections']}
                )
            
        except Exception as e:
            logger.error(f"Error checking alerts: {e}")
    
    async def _create_alert(self, category: str, level: str, message: str, details: Dict[str, Any]):
        """Create a new alert if not in cooldown."""
        try:
            # Create alert key for cooldown
            alert_key = f"{category}_{level}_{message}"
            
            # Check cooldown
            if alert_key in self.alert_cooldowns:
                last_alert = self.alert_cooldowns[alert_key]
                if datetime.utcnow() - last_alert < timedelta(seconds=self.config['alert_cooldown']):
                    return  # Still in cooldown
            
            # Create alert
            alert = Alert(
                id=f"alert_{int(time.time())}_{len(self.alerts)}",
                timestamp=datetime.utcnow().isoformat(),
                level=level,
                category=category,
                message=message,
                details=details
            )
            
            self.alerts.append(alert)
            self.alert_cooldowns[alert_key] = datetime.utcnow()
            
            logger.warning(f"Alert created: {level.upper()} - {message}")
            
        except Exception as e:
            logger.error(f"Error creating alert: {e}")
    
    async def get_health_status(self) -> Dict[str, Any]:
        """Get overall system health status."""
        try:
            # Get current metrics
            system_metrics = await self.get_system_metrics()
            app_metrics = await self.get_application_metrics()
            
            # Determine health status
            health_status = 'healthy'
            issues = []
            
            thresholds = self.config['alert_thresholds']
            
            # Check system health
            if system_metrics.cpu_percent > thresholds['cpu_percent']:
                health_status = 'degraded'
                issues.append(f'High CPU usage: {system_metrics.cpu_percent:.1f}%')
            
            if system_metrics.memory_percent > thresholds['memory_percent']:
                health_status = 'degraded'
                issues.append(f'High memory usage: {system_metrics.memory_percent:.1f}%')
            
            if system_metrics.disk_usage_percent > thresholds['disk_usage_percent']:
                health_status = 'critical'
                issues.append(f'High disk usage: {system_metrics.disk_usage_percent:.1f}%')
            
            # Check application health
            if app_metrics.error_rate > thresholds['error_rate']:
                health_status = 'critical'
                issues.append(f'High error rate: {app_metrics.error_rate:.2%}')
            
            if app_metrics.queue_size > thresholds['queue_size']:
                health_status = 'degraded'
                issues.append(f'High queue size: {app_metrics.queue_size}')
            
            # Get recent alerts
            recent_alerts = [
                alert for alert in self.alerts
                if datetime.fromisoformat(alert.timestamp) > datetime.utcnow() - timedelta(hours=1)
            ]
            
            return {
                'status': health_status,
                'timestamp': datetime.utcnow().isoformat(),
                'issues': issues,
                'recent_alerts': len(recent_alerts),
                'system_metrics': asdict(system_metrics),
                'application_metrics': asdict(app_metrics),
                'uptime': time.time() - self.network_stats_start_time
            }
            
        except Exception as e:
            logger.error(f"Error getting health status: {e}")
            return {
                'status': 'unknown',
                'error': str(e),
                'timestamp': datetime.utcnow().isoformat()
            }
    
    async def get_metrics_summary(self, hours: int = 1) -> Dict[str, Any]:
        """Get metrics summary for the specified time period."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            # Filter metrics by time
            recent_system_metrics = [
                m for m in self.metrics_history
                if datetime.fromisoformat(m.timestamp) > cutoff_time
            ]
            
            recent_app_metrics = [
                m for m in self.app_metrics_history
                if datetime.fromisoformat(m.timestamp) > cutoff_time
            ]
            
            if not recent_system_metrics or not recent_app_metrics:
                return {'error': 'No metrics available for the specified time period'}
            
            # Calculate averages
            avg_cpu = sum(m.cpu_percent for m in recent_system_metrics) / len(recent_system_metrics)
            avg_memory = sum(m.memory_percent for m in recent_system_metrics) / len(recent_system_metrics)
            avg_queue_size = sum(m.queue_size for m in recent_app_metrics) / len(recent_app_metrics)
            avg_processing_time = sum(m.avg_processing_time for m in recent_app_metrics) / len(recent_app_metrics)
            
            # Calculate peaks
            max_cpu = max(m.cpu_percent for m in recent_system_metrics)
            max_memory = max(m.memory_percent for m in recent_system_metrics)
            max_queue_size = max(m.queue_size for m in recent_app_metrics)
            
            return {
                'time_period_hours': hours,
                'metrics_count': len(recent_system_metrics),
                'averages': {
                    'cpu_percent': avg_cpu,
                    'memory_percent': avg_memory,
                    'queue_size': avg_queue_size,
                    'processing_time': avg_processing_time
                },
                'peaks': {
                    'cpu_percent': max_cpu,
                    'memory_percent': max_memory,
                    'queue_size': max_queue_size
                },
                'current': {
                    'system': asdict(recent_system_metrics[-1]),
                    'application': asdict(recent_app_metrics[-1])
                },
                'timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting metrics summary: {e}")
            return {'error': str(e)}
    
    async def get_alerts(self, limit: int = 50, unresolved_only: bool = False) -> List[Dict[str, Any]]:
        """Get recent alerts."""
        try:
            alerts = self.alerts.copy()
            
            if unresolved_only:
                alerts = [alert for alert in alerts if not alert.resolved]
            
            # Sort by timestamp (newest first)
            alerts.sort(key=lambda x: x.timestamp, reverse=True)
            
            # Limit results
            alerts = alerts[:limit]
            
            return [asdict(alert) for alert in alerts]
            
        except Exception as e:
            logger.error(f"Error getting alerts: {e}")
            return []
    
    async def resolve_alert(self, alert_id: str) -> bool:
        """Mark an alert as resolved."""
        try:
            for alert in self.alerts:
                if alert.id == alert_id:
                    alert.resolved = True
                    logger.info(f"Alert {alert_id} marked as resolved")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error resolving alert {alert_id}: {e}")
            return False
    
    async def _cleanup_old_metrics(self):
        """Clean up old metrics data."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=self.config['metrics_retention_hours'])
            
            # Clean system metrics
            self.metrics_history = [
                m for m in self.metrics_history
                if datetime.fromisoformat(m.timestamp) > cutoff_time
            ]
            
            # Clean application metrics
            self.app_metrics_history = [
                m for m in self.app_metrics_history
                if datetime.fromisoformat(m.timestamp) > cutoff_time
            ]
            
            # Clean old alerts (keep for 7 days)
            alert_cutoff = datetime.utcnow() - timedelta(days=7)
            self.alerts = [
                alert for alert in self.alerts
                if datetime.fromisoformat(alert.timestamp) > alert_cutoff
            ]
            
        except Exception as e:
            logger.error(f"Error cleaning up old metrics: {e}")
    
    def _start_monitoring(self):
        """Start the monitoring task."""
        if self._monitoring_task is None or self._monitoring_task.done():
            self._monitoring_task = asyncio.create_task(self._monitoring_loop())
    
    async def _monitoring_loop(self):
        """Main monitoring loop."""
        while True:
            try:
                await self.collect_metrics()
                await asyncio.sleep(self.config['collection_interval'])
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(60)  # Wait a minute before retrying


# Global monitoring service instance
monitoring_service = MonitoringService()
