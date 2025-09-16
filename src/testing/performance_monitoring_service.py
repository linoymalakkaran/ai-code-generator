"""
Performance Monitoring Service for real-time system performance tracking.
"""
import sys
import os
import asyncio
import logging
import time
import psutil
import json
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import aiohttp
import redis.asyncio as redis
from celery import Celery

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

logger = logging.getLogger(__name__)


@dataclass
class SystemMetrics:
    """System-level performance metrics."""
    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_gb: float
    memory_total_gb: float
    disk_percent: float
    disk_used_gb: float
    disk_total_gb: float
    network_bytes_sent: int
    network_bytes_recv: int
    load_average: Tuple[float, float, float]


@dataclass
class ApplicationMetrics:
    """Application-level performance metrics."""
    timestamp: datetime
    active_sessions: int
    active_users: int
    active_connections: int
    active_tasks: int
    queue_size: int
    worker_count: int
    avg_response_time: float
    requests_per_second: float
    error_rate: float
    memory_usage_mb: float


@dataclass
class PerformanceAlert:
    """Performance alert data."""
    alert_id: str
    timestamp: datetime
    alert_type: str
    severity: str
    message: str
    metric_name: str
    metric_value: float
    threshold: float
    resolved: bool = False


class PerformanceMonitoringService:
    """Service for monitoring system and application performance."""
    
    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        celery_app_name: str = "ai_processor",
        monitoring_interval: int = 30
    ):
        self.redis_url = redis_url
        self.celery_app_name = celery_app_name
        self.monitoring_interval = monitoring_interval
        self.redis_client: Optional[redis.Redis] = None
        self.celery_app: Optional[Celery] = None
        self.monitoring_active = False
        self.metrics_history: List[Dict[str, Any]] = []
        self.alerts: List[PerformanceAlert] = []
        self.alert_thresholds = {
            "cpu_percent": 80.0,
            "memory_percent": 85.0,
            "disk_percent": 90.0,
            "avg_response_time": 10.0,
            "error_rate": 5.0,
            "queue_size": 100,
            "active_connections": 1000
        }
    
    async def initialize(self):
        """Initialize the monitoring service."""
        try:
            # Initialize Redis client
            self.redis_client = redis.from_url(self.redis_url, decode_responses=True)
            await self.redis_client.ping()
            logger.info("Redis client initialized for performance monitoring")
            
            # Initialize Celery app
            self.celery_app = Celery(self.celery_app_name)
            self.celery_app.config_from_object('src.celery_config')
            logger.info("Celery app initialized for performance monitoring")
            
        except Exception as e:
            logger.error(f"Failed to initialize performance monitoring: {e}")
            raise
    
    async def start_monitoring(self):
        """Start continuous performance monitoring."""
        if self.monitoring_active:
            logger.warning("Performance monitoring is already active")
            return
        
        self.monitoring_active = True
        logger.info("Starting performance monitoring...")
        
        try:
            while self.monitoring_active:
                # Collect metrics
                system_metrics = await self._collect_system_metrics()
                app_metrics = await self._collect_application_metrics()
                
                # Store metrics
                await self._store_metrics(system_metrics, app_metrics)
                
                # Check for alerts
                await self._check_alerts(system_metrics, app_metrics)
                
                # Clean up old data
                await self._cleanup_old_data()
                
                # Wait for next monitoring cycle
                await asyncio.sleep(self.monitoring_interval)
                
        except Exception as e:
            logger.error(f"Error in performance monitoring loop: {e}")
        finally:
            self.monitoring_active = False
            logger.info("Performance monitoring stopped")
    
    async def stop_monitoring(self):
        """Stop performance monitoring."""
        self.monitoring_active = False
        logger.info("Stopping performance monitoring...")
    
    async def _collect_system_metrics(self) -> SystemMetrics:
        """Collect system-level performance metrics."""
        try:
            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory metrics
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_gb = memory.used / (1024**3)
            memory_total_gb = memory.total / (1024**3)
            
            # Disk metrics
            disk = psutil.disk_usage('/')
            disk_percent = (disk.used / disk.total) * 100
            disk_used_gb = disk.used / (1024**3)
            disk_total_gb = disk.total / (1024**3)
            
            # Network metrics
            network = psutil.net_io_counters()
            network_bytes_sent = network.bytes_sent
            network_bytes_recv = network.bytes_recv
            
            # Load average
            load_average = psutil.getloadavg()
            
            return SystemMetrics(
                timestamp=datetime.utcnow(),
                cpu_percent=cpu_percent,
                memory_percent=memory_percent,
                memory_used_gb=memory_used_gb,
                memory_total_gb=memory_total_gb,
                disk_percent=disk_percent,
                disk_used_gb=disk_used_gb,
                disk_total_gb=disk_total_gb,
                network_bytes_sent=network_bytes_sent,
                network_bytes_recv=network_bytes_recv,
                load_average=load_average
            )
            
        except Exception as e:
            logger.error(f"Error collecting system metrics: {e}")
            raise
    
    async def _collect_application_metrics(self) -> ApplicationMetrics:
        """Collect application-level performance metrics."""
        try:
            # Get connection stats from Redis
            connection_stats = await self._get_connection_stats()
            
            # Get Celery queue metrics
            queue_metrics = await self._get_celery_metrics()
            
            # Get response time metrics
            response_time_metrics = await self._get_response_time_metrics()
            
            # Get error rate
            error_rate = await self._get_error_rate()
            
            return ApplicationMetrics(
                timestamp=datetime.utcnow(),
                active_sessions=connection_stats.get("total_sessions", 0),
                active_users=connection_stats.get("total_users", 0),
                active_connections=connection_stats.get("total_connections", 0),
                active_tasks=connection_stats.get("total_active_tasks", 0),
                queue_size=queue_metrics.get("total_queued", 0),
                worker_count=queue_metrics.get("active_workers", 0),
                avg_response_time=response_time_metrics.get("avg_response_time", 0.0),
                requests_per_second=response_time_metrics.get("requests_per_second", 0.0),
                error_rate=error_rate,
                memory_usage_mb=psutil.Process().memory_info().rss / (1024**2)
            )
            
        except Exception as e:
            logger.error(f"Error collecting application metrics: {e}")
            raise
    
    async def _get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics from Redis."""
        try:
            if not self.redis_client:
                return {}
            
            # Get connection stats from Redis
            stats_key = "connection_stats"
            stats_data = await self.redis_client.get(stats_key)
            
            if stats_data:
                return json.loads(stats_data)
            else:
                return {}
                
        except Exception as e:
            logger.error(f"Error getting connection stats: {e}")
            return {}
    
    async def _get_celery_metrics(self) -> Dict[str, Any]:
        """Get Celery queue and worker metrics."""
        try:
            if not self.celery_app:
                return {}
            
            # Get active workers
            inspect = self.celery_app.control.inspect()
            active_workers = inspect.active()
            worker_count = len(active_workers) if active_workers else 0
            
            # Get queue sizes
            queue_sizes = {}
            total_queued = 0
            
            try:
                # Get queue sizes from Redis
                if self.redis_client:
                    for queue_name in ["ai_processing", "chat_processing", "file_processing"]:
                        size = await self.redis_client.llen(queue_name)
                        queue_sizes[queue_name] = size
                        total_queued += size
            except Exception as e:
                logger.warning(f"Could not get queue sizes: {e}")
            
            return {
                "active_workers": worker_count,
                "queue_sizes": queue_sizes,
                "total_queued": total_queued
            }
            
        except Exception as e:
            logger.error(f"Error getting Celery metrics: {e}")
            return {}
    
    async def _get_response_time_metrics(self) -> Dict[str, Any]:
        """Get response time metrics from Redis."""
        try:
            if not self.redis_client:
                return {}
            
            # Get response time data from Redis
            response_times_key = "response_times"
            response_times_data = await self.redis_client.lrange(response_times_key, 0, -1)
            
            if response_times_data:
                response_times = [float(rt) for rt in response_times_data]
                avg_response_time = sum(response_times) / len(response_times)
                
                # Calculate requests per second (last minute)
                current_time = time.time()
                recent_times = [float(rt) for rt in response_times_data if current_time - float(rt) < 60]
                requests_per_second = len(recent_times) / 60.0
                
                return {
                    "avg_response_time": avg_response_time,
                    "requests_per_second": requests_per_second,
                    "total_requests": len(response_times)
                }
            else:
                return {}
                
        except Exception as e:
            logger.error(f"Error getting response time metrics: {e}")
            return {}
    
    async def _get_error_rate(self) -> float:
        """Get error rate from Redis."""
        try:
            if not self.redis_client:
                return 0.0
            
            # Get error count and total requests from Redis
            error_count = await self.redis_client.get("error_count") or 0
            total_requests = await self.redis_client.get("total_requests") or 0
            
            if int(total_requests) > 0:
                return (int(error_count) / int(total_requests)) * 100
            else:
                return 0.0
                
        except Exception as e:
            logger.error(f"Error getting error rate: {e}")
            return 0.0
    
    async def _store_metrics(self, system_metrics: SystemMetrics, app_metrics: ApplicationMetrics):
        """Store metrics in Redis and local history."""
        try:
            # Store in Redis
            if self.redis_client:
                metrics_data = {
                    "system": asdict(system_metrics),
                    "application": asdict(app_metrics)
                }
                
                # Store with timestamp as key
                timestamp_key = f"metrics:{int(system_metrics.timestamp.timestamp())}"
                await self.redis_client.setex(timestamp_key, 3600, json.dumps(metrics_data, default=str))
                
                # Update latest metrics
                await self.redis_client.setex("latest_metrics", 60, json.dumps(metrics_data, default=str))
            
            # Store in local history
            self.metrics_history.append({
                "timestamp": system_metrics.timestamp,
                "system": asdict(system_metrics),
                "application": asdict(app_metrics)
            })
            
            # Keep only last 1000 entries
            if len(self.metrics_history) > 1000:
                self.metrics_history = self.metrics_history[-1000:]
                
        except Exception as e:
            logger.error(f"Error storing metrics: {e}")
    
    async def _check_alerts(self, system_metrics: SystemMetrics, app_metrics: ApplicationMetrics):
        """Check for performance alerts based on thresholds."""
        try:
            # Check system metrics
            await self._check_system_alerts(system_metrics)
            
            # Check application metrics
            await self._check_application_alerts(app_metrics)
            
        except Exception as e:
            logger.error(f"Error checking alerts: {e}")
    
    async def _check_system_alerts(self, metrics: SystemMetrics):
        """Check system-level alerts."""
        alerts_to_check = [
            ("cpu_percent", metrics.cpu_percent),
            ("memory_percent", metrics.memory_percent),
            ("disk_percent", metrics.disk_percent)
        ]
        
        for metric_name, value in alerts_to_check:
            threshold = self.alert_thresholds.get(metric_name)
            if threshold and value > threshold:
                await self._create_alert(
                    alert_type="system",
                    severity="warning" if value < threshold * 1.2 else "critical",
                    message=f"{metric_name} is {value:.1f}% (threshold: {threshold}%)",
                    metric_name=metric_name,
                    metric_value=value,
                    threshold=threshold
                )
    
    async def _check_application_alerts(self, metrics: ApplicationMetrics):
        """Check application-level alerts."""
        alerts_to_check = [
            ("avg_response_time", metrics.avg_response_time),
            ("error_rate", metrics.error_rate),
            ("queue_size", metrics.queue_size),
            ("active_connections", metrics.active_connections)
        ]
        
        for metric_name, value in alerts_to_check:
            threshold = self.alert_thresholds.get(metric_name)
            if threshold and value > threshold:
                await self._create_alert(
                    alert_type="application",
                    severity="warning" if value < threshold * 1.2 else "critical",
                    message=f"{metric_name} is {value:.1f} (threshold: {threshold})",
                    metric_name=metric_name,
                    metric_value=value,
                    threshold=threshold
                )
    
    async def _create_alert(
        self,
        alert_type: str,
        severity: str,
        message: str,
        metric_name: str,
        metric_value: float,
        threshold: float
    ):
        """Create a new performance alert."""
        alert = PerformanceAlert(
            alert_id=f"alert_{int(time.time())}_{metric_name}",
            timestamp=datetime.utcnow(),
            alert_type=alert_type,
            severity=severity,
            message=message,
            metric_name=metric_name,
            metric_value=metric_value,
            threshold=threshold
        )
        
        self.alerts.append(alert)
        
        # Store in Redis
        if self.redis_client:
            alert_key = f"alert:{alert.alert_id}"
            await self.redis_client.setex(alert_key, 86400, json.dumps(asdict(alert), default=str))
        
        logger.warning(f"Performance alert: {message}")
    
    async def _cleanup_old_data(self):
        """Clean up old metrics and alerts data."""
        try:
            # Clean up old metrics from Redis
            if self.redis_client:
                current_time = int(time.time())
                cutoff_time = current_time - 3600  # Keep 1 hour of data
                
                # Get all metrics keys
                metrics_keys = await self.redis_client.keys("metrics:*")
                for key in metrics_keys:
                    try:
                        timestamp = int(key.split(":")[1])
                        if timestamp < cutoff_time:
                            await self.redis_client.delete(key)
                    except (ValueError, IndexError):
                        continue
            
            # Clean up old alerts
            cutoff_time = datetime.utcnow() - timedelta(hours=24)
            self.alerts = [alert for alert in self.alerts if alert.timestamp > cutoff_time]
            
        except Exception as e:
            logger.error(f"Error cleaning up old data: {e}")
    
    async def get_current_metrics(self) -> Dict[str, Any]:
        """Get current system and application metrics."""
        try:
            system_metrics = await self._collect_system_metrics()
            app_metrics = await self._collect_application_metrics()
            
            return {
                "system": asdict(system_metrics),
                "application": asdict(app_metrics),
                "timestamp": datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting current metrics: {e}")
            return {}
    
    async def get_metrics_history(self, hours: int = 1) -> List[Dict[str, Any]]:
        """Get metrics history for the specified time period."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            return [
                metrics for metrics in self.metrics_history
                if metrics["timestamp"] > cutoff_time
            ]
            
        except Exception as e:
            logger.error(f"Error getting metrics history: {e}")
            return []
    
    async def get_active_alerts(self) -> List[Dict[str, Any]]:
        """Get all active (unresolved) alerts."""
        try:
            active_alerts = [alert for alert in self.alerts if not alert.resolved]
            return [asdict(alert) for alert in active_alerts]
            
        except Exception as e:
            logger.error(f"Error getting active alerts: {e}")
            return []
    
    async def resolve_alert(self, alert_id: str) -> bool:
        """Resolve a specific alert."""
        try:
            for alert in self.alerts:
                if alert.alert_id == alert_id:
                    alert.resolved = True
                    logger.info(f"Alert {alert_id} resolved")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error resolving alert {alert_id}: {e}")
            return False
    
    async def update_alert_thresholds(self, new_thresholds: Dict[str, float]):
        """Update alert thresholds."""
        try:
            self.alert_thresholds.update(new_thresholds)
            logger.info(f"Updated alert thresholds: {new_thresholds}")
            
        except Exception as e:
            logger.error(f"Error updating alert thresholds: {e}")
    
    async def generate_performance_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate a comprehensive performance report."""
        try:
            # Get metrics history
            metrics_history = await self.get_metrics_history(hours)
            
            if not metrics_history:
                return {"error": "No metrics data available"}
            
            # Calculate statistics
            system_metrics = [m["system"] for m in metrics_history]
            app_metrics = [m["application"] for m in metrics_history]
            
            # System statistics
            cpu_values = [m["cpu_percent"] for m in system_metrics]
            memory_values = [m["memory_percent"] for m in system_metrics]
            disk_values = [m["disk_percent"] for m in system_metrics]
            
            # Application statistics
            response_times = [m["avg_response_time"] for m in app_metrics if m["avg_response_time"] > 0]
            error_rates = [m["error_rate"] for m in app_metrics]
            queue_sizes = [m["queue_size"] for m in app_metrics]
            
            report = {
                "report_period": f"{hours} hours",
                "generated_at": datetime.utcnow().isoformat(),
                "system_performance": {
                    "cpu": {
                        "avg": sum(cpu_values) / len(cpu_values) if cpu_values else 0,
                        "max": max(cpu_values) if cpu_values else 0,
                        "min": min(cpu_values) if cpu_values else 0
                    },
                    "memory": {
                        "avg": sum(memory_values) / len(memory_values) if memory_values else 0,
                        "max": max(memory_values) if memory_values else 0,
                        "min": min(memory_values) if memory_values else 0
                    },
                    "disk": {
                        "avg": sum(disk_values) / len(disk_values) if disk_values else 0,
                        "max": max(disk_values) if disk_values else 0,
                        "min": min(disk_values) if disk_values else 0
                    }
                },
                "application_performance": {
                    "response_time": {
                        "avg": sum(response_times) / len(response_times) if response_times else 0,
                        "max": max(response_times) if response_times else 0,
                        "min": min(response_times) if response_times else 0
                    },
                    "error_rate": {
                        "avg": sum(error_rates) / len(error_rates) if error_rates else 0,
                        "max": max(error_rates) if error_rates else 0,
                        "min": min(error_rates) if error_rates else 0
                    },
                    "queue_size": {
                        "avg": sum(queue_sizes) / len(queue_sizes) if queue_sizes else 0,
                        "max": max(queue_sizes) if queue_sizes else 0,
                        "min": min(queue_sizes) if queue_sizes else 0
                    }
                },
                "alerts": {
                    "total_alerts": len(self.alerts),
                    "active_alerts": len([a for a in self.alerts if not a.resolved]),
                    "critical_alerts": len([a for a in self.alerts if a.severity == "critical" and not a.resolved])
                },
                "recommendations": self._generate_performance_recommendations(metrics_history)
            }
            
            return report
            
        except Exception as e:
            logger.error(f"Error generating performance report: {e}")
            return {"error": str(e)}
    
    def _generate_performance_recommendations(self, metrics_history: List[Dict[str, Any]]) -> List[str]:
        """Generate performance recommendations based on metrics history."""
        recommendations = []
        
        try:
            # Analyze system metrics
            system_metrics = [m["system"] for m in metrics_history]
            app_metrics = [m["application"] for m in metrics_history]
            
            # CPU analysis
            cpu_values = [m["cpu_percent"] for m in system_metrics]
            if cpu_values and max(cpu_values) > 80:
                recommendations.append("High CPU usage detected. Consider scaling up or optimizing CPU-intensive operations.")
            
            # Memory analysis
            memory_values = [m["memory_percent"] for m in system_metrics]
            if memory_values and max(memory_values) > 85:
                recommendations.append("High memory usage detected. Consider increasing memory or optimizing memory usage.")
            
            # Response time analysis
            response_times = [m["avg_response_time"] for m in app_metrics if m["avg_response_time"] > 0]
            if response_times and max(response_times) > 10:
                recommendations.append("High response times detected. Consider optimizing AI processing or increasing worker capacity.")
            
            # Error rate analysis
            error_rates = [m["error_rate"] for m in app_metrics]
            if error_rates and max(error_rates) > 5:
                recommendations.append("High error rate detected. Investigate error causes and improve error handling.")
            
            # Queue size analysis
            queue_sizes = [m["queue_size"] for m in app_metrics]
            if queue_sizes and max(queue_sizes) > 100:
                recommendations.append("Large queue sizes detected. Consider adding more workers or optimizing queue processing.")
            
            if not recommendations:
                recommendations.append("System performance is within acceptable limits.")
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            recommendations.append("Unable to generate recommendations due to data analysis error.")
        
        return recommendations


# Global instance
performance_monitoring_service = PerformanceMonitoringService()
