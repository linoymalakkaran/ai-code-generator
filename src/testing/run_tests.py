#!/usr/bin/env python3
"""
Test Runner Script for the concurrent AI system.
"""
import sys
import os
import asyncio
import logging
import argparse
import json
from datetime import datetime
from typing import Dict, Any

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, src_dir)

from testing.testing_framework import TestingFramework
from testing.load_testing_service import LoadTestingService
from testing.performance_monitoring_service import PerformanceMonitoringService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('test_results.log')
    ]
)

logger = logging.getLogger(__name__)


async def run_comprehensive_tests(
    base_url: str = "http://localhost:8000",
    ws_url: str = "ws://localhost:8000/ws",
    output_file: str = None
) -> Dict[str, Any]:
    """Run comprehensive test suite."""
    logger.info("Starting comprehensive test suite...")
    
    framework = TestingFramework(base_url, ws_url)
    await framework.initialize()
    
    try:
        results = await framework.run_comprehensive_test_suite()
        
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            logger.info(f"Test results saved to {output_file}")
        
        return results
        
    except Exception as e:
        logger.error(f"Comprehensive test suite failed: {e}")
        raise


async def run_load_tests(
    num_users: int = 50,
    duration: int = 120,
    base_url: str = "http://localhost:8000",
    ws_url: str = "ws://localhost:8000/ws",
    output_file: str = None
) -> Dict[str, Any]:
    """Run load tests."""
    logger.info(f"Starting load tests with {num_users} users for {duration} seconds...")
    
    load_testing_service = LoadTestingService(base_url, ws_url)
    
    try:
        metrics = await load_testing_service.run_load_test(
            num_users=num_users,
            duration_seconds=duration,
            messages_per_user=20,
            message_interval=1.0
        )
        
        report = load_testing_service.generate_test_report(metrics)
        
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Load test results saved to {output_file}")
        
        return report
        
    except Exception as e:
        logger.error(f"Load tests failed: {e}")
        raise


async def run_stress_tests(
    max_users: int = 200,
    base_url: str = "http://localhost:8000",
    ws_url: str = "ws://localhost:8000/ws",
    output_file: str = None
) -> Dict[str, Any]:
    """Run stress tests."""
    logger.info(f"Starting stress tests with up to {max_users} users...")
    
    load_testing_service = LoadTestingService(base_url, ws_url)
    
    try:
        metrics = await load_testing_service.run_stress_test(
            max_users=max_users,
            ramp_up_duration=120,
            hold_duration=300,
            ramp_down_duration=120
        )
        
        report = load_testing_service.generate_test_report(metrics)
        
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Stress test results saved to {output_file}")
        
        return report
        
    except Exception as e:
        logger.error(f"Stress tests failed: {e}")
        raise


async def run_performance_monitoring(
    duration: int = 300,
    output_file: str = None
) -> Dict[str, Any]:
    """Run performance monitoring."""
    logger.info(f"Starting performance monitoring for {duration} seconds...")
    
    monitoring_service = PerformanceMonitoringService()
    await monitoring_service.initialize()
    
    try:
        # Start monitoring
        monitoring_task = asyncio.create_task(monitoring_service.start_monitoring())
        
        # Wait for specified duration
        await asyncio.sleep(duration)
        
        # Stop monitoring
        await monitoring_service.stop_monitoring()
        monitoring_task.cancel()
        
        # Generate report
        report = await monitoring_service.generate_performance_report(1)
        
        if output_file:
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Performance monitoring results saved to {output_file}")
        
        return report
        
    except Exception as e:
        logger.error(f"Performance monitoring failed: {e}")
        raise


async def run_quick_smoke_tests(
    base_url: str = "http://localhost:8000",
    ws_url: str = "ws://localhost:8000/ws"
) -> Dict[str, Any]:
    """Run quick smoke tests to verify basic functionality."""
    logger.info("Running quick smoke tests...")
    
    framework = TestingFramework(base_url, ws_url)
    await framework.initialize()
    
    try:
        # Run only unit and integration tests
        unit_results = await framework._run_unit_tests()
        integration_results = await framework._run_integration_tests()
        
        results = {
            "smoke_tests": {
                "unit_tests": unit_results,
                "integration_tests": integration_results
            },
            "overall_status": "PASS" if (
                unit_results.get("failed_tests", 0) == 0 and
                integration_results.get("failed_tests", 0) == 0
            ) else "FAIL"
        }
        
        logger.info(f"Smoke tests completed. Status: {results['overall_status']}")
        return results
        
    except Exception as e:
        logger.error(f"Smoke tests failed: {e}")
        raise


def print_test_summary(results: Dict[str, Any]):
    """Print a summary of test results."""
    print("\n" + "="*80)
    print("TEST RESULTS SUMMARY")
    print("="*80)
    
    if "test_summary" in results:
        summary = results["test_summary"]
        print(f"Total Tests: {summary.get('total_tests', 0)}")
        print(f"Passed: {summary.get('passed_tests', 0)}")
        print(f"Failed: {summary.get('failed_tests', 0)}")
        print(f"Success Rate: {summary.get('success_rate', 0):.1f}%")
        print(f"Overall Status: {results.get('overall_status', 'UNKNOWN')}")
    
    if "recommendations" in results:
        print("\nRecommendations:")
        for i, rec in enumerate(results["recommendations"], 1):
            print(f"  {i}. {rec}")
    
    print("="*80)


def main():
    """Main entry point for the test runner."""
    parser = argparse.ArgumentParser(description="Run tests for the concurrent AI system")
    parser.add_argument("--test-type", choices=[
        "comprehensive", "load", "stress", "performance", "smoke"
    ], default="comprehensive", help="Type of tests to run")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Base URL for the API")
    parser.add_argument("--ws-url", default="ws://localhost:8000/ws", help="WebSocket URL")
    parser.add_argument("--output", help="Output file for test results")
    parser.add_argument("--users", type=int, default=50, help="Number of users for load/stress tests")
    parser.add_argument("--duration", type=int, default=120, help="Test duration in seconds")
    parser.add_argument("--max-users", type=int, default=200, help="Maximum users for stress tests")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Generate output filename if not provided
    if not args.output:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        args.output = f"test_results_{args.test_type}_{timestamp}.json"
    
    async def run_tests():
        try:
            if args.test_type == "comprehensive":
                results = await run_comprehensive_tests(
                    args.base_url, args.ws_url, args.output
                )
            elif args.test_type == "load":
                results = await run_load_tests(
                    args.users, args.duration, args.base_url, args.ws_url, args.output
                )
            elif args.test_type == "stress":
                results = await run_stress_tests(
                    args.max_users, args.base_url, args.ws_url, args.output
                )
            elif args.test_type == "performance":
                results = await run_performance_monitoring(
                    args.duration, args.output
                )
            elif args.test_type == "smoke":
                results = await run_quick_smoke_tests(
                    args.base_url, args.ws_url
                )
            else:
                raise ValueError(f"Unknown test type: {args.test_type}")
            
            print_test_summary(results)
            logger.info(f"Tests completed successfully. Results saved to {args.output}")
            
        except Exception as e:
            logger.error(f"Tests failed: {e}")
            sys.exit(1)
    
    # Run the tests
    asyncio.run(run_tests())


if __name__ == "__main__":
    main()
